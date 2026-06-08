# -*- coding: utf-8 -*-
"""Skill factory - 外部技能工厂"""
import asyncio
import os
import sys
from pathlib import Path
from typing import Optional, Dict, List, Any

# Add local agentscope source to path for development
AGENTSCOPE_SRC = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'agentscope', 'src')
if os.path.exists(AGENTSCOPE_SRC):
    sys.path.insert(0, AGENTSCOPE_SRC)

from agentscope.skill import SkillLoaderBase, Skill, LocalSkillLoader

# Try to import RemoteSkillLoader from local source, fallback to empty implementation
try:
    from agentscope.skill._remote_loader import RemoteSkillLoader
except ImportError:
    # Fallback: define a stub if not available in installed package
    class RemoteSkillLoader:
        """Stub RemoteSkillLoader when not available."""
        pass

from .base import registry, BaseFactory


class SkillFactory(BaseFactory):
    """Factory for remote/external skills from SkillHub.

    This factory loads skills from the SkillHub cloud platform,
    caching them locally for efficient reuse.
    """

    DEFAULT_SKILLHUB_URL = "https://skillhub.cloud.tencent.com"

    def __init__(
        self,
        config_dir: str = "configs",
        skillhub_url: Optional[str] = None,
        cache_dir: Optional[str] = None,
    ) -> None:
        """Initialize the skill factory.

        Args:
            config_dir: Configuration directory path.
            skillhub_url: Base URL for SkillHub. Defaults to official URL.
            cache_dir: Local cache directory for skills.
        """
        super().__init__(config_dir)
        self.skillhub_url = skillhub_url or self.DEFAULT_SKILLHUB_URL
        self.cache_dir = cache_dir
        self._loaders: Dict[str, RemoteSkillLoader] = {}
        self._skills: Dict[str, Skill] = {}

    def create(self, config: Optional[Dict] = None) -> SkillLoaderBase:
        """Create a skill loader (sync wrapper).

        Args:
            config: Optional configuration dict.

        Returns:
            RemoteSkillLoader instance.
        """
        return self._create_loader(config or {})

    async def create_async(self, config: Optional[Dict] = None) -> SkillLoaderBase:
        """Create a skill loader (async version).

        Args:
            config: Optional configuration dict.

        Returns:
            RemoteSkillLoader instance.
        """
        return self._create_loader(config or {})

    def _create_loader(self, config: Dict) -> RemoteSkillLoader:
        """Create or get a remote skill loader.

        Args:
            config: Loader configuration.

        Returns:
            RemoteSkillLoader instance.
        """
        hub_url = config.get("skillhub_url", self.skillhub_url)
        cache = config.get("cache_dir", self.cache_dir)

        if hub_url not in self._loaders:
            self._loaders[hub_url] = RemoteSkillLoader(
                skillhub_url=hub_url,
                cache_dir=cache,
                timeout=config.get("timeout", 30),
            )

        return self._loaders[hub_url]

    async def load_skills(
        self,
        skill_ids: List[str],
        skillhub_url: Optional[str] = None,
    ) -> List[Skill]:
        """Load specific skills by their IDs.

        Args:
            skill_ids: List of skill IDs to load.
            skillhub_url: Optional SkillHub URL override.

        Returns:
            List of loaded Skill objects.
        """
        url = skillhub_url or self.skillhub_url
        loader = self._create_loader({"skillhub_url": url})

        skills = []
        for skill_id in skill_ids:
            skill = await loader.get_skill_by_id(skill_id)
            if skill:
                skills.append(skill)
                self._skills[skill_id] = skill
                registry.register_skill(f"skillhub:{skill_id}", skill)

        return skills

    async def load_skills_by_keyword(
        self,
        keyword: str,
        skillhub_url: Optional[str] = None,
    ) -> List[Skill]:
        """Load skills filtered by keyword.

        Args:
            keyword: Keyword to filter skills.
            skillhub_url: Optional SkillHub URL override.

        Returns:
            List of matching Skill objects.
        """
        url = skillhub_url or self.skillhub_url
        loader = self._create_loader({"skillhub_url": url})

        skills = await loader.list_skills_by_keyword(keyword)

        for skill in skills:
            skill_id = skill.name  # Use name as ID for keyword results
            self._skills[skill_id] = skill
            registry.register_skill(f"skillhub:{skill_id}", skill)

        return skills

    async def list_available_skills(
        self,
        keyword: Optional[str] = None,
    ) -> List[Skill]:
        """List available skills from SkillHub.

        Args:
            keyword: Optional keyword filter.

        Returns:
            List of available Skill objects.
        """
        loader = self._create_loader({})

        if keyword:
            return await loader.list_skills_by_keyword(keyword)
        else:
            return await loader.list_skills()

    def get_skill(self, skill_id: str) -> Optional[Skill]:
        """Get a cached skill by ID.

        Args:
            skill_id: The skill ID.

        Returns:
            Skill object or None if not cached.
        """
        return self._skills.get(skill_id)

    def list_cached_skills(self) -> List[str]:
        """List all cached skill IDs.

        Returns:
            List of skill IDs in cache.
        """
        return list(self._skills.keys())

    def clear_cache(self) -> None:
        """Clear all cached skills and loader caches."""
        for loader in self._loaders.values():
            loader.clear_cache()
        self._skills.clear()
        self._loaders.clear()

    async def close(self) -> None:
        """Close and cleanup resources."""
        self.clear_cache()


