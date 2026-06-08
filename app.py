# -*- coding: utf-8 -*-
"""All-in-AgentScope - 统一智能体运行时

主入口文件 - 支持深度调研智能体与 SkillHub 外部技能
"""
import asyncio
import os
import sys
import argparse
from pathlib import Path
from typing import Any, Dict, Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from agentscope.message import Msg, TextBlock
from agentscope_runtime.engine import AgentApp
from agentscope_runtime.engine.schemas.agent_schemas import AgentRequest, Message

from factory import AgentFactory, AgentRegistry, langflow_factory

# Global agent factory instance
agent_factory = AgentFactory()

# Global agent registry for hot-reload
agent_registry = AgentRegistry(
    config_path=str(project_root / "configs" / "agents" / "main.yaml"),
    agent_factory=agent_factory,
)

# Load environment variables from .env file
# Look for .env in project root
env_path = project_root / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try parent directory
    parent_env = project_root.parent / ".env"
    if parent_env.exists():
        load_dotenv(parent_env)
    else:
        load_dotenv()  # Use default lookup

# Create AgentApp instance
agent_app = AgentApp(
    app_name="AllInAgentScope",
    app_description="统一智能体运行时：支持深度调研 + SkillHub 外部技能",
)


@agent_app.init
async def init_func(self):
    """Initialize runtime"""
    print("=" * 60)
    print("All-in-AgentScope Runtime Initializing...")
    print("=" * 60)

    # Load configurations
    try:
        from factory.base import registry

        # Load agents config
        agents_config = _load_config("configs/agents/main.yaml")
        agents = agents_config.get("agents", {})
        print(f"Loaded {len(agents)} agent configurations")

        # List available skills
        print("Checking SkillHub skills...")
        try:
            result = os.popen("skillhub --version").read().strip()
            print(f"  skillhub CLI: {result}")
        except Exception:
            print("  skillhub CLI: not installed")

    except Exception as e:
        print(f"Config loading: {e}")

    print("=" * 60)
    print("Ready for requests!")
    print("=" * 60)

    # Start watching for config changes (hot-reload)
    agent_registry.start_watching()


@agent_app.shutdown
async def shutdown_func(self):
    """Cleanup on shutdown"""
    agent_registry.stop_watching()
    await agent_factory.close()
    print("All-in-AgentScope Runtime shutdown complete.")


def _load_config(path: str) -> Dict:
    """Load YAML config safely"""
    import yaml
    config_path = project_root / path
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}


def _convert_message(msg_dict: Dict) -> Msg:
    """Convert API message format to internal Msg format."""
    role = msg_dict.get("role", "user")
    content = msg_dict.get("content", "")

    if isinstance(content, list):
        blocks = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    blocks.append(TextBlock(type="text", text=item.get("text", "")))
            elif isinstance(item, str):
                blocks.append(TextBlock(type="text", text=item))

        if not blocks:
            blocks = [TextBlock(type="text", text="")]
        return Msg(name=role, content=blocks, role=role)
    else:
        return Msg(
            name=role,
            content=[TextBlock(type="text", text=str(content))] if content else [],
            role=role
        )


@agent_app.query(framework="agentscope")
async def query_func(
    self,
    msgs,
    request: AgentRequest = None,
    **kwargs,
):
    """Handle agent queries"""
    agent_config = _resolve_agent_config(request, kwargs)
    if not agent_config:
        yield _error_msg("Missing agent configuration"), False
        return

    agent_type = agent_config.get("type", "react")

    if agent_type == "langflow":
        async for chunk in _handle_langflow(msgs, agent_config):
            yield chunk
        return

    async for result in _handle_react_agent(msgs, agent_config):
        yield result


async def _handle_langflow(msgs, config: Dict):
    """Handle Langflow workflow execution"""
    flow_name = config.get("flow_name")
    workflow_config = config.get("workflow", {})

    try:
        async for chunk in langflow_factory.invoke(
            flow_name,
            {"messages": msgs},
            config=workflow_config,
        ):
            yield chunk, False
        yield None, True

    except FileNotFoundError as e:
        yield _error_msg(f"Flow file not found: {e}"), False
    except Exception as e:
        yield _error_msg(f"Langflow execution error: {e}"), False


