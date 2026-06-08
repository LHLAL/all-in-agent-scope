# -*- coding: utf-8 -*-
"""Model factory - 模型工厂"""
import os
from typing import Any, Dict, Optional
from agentscope.model import (
    DashScopeChatModel,
    OpenAIChatModel,
    ChatModelBase,
)
from agentscope.formatter import (
    DashScopeChatFormatter,
    OpenAIChatFormatter,
    FormatterBase,
)
from agentscope.credential import DashScopeCredential
from .base import BaseFactory


class ModelFactory(BaseFactory):
    """Model factory for creating LLM instances"""

    MODEL_CLASSES = {
        "dashscope": DashScopeChatModel,
        "openai": OpenAIChatModel,
        "minimax": OpenAIChatModel,
    }

    # MiniMax API endpoint
    MINIMAX_BASE_URL = "https://api.minimax.chat/v1"

    FORMATTER_CLASSES = {
        "DashScopeChatFormatter": DashScopeChatFormatter,
        "OpenAIChatFormatter": OpenAIChatFormatter,
    }

    def create(self, config: Dict[str, Any]) -> ChatModelBase:
        """Create a model instance from config

        Args:
            config: Model configuration dict, e.g.:
                {
                    "type": "dashscope",
                    "model_name": "qwen-max",
                    "api_key_env": "DASHSCOPE_API_KEY"
                }
        """
        if isinstance(config, str):
            # Simple string config: "dashscope" or "openai"
            model_type = config.lower()
            model_config = {}
        else:
            model_type = config.get("type", "dashscope").lower()
            # Only use relevant config fields, not 'type', 'formatter', etc.
            model_config = {k: v for k, v in config.items() 
                          if k not in ['type', 'formatter', 'sys_prompt', 'max_iters']}
            
        if model_type not in self.MODEL_CLASSES:
            raise ValueError(f"Unknown model type: {model_type}")

        # Handle API key from environment variable
        api_key_env = model_config.pop("api_key_env", None)
        if api_key_env:
            api_key = os.getenv(api_key_env, "")
        elif "api_key" in model_config:
            api_key = model_config.pop("api_key")
        elif "credential" in model_config:
            api_key = model_config.pop("credential")
        else:
            # Try to get from environment for dashscope
            if model_type == "dashscope":
                api_key = os.getenv("DASHSCOPE_API_KEY", "")
            else:
                api_key = ""

        # Handle model_name -> model for dashscope
        model_name = model_config.pop("model_name", None)
        if not model_name:
            model_name = model_config.pop("model", "qwen-max")
        
        # Create model
        model_class = self.MODEL_CLASSES[model_type]
        
        if model_type == "dashscope":
            # Create credential for dashscope
            credential = DashScopeCredential(api_key=api_key)
            return model_class(
                credential=credential,
                model=model_name,
                **model_config
            )
        elif model_type == "openai":
            return model_class(
                model=model_name,
                api_key=api_key,
                **model_config
            )
        elif model_type == "minimax":
            # MiniMax uses OpenAI-compatible API with custom base_url
            from agentscope.credential import OpenAICredential
            # Create credential with base_url
            credential = OpenAICredential(
                api_key=api_key,
                base_url=self.MINIMAX_BASE_URL
            )
            return model_class(
                credential=credential,
                model=model_name,
                **model_config
            )
        else:
            return model_class(**model_config)

    def create_formatter(self, formatter_type: str) -> FormatterBase:
        """Create a formatter instance

        Args:
            formatter_type: Formatter type name, e.g., "DashScopeChatFormatter"
        """
        formatter_class = self.FORMATTER_CLASSES.get(formatter_type)
        if not formatter_class:
            # Default to DashScope formatter
            formatter_class = DashScopeChatFormatter
        return formatter_class()

    def get_model_config(self, model_name: str) -> Dict:
        """Load model config from file

        Args:
            model_name: Model config filename without extension
        """
        return self.load_config_safe(f"models/{model_name}.yaml")