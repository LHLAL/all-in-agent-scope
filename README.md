# All-in-AgentScope

统一智能体运行时系统 - 基于 agentscope + agentscope-runtime 构建，支持热加载和 AgentScope Studio 可观测性

## 特性

- **高代码开发**: 使用 agentscope 构建智能体，支持 ReAct 模式
- **低代码支持**: 加载 Langflow 导出的 Python 工作流
- **配置文件驱动**: 通过 YAML 添加新智能体，最小改动
- **本地 + 远程工具**: 内置工具 + MCP (Model Context Protocol) + 本地浏览器自动化
- **热加载**: 配置文件变更自动重载智能体
- **Studio 可观测**: 集成 AgentScope Studio 实时追踪
- **工具自动执行**: `AutoFunctionTool` 子类让 FunctionTool 绕过默认确认机制，端到端自动执行，无需客户端确认

## 项目结构

```
all-in-agent-scope/
├── factory/                 # 工厂模块
│   ├── base.py             # 基础工厂类
│   ├── model_factory.py    # 模型工厂
│   ├── tool_factory.py     # 内置工具工厂
│   ├── mcp_factory.py      # MCP 工具工厂
│   ├── skill_factory.py     # 技能工厂 (含 SkillLifecycleManager)
│   ├── registry.py          # 智能体注册表 (含 AgentRegistry)
│   ├── langflow_factory.py # Langflow 工作流工厂
│   └── agent_factory.py    # 智能体工厂 (含 AutoFunctionTool)
├── agents/                  # 智能体实现
│   └── deep_research/       # 深度调研智能体
├── configs/                  # 配置文件
│   ├── agents/main.yaml     # 智能体配置
│   ├── models/main.yaml     # 模型配置
│   └── skills/              # 工具配置
├── skills/                  # 本地技能
│   ├── calculator.py
│   ├── file_ops.py
│   └── browser_skill.py     # 浏览器自动化技能 (AutoFunctionTool 包装)
├── flows/                   # Langflow 工作流
├── tests/                   # 测试
├── app.py                   # 主入口
└── requirements.txt         # 依赖
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
# 或
pip install pyyaml watchdog
```

### 2. 配置环境变量

```bash
cp .env.template .env
# 编辑 .env 添加 API Keys
```

### 3. 启动服务

```bash
python app.py
```

服务启动后访问:
- Agent 服务: `http://localhost:8080/process`
- API 文档: `http://localhost:8080/api/agents` 查看所有智能体

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/process` | POST | 执行智能体 |
| `/api/agents` | GET | 列出所有智能体 |
| `/api/agents/{name}` | GET | 获取智能体状态 |
| `/api/agents/{name}/reload` | POST | 手动重载智能体 |
| `/api/flows` | GET | 列出工作流 |
| `/api/flows/{name}/reload` | POST | 重载工作流 |
| `/api/skills` | GET | 列出 SkillHub 技能 |
| `/api/skills/search` | GET | 搜索技能 |
| `/api/skills/install` | POST | 安装技能 |
| `/api/chat` | POST | 简单聊天（自动执行工具） |
| `/api/chat/stream` | POST | 流式聊天（SSE，自动执行工具）|
| `/api/tool/execute` | POST | 手动执行工具 |
| `/api/health` | GET | 健康检查 |

## 配置示例

### 添加新智能体 (configs/agents/main.yaml)

```yaml
agents:
  my_agent:
    name: "MyAgent"
    type: "react"                    # 或 "langflow", "deep_research"
    model:
      type: "dashscope"
      model_name: "qwen-max"
    sys_prompt: "You are a helpful assistant."
    max_iters: 10
    skills:
      - builtin: "execute_python_code"
      - builtin: "view_text_file"
      - mcp: "filesystem"             # MCP 工具
    remote_skills:
      browser:
        keyword: "agent-browser"
        install_mode: "sync"          # sync 或 async
        enabled: true
```

### 添加远程 Skill

```yaml
remote_skills:
  browser:
    keyword: "agent-browser"        # SkillHub 关键词
    skillhub_url: "https://skillhub.cloud.tencent.com"
    install_mode: "sync"            # 同步安装，立即可用
    enabled: true
```

## 热加载

智能体配置支持热加载，修改 `configs/agents/main.yaml` 后自动重载。

### 自动重载

启动服务后，FileWatcher 会监控配置文件变化，自动重载有变化的智能体。

### 手动重载

```bash
curl -X POST "http://localhost:8080/api/agents/my_agent/reload"
```

## 浏览器自动化 (deep_research 智能体)

`deep_researcher` 智能体使用本地浏览器自动化技能 (`browser_skill.py`)，无需 Docker 或远程服务。

### 工作原理

智能体通过 `deep_research` 工具发起真实网络搜索：

1. 智能体调用 `deep_research(deep_research_query=...)` 工具
2. 工具内部调用 `browser_search()` 发起 Bing 搜索（自动选择中文/英文）
3. 搜索结果以 `ToolChunk` 形式返回给智能体
4. 智能体基于搜索结果合成最终答案

### 提供的工具

| 工具 | 功能 |
|------|------|
| `browser_search` | 使用 Bing 搜索（含中文本地化） |
| `browser_navigate` | 访问 URL 获取页面内容 |
| `browser_get_text` | 从 URL 提取纯文本 |
| `browser_screenshot` | 获取页面文本描述 |

### 测试示例

```bash
# 非流式
curl -X POST "http://localhost:8080/api/chat" \
  -H "Content-Type: application/json" \
  -d '{"message": "查今年世界杯在哪里举行", "agent_type": "deep_researcher"}'

