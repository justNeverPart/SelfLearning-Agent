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

### 1. 分析项目结构
```bash
ls -la
cat requirements.txt
cat run.py
find src -type f -name "*.py" | head -20
```

### 2. 创建 Dockerfile（多阶段构建）
```dockerfile
# 构建阶段
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 运行阶段
FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .
RUN chmod +x run.py
CMD ["python", "run.py"]
```

### 3. 创建 docker-compose.yml
```yaml
version: '3.8'
services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - ENV=${ENV}
    volumes:
      - ./data:/app/data

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - app
```

### 4. 创建 nginx 反向代理配置
```nginx
server {
    listen 80;
    server_name localhost;

    location / {
        proxy_pass http://app:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 5. 构建镜像
```bash
docker build -t myapp:latest .
```

### 6. 启动服务
```bash
docker-compose up -d
```

### 7. 验证部署
```bash
curl http://localhost:8000/health
curl http://localhost/health
```

## 已知坑
- Python 3.11 + Alpine 镜像需要 `apk add --no-cache libpq` 安装 PostgreSQL 驱动
- 多阶段构建时确保最终镜像包含 `libpq` 而非完整构建工具链