async def _handle_react_agent(msgs, config: Dict):
    """Handle ReAct agent execution including deep research"""
    try:
        agent = await agent_factory.create_agent(config)

        internal_msgs = []
        if msgs:
            for msg in msgs:
                if isinstance(msg, dict):
                    internal_msgs.append(_convert_message(msg))
                elif isinstance(msg, Msg):
                    internal_msgs.append(msg)
                else:
                    internal_msgs.append(Msg(
                        name="user",
                        content=[TextBlock(type="text", text=str(msg))],
                        role="user"
                    ))

        result = await agent(internal_msgs if internal_msgs else None)

        if isinstance(result, Msg):
            yield result, True
        elif isinstance(result, list):
            for msg in result:
                yield msg, False
            yield None, True
        else:
            yield Msg(
                name="assistant",
                content=[TextBlock(type="text", text=str(result))],
                role="assistant",
            ), True

    except Exception as e:
        import traceback
        traceback.print_exc()
        yield _error_msg(f"Agent execution error: {str(e)}"), False


def _resolve_agent_config(request: AgentRequest, kwargs: Dict) -> Dict:
    """Resolve agent configuration from request"""
    if kwargs.get("config"):
        return kwargs.get("config")

    agent_type = kwargs.get("agent_type")
    if agent_type:
        return agent_factory.load_agent_config(agent_type) or {}

    agent_type = kwargs.get("type")
    if agent_type:
        return {
            "type": agent_type,
            "flow_name": kwargs.get("flow_name"),
            "model": kwargs.get("model", {}),
            "sys_prompt": kwargs.get("sys_prompt", "You are a helpful assistant."),
        }

    return {
        "type": "react",
        "name": "DefaultAgent",
        "model": {"type": "dashscope", "model_name": "qwen-max"},
        "sys_prompt": "You are a helpful assistant.",
    }


def _error_msg(text: str) -> Msg:
    """Create error message"""
    return Msg(
        name="system",
        content=[TextBlock(type="text", text=f"Error: {text}")],
        role="assistant",
    )


# ==================== Management APIs ====================

@agent_app.endpoint("/api/agents", methods=["GET"])
async def list_agents():
    """List all configured agents"""
    try:
        config = _load_config("configs/agents/main.yaml")
        return {"agents": config.get("agents", {})}
    except Exception as e:
        return {"error": str(e)}


@agent_app.endpoint("/api/agents/{name}", methods=["GET"])
async def get_agent(name: str):
    """Get a specific agent's status"""
    agent = agent_registry.get_agent(name)
    if agent:
        return {"name": name, "status": "loaded", "type": type(agent).__name__}
    return {"name": name, "status": "not_loaded"}