# 流式
curl -N -X POST "http://localhost:8080/api/chat/stream" \
  -H "Content-Type: application/json" \
  -d '{"message": "查今年世界杯在哪里举行", "agent_type": "deep_researcher"}'
```

## 工厂模块

### AgentFactory (factory/agent_factory.py)

统一智能体工厂，支持 `react` / `langflow` / `deep_research` 三种类型。

**关键类 - `AutoFunctionTool`：**

```python
from factory.agent_factory import AutoFunctionTool

# 继承 FunctionTool，但重写 check_permissions 直接返回 ALLOW
# 这样智能体的 toolkit 可以自动执行工具，无需外部确认
tool = AutoFunctionTool(my_async_function, name='my_tool')
toolkit.tool_groups[0].tools.append(tool)
```

**为什么需要 `AutoFunctionTool`：**

agentscope 2.0 的 `FunctionTool` 默认 `check_permissions()` 返回 `PermissionBehavior.ASK`，要求用户/客户端确认才能执行。这对于交互式场景是合理的，但对于服务端自主决策的智能体来说会造成"等待外部执行"状态。

`AutoFunctionTool` 绕过这个机制，让智能体端到端自动运行。

### AgentRegistry (factory/registry.py)

管理智能体实例生命周期和热加载：

```python
from factory import AgentRegistry, AgentFactory

af = AgentFactory()
registry = AgentRegistry(
    config_path="configs/agents/main.yaml",
    agent_factory=af
)

registry.start_watching()                    # 开始监控
agent = registry.get_agent("my_agent")        # 获取缓存
await registry.reload_agent("my_agent")       # 手动重载
registry.stop_watching()                      # 停止监控
```

### SkillLifecycleManager (factory/skill_factory.py)

管理远程技能生命周期，同步安装和使用。

### ModelFactory / ToolFactory / AgentFactory

各层工厂负责创建对应组件。

## 支持的模型

| 类型 | 模型 |
|------|------|
| DashScope | qwen-max, qwen-turbo, qwen-plus |
| OpenAI | gpt-4o, gpt-4-turbo, gpt-3.5-turbo |
| MiniMax | MiniMax-M2.7 |

## 内置智能体类型

| 类型 | 说明 |
|------|------|
| `react` | 标准 ReAct 模式智能体 |
| `langflow` | Langflow 导出的工作流 |
| `deep_research` | 深度调研智能体（内置 `deep_research` 工具） |

### deep_research 智能体的工具

`deep_researcher` 智能体自动获得两个核心工具：

| 工具 | 作用 |
|------|------|
| `deep_research` | 实际执行网络搜索，返回真实结果 |
| `generate_final_report` | 基于研究生成最终报告 |

## 常见问题

### Q: 智能体显示 "Waiting for tool calls to be confirmed or executed from outside"

A: 工具的 `check_permissions` 返回 ASK。解决：使用 `AutoFunctionTool` 替代 `FunctionTool`，或显式允许该工具。

### Q: FunctionTool 工具调用后报 "must return a ToolChunk" 错误

A: FunctionTool 要求工具返回 `ToolChunk` 对象（包含 `TextBlock` 和 `state`），不是原始字符串。

```python
from agentscope.tool import ToolChunk
from agentscope.message import TextBlock, ToolResultState

async def my_tool() -> ToolChunk:
    return ToolChunk(
        content=[TextBlock(type="text", text="result")],
        state=ToolResultState.SUCCESS,
    )
```

### Q: Msg 验证错误 "role should be user/assistant/system"

A: agentscope 2.0 的 `Msg` 不接受 `role="tool"`，使用 `role="assistant"` 配合 `ToolResultBlock`。

## 开发

### 运行测试

```bash
python -m pytest tests/
```

### 验证语法

```bash
python3 -m py_compile app.py factory/*.py skills/*.py
```

## 项目架构图

```
┌─────────────────────────────────────────────────────────┐
│                    AgentApp (AgentScope Runtime)         │
│  ┌─────────────────────────────────────────────────┐   │
│  │              AgentRegistry (新增)               │   │
│  │   - 文件监控 (watchdog)                           │   │
│  │   - 智能体实例缓存                                │   │
│  │   - 热加载触发器                                   │   │
│  └─────────────────────────────────────────────────┘   │
│                         │                              │
│  ┌──────────┬───────────┼───────────┬──────────┐     │
│  │          │           │           │          │      │
│  ▼          ▼           ▼           ▼          ▼      │
│ Model    Tool         Skill      MCP      Agent     │
│Factory  Factory      Factory   Factory   Factory    │
│          │                                    │       │
│          └──────────┬─────────────────────────┘       │
│                      ▼                                 │
│              ┌──────────────┐                         │
│              │   Toolkit    │                         │
│              │  (含 Auto-   │                         │
│              │  FunctionTool)│                         │
│              └──────────────┘                         │
└─────────────────────────────────────────────────────────┘
```

## License

MIT
