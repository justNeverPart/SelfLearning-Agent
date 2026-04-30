---
name: project_description
description: 分析项目依赖并整理为一份完整的项目清单
version: 1.0.0
category: development
platforms: [linux, macos, windows]

conditions:
  requires_tools: [read_file, search_files, terminal]

metadata:
  author: agent
  created: 2026-04-26
  last_verified: 2026-04-26
  success_count: 0
  tags: [analysis, dependencies, python, project]
---

# 项目依赖分析技能

## 触发条件
当用户提到以下场景时激活：
- "分析项目依赖"
- "整理依赖清单"
- "项目需要哪些包"
- "requirements 分析"
- "项目有什么依赖"
- "生成依赖清单"

## 标准步骤

### 第一步：收集项目基本信息

```bash
# 查看项目结构
ls -la <project_path>

# 确定项目类型（Python/JavaScript/Go等）
cat <project_path>/README.md | head -50
```

### 第二步：识别依赖声明文件

根据项目类型查找对应的依赖文件：

| 项目类型 | 依赖文件 |
|---------|---------|
| Python | requirements.txt, pyproject.toml, setup.py |
| JavaScript | package.json, package-lock.json |
| Go | go.mod |
| Docker | Dockerfile, docker-compose.yml |
| Rust | Cargo.toml |

```bash
# 搜索所有依赖相关文件
find <project_path> -maxdepth 3 -type f \( -name "requirements*.txt" -o -name "pyproject.toml" -o -name "setup.py" -o -name "package.json" -o -name "go.mod" -o -name "Dockerfile" \) 2>/dev/null
```

### 第三步：读取并分析依赖文件

```bash
# 读取 requirements.txt
cat <project_path>/requirements.txt

# 读取 pyproject.toml
cat <project_path>/pyproject.toml

# 读取 Dockerfile 查看基础镜像
cat <project_path>/Dockerfile
```

### 第四步：分析源代码中的隐式依赖

搜索代码中 import 的包（可能未在 requirements.txt 中声明）：

```bash
# Python: 搜索 import 语句
grep -rh "^import \|^from " <project_path>/src --include="*.py" | sort | uniq

# 检查版本比较相关的导入（如 packaging）
grep -rh "packaging\|version" <project_path>/src --include="*.py"
```

### 第五步：分析系统级依赖

```bash
# 检查 docker-compose.yml
cat <project_path>/docker-compose.yml

# 检查 Dockerfile 中的 FROM 镜像
grep "^FROM" <project_path>/Dockerfile
```

### 第六步：整理依赖清单

按以下分类整理：

1. **核心 Python 依赖** - requirements.txt/pyproject.toml 中声明的包
2. **隐式依赖** - 代码中使用但未声明的包
3. **可选依赖** - 注释掉的或条件依赖
4. **系统级依赖** - Docker 镜像、系统工具等
5. **Python 标准库** - 无需安装的模块

### 第七步：生成清单报告

输出格式：

```markdown
## 项目依赖清单

### 一、Python 依赖

| 包名 | 版本要求 | 用途 |
|------|---------|------|
| xxx | >=1.0.0 | xxx |

### 二、系统级依赖

| 依赖 | 用途 |
|------|------|
| xxx | xxx |

### 三、标准库（无需安装）

| 模块 |
|------|
| xxx |

### 四、完整 requirements.txt

```txt
xxx
```
```

## 验证步骤

1. **检查 requirements.txt 完整性**
   ```bash
   # 尝试安装依赖，确保无语法错误
   pip install -r <project_path>/requirements.txt --dry-run
   ```

2. **验证 Dockerfile 构建**
   ```bash
   docker build -t test_build <project_path> --target production --no-cache
   ```

3. **交叉检查**
   - 确认代码中所有 `import` 的包都在清单中
   - 确认所有声明的依赖都被代码使用
   - 验证版本冲突

## 已知坑

- **隐式依赖遗漏**：某些包（如 `packaging`）在代码中动态导入但未在 requirements.txt 声明
- **可选依赖遗漏**：注释掉的依赖可能被遗漏，必要时需询问用户
- **系统工具遗漏**：curl、git 等系统工具可能未在文档中说明