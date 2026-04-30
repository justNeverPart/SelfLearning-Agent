"""skill_view tool - Load skill content on demand."""

import json
from pathlib import Path
from typing import Optional

# Import from sibling modules
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.skills.skill_parser import parse_frontmatter

SKILLS_DIR = Path("skills")

TOOL_SCHEMA = {
    "name": "skill_view",
    "description": (
        "Load the full content of a skill by name or path. "
        "Skills contain specialized knowledge and procedures. "
        "Use this when a skill is relevant to the current task. "
        "Returns the full SKILL.md content including frontmatter and body."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": (
                    "Skill name (e.g. 'bug-debugging') or path "
                    "(e.g. 'coding/fastapi-project')."
                )
            },
            "file_path": {
                "type": "string",
                "description": (
                    "Optional: specific supporting file within the skill "
                    "(e.g. 'references/api.md')."
                )
            }
        },
        "required": ["name"]
    }
}


def _find_skill_dir(name: str) -> Optional[Path]:
    """Find skill directory by name or path."""
    # Try direct path first
    direct = SKILLS_DIR / name
    if direct.exists() and direct.is_dir():
        return direct

    # Try to find by matching directory name
    if "/" not in name:
        for d in SKILLS_DIR.rglob("*"):
            if d.is_dir() and d.name == name:
                return d

    return None


def skill_view_impl(args: dict) -> str:
    """Load and return skill content."""
    name = args.get("name", "").strip()
    file_path = args.get("file_path")

    if not name:
        return json.dumps({"success": False, "error": "skill name is required."})

    # Find skill directory
    skill_dir = _find_skill_dir(name)
    if not skill_dir:
        return json.dumps({
            "success": False,
            "error": f"Skill '{name}' not found. "
                      f"Available skills are in the <available_skills> list above."
        })

    # Determine target file
    if file_path:
        target = skill_dir / file_path
        if not target.exists():
            return json.dumps({
                "success": False,
                "error": f"File '{file_path}' not found in skill '{name}'."
            })
        content = target.read_text(encoding="utf-8")
    else:
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            return json.dumps({
                "success": False,
                "error": f"SKILL.md not found in skill '{name}'."
            })
        content = skill_md.read_text(encoding="utf-8")

    # Parse and return with metadata
    frontmatter, body = parse_frontmatter(content)
    skill_name = frontmatter.get("name", skill_dir.name)

    return json.dumps({
        "success": True,
        "name": skill_name,
        "content": content,
        "category": str(skill_dir.parent.relative_to(SKILLS_DIR)) if SKILLS_DIR in skill_dir.parents else "general",
        "path": str(skill_dir)
    })