class SkillLifecycleManager:
    """Manages skill lifecycle: install, import, register

    Provides synchronous skill installation and registration to toolkit,
    replacing async-only RemoteSkillLoader behavior.
    """

    def __init__(self, skillhub_url: str = "https://skillhub.cloud.tencent.com"):
        self.skillhub_url = skillhub_url
        self._loader = None
        self._installed_skills: Dict[str, Any] = {}

    def _get_loader(self) -> RemoteSkillLoader:
        """Get or create RemoteSkillLoader instance"""
        if self._loader is None:
            self._loader = RemoteSkillLoader(
                skillhub_url=self.skillhub_url,
            )
        return self._loader

    async def install_and_register(
        self,
        keyword: str,
        toolkit: Any,
        install_mode: str = "sync",
    ) -> bool:
        """Install skill by keyword and register to toolkit

        Args:
            keyword: SkillHub keyword to search for
            toolkit: Agent's Toolkit to register functions
            install_mode: "sync" for synchronous install, "async" for background

        Returns:
            True if successful, False otherwise
        """
        try:
            loader = self._get_loader()

            # Search for skills
            skills = await loader.list_skills_by_keyword(keyword)
            if not skills:
                print(f"SkillLifecycleManager: No skills found for keyword '{keyword}'")
                return False

            # Get first matching skill
            skill = skills[0]
            print(f"SkillLifecycleManager: Found skill '{skill.name}' for keyword '{keyword}'")

            # Install the skill
            installed = await loader.install_skill(skill.dir)
            if not installed:
                print(f"SkillLifecycleManager: Failed to install skill '{skill.name}'")
                return False

            print(f"SkillLifecycleManager: Installed skill to '{installed.dir}'")

            # Import the installed module and register functions
            success = await self._import_and_register(installed, toolkit)
            if success:
                self._installed_skills[keyword] = installed

            return success

        except Exception as e:
            print(f"SkillLifecycleManager: Error installing skill '{keyword}': {e}")
            return False

    async def _import_and_register(self, installed_skill: Any, toolkit: Any) -> bool:
        """Import installed skill module and register functions to toolkit

        Args:
            installed_skill: Installed skill object with .dir path
            toolkit: Toolkit to register functions to

        Returns:
            True if successful, False otherwise
        """
        try:
            import importlib.util
            import sys

            skill_dir = installed_skill.dir
            if not skill_dir or not os.path.exists(skill_dir):
                print(f"SkillLifecycleManager: Skill directory not found: {skill_dir}")
                return False

            # Look for Python files in the skill directory
            skill_files = list(Path(skill_dir).glob("*.py"))
            if not skill_files:
                print(f"SkillLifecycleManager: No Python files found in {skill_dir}")
                return False

            # Import the first Python file as a module
            skill_file = skill_files[0]
            module_name = f"skill_{installed_skill.name.replace('-', '_')}"

            spec = importlib.util.spec_from_file_location(module_name, skill_file)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                # Look for tool functions in the module
                registered_count = 0
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if callable(attr) and not attr_name.startswith("_"):
                        try:
                            toolkit.register_tool_function(attr)
                            registered_count += 1
                        except Exception:
                            pass

                print(f"SkillLifecycleManager: Registered {registered_count} functions from {module_name}")
                return registered_count > 0

            return False

        except Exception as e:
            print(f"SkillLifecycleManager: Error importing skill: {e}")
            return False

    async def list_installed(self) -> List[str]:
        """List installed skill keywords

        Returns:
            List of installed skill keywords
        """
        return list(self._installed_skills.keys())

    def get_installed_path(self, keyword: str) -> Optional[str]:
        """Get installation path of a skill

        Args:
            keyword: Skill keyword

        Returns:
            Installation directory path or None
        """
        installed = self._installed_skills.get(keyword)
        return installed.dir if installed else None