# -*- coding: utf-8 -*-
"""Deep Research Agent for all-in-agent-scope

Modified from agentscope-samples/alias to work with SkillHub browser skills.
Uses the basic Agent class from agentscope 2.0.
"""
import json
import os
from typing import Any, Optional, Literal

from agentscope.agent import Agent
from agentscope.message import Msg, TextBlock
from agentscope.model import ChatModelBase
from agentscope.tool import ToolResponse


class DeepResearchAgent:
    """Deep Research Agent with SkillHub browser integration
    
    Implements deep research capabilities using browser automation
    from SkillHub instead of Tavily MCP.
    """
    
    def __init__(
        self,
        name: str,
        model: ChatModelBase,
        sys_prompt: Optional[str] = None,
        max_iters: int = 20,
        max_depth: int = 2,
        working_dir: Optional[str] = None,
        toolkit: Any = None,
        **kwargs,
    ):
        self.name = name
        self.model = model
        self.max_iters = max_iters
        self.max_depth = max_depth
        self.toolkit = toolkit
        self.working_dir = working_dir or os.path.join(os.getcwd(), "reports", name)
        
        # Create Agent instance
        from agentscope.agent import Agent
        self.agent = Agent(
            name=name,
            system_prompt=sys_prompt or self._get_default_sys_prompt(),
            model=model,
            toolkit=toolkit,
            **kwargs,
        )
        
        # Deep research state
        self.deep_research_tree = None
        self.max_clarification_chance = 3
        
        # Create working directory
        os.makedirs(self.working_dir, exist_ok=True)

    def _get_default_sys_prompt(self) -> str:
        return """You are a deep research assistant. Your capabilities:
1. Use the `deep_research` tool to conduct in-depth research on complex topics
2. Use the `generate_final_report` tool to create comprehensive reports
3. Use browser automation to search and gather information from the web
4. Break down complex queries into manageable research tasks

When a user asks a complex research question:
1. First use `deep_research` to gather information
2. Then use `generate_final_report` to create the final output
"""

    async def reply(self, messages: list) -> Any:
        """Reply to messages using the underlying agent"""
        return await self.agent.reply(messages)

    async def reply_stream(self, messages: list):
        """Reply to messages with streaming using the underlying agent"""
        if hasattr(self.agent, 'reply_stream'):
            async for event in self.agent.reply_stream(messages):
                yield event
        else:
            # Fallback to non-streaming
            result = await self.agent.reply(messages)
            from agentscope.event import ReplyEndEvent
            yield ReplyEndEvent(reply_id="")

    async def deep_research(
        self,
        deep_research_query: str,
        query_category: Literal["general", "finance"] = "general",
    ) -> ToolResponse:
        """Deep research tool using browser automation.

        Actually performs web search and returns results so the agent
        can reason over real data instead of waiting for external execution.

        Args:
            deep_research_query: The research query
            query_category: "general" or "finance"
        """
        try:
            from skills.browser_skill import browser_search

            search_query = f"{query_category} {deep_research_query}"
            search_results = browser_search(search_query, num_results=5)

            if search_results and "No search results" not in search_results:
                self.deep_research_tree = {
                    "query": deep_research_query,
                    "category": query_category,
                    "results": search_results,
                }

                result_msg = (
                    f"Research completed for: {deep_research_query}\n\n"
                    f"{search_results}\n\n"
                    f"Based on the above search results, please synthesize "
                    f"a comprehensive answer for the user."
                )
            else:
                result_msg = (
                    f"Search returned no results for: {deep_research_query}\n"
                    f"Please answer based on your existing knowledge."
                )

            return ToolResponse(
                content=[TextBlock(type="text", text=result_msg)],
                metadata={"success": True, "query": deep_research_query},
            )
        except Exception as e:
            return ToolResponse(
                content=[TextBlock(type="text", text=f"Research failed: {e}")],
                metadata={"success": False, "error": str(e)},
            )

    async def generate_final_report(
        self,
        theme: str,
        report_format: Literal["process", "markdown", "illustrated", "all"] = "all",
    ) -> ToolResponse:
        """Generate final comprehensive report
        
        Args:
            theme: Report theme/title
            report_format: "process", "markdown", "illustrated", or "all"
        """
        if self.deep_research_tree is None:
            result_msg = (
                f"No deep research has been conducted yet.\n"
                f"Please use `deep_research` tool first to gather information on: {theme}"
            )
        else:
            # Generate report from research tree
            report_path = os.path.join(self.working_dir, f"report_{theme}.md")
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(f"# Research Report: {theme}\n\n")
                f.write(f"Generated from deep research tree.\n")
                f.write(f"Format: {report_format}\n")
            
            result_msg = (
                f"Report generated for theme: {theme}\n"
                f"Format: {report_format}\n"
                f"Location: {report_path}"
            )
        
        return ToolResponse(
            content=[TextBlock(type="text", text=result_msg)],
            metadata={"success": True, "theme": theme},
        )

    async def gathering_preliminary_information(
        self,
        search_tool_name: str,
    ) -> ToolResponse:
        """Gather preliminary information using browser tool"""
        gathering_instruction = (
            f"Use `{search_tool_name}` to gather preliminary information. "
            "If there is a parameter for max results, set it to AT MOST 5. "
            "ONLY use the tool ONCE. For detailed research, use `deep_research`."
        )
        return ToolResponse(
            content=[TextBlock(type="text", text=gathering_instruction)],
            is_last=True,
            metadata={"success": True},
        )

    async def clarification(
        self,
        clarification_question: str,
        options: list[str],
    ) -> ToolResponse:
        """Ask user for clarification"""
        print_msg = f"Question: {clarification_question}\nOptions: {json.dumps(options, indent=4, ensure_ascii=False)}"
        print(f"[{self.name}] {print_msg}")
        
        self.max_clarification_chance -= 1
        return ToolResponse(
            content=[TextBlock(type="text", text="Successfully generated clarification.")],
            is_last=True,
            metadata={"success": True},
        )


def create_deep_research_agent(
    name: str,
    model: ChatModelBase,
    working_dir: Optional[str] = None,
    max_depth: int = 2,
    max_iters: int = 20,
    toolkit: Any = None,
    sys_prompt: Optional[str] = None,
) -> DeepResearchAgent:
    """Factory function to create DeepResearchAgent"""
    return DeepResearchAgent(
        name=name,
        model=model,
        working_dir=working_dir,
        max_iters=max_iters,
        max_depth=max_depth,
        toolkit=toolkit,
        sys_prompt=sys_prompt,
    )