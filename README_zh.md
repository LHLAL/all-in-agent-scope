# All-in-AgentScope

统一智能体运行时。

## 项目结构

```
all-in-agent-scope/
├── app.py                  # 主入口
├── factory/               # 工厂模块
│   ├── base.py           # 基础工厂
│   ├── model_factory.py  # 模型工厂
│   ├── tool_factory.py   # 工具工厂
│   ├── mcp_factory.py   # MCP工厂
│   ├── langflow_factory.py  # Langflow热加载工厂
│   └── agent_factory.py # 智能体工厂
├── configs/              # 配置文件
│   ├── agents/main.yaml # 智能体配置
│   ├── models/          # 模型配置
│   ├── skills/          # 技能配置
│   │   ├── builtin.yaml # 内置工具
│   │   └── mcp.yaml    # MCP服务
│   └── langflow/        # Langflow配置
├── skills/              # 本地技能实现
├── flows/              # Langflow导出的工作流
├── mcps/               # MCP配置文件模板
└── tests/              # 测试
```

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.template .env
# 编辑 .env 填入 API Key

# 启动服务
python app.py --port 8080
```

## 新增智能体

### 方式1: ReAct 智能体（高代码）

在 `configs/agents/main.yaml` 添加：

```yaml
my_agent:
  name: "MyBot"
  type: "react"
  model:
    type: "dashscope"
    model_name: "qwen-max"
  sys_prompt: "You are MyBot..."
  skills:
    - builtin: "execute_python_code"
    - mcp: "tavily"
```

### 方式2: Langflow 工作流（低代码）

1. 在 Langflow 导出 Python 代码
2. 保存到 `flows/my_workflow.py`
3. 在 `configs/agents/main.yaml` 添加：

```yaml
my_workflow:
  name: "MyWorkflow"
  type: "langflow"
  flow_name: "my_workflow"
```

## API 调用

```bash
# 调用 ReAct 智能体
curl -X POST "http://localhost:8080/process" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_type": "basic",
    "input": [{"role": "user", "content": [{"type": "text", "text": "你好"}]}]
  }'

# 调用 Langflow 工作流
curl -X POST "http://localhost:8080/process" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "langflow",
    "flow_name": "research",
    "input": [{"role": "user", "content": [{"type": "text", "text": "研究量子计算"}]}]
  }'

# 热更新工作流
curl -X POST "http://localhost:8080/api/flows/my_workflow/reload"

# 列出所有智能体
curl "http://localhost:8080/api/agents"

# 列出所有工作流
curl "http://localhost:8080/api/flows"
```

## 开发

```bash
# 运行测试
pytest tests/

# 代码格式化
black .
```