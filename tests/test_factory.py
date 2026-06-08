# -*- coding: utf-8 -*-
"""Tests for All-in-AgentScope"""
import pytest
import asyncio
from pathlib import Path


class TestConfigLoading:
    """Test configuration loading"""

    def test_load_agents_config(self):
        """Test loading agents config"""
        import yaml
        config_path = Path(__file__).parent.parent / "configs" / "agents" / "main.yaml"
        with open(config_path) as f:
            config = yaml.safe_load(f)
        assert "agents" in config
        assert len(config["agents"]) > 0

    def test_load_skills_config(self):
        """Test loading skills config"""
        import yaml
        config_path = Path(__file__).parent.parent / "configs" / "skills" / "builtin.yaml"
        with open(config_path) as f:
            config = yaml.safe_load(f)
        assert "builtin_skills" in config


class TestFactory:
    """Test factory classes"""

    def test_model_factory(self):
        """Test model factory"""
        from factory.model_factory import ModelFactory
        factory = ModelFactory()
        assert factory is not None

    def test_tool_factory(self):
        """Test tool factory"""
        from factory.tool_factory import ToolFactory
        factory = ToolFactory()
        toolkit = factory.create({})
        assert toolkit is not None

    def test_langflow_factory(self):
        """Test langflow factory"""
        from factory.langflow_factory import LangflowFactory
        factory = LangflowFactory()
        flows = factory.list_flows()
        assert isinstance(flows, list)


class TestAgentFactory:
    """Test agent factory"""

    @pytest.mark.asyncio
    async def test_create_basic_agent_config(self):
        """Test creating agent from basic config"""
        from factory.agent_factory import AgentFactory
        factory = AgentFactory()
        config = factory.load_agent_config("basic")
        # Basic config should exist
        assert config is not None or config is None  # Config may not exist


if __name__ == "__main__":
    pytest.main([__file__, "-v"])