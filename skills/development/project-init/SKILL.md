---
name: project-init
description: 快速创建 Python Web 项目结构（Flask + Dockerfile + config.yaml）
category: development
---

# Python Web 项目初始化

## 适用场景
创建包含 Flask 应用的基础项目结构，包括依赖文件、代码入口、Dockerfile 和配置文件。

## 标准流程

### 1. 创建项目目录
```bash
mkdir -p /path/to/project
```

### 2. 创建 requirements.txt
```text
flask
gunicorn
```

### 3. 创建 main.py
```python
from flask import Flask

app = Flask(__name__)

@app.route("/")
def hello():
    return "Hello"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
```

### 4. 创建 Dockerfile
```dockerfile
FROM python:3.9
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["gunicorn", "-b", "0.0.0.0:8000", "main:app"]
```

### 5. 创建 config.yaml
```yaml
port: 8000
```

### 6. 验证目录结构
```bash
ls -la /path/to/project
```

## 关键配置说明
- **端口**: 默认使用 8000
- **Web 服务器**: gunicorn 用于生产环境
- **Python 版本**: 3.9
- **工作目录**: /app（容器内）
