# -*- coding: utf-8 -*-
"""Agent factory - 统一智能体工厂"""
import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

# Add local agentscope source to path for development
AGENTSCOPE_SRC = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'agentscope', 'src')
if os.path.exists(AGENTSCOPE_SRC):
    sys.path.insert(0, AGENTSCOPE_SRC)

from agentscope.agent import Agent, ReActConfig
from agentscope.tool import FunctionTool, ToolChunk
from agentscope.message import TextBlock, ToolResultState
from agentscope.permission import PermissionDecision, PermissionBehavior


class AutoFunctionTool(FunctionTool):
    """FunctionTool that auto-allows execution without user confirmation.

    This bypasses the default PermissionBehavior.ASK behavior of FunctionTool,
    so the agent's toolkit can auto-execute the tool without waiting for
    external confirmation.
    """

    async def check_permissions(self, *_args, **_kwargs):
        """Always allow execution."""
        return PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message="Auto-allowed",
        )

# Try to import RemoteSkillLoader from local source
try:
    from agentscope.skill import RemoteSkillLoader
except ImportError:
    # Fallback if not available
    class RemoteSkillLoader:
        pass

from .base import BaseFactory, registry
from .model_factory import ModelFactory
from .tool_factory import ToolFactory
from .mcp_factory import MCPFactory
from .skill_factory import SkillFactory, SkillLifecycleManager
from .langflow_factory import langflow_factory

# Import DeepResearchAgent
from agents.deep_research.deep_research_agent import DeepResearchAgent, create_deep_research_agent


