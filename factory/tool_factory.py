# -*- coding: utf-8 -*-
"""Tool factory - Builtin tools factory for agentscope 2.0"""
from typing import Any, Dict, List
from agentscope.tool import Toolkit, Read, Write, Bash
from .base import BaseFactory, registry


# Builtin tools mapping: name -> class
BUILTIN_TOOLS = {
    "view_text_file": Read,
    "write_text_file": Write,
    "execute_shell_command": Bash,
}


class ToolFactory(BaseFactory):
    """Factory for builtin tools (agentscope 2.0)"""

    def __init__(self, config_dir: str = "configs"):
        super().__init__(config_dir)

    def create(self, config: Dict) -> Toolkit:
        """Create toolkit from config

        Args:
            config: Config dict, may contain "skills" list

        Returns:
            Configured Toolkit
        """
        # Get list of tool names from config
        skills = config.get("skills", [])
        tool_names = [s.get("builtin") for s in skills if "builtin" in s]
        
        # If no skills specified, use default tools
        if not tool_names:
            tool_names = ["view_text_file", "write_text_file", "execute_shell_command"]
        
        # Create tool instances
        tool_instances = []
        for name in tool_names:
            if name in BUILTIN_TOOLS:
                tool_instances.append(BUILTIN_TOOLS[name]())
        
        # Create toolkit with tools
        toolkit = Toolkit(tools=tool_instances)
        
        # Register in registry
        for name, tool_cls in BUILTIN_TOOLS.items():
            if tool_cls and tool_cls() in tool_instances:
                registry.register_skill(f"builtin:{name}", tool_cls())
        
        return toolkit

    def create_from_names(self, tool_names: List[str]) -> Toolkit:
        """Create toolkit from list of tool names

        Args:
            tool_names: List of tool names to register

        Returns:
            Configured Toolkit
        """
        tool_instances = []
        for name in tool_names:
            if name in BUILTIN_TOOLS:
                tool_instances.append(BUILTIN_TOOLS[name]())
        
        return Toolkit(tools=tool_instances)