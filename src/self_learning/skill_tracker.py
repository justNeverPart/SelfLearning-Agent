"""
Skill Tracker - Track skill usage and growth metrics.

Stores usage statistics in skills/.metadata/usage.json
to avoid modifying SKILL.md files.
"""

import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

SKILLS_DIR = Path("skills")
METADATA_DIR = SKILLS_DIR / ".metadata"
USAGE_FILE = METADATA_DIR / "usage.json"


def _ensure_metadata_dir():
    """Ensure metadata directory exists."""
    METADATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_usage() -> Dict:
    """Load usage statistics."""
    _ensure_metadata_dir()
    if not USAGE_FILE.exists():
        return {}
    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_usage(data: Dict) -> None:
    """Save usage statistics."""
    _ensure_metadata_dir()
    USAGE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def record_skill_view(skill_name: str) -> None:
    """Record that a skill was viewed/loaded."""
    usage = _load_usage()
    if skill_name not in usage:
        usage[skill_name] = {"views": 0, "last_used": None, "created_sessions": 0}
    usage[skill_name]["views"] += 1
    usage[skill_name]["last_used"] = datetime.now().isoformat()
    _save_usage(usage)


def record_session_start() -> None:
    """Record session start time."""
    usage = _load_usage()
    usage["_meta"] = usage.get("_meta", {})
    usage["_meta"]["session_count"] = usage["_meta"].get("session_count", 0) + 1
    usage["_meta"]["last_session"] = datetime.now().isoformat()
    _save_usage(usage)


def get_skill_stats(skill_name: Optional[str] = None) -> Dict:
    """Get usage statistics for a skill or all skills."""
    usage = _load_usage()
    if skill_name:
        return usage.get(skill_name, {"views": 0})
    return usage


def get_top_skills(limit: int = 5) -> list:
    """Get most-used skills."""
    usage = _load_usage()
    # Exclude _meta
    skills = {k: v for k, v in usage.items() if not k.startswith("_")}
    sorted_skills = sorted(
        skills.items(),
        key=lambda x: x[1].get("views", 0),
        reverse=True
    )
    return sorted_skills[:limit]
