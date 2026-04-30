---
name: test-skill
description: 如何用 Docker 部署 FastAPI 应用的完整指南
version: 1.0.0
category: devops
platforms: [linux, macos, windows]
conditions:
  requires_tools: [docker, terminal]

---

# Docker 部署 FastAPI 应用

## 触发条件
当用户提到 "Docker 部署 FastAPI"、"FastAPI 容器化"、"Dockerfile FastAPI" 时激活。

## 完整部署流程

### 1. 准备阶段

**目录结构要求：**
```
project/
├── app/
│   ├── main.py
│   └── ...
├── requirements.txt
├── Dockerfile
└── docker-compose.yml (可选)
```

**requirements.txt 示例：**
```
fastapi>=0.100.0
uvicorn[standard]>=0.23.0
```

### 2. 编写 Dockerfile

**多阶段构建推荐配置：**

```dockerfile
# 第一阶段：构建
FROM python:3.11-slim as builder

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 第二阶段：运行
FROM python:3.11-slim

WORKDIR /app

# 复制依赖
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY ./app /app

# 环境变量
ENV PYTHONUNBUFFERED=1

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 3. 构建镜像

```bash
# 基本构建
docker build -t fastapi-app:latest .

# 带构建参数
docker build -t fastapi-app:latest --build-arg ENVIRONMENT=production .
```

### 4. 运行容器

```bash
# 前台运行
docker run -p 8000:8000 fastapi-app:latest

# 后台运行
docker run -d -p 8000:8000 --name myapi fastapi-app:latest

# 带环境变量
docker run -d -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host/db \
  --name myapi fastapi-app:latest
```

### 5. docker-compose 部署（推荐）

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:pass@db:5432/myapp
    depends_on:
      - db
    restart: unless-stopped

  db:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass
      - POSTGRES_DB=myapp
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

**启动命令：**
```bash
docker-compose up -d
docker-compose logs -f
docker-compose down
```

### 6. 验证部署

```bash
# 检查容器状态
docker ps

# 检查健康状态
curl http://localhost:8000/health

# 查看日志
docker logs <container_id>
```

## 常见问题排查

| 问题 | 解决方案 |
|------|----------|
| 端口冲突 | 更换主机端口：`8001:8000` |
| 依赖安装失败 | 检查 requirements.txt 格式，确保使用 `pip install` 兼容版本 |
| 数据库连接失败 | 检查 `DATABASE_URL` 环境变量和网络配置 |
| 内存不足 | 增加 Docker 资源限制 |

## 已知坑点

1. **Python 3.11 + Alpine 镜像**：需要额外安装数据库驱动
   ```dockerfile
   RUN apk add --no-cache libpq
   ```

2. **多阶段构建**：确保最终镜像只包含运行时依赖，不包含构建工具

3. **UVicorn workers**：生产环境建议使用多 worker
   ```dockerfile
   CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
   ```
