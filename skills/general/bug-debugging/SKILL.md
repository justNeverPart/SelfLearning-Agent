---
name: bug-debugging
description: Bug 定位与修复的标准方法论
version: 1.0.0
category: general
platforms: [linux, macos, windows]
---

# Bug Debugging 技能

## 触发条件
当用户报告 bug、错误、异常、崩溃时激活。

## 标准步骤

1. **复现问题** — 收集复现步骤，确定触发条件
2. **定位根源** — 查看错误堆栈定位出错文件和行号
3. **分析变量状态** — 在可疑位置添加日志或使用调试器
4. **修复代码** — 先写测试用例，再修改代码
5. **确认修复** — 重新执行复现步骤

## 验证命令
python -m pytest tests/ -v
