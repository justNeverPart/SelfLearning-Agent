---
name: fastapi-project
description: FastAPI 项目初始化与结构约定
version: 1.0.0
category: coding
platforms: [linux, macos, windows]
---

# FastAPI 项目技能

## 触发条件
当用户要创建新的 FastAPI 项目或询问 FastAPI 项目结构时激活。

## 标准步骤

1. **创建项目结构**
   - src/main.py
   - src/api/
   - src/models/
   - tests/

2. **初始化依赖**
   - fastapi
   - uvicorn
   - pydantic

3. **编写 main.py**
   - 创建 FastAPI app
   - 添加健康检查端点

## 验证
uvicorn src.main:app --reload
curl http://localhost:8000/health
