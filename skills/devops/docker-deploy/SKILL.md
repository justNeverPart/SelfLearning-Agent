---
name: docker-deploy
description: FastAPI 项目 Docker 容器化部署的标准流程
version: 1.0.0
category: devops
platforms: [linux, macos]
conditions:
  requires_tools: [terminal]

---

# Docker 部署技能

## 触发条件
当用户提到"部署"、"docker"、"容器化"、"发布"时激活。

## 标准步骤

1. **检查 Dockerfile**
   ```bash
   test -f Dockerfile && echo "exists" || echo "missing"
   ```

2. **构建镜像**
   ```bash
   docker build -t myapp:latest .
   ```

3. **运行容器**
   ```bash
   docker run -d -p 8000:8000 myapp:latest
   ```

4. **验证部署**
   ```bash
   curl http://localhost:8000/health
   ```

## 已知坑
- Python 3.11 + Alpine 镜像需要 `apk add --no-cache libpq`
- 多阶段构建时确保最终镜像包含 `libpq` 而非完整构建工具链