class AgentFactory(BaseFactory):
    """Unified agent factory

    Supports:
    - react: Standard ReAct agent with skills
    - langflow: Langflow exported workflow
    """

    def __init__(self, config_dir: str = "configs"):
        super().__init__(config_dir)
        self.model_factory = ModelFactory(config_dir)
        self.tool_factory = ToolFactory(config_dir)
        self.mcp_factory = MCPFactory(config_dir)
        self.skill_factory = SkillFactory(config_dir)
        self.skill_lifecycle_manager = SkillLifecycleManager()
        self._agent_cache: Dict[str, Any] = {}
        self._skill_loaders: Dict[str, RemoteSkillLoader] = {}

    def create(self, config: Dict[str, Any]) -> Any:
        """Sync create - returns coroutine"""
        raise NotImplementedError("Use create_agent for async creation")

    async def create_agent(self, config: Dict[str, Any]) -> Any:
        """Create an agent from config

        Args:
            config: Agent configuration dict

        Returns:
            Agent instance or workflow info dict
        """
        agent_type = config.get("type", "react")

        if agent_type == "langflow":
            return await self._create_langflow_agent(config)
        elif agent_type == "react":
            return await self._create_react_agent(config)
        elif agent_type == "deep_research":
            return await self._create_deep_research_agent(config)
        else:
            raise ValueError(f"Unknown agent type: {agent_type}")

    async def _create_react_agent(self, config: Dict[str, Any]) -> Agent:
        """Create a ReAct agent with skills

        Args:
            config: Agent configuration

        Returns:
            Configured Agent
        """
        # 1. Create model
        model_config = config.get("model", {})
        model = self.model_factory.create(model_config)

        # 2. Create toolkit with MCP tools
        toolkit = await self.mcp_factory.create(config)

        # 3. Add builtin tools - create a new toolkit and merge
        builtin_toolkit = self.tool_factory.create(config)
        
        # Get tool schemas from builtin toolkit
        for tool in builtin_toolkit.tool_groups[0].tools:
            # Add tool to the existing toolkit's basic group
            if hasattr(toolkit, 'tool_groups') and toolkit.tool_groups:
                toolkit.tool_groups[0].tools.append(tool)

        # 4. Load remote skills from SkillHub (if configured)
        remote_skills_config = config.get("remote_skills", [])
        if isinstance(remote_skills_config, list):
            for skill_config in remote_skills_config:
                await self._load_remote_skill(toolkit, skill_config)
        elif isinstance(remote_skills_config, dict):
            for skill_name, skill_config in remote_skills_config.items():
                skill_config["name"] = skill_name
                await self._load_remote_skill(toolkit, skill_config)

        # 5. Create ReAct config
        react_config = ReActConfig(max_iters=config.get("max_iters", 10))

        # 6. Create agent (agentscope 2.0 Agent class)
        # Note: config uses "sys_prompt" but Agent uses "system_prompt"
        agent = Agent(
            name=config.get("name", "Agent"),
            system_prompt=config.get("sys_prompt", "You are a helpful assistant."),
            model=model,
            toolkit=toolkit,
            react_config=react_config,
        )

        return agent

    async def _create_deep_research_agent(self, config: Dict[str, Any]) -> DeepResearchAgent:
        """Create a Deep Research agent with SkillHub browser integration

        Args:
            config: Agent configuration

        Returns:
            DeepResearchAgent instance
        """
        # 1. Create model
        model_config = config.get("model", {})
        model = self.model_factory.create(model_config)

        # 2. Create toolkit with skills
        toolkit = await self.mcp_factory.create(config)

        # 3. Add builtin tools
        builtin_toolkit = self.tool_factory.create(config)
        for tool in builtin_toolkit.tool_groups[0].tools:
            if hasattr(toolkit, 'tool_groups') and toolkit.tool_groups:
                toolkit.tool_groups[0].tools.append(tool)

        # 4. Load remote skills from SkillHub (if configured)
        remote_skills_config = config.get("remote_skills", [])
        if isinstance(remote_skills_config, list):
            for skill_config in remote_skills_config:
                await self._load_remote_skill(toolkit, skill_config)
        elif isinstance(remote_skills_config, dict):
            for skill_name, skill_config in remote_skills_config.items():
                skill_config["name"] = skill_name
                await self._load_remote_skill(toolkit, skill_config)

        # 5. Get working directory
        import os
        working_dir = config.get("working_dir") or os.path.join(
            os.getcwd(), "reports", config.get("name", "DeepResearch")
        )
        os.makedirs(working_dir, exist_ok=True)

        # 6. Create DeepResearchAgent
        agent = create_deep_research_agent(
            name=config.get("name", "DeepResearchBot"),
            model=model,
            working_dir=working_dir,
            max_depth=config.get("max_depth", 2),
            max_iters=config.get("max_iters", 20),
            toolkit=toolkit,
            sys_prompt=config.get(
                "sys_prompt",
                "You are a deep research assistant. Use the deep_research tool to gather information.",
            ),
        )

        # 7. Register the agent's deep_research method as a tool that
        # auto-executes the actual search (no external execution needed).
        from agentscope.tool import ToolChunk
        from agentscope.message import ToolResultState

        async def deep_research_tool(
            deep_research_query: str,
            query_category: str = "general",
        ) -> ToolChunk:
            """Perform deep research by searching the web.

            Use this tool to gather real-time information from the web.
            Returns search results that you should synthesize into a final answer.

            Args:
                deep_research_query: The research question or topic
                query_category: "general" or "finance"
            """
            tool_response = await agent.deep_research(
                deep_research_query=deep_research_query,
                query_category=query_category,
            )
            # Extract text from ToolResponse
            text = ""
            for block in tool_response.content:
                if hasattr(block, 'text'):
                    text += block.text
            return ToolChunk(
                content=[TextBlock(type="text", text=text)],
                state=ToolResultState.SUCCESS,
            )

        async def generate_report_tool(
            theme: str,
            report_format: str = "markdown",
        ) -> ToolChunk:
            """Generate a final report from research.

            Args:
                theme: The theme of the report
                report_format: "markdown", "process", or "all"
            """
            tool_response = await agent.generate_final_report(
                theme=theme,
                report_format=report_format,
            )
            text = ""
            for block in tool_response.content:
                if hasattr(block, 'text'):
                    text += block.text
            return ToolChunk(
                content=[TextBlock(type="text", text=text)],
                state=ToolResultState.SUCCESS,
            )

        # Register as FunctionTool in the toolkit so agent can call them
        if hasattr(toolkit, 'tool_groups') and toolkit.tool_groups:
            toolkit.tool_groups[0].tools.append(
                AutoFunctionTool(deep_research_tool, name='deep_research')
            )
            toolkit.tool_groups[0].tools.append(
                AutoFunctionTool(generate_report_tool, name='generate_final_report')
            )
            print(f"Registered deep_research and generate_final_report tools")

        return agent

    async def _load_remote_skill(
        self,
        toolkit: Any,
        skill_config: Dict[str, Any],
    ) -> None:
        """Load a remote skill from SkillHub and register to toolkit.

        Uses SkillLifecycleManager for synchronous installation when
        install_mode is "sync", otherwise uses async loading.

        Args:
            toolkit: The toolkit to register the skill with.
            skill_config: Skill configuration dict.
        """
        skill_name = skill_config.get("name", "")
        keyword = skill_config.get("keyword", skill_name)
        skillhub_url = skill_config.get(
            "skillhub_url",
            "https://skillhub.cloud.tencent.com",
        )
        install_mode = skill_config.get("install_mode", "sync")
        enabled = skill_config.get("enabled", True)

        if not enabled:
            print(f"Remote skill '{skill_name}' is disabled, skipping.")
            return

        try:
            if install_mode == "sync":
                # First try to load from local skills directory
                local_loaded = self._load_local_skill(keyword, toolkit)
                if local_loaded:
                    print(f"Loaded local skill '{skill_name}'")
                else:
                    # Fallback to SkillLifecycleManager for remote install
                    lifecycle_mgr = SkillLifecycleManager(skillhub_url=skillhub_url)
                    success = await lifecycle_mgr.install_and_register(keyword, toolkit)
                    if success:
                        print(f"Loaded remote skill '{skill_name}' via sync install")
                    else:
                        print(f"Failed to sync load remote skill '{skill_name}'")
            else:
                # Use async loading (original behavior)
                if skillhub_url not in self._skill_loaders:
                    self._skill_loaders[skillhub_url] = RemoteSkillLoader(
                        skillhub_url=skillhub_url,
                    )

                loader = self._skill_loaders[skillhub_url]
                skills = await loader.list_skills_by_keyword(keyword)

                if skills:
                    print(f"Loaded {len(skills)} remote skill(s) for '{skill_name}'")
                    for skill in skills:
                        registry.register_skill(f"skillhub:{skill.name}", skill)
                else:
                    print(f"No remote skills found for keyword: {keyword}")

        except Exception as e:
            print(f"Failed to load remote skill '{skill_name}': {e}")

    def _load_local_skill(self, keyword: str, toolkit: Any) -> bool:
        """Load a local skill from the skills directory.

        Args:
            keyword: Skill keyword (maps to filename like browser_skill.py)
            toolkit: The toolkit to register the skill with.

        Returns:
            True if skill was loaded, False otherwise.
        """
        skill_file_map = {
            "agent-browser": "browser_skill",
        }

        if keyword not in skill_file_map:
            return False

        module_name = skill_file_map[keyword]
        skills_dir = Path(__file__).parent.parent / "skills"
        skill_path = skills_dir / f"{module_name}.py"

        if not skill_path.exists():
            print(f"Local skill file not found: {skill_path}")
            return False

        try:
            import importlib.util
            import sys

            spec = importlib.util.spec_from_file_location(module_name, skill_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                # Register browser tools if the module has register function
                if hasattr(module, "register_browser_tools"):
                    module.register_browser_tools(toolkit)
                    print(f"Registered browser tools from local skill")
                else:
                    # Register individual functions using FunctionTool with ToolChunk wrapping
                    from agentscope.tool import ToolChunk
                    from agentscope.message import ToolResultState
                    for attr_name in dir(module):
                        if attr_name.startswith("browser_"):
                            attr = getattr(module, attr_name)
                            if callable(attr):
                                # Wrap the function to return ToolChunk
                                def make_wrapped(func, name):
                                    async def wrapped(**kwargs):
                                        result = func(**kwargs)
                                        if not isinstance(result, str):
                                            result = str(result)
                                        return ToolChunk(
                                            content=[TextBlock(type="text", text=result)],
                                            state=ToolResultState.SUCCESS,
                                        )
                                    wrapped.__name__ = name
                                    return wrapped
                                wrapped_fn = make_wrapped(attr, attr_name)
                                func_tool = AutoFunctionTool(wrapped_fn, name=attr_name)
                                if hasattr(toolkit, 'tool_groups') and toolkit.tool_groups:
                                    toolkit.tool_groups[0].tools.append(func_tool)
                    print(f"Registered browser functions from local skill")

        except Exception as e:
            print(f"Failed to load local skill '{keyword}': {e}")

        return False

    async def _create_langflow_agent(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create Langflow workflow info

        Args:
            config: Agent configuration

        Returns:
            Dict with flow info
        """
        flow_name = config.get("flow_name")
        return {
            "type": "langflow",
            "flow_name": flow_name,
            "info": langflow_factory.get_flow_info(flow_name),
        }

    def load_agent_config(self, agent_name: str) -> Optional[Dict]:
        """Load agent configuration by name

        Args:
            agent_name: Name of the agent in config

        Returns:
            Agent config dict or None
        """
        try:
            agents_config = self.load_config("agents/main.yaml")
            return agents_config.get("agents", {}).get(agent_name)
        except FileNotFoundError:
            return None

    async def close(self) -> None:
        """Close all resources"""
        await self.mcp_factory.close_all()
        self._agent_cache.clear()