@agent_app.endpoint("/api/agents/{name}/reload", methods=["POST"])
async def reload_agent(name: str):
    """Manually reload a specific agent"""
    try:
        agent = await agent_registry.reload_agent(name)
        if agent:
            return {"status": "ok", "message": f"Agent '{name}' reloaded successfully"}
        else:
            return {"status": "error", "message": f"Agent '{name}' not found in config"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@agent_app.endpoint("/api/flows", methods=["GET"])
async def list_flows():
    """List all available Langflow workflows"""
    try:
        flows = langflow_factory.list_flows()
        return {
            "flows": [
                {
                    "name": flow,
                    **langflow_factory.get_flow_info(flow),
                }
                for flow in flows
            ]
        }
    except Exception as e:
        return {"flows": [], "error": str(e)}


@agent_app.endpoint("/api/flows/{flow_name}/reload", methods=["POST"])
async def reload_flow(flow_name: str):
    """Hot reload a specific flow"""
    try:
        langflow_factory.load_flow(flow_name, force_reload=True)
        return {"status": "ok", "message": f"Flow '{flow_name}' reloaded successfully"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@agent_app.endpoint("/api/flows/{flow_name}", methods=["GET"])
async def get_flow_info(flow_name: str):
    """Get information about a specific flow"""
    return langflow_factory.get_flow_info(flow_name)


@agent_app.endpoint("/api/skills", methods=["GET"])
async def list_skills():
    """List all available skills from SkillHub"""
    try:
        from agentscope.skill import RemoteSkillLoader
        loader = RemoteSkillLoader()
        skills = await loader.list_skills()
        return {
            "skills": [
                {"name": s.name, "description": s.description, "dir": s.dir}
                for s in skills
            ]
        }
    except Exception as e:
        return {"skills": [], "error": str(e)}


@agent_app.endpoint("/api/skills/search", methods=["GET"])
async def search_skills(keyword: str = ""):
    """Search skills by keyword"""
    try:
        from agentscope.skill import RemoteSkillLoader
        loader = RemoteSkillLoader()
        if keyword:
            skills = await loader.list_skills_by_keyword(keyword)
        else:
            skills = await loader.list_skills()
        return {
            "skills": [
                {"name": s.name, "description": s.description, "slug": s.dir}
                for s in skills
            ]
        }
    except Exception as e:
        return {"skills": [], "error": str(e)}


@agent_app.endpoint("/api/skills/install", methods=["POST"])
async def install_skill(slug: str):
    """Install a skill by slug"""
    try:
        from agentscope.skill import RemoteSkillLoader
        loader = RemoteSkillLoader()
        skill = await loader.install_skill(slug)
        if skill:
            return {
                "status": "ok",
                "skill": {"name": skill.name, "description": skill.description, "dir": skill.dir}
            }
        else:
            return {"status": "error", "message": "Failed to install skill"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@agent_app.endpoint("/api/mcp", methods=["GET"])
async def list_mcp_servers():
    """List all configured MCP servers"""
    try:
        config = _load_config("configs/skills/mcp.yaml")
        return {"mcp_servers": config.get("mcp_servers", {})}
    except Exception as e:
        return {"error": str(e)}


@agent_app.endpoint("/api/health", methods=["GET"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "agents": len(_load_config("configs/agents/main.yaml").get("agents", {})),
        "skills_available": True,
    }


@agent_app.endpoint("/api/deep-research", methods=["POST"])
async def deep_research(query: str, keyword: str = "agent-browser"):
    """Quick deep research endpoint"""
    try:
        from agentscope.skill import RemoteSkillLoader

        loader = RemoteSkillLoader()
        skills = await loader.list_skills_by_keyword(keyword)

        if not skills:
            return {"error": f"No skills found for keyword: {keyword}"}

        installed = await loader.install_skill(skills[0].dir)

        return {
            "status": "ok",
            "query": query,
            "skill_loaded": installed.name if installed else None,
            "skill_dir": installed.dir if installed else None,
            "instructions": installed.markdown[:500] if installed else None,
        }
    except Exception as e:
        return {"error": str(e)}


@agent_app.endpoint("/api/chat", methods=["POST"])
async def chat(request_data: dict):
    """Simple chat endpoint for deep research"""
    try:
        message = request_data.get("message", "")
        agent_type = request_data.get("agent_type", "basic")

        if not message:
            return {"error": "No message provided"}

        agent_config = agent_factory.load_agent_config(agent_type)
        if not agent_config:
            return {"error": f"Agent type '{agent_type}' not found"}

        agent = await agent_factory.create_agent(agent_config)

        from agentscope.message import Msg, TextBlock
        msg = Msg(
            name="user",
            content=[TextBlock(type="text", text=message)],
            role="user"
        )

        result = await agent.reply([msg])

        response_text = ""
        if isinstance(result, Msg):
            response_text = result.get_text_content()
        elif isinstance(result, list) and result:
            response_text = result[0].get_text_content() if hasattr(result[0], 'get_text_content') else str(result[0])
        else:
            response_text = str(result)

        return {
            "status": "ok",
            "message": message,
            "response": response_text,
            "agent_type": agent_type
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


@agent_app.endpoint("/api/tool/execute", methods=["POST"])
async def execute_tool(request_data: dict):
    """Execute a tool call and return result"""
    try:
        tool_call_id = request_data.get("tool_call_id", "")
        tool_name = request_data.get("tool_name", "")
        tool_input = request_data.get("tool_input", {})

        result = ""
        state = "success"

        if tool_name == "Bash" or tool_name == "bash":
            command = tool_input.get("command", "")
            import subprocess
            try:
                proc = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                result = proc.stdout if proc.stdout else proc.stderr
                if proc.returncode != 0:
                    state = "failed"
            except Exception as e:
                result = str(e)
                state = "failed"

        elif tool_name == "Read":
            file_path = tool_input.get("file_path", "")
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    result = f.read()
            except Exception as e:
                result = str(e)
                state = "failed"

        elif tool_name == "Write":
            file_path = tool_input.get("file_path", "")
            content = tool_input.get("content", "")
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
                result = f"Written to {file_path}"
            except Exception as e:
                result = str(e)
                state = "failed"

        else:
            result = f"Tool {tool_name} not implemented for auto-execution"
            state = "failed"

        return {
            "tool_call_id": tool_call_id,
            "tool_name": tool_name,
            "result": result,
            "state": state
        }

    except Exception as e:
        return {
            "tool_call_id": request_data.get("tool_call_id", ""),
            "result": str(e),
            "state": "failed"
        }


@agent_app.endpoint("/api/chat/stream", methods=["POST"])
async def chat_stream(request_data: dict):
    """Streaming chat endpoint - auto-executes tools internally via agent's toolkit"""
    try:
        message = request_data.get("message", "")
        agent_type = request_data.get("agent_type", "basic")

        if not message:
            yield {"error": "No message provided"}
            return

        agent_config = agent_factory.load_agent_config(agent_type)
        if not agent_config:
            yield {"error": f"Agent type '{agent_type}' not found"}
            return

        agent = await agent_factory.create_agent(agent_config)

        from agentscope.message import Msg, TextBlock
        msg = Msg(
            name="user",
            content=[TextBlock(type="text", text=message)],
            role="user"
        )

        from agentscope.event import (
            ReplyStartEvent,
            ReplyEndEvent,
            ModelCallStartEvent,
            ModelCallEndEvent,
            ToolCallStartEvent,
            ToolCallDeltaEvent,
            ToolCallEndEvent,
            ToolResultStartEvent,
            ToolResultTextDeltaEvent,
            ToolResultEndEvent,
            TextBlockDeltaEvent,
            TextBlockEndEvent,
        )

        full_response = ""

        # The agent's toolkit auto-executes tools internally.
        # We just forward events to the client.
        async for event in agent.reply_stream([msg]):
            if isinstance(event, ReplyStartEvent):
                yield {"type": "start", "agent_type": agent_type}

            elif isinstance(event, ModelCallStartEvent):
                yield {"type": "llm_call", "model": event.model_name}

            elif isinstance(event, ModelCallEndEvent):
                yield {"type": "llm_call_end"}

            elif isinstance(event, ToolCallStartEvent):
                yield {
                    "type": "tool_call_start",
                    "id": event.tool_call_id,
                    "name": event.tool_call_name
                }

            elif isinstance(event, ToolCallDeltaEvent):
                yield {
                    "type": "tool_call_delta",
                    "id": event.tool_call_id,
                    "delta": event.delta
                }

            elif isinstance(event, ToolCallEndEvent):
                yield {"type": "tool_call_end", "id": event.tool_call_id}

            elif isinstance(event, ToolResultStartEvent):
                yield {
                    "type": "tool_result_start",
                    "id": event.tool_call_id,
                    "name": event.tool_call_name
                }

            elif isinstance(event, ToolResultTextDeltaEvent):
                yield {
                    "type": "tool_result",
                    "id": event.tool_call_id,
                    "delta": event.delta
                }

            elif isinstance(event, ToolResultEndEvent):
                yield {
                    "type": "tool_result_end",
                    "id": event.tool_call_id,
                    "state": str(event.state)
                }

            elif isinstance(event, TextBlockDeltaEvent):
                full_response += event.delta
                yield {"type": "text_delta", "delta": event.delta}

            elif isinstance(event, TextBlockEndEvent):
                yield {"type": "text_end", "id": event.id}

            elif isinstance(event, ReplyEndEvent):
                yield {"type": "end", "response": full_response}
                return

        yield {"type": "end", "response": full_response}

    except Exception as e:
        import traceback
        traceback.print_exc()
        yield {"type": "error", "error": str(e)}


# ==================== Main Entry ====================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="All-in-AgentScope Runtime")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8080, help="Port to bind to")
    parser.add_argument("--config-dir", default="configs", help="Config directory")
    args = parser.parse_args()

    print(f"Starting All-in-AgentScope Runtime on {args.host}:{args.port}")
    print(f"Config directory: {args.config_dir}")
    print()
    print("Available endpoints:")
    print("  POST /process     - Execute agent")
    print("  GET  /api/agents  - List agents")
    print("  GET  /api/flows   - List workflows")
    print("  GET  /api/skills  - List SkillHub skills")
    print("  GET  /api/skills/search?keyword=xxx - Search skills")
    print("  POST /api/deep-research - Quick research test")
    print("  GET  /health     - Health check")
    print()

    agent_app.run(host=args.host, port=args.port)
