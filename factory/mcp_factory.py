# -*- coding: utf-8 -*-
"""MCP factory - 远程工具工厂 (agentscope 2.0)"""
import os
from typing import Any, Dict, List, Optional
from agentscope.mcp import MCPClient, StdioMCPConfig, HttpMCPConfig
from agentscope.tool import Toolkit
from .base import BaseFactory, registry


class MCPFactory(BaseFactory):
    """Factory for MCP (Model Context Protocol) remote tools

    Supports agentscope 2.0 API:
    - Toolkit accepts mcps parameter in constructor
    - MCPClient is created from StdioMCPConfig or HttpMCPConfig
    """

    def __init__(self, config_dir: str = "configs"):
        super().__init__(config_dir)
        self._clients: Dict[str, MCPClient] = {}
        self._initialized: bool = False

    async def create(self, config: Dict) -> Toolkit:
        """Create toolkit with MCP tools

        Args:
            config: Config dict with "skills" containing MCP definitions

        Returns:
            Toolkit with MCP tools registered
        """
        # Get MCP server names from config
        skills = config.get("skills", [])
        mcp_names = []
        for skill in skills:
            if isinstance(skill, dict) and skill.get("mcp"):
                mcp_names.append(skill["mcp"])

        # If no skills specified, load all enabled MCPs from config
        if not mcp_names:
            mcp_config = self.load_config_safe("skills/mcp.yaml")
            mcp_servers = mcp_config.get("mcp_servers", {})
            mcp_names = [
                name for name, cfg in mcp_servers.items()
                if cfg.get("enabled", True)
            ]

        # Create MCP clients
        mcp_clients = []
        for mcp_name in mcp_names:
            client = await self._get_or_create_client(mcp_name)
            if client:
                mcp_clients.append(client)

        # Create toolkit with MCP clients
        return Toolkit(mcps=mcp_clients)

    async def _get_or_create_client(self, mcp_name: str) -> Optional[MCPClient]:
        """Get or create an MCP client

        Args:
            mcp_name: Name of the MCP server

        Returns:
            MCP client instance or None
        """
        if mcp_name in self._clients:
            return self._clients[mcp_name]

        # Load MCP config
        mcp_config = self.load_config_safe("skills/mcp.yaml")
        servers = mcp_config.get("mcp_servers", {})

        if mcp_name not in servers:
            return None

        return await self._create_client(mcp_name, servers[mcp_name])

    async def _create_client(self, name: str, config: Dict) -> Optional[MCPClient]:
        """Create an MCP client from config

        Args:
            name: Client name
            config: MCP server configuration

        Returns:
            Connected MCP client or None
        """
        mcp_type = config.get("type", "stdio").lower()
        enabled = config.get("enabled", True)

        if not enabled:
            return None

        # Resolve environment variables
        env = {}
        for key, value in config.get("env", {}).items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_name = value[2:-1]
                env[key] = os.getenv(env_name, "")
            else:
                env[key] = value

        try:
            if mcp_type == "stdio":
                mcp_config = StdioMCPConfig(
                    name=name,
                    command=config["command"],
                    args=config.get("args", []),
                    env=env if env else None,
                )
            elif mcp_type == "http":
                mcp_config = HttpMCPConfig(
                    name=name,
                    url=config["url"],
                    env=env if env else None,
                )
            else:
                return None

            client = MCPClient(**mcp_config.model_dump())
            await client.connect()
            self._clients[name] = client
            registry.register_skill(f"mcp:{name}", client)
            return client

        except Exception as e:
            print(f"Failed to create MCP client {name}: {e}")
            return None

    async def create_client(self, name: str, config: Dict) -> Optional[MCPClient]:
        """Public method to create a specific MCP client

        Args:
            name: Client name
            config: MCP server configuration

        Returns:
            Connected MCP client
        """
        return await self._create_client(name, config)

    async def close_all(self) -> None:
        """Close all MCP clients"""
        for name, client in self._clients.items():
            try:
                await client.close()
            except Exception:
                pass
        self._clients.clear()

    def list_mcp_servers(self) -> List[str]:
        """List all configured MCP servers"""
        mcp_config = self.load_config_safe("skills/mcp.yaml")
        return list(mcp_config.get("mcp_servers", {}).keys())

    def get_client(self, name: str) -> Optional[MCPClient]:
        """Get an existing MCP client"""
        return self._clients.get(name)
