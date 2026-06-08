# -*- coding: utf-8 -*-
"""Langflow factory - Langflow 工作流热加载工厂"""
import hashlib
import importlib
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, AsyncIterator
from .base import registry


class LangflowFactory:
    """Factory for loading and executing Langflow exported workflows

    Features:
    - Hot reload: detect file changes and reload automatically
    - Cache management: cache loaded flows for performance
    - Support for LangGraph, LangChain chains
    """

    def __init__(self, flows_dir: str = "flows", config_dir: str = "configs"):
        self.config_dir = Path(config_dir)
        self.flows_dir = Path(flows_dir)
        self._cache: Dict[str, Any] = {}
        self._cache_hash: Dict[str, str] = {}
        self._lock = False

    def load_config_safe(self, relative_path: str) -> Dict:
        """Load YAML config safely, return empty dict if not found"""
        try:
            config_path = self.config_dir / relative_path
            with open(config_path, "r", encoding="utf-8") as f:
                import yaml
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            return {}

    def _compute_hash(self, file_path: Path) -> str:
        """Compute MD5 hash of file content"""
        return hashlib.md5(file_path.read_bytes()).hexdigest()

    def _is_stale(self, flow_name: str, file_path: Path) -> bool:
        """Check if cache is stale

        Args:
            flow_name: Name of the flow
            file_path: Path to the flow file

        Returns:
            True if cache is stale and needs reload
        """
        if flow_name not in self._cache:
            return True
        current_hash = self._compute_hash(file_path)
        return self._cache_hash.get(flow_name) != current_hash

    def load_flow(
        self,
        flow_name: str,
        force_reload: bool = False,
        config: Optional[Dict] = None,
    ) -> Any:
        """Load a Langflow workflow with hot reload support

        Args:
            flow_name: Name of the workflow
            force_reload: Force reload even if not stale
            config: Optional workflow config

        Returns:
            Loaded flow/chain/graph object
        """
        # Determine file path
        if config and "file" in config:
            file_path = Path(config["file"])
        else:
            file_path = self.flows_dir / f"{flow_name}.py"

        if not file_path.exists():
            raise FileNotFoundError(f"Flow file not found: {file_path}")

        # Check if reload needed
        if not force_reload and not self._is_stale(flow_name, file_path):
            return self._cache[flow_name]

        # Prevent concurrent loading
        if self._lock:
            return self._cache.get(flow_name)
        self._lock = True

        try:
            # Dynamic compile and execute
            unique_name = f"flows_{flow_name}_{int(time.time()*1000)}"
            spec = importlib.util.spec_from_file_location(unique_name, file_path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[unique_name] = module
            spec.loader.exec_module(module)

            # Extract flow object (check common names)
            flow = (
                getattr(module, "flow", None)
                or getattr(module, "chain", None)
                or getattr(module, "graph", None)
                or getattr(module, "app", None)
            )

            if not flow:
                # List available exports for debugging
                available = [n for n in dir(module) if not n.startswith("_")]
                raise ValueError(
                    f"No flow/chain/graph/app found in {flow_name}.py. "
                    f"Available: {available}"
                )

            # Update cache
            self._cache[flow_name] = flow
            self._cache_hash[flow_name] = self._compute_hash(file_path)
            registry.register_flow(flow_name, flow)

            return flow

        finally:
            self._lock = False

    async def invoke(
        self,
        flow_name: str,
        inputs: Dict[str, Any],
        config: Optional[Dict] = None,
        force_reload: bool = False,
    ) -> AsyncIterator:
        """Execute a workflow asynchronously

        Args:
            flow_name: Name of the workflow
            inputs: Input parameters
            config: Optional workflow config
            force_reload: Force reload before execution

        Yields:
            Response chunks
        """
        flow = self.load_flow(flow_name, force_reload, config)

        # Check if LangGraph graph
        if hasattr(flow, "astream"):
            async for chunk in flow.astream(inputs, stream_mode="messages"):
                yield chunk
        elif hasattr(flow, "ainvoke"):
            result = await flow.ainvoke(inputs)
            yield result
        elif hasattr(flow, "stream"):
            for chunk in flow.stream(inputs):
                yield chunk
        else:
            result = flow.invoke(inputs)
            yield result

    def list_flows(self) -> list:
        """List all available workflows

        Returns:
            List of workflow names
        """
        if not self.flows_dir.exists():
            return []
        return [f.stem for f in self.flows_dir.glob("*.py")]

    def get_flow_info(self, flow_name: str) -> Dict:
        """Get information about a workflow

        Args:
            flow_name: Name of the workflow

        Returns:
            Dict with flow information
        """
        file_path = self.flows_dir / f"{flow_name}.py"
        if not file_path.exists():
            return {"exists": False}

        return {
            "exists": True,
            "file": str(file_path.relative_to(self.flows_dir)),
            "full_path": str(file_path),
            "modified": file_path.stat().st_mtime,
            "hash": self._compute_hash(file_path),
            "hot_reload_enabled": True,
        }

    def clear_cache(self, flow_name: Optional[str] = None) -> None:
        """Clear cache for specific flow or all flows

        Args:
            flow_name: Specific flow to clear, or None for all
        """
        if flow_name:
            self._cache.pop(flow_name, None)
            self._cache_hash.pop(flow_name, None)
        else:
            self._cache.clear()
            self._cache_hash.clear()


# Global instance
langflow_factory = LangflowFactory()