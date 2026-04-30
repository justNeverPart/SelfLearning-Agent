# SelfLearning Agent

一个基于 **Hermes Agent** 架构的 AI Agent 系统，演示如何让大模型具备自我学习、技能积累和持久记忆能力。

## 系统做什么

Hermes Learning Demo 是一个**命令行 AI Agent**，具有以下核心能力：

### 1. 持久记忆

三层记忆系统，跨会话保留重要信息：

| 记忆类型 | 存储位置 | 内容 | 生命周期 |
|----------|----------|------|----------|
| **会话记忆** | `memories/sessions/*.json` | 对话历史记录 | 永久 |
| **长期记忆** | `memories/user/*.md` | 用户偏好、档案 | 永久 |
| **环境记忆** | `memories/environment/*.md` | 系统环境信息 | 永久 |

- 支持实时保存（每条消息自动存储）
- 超过字符阈值（默认 10000）自动压缩
- 通过 `memory` 工具按需读写

### 2. 技能系统

可复用的工作流程自动积累：

```
skills/
├── general/           # 通用技能
│   ├── bug-debugging/
│   ├── project_description/
│   └── docker-deploy/
├── development/       # 开发技能
│   ├── project-init/
│   └── hermes-deploy/
├── coding/            # 编码技能
│   └── fastapi-project/
└── devops/            # 运维技能
    ├── docker-deploy/
    └── test-skill/
```

- 技能以 `SKILL.md` 文件存储，包含触发条件、标准步骤、验证方法
- 技能索引注入系统提示，LLM 按需通过 `skill_view(name)` 加载完整内容
- 支持条件激活（根据平台、工具可用性过滤）
- 工具调用 ≥5 次时，LLM 自动提议创建新技能

### 3. MCP 服务器集成

通过 MCP（Model Context Protocol）扩展工具能力：

```
servers/
├── weather_server.py    # 天气查询
├── news_server.py        # 微博热搜
└── api_server.py         # FastAPI Web 接口
```

- MCP Server 通过 stdin/stdout 与 Agent 通信
- 动态注册 MCP 工具到 Agent 工具列表
- 支持扩展新的外部服务

### 4. 自我学习

基于任务复杂度自动学习：

- **复杂度检测**：工具调用 ≥5 时判定为复杂任务
- **自动提议**：复杂任务完成后，LLM 主动提议保存为技能
- **用户确认**：保存前必须获得用户同意

## 技术架构

```
┌─────────────────────────────────────────────────────────┐
│                    User Input                           │
└─────────────────────────┬───────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────┐
│                  run_agent.py                           │
│                  Agent 主循环                           │
│  ┌─────────────────────────────────────────────────┐   │
│  │            System Prompt Builder                │   │
│  │  • Memory Index（记忆索引）                    │   │
│  │  • Skills Index（技能索引）                     │   │
│  │  • Self-Learning Guidance（自我学习指引）       │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────┐
│                      LLM                                │
│              （MiniMax / OpenAI 等）                    │
└─────────────────────────┬───────────────────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────┐
│                   Tool Registry                         │
│  • terminal / read_file / write_file / search_files   │
│  • skill_view / skill_manage                           │
│  • memory                                               │
│  • session_manage                                       │
│  • MCP tools (weather, news, etc.)                      │
└─────────────────────────────────────────────────────────┘
```

## 项目结构

```
Hermes-Learning-Demo/
├── run.py                    # 入口脚本
├── src/
│   ├── agent/
│   │   └── run_agent.py      # Agent 主循环、配置
│   ├── llm/
│   │   └── client.py         # LLM 接口封装
│   ├── memory/
│   │   ├── memory_parser.py  # 记忆读写
│   │   └── session_manager.py # 会话持久化 + 压缩
│   ├── skills/
│   │   ├── skill_indexer.py  # 技能索引构建
│   │   └── skill_parser.py   # SKILL.md 解析
│   ├── self_learning/
│   │   └── complexity_detector.py  # 复杂度检测
│   ├── tools/
│   │   ├── registry.py       # 工具注册中心
│   │   ├── terminal_tool.py
│   │   ├── file_tools.py
│   │   ├── skill_view_tool.py
│   │   ├── skill_manage_tool.py
│   │   ├── memory_tool.py
│   │   └── session_tool.py
│   └── prompts/
│       └── system_prompt.py  # 系统提示构建
├── servers/                  # MCP Servers
│   ├── weather_server.py
│   ├── news_server.py
│   └── api_server.py
├── memories/                 # 记忆存储
│   ├── sessions/            # 会话历史（JSON）
│   ├── user/                # 用户档案
│   └── environment/         # 环境信息
├── skills/                  # 技能存储
│   └── */SKILL.md           # 技能定义文件
├── config/
│   └── agent.yaml           # Agent 配置
└── requirements.txt
```

## 快速开始

### 环境要求

- Python 3.10+
- 大模型 API（支持 OpenAI Compatible API）

### 安装

```bash
cd Hermes-Learning-Demo
pip install -r requirements.txt
```

### 配置

编辑 `config/agent.yaml`：

```yaml
model: "MiniMax-M2.7"
provider: "minimax"
api_key: "your-api-key"
memories_dir: "./memories"
skills_dir: "./skills"
mcp_servers:
  - name: "weather"
    command: ["python", "servers/weather_server.py"]
  - name: "news"
    command: ["python", "servers/news_server.py"]
```

### 运行

```bash
python run.py
```

## 核心工具

| 工具 | 功能 |
|------|------|
| `terminal` | 执行 shell 命令 |
| `read_file` | 读取文件内容 |
| `write_file` | 写入文件内容 |
| `search_files` | 搜索文件内容 |
| `skill_view` | 查看技能详情 |
| `skill_manage` | 创建/更新/删除技能 |
| `memory` | 读写长期记忆 |
| `session_manage` | 管理会话历史 |
| `mcp_tool` | 调用 MCP 工具 |

## 记忆压缩策略

当字符数超过阈值（默认 10000）时自动压缩：

1. **工具结果裁剪**：超过 300 字符的工具结果截断保留
2. **中间轮次摘要**：保留首尾轮次，中间轮次合并为摘要
3. **系统消息截断**：保留 40% 预算空间

## License

MIT