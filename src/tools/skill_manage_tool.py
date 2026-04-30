"""skill_manage tool - Create, update, delete skills."""

import json
import shutil
from pathlib import Path
from typing import Optional

SKILLS_DIR = Path("skills")
SKILL_TEMPLATE = """---
name: {name}
description: {description}
version: 1.0.0
category: {category}
platforms: [linux, macos, windows]
---

# {title}

## 触发条件
{trigger}

## 标准步骤
{steps}

## 验证
{verification}
"""

TOOL_SCHEMA = {
    "name": "skill_manage",
    "description": (
        "Manage skills (create, update, delete). Skills are your procedural memory — "
        "reusable approaches for recurring task types. New skills go to ~/.hermes/skills/. "
        "After difficult/iterative tasks, offer to save as a skill. "
        "Skip for simple one-offs. Confirm with user before creating/deleting."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["create", "patch", "edit", "delete", "write_file", "remove_file"],
                "description": "The action to perform."
            },
            "name": {
                "type": "string",
                "description": "Skill name (lowercase, hyphens/underscores, max 64 chars). "
                              "Must match an existing skill for patch/edit/delete."
            },
            "content": {
                "type": "string",
                "description": "Full SKILL.md content (YAML frontmatter + markdown body). "
                              "Required for 'create' and 'edit'."
            },
            "old_string": {
                "type": "string",
                "description": "Text to find in the file (required for 'patch'). "
                              "Must be unique unless replace_all=true."
            },
            "new_string": {
                "type": "string",
                "description": "Replacement text (required for 'patch'). Can be empty to delete."
            },
            "replace_all": {
                "type": "boolean",
                "description": "For 'patch': replace all occurrences instead of requiring unique match. (default: false)"
            },
            "category": {
                "type": "string",
                "description": "Optional category/domain for organizing the skill (e.g. 'coding', 'devops'). Only used with 'create'."
            },
            "file_path": {
                "type": "string",
                "description": "Path to a supporting file within the skill directory. "
                              "For 'write_file'/'remove_file': required, must be under "
                              "references/, templates/, scripts/, or assets/. "
                              "For 'patch': optional, defaults to SKILL.md if omitted."
            },
            "file_content": {
                "type": "string",
                "description": "Content for the file. Required for 'write_file'."
            }
        },
        "required": ["action"]
    }
}


def _find_skill_dir(name: str) -> Optional[Path]:
    """Find skill directory by name or path."""
    direct = SKILLS_DIR / name
    if direct.exists() and direct.is_dir():
        return direct
    if "/" not in name:
        for d in SKILLS_DIR.rglob("*"):
            if d.is_dir() and d.name == name:
                return d
    return None


def _ensure_skill_dir(name: str, category: str = "general") -> Path:
    """Ensure skill directory exists."""
    if "/" in name:
        return SKILLS_DIR / name
    return SKILLS_DIR / category / name


def skill_manage_impl(args: dict) -> str:
    """Handle skill management actions."""
    action = args.get("action", "")
    name = args.get("name", "").strip()
    content = args.get("content", "")
    old_string = args.get("old_string", "")
    new_string = args.get("new_string", "")
    replace_all = args.get("replace_all", False)
    category = args.get("category", "general")
    file_path = args.get("file_path")
    file_content = args.get("file_content", "")

    if action in ("patch", "edit", "delete", "write_file", "remove_file"):
        if not name:
            return json.dumps({"success": False, "error": f"action '{action}' requires 'name'."})

    # --- create ---
    if action == "create":
        if not name:
            return json.dumps({"success": False, "error": "'name' is required for create."})
        if not content:
            return json.dumps({"success": False, "error": "'content' is required for create."})

        skill_dir = _ensure_skill_dir(name, category)
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_file = skill_dir / "SKILL.md"

        if skill_file.exists():
            return json.dumps({"success": False, "error": f"Skill '{name}' already exists."})

        try:
            skill_file.write_text(content, encoding="utf-8")
            return json.dumps({
                "success": True,
                "path": str(skill_file),
                "action": "created"
            })
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    # --- patch ---
    if action == "patch":
        if not old_string:
            return json.dumps({"success": False, "error": "'old_string' is required for patch."})

        skill_dir = _find_skill_dir(name)
        if not skill_dir:
            return json.dumps({"success": False, "error": f"Skill '{name}' not found."})

        target = skill_dir / (file_path or "SKILL.md")
        if not target.exists():
            return json.dumps({"success": False, "error": f"File not found: {file_path}"})

        try:
            text = target.read_text(encoding="utf-8")
            if old_string not in text:
                return json.dumps({"success": False, "error": "'old_string' not found in file."})

            if replace_all:
                text = text.replace(old_string, new_string)
                count = text.count(new_string)
            else:
                text = text.replace(old_string, new_string, 1)
                count = 1

            target.write_text(text, encoding="utf-8")
            return json.dumps({"success": True, "replacements": count})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    # --- edit ---
    if action == "edit":
        if not content:
            return json.dumps({"success": False, "error": "'content' is required for edit."})

        skill_dir = _find_skill_dir(name)
        if not skill_dir:
            return json.dumps({"success": False, "error": f"Skill '{name}' not found."})

        skill_file = skill_dir / "SKILL.md"
        try:
            skill_file.write_text(content, encoding="utf-8")
            return json.dumps({"success": True, "path": str(skill_file), "action": "edited"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    # --- delete ---
    if action == "delete":
        skill_dir = _find_skill_dir(name)
        if not skill_dir:
            return json.dumps({"success": False, "error": f"Skill '{name}' not found."})

        try:
            shutil.rmtree(skill_dir)
            return json.dumps({"success": True, "path": str(skill_dir), "action": "deleted"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    # --- write_file ---
    if action == "write_file":
        if not file_path:
            return json.dumps({"success": False, "error": "'file_path' is required for write_file."})
        if not file_content:
            return json.dumps({"success": False, "error": "'file_content' is required for write_file."})

        skill_dir = _find_skill_dir(name)
        if not skill_dir:
            return json.dumps({"success": False, "error": f"Skill '{name}' not found."})

        target = skill_dir / file_path
        # Restrict to safe subdirectories
        allowed = {"references", "templates", "scripts", "assets"}
        parts = target.parts
        if len(parts) < 2 or parts[-2] not in allowed:
            return json.dumps({"success": False, "error": f"file_path must be under {allowed}."})

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(file_content, encoding="utf-8")
            return json.dumps({"success": True, "path": str(target), "action": "written"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    # --- remove_file ---
    if action == "remove_file":
        if not file_path:
            return json.dumps({"success": False, "error": "'file_path' is required for remove_file."})

        skill_dir = _find_skill_dir(name)
        if not skill_dir:
            return json.dumps({"success": False, "error": f"Skill '{name}' not found."})

        target = skill_dir / file_path
        if not target.exists():
            return json.dumps({"success": False, "error": f"File not found: {file_path}"})

        try:
            target.unlink()
            return json.dumps({"success": True, "path": str(target), "action": "removed"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    return json.dumps({"success": False, "error": f"Unknown action: '{action}'."})
