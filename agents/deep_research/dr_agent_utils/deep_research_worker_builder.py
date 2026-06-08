# -*- coding: utf-8 -*-
"""Deep Research Worker Builder for SkillHub browser

Modified from original to use SkillHub browser skills instead of Tavily MCP.
"""
import uuid
from typing import Callable
from agentscope.memory import InMemoryMemory
from agentscope.agent import ReActAgent


def default_dr_worker_builder(self, toolkit=None):
    """Default worker builder using SkillHub browser skills
    
    Uses browser automation from SkillHub instead of Tavily search.
    """
    worker_sys_prompt = (
        "You are a helpful assistant who is good at "
        "searching online information and "
        "summarizing the gathered information. "
        "Use the browser automation skill to search the web."
    )
    
    # Create worker toolkit - will be populated with SkillHub browser tools
    from agentscope.tool import ToolMetadata
    
    worker_toolkit = toolkit  # Use the same toolkit as parent
    
    worker = ReActAgent(
        name="Deep_Research_Assistant_" + str(uuid.uuid4())[:8],
        model=self.model,
        formatter=self.formatter,
        memory=InMemoryMemory(),
        toolkit=worker_toolkit,
        sys_prompt=worker_sys_prompt,
        max_iters=10,
    )
    return worker


def get_deep_research_worker_builder(
    worker_type: str = "default",
) -> Callable:
    """Get worker builder function
    
    Args:
        worker_type: "default" or "finance"
    """
    return default_dr_worker_builder