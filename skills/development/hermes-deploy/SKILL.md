---
name: hermes-agent-deploy
description: Hermes Learning Demo 项目部署流程
version: 1.0.0
category: development
platforms: [linux, macos]
conditions:
  requires_tools: [terminal, file_tools]

metadata:
  author: agent
  created: 2026-04-28
  last_verified: 2026-04-28
  success_count: 0
  tags: [hermes, fastapi, python, deployment]
---

# Hermes Learning Demo 部署技能

## 触发条件
当用户提到"部署 Hermes"、"部署这个项目"、"运行项目"、"start the project"时激活。

## 项目概述
Hermes Learning Demo 是一个基于 FastAPI 的 AI Agent 自我学习系统，包含三大核心能力：持久记忆、技能成长、自我学习。

## 标准部署流程

### 1. 环境检查
```bash
# 检查 Python 版本（需要 3.10+）
python3 --version

# 检查 pip
pip --version
```

### 2. 安装依赖
```bash
cd /path/to/Hermes-Learning-Demo
pip install -e .
```

### 3. 配置
编辑 `config/agent.yaml`：

```yaml
model: "anthropic/claude-sonnet-4"
provider: "openai"
api_key: "your-api-key"
skills_dir: "./skills"
memories_dir: "./memories"
```

关键配置项：
- `model`: 使用的大模型（支持 OpenAI Compatible API）
- `api_key`: 大模型 API 密钥
- `skills_dir`: 技能文件目录（默认 ./skills）
- `memories_dir`: 记忆文件目录（默认 ./memories）

### 4. 运行项目
```bash
python run.py
```

### 5. 验证部署
启动后应该看到交互式 REPL 提示符，可以直接输入对话。

## 项目目录结构

```
Hermes-Learning-Demo/
├── src/                       # 源代码
│   ├── agent/                 # Agent 核心
│   │   ├── run_agent.py       # 主循环
│   │   └── prompt_builder.py  # 提示构建
│   ├── tools/                 # 工具集
│   │   ├── registry.py        # 工具注册
│   │   ├── terminal_tool.py   # 终端工具
│   │   ├── file_tools.py      # 文件工具
│   │   ├── memory_tool.py     # 记忆工具
│   │   ├── skill_view_tool.py # 技能查看
│   │   └── skill_manage_tool.py # 技能管理
│   ├── memory/                # 记忆系统
│   ├── skills/                # 技能系统
│   └── llm/                   # LLM 客户端
├── skills/                    # 技能存储
│   ├── devops/
│   ├── coding/
│   └── general/
├── memories/                  # 记忆存储
│   ├── user/
│   ├── environment/
│   └── sessions/
├── config/
│   └── agent.yaml             # 配置文件
├── run.py                     # 入口脚本
└── requirements.txt           # Python 依赖
```

## 生产环境部署

### Docker 部署
```bash
# 构建镜像
docker build -t hermes-demo:latest .

# 运行容器
docker run -d -p 8000:8000 \
  -e API_KEY=your-api-key \
  hermes-demo:latest
```

### Docker Compose 部署
```yaml
version: '3.8'
services:
  hermes:
    build: .
    ports:
      - "8000:8000"
    environment:
      - API_KEY=${API_KEY}
    volumes:
      - ./skills:/app/skills
      - ./memories:/app/memories
```

## 已知问题与注意事项

1. **API Key 必填**: 必须配置有效的模型 API Key 才能正常运行
2. **首次运行**: 会自动创建 memories/ 目录结构
3. **技能索引缓存**: 技能变更后自动清除缓存，无需手动处理
4. **Windows 兼容性**: 部分工具（terminal）仅支持 Linux/macOS

## 验证检查清单

- [ ] Python 版本 >= 3.10
- [ ] 依赖安装成功（pip install -e .）
- [ ] config/agent.yaml 配置完成
- [ ] API Key 已设置
- [ ] run.py 可以正常启动
- [ ] 对话功能正常

## 相关技能

- `docker-deploy`: 通用 Docker 部署流程
- `fastapi-project`: FastAPI 项目结构约定