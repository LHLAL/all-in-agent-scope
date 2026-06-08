# -*- coding: utf-8 -*-
"""Common Agent Utilities for all-in-agent-scope

Simplified from original to remove AliasAgentBase dependencies.
"""


def get_user_input_to_mem_pre_reply_hook(agent, message):
    """Add user input to memory before reply"""
    pass


def save_post_reasoning_state(agent, message):
    """Save state after reasoning"""
    pass


def save_post_action_state(agent, message):
    """Save state after action"""
    pass


# Stub for compatibility
agent_load_states_pre_reply_hook = None
generate_response_post_action_hook = None
alias_post_print_hook = None


__all__ = [
    "get_user_input_to_mem_pre_reply_hook",
    "save_post_reasoning_state",
    "save_post_action_state",
    "agent_load_states_pre_reply_hook",
    "generate_response_post_action_hook",
    "alias_post_print_hook",
]