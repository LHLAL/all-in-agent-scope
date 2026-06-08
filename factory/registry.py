# -*- coding: utf-8 -*-
"""Agent Registry with FileWatcher for hot-reload

Manages Agent instance lifecycle with file-based configuration monitoring.
"""
import asyncio
import os
import yaml
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional, Callable
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent

from .base import BaseFactory


class ConfigFileHandler(FileSystemEventHandler):
    """Handler for config file changes"""

    def __init__(self, config_path: str, callback: Callable):
        self.config_path = Path(config_path).resolve()
        self.callback = callback
        self._last_modified = 0

    def on_modified(self, event):
        if Path(event.src_path).resolve() == self.config_path:
            # Debounce: ignore if modified within 100ms
            import time
            now = time.time()
            if now - self._last_modified > 0.1:
                self._last_modified = now
                self.callback()


class AgentRegistry:
    """Agent Registry with file watching for hot-reload

    Responsibilities:
    - Monitor config file changes using watchdog
    - Cache Agent instances
    - Trigger hot-reload on config changes
    """

    def __init__(self, config_path: str, agent_factory: "AgentFactory"):
        self.config_path = Path(config_path).resolve()
        self.factory = agent_factory
        self._agents: Dict[str, Any] = {}
        self._config_hash: str = ""
        self._observer: Optional[Observer] = None
        self._lock = asyncio.Lock()

        # Load initial config
        self._load_config_hash()

    def _load_config_hash(self) -> str:
        """Calculate hash of current config for change detection"""
        if not self.config_path.exists():
            return ""
        with open(self.config_path, "r", encoding="utf-8") as f:
            content = f.read()
            self._config_hash = hashlib.md5(content.encode()).hexdigest()
        return self._config_hash

    def _on_config_change(self) -> None:
        """Callback when config file is modified"""
        import threading
        asyncio.run(self._reload_agents())

    async def _reload_agents(self) -> None:
        """Reload agents that have changed in config"""
        async with self._lock:
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    new_content = f.read()
                    new_hash = hashlib.md5(new_content.encode()).hexdigest()

                if new_hash == self._config_hash:
                    return  # No actual change

                new_config = yaml.safe_load(new_content) or {}
                old_config = yaml.safe_load(
                    open(self.config_path.parent / "agents" / "main.yaml").read()
                ) if (self.config_path.parent / "agents" / "main.yaml").exists() else {}

                agents = new_config.get("agents", {})
                old_agents = old_config.get("agents", {}) if old_config else {}

                # Find changed or new agents
                for name, config in agents.items():
                    if name not in old_agents or old_agents[name] != config:
                        print(f"AgentRegistry: Detected change in '{name}', reloading...")
                        try:
                            agent = await self.factory.create_agent(config)
                            self._agents[name] = agent
                            print(f"AgentRegistry: '{name}' reloaded successfully")
                        except Exception as e:
                            print(f"AgentRegistry: Failed to reload '{name}': {e}")

                # Remove agents that were deleted from config
                for name in list(self._agents.keys()):
                    if name not in agents:
                        del self._agents[name]
                        print(f"AgentRegistry: Removed '{name}' from cache")

                self._config_hash = new_hash

            except Exception as e:
                print(f"AgentRegistry: Error reloading agents: {e}")

    def start_watching(self) -> None:
        """Start watching config file for changes"""
        if self._observer is not None:
            return

        config_dir = str(self.config_path.parent)
        handler = ConfigFileHandler(str(self.config_path), self._on_config_change)
        self._observer = Observer()
        self._observer.schedule(handler, config_dir, recursive=False)
        self._observer.daemon = True
        self._observer.start()
        print(f"AgentRegistry: Watching {self.config_path} for changes")

    def stop_watching(self) -> None:
        """Stop watching config file"""
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=1.0)
            self._observer = None
            print("AgentRegistry: Stopped watching")

    def get_agent(self, name: str) -> Optional[Any]:
        """Get cached agent instance"""
        return self._agents.get(name)

    def list_agents(self) -> Dict[str, Any]:
        """List all cached agents"""
        return dict(self._agents)

    async def reload_agent(self, name: str) -> Optional[Any]:
        """Manually trigger reload of a specific agent"""
        async with self._lock:
            try:
                config_path = self.config_path
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f) or {}

                agents = config.get("agents", {})
                if name in agents:
                    agent = await self.factory.create_agent(agents[name])
                    self._agents[name] = agent
                    print(f"AgentRegistry: '{name}' manually reloaded")
                    return agent
            except Exception as e:
                print(f"AgentRegistry: Failed to reload '{name}': {e}")
            return None

    async def preload_agents(self) -> None:
        """Preload all agents from config"""
        async with self._lock:
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f) or {}

                agents = config.get("agents", {})
                for name, agent_config in agents.items():
                    try:
                        agent = await self.factory.create_agent(agent_config)
                        self._agents[name] = agent
                        print(f"AgentRegistry: Preloaded '{name}'")
                    except Exception as e:
                        print(f"AgentRegistry: Failed to preload '{name}': {e}")

            except Exception as e:
                print(f"AgentRegistry: Failed to preload agents: {e}")
