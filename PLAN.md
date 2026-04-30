# SelfLearning Agent — Implementation Plan

本文档描述项目的实施计划。

---

## 项目概述

SelfLearning Agent 是一个**命令行 AI Agent**，具有以下核心能力：
- **持久记忆** — 三层记忆系统（会话/长期/环境），支持实时保存和自动压缩
- **技能系统** — 可复用工作流程的自动积累，通过 SKILL.md 定义
- **MCP 服务器** — 通过 Model Context Protocol 扩展工具能力
- **自我学习** — 基于任务复杂度自动学习，工具调用 ≥5 时提议创建技能

---

## 架构

```
src/
├── agent/
│   └── run_agent.py       # Agent 主循环、配置
├── llm/
│   └── client.py          # LLM 接口封装
├── memory/
│   ├── memory_parser.py   # 记忆读写
│   └── session_manager.py # 会话持久化 + 压缩
├── skills/
│   ├── skill_indexer.py   # 技能索引构建
│   └── skill_parser.py    # SKILL.md 解析
├── self_learning/
│   └── complexity_detector.py  # 复杂度检测
├── tools/
│   ├── registry.py        # 工具注册中心
│   ├── terminal_tool.py
│   ├── file_tools.py
│   ├── skill_view_tool.py
│   ├── skill_manage_tool.py
│   ├── memory_tool.py
│   ├── session_tool.py
│   └── mcp_tools.py
├── prompts/
│   └── system_prompt.py   # 系统提示构建
└── mcp_integration/
    └── client_manager.py   # MCP 客户端管理

servers/
├── weather_server.py      # MCP 天气服务器
├── news_server.py         # MCP 微博热搜服务器
└── api_server.py          # FastAPI Web 接口

memories/
├── sessions/              # 会话历史（JSON，可读）
├── user/                  # 用户档案
└── environment/           # 环境信息

skills/
├── general/               # 通用技能
├── development/           # 开发技能
├── coding/                # 编码技能
└── devops/                # 运维技能
```

---

### 基础框架 ✅

- [x] `src/llm/client.py` — LLM API 客户端封装
- [x] `src/tools/registry.py` — 工具注册中心
- [x] `src/agent/run_agent.py` — Agent 主循环
- [x] `src/prompts/system_prompt.py` — 系统提示构建

### 基础工具 ✅

- [x] `terminal` — 执行 Shell 命令
- [x] `read_file` — 读取文件内容
- [x] `write_file` — 写入文件内容
- [x] `search_files` — 搜索文件内容

### 技能系统 ✅

- [x] `src/skills/skill_parser.py` — SKILL.md 解析
- [x] `src/skills/skill_indexer.py` — 技能索引构建（两层缓存）
- [x] `skill_view` 工具 — 加载技能详情
- [x] `skill_manage` 工具 — 技能 CRUD
- [x] 技能索引注入系统提示
- [x] 技能条件激活（platforms、requires_tools）

### 记忆系统 ✅

- [x] `src/memory/memory_parser.py` — 记忆读写
- [x] `src/memory/session_manager.py` — 会话持久化 + 压缩
- [x] 三层记忆架构（sessions/user/environment）
- [x] `memory` 工具 — 记忆读写
- [x] 记忆索引注入系统提示
- [x] 实时保存（每条消息自动存储）
- [x] 自动压缩（字符阈值，默认 10000）

### MCP 服务器 ✅

- [x] `servers/weather_server.py` — 天气查询
- [x] `servers/news_server.py` — 微博热搜
- [x] `mcp_integration/client_manager.py` — MCP 客户端
- [x] 动态注册 MCP 工具

### 自我学习 ✅

- [x] `src/self_learning/complexity_detector.py` — 复杂度检测
- [x] 工具调用 ≥5 时触发技能创建提议
- [x] 自我学习指引注入系统提示

## License

MIT