# -*- coding: utf-8 -*-
"""Base factory and registry"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import yaml
from pathlib import Path


class BaseFactory(ABC):
    """Base factory class"""

    def __init__(self, config_dir: str = "configs"):
        self.config_dir = Path(config_dir)
        self._cache: Dict[str, Any] = {}

    def load_config(self, relative_path: str) -> Dict:
        """Load YAML config"""
        config_path = self.config_dir / relative_path
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def load_config_safe(self, relative_path: str) -> Dict:
        """Load YAML config safely, return empty dict if not found"""
        try:
            return self.load_config(relative_path)
        except FileNotFoundError:
            return {}

    @abstractmethod
    def create(self, config: Dict) -> Any:
        """Create instance"""
        pass


class Registry:
    """Global registry for skills and agents"""

    def __init__(self):
        self._skills: Dict[str, Any] = {}
        self._agents: Dict[str, Any] = {}
        self._flows: Dict[str, Any] = {}

    def register_skill(self, name: str, skill: Any) -> None:
        """Register a skill"""
        self._skills[name] = skill

    def get_skill(self, name: str) -> Optional[Any]:
        """Get a skill"""
        return self._skills.get(name)

    def list_skills(self) -> List[str]:
        """List all registered skills"""
        return list(self._skills.keys())

    def register_agent(self, name: str, agent: Any) -> None:
        """Register an agent"""
        self._agents[name] = agent

    def get_agent(self, name: str) -> Optional[Any]:
        """Get an agent"""
        return self._agents.get(name)

    def register_flow(self, name: str, flow: Any) -> None:
        """Register a flow"""
        self._flows[name] = flow

    def get_flow(self, name: str) -> Optional[Any]:
        """Get a flow"""
        return self._flows.get(name)

    def clear(self) -> None:
        """Clear all registries"""
        self._skills.clear()
        self._agents.clear()
        self._flows.clear()


# Global registry instance
registry = Registry()