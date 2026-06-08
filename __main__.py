# -*- coding: utf-8 -*-
"""Main entry point for All-in-AgentScope"""
from app import agent_app

if __name__ == "__main__":
    agent_app.run(host="0.0.0.0", port=8080)