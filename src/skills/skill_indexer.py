"""
Skill Indexer - Build skill index for system prompt injection.

Two-layer cache:
1. In-process LRU dict keyed by (skills_dir, available_tools, toolsets)
2. Disk snapshot validated by mtime/size manifest
"""

import json
import os
import sys
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Set

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.skills.skill_parser import (
    parse_frontmatter,
    get_skill_name,
    get_skill_description,
    extract_conditions,
    extract_skill_description,
    skill_matches_platform,
)

# Default skills directory
SKILLS_DIR = Path("skills")
SNAPSHOT_FILE = Path.home() / ".hermes" / ".skills_prompt_snapshot.json"

# LRU cache with lock
_cache: OrderedDict = OrderedDict()
_CACHE_LOCK = threading.Lock()
_CACHE_MAX = 10

# Snapshot version for cache invalidation
_SNAPSHOT_VERSION = 1


def _iter_skill_files(skills_dir: Path) -> List[Path]:
    """Iterate all SKILL.md files in skills directory."""
    if not skills_dir.exists():
        return []
    return list(skills_dir.rglob("SKILL.md"))


def _build_manifest(skills_dir: Path) -> Dict[str, List[int]]:
    """Build mtime/size manifest for all SKILL.md files."""
    manifest: Dict[str, List[int]] = {}
    for skill_file in _iter_skill_files(skills_dir):
        try:
            st = skill_file.stat()
            rel = str(skill_file.relative_to(skills_dir))
            manifest[rel] = [st.st_mtime_ns, st.st_size]
        except OSError:
            continue
    return manifest


def _load_snapshot() -> Optional[Dict]:
    """Load disk snapshot if valid."""
    if not SNAPSHOT_FILE.exists():
        return None
    try:
        snapshot = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
        if snapshot.get("version") != _SNAPSHOT_VERSION:
            return None
        return snapshot
    except Exception:
        return None


def _write_snapshot(data: Dict) -> None:
    """Write snapshot to disk."""
    try:
        SNAPSHOT_FILE.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _parse_skill_file(skill_file: Path, skills_dir: Path) -> Optional[Dict]:
    """Parse one SKILL.md and return skill metadata dict."""
    try:
        content = skill_file.read_text(encoding="utf-8")
        frontmatter, body = parse_frontmatter(content)

        rel_path = skill_file.relative_to(skills_dir)
        parts = rel_path.parts
        if len(parts) >= 2:
            category = parts[-2]
        else:
            category = "general"

        name = get_skill_name(frontmatter, skill_file.parent.name)
        description = get_skill_description(frontmatter, body)
        platforms = frontmatter.get("platforms", [])
        if isinstance(platforms, str):
            platforms = [platforms]

        return {
            "name": name,
            "category": category,
            "description": description,
            "platforms": [str(p).strip() for p in platforms],
            "conditions": extract_conditions(frontmatter),
            "skill_file": str(skill_file),
        }
    except Exception:
        return None


def _skill_should_show(
    conditions: Dict,
    available_tools: Optional[Set[str]] = None,
    available_toolsets: Optional[Set[str]] = None,
) -> bool:
    """Check if skill should be shown given available tools."""
    if available_tools is None and available_toolsets is None:
        return True

    at = available_tools or set()
    ats = available_toolsets or set()

    # fallback_for: hide when primary tool/toolset IS available
    for ts in conditions.get("fallback_for_toolsets", []):
        if ts in ats:
            return False
    for t in conditions.get("fallback_for_tools", []):
        if t in at:
            return False

    # requires: hide when required tool/toolset is NOT available
    for ts in conditions.get("requires_toolsets", []):
        if ts not in ats:
            return False
    for t in conditions.get("requires_tools", []):
        if t not in at:
            return False

    return True


def build_skills_index(
    force_refresh: bool = False,
    available_tools: Optional[Set[str]] = None,
    available_toolsets: Optional[Set[str]] = None,
    current_platform: Optional[str] = None,
) -> str:
    """Build the skills index string for system prompt injection.

    Uses two-layer caching: in-process LRU + disk snapshot.
    """
    global _cache

    # Determine platform hint
    platform_hint = os.environ.get("HERMES_PLATFORM", "")

    # Build cache key
    cache_key = (
        str(SKILLS_DIR.resolve()),
        platform_hint,
        tuple(sorted(available_tools or [])),
        tuple(sorted(available_toolsets or [])),
    )

    # Check in-process cache
    with _CACHE_LOCK:
        if not force_refresh and cache_key in _cache:
            _cache.move_to_end(cache_key)
            return _cache[cache_key]

    # Check disk snapshot (fast path)
    # snapshot = None
    # if not force_refresh:
    #     snapshot = _load_snapshot()
    #     if snapshot:
    #         manifest = _build_manifest(SKILLS_DIR)
    #         if snapshot.get("manifest") == manifest:
    #             # Valid snapshot - use it
    #             result = _build_index_from_snapshot(snapshot, available_tools, available_toolsets, current_platform)
    #             with _CACHE_LOCK:
    #                 _cache[cache_key] = result
    #                 _cache.move_to_end(cache_key)
    #             return result

    # Cold path: full filesystem scan
    skills_by_category: Dict[str, List[Tuple[str, str]]] = {}
    skill_entries: List[Dict] = []

    for skill_file in _iter_skill_files(SKILLS_DIR):
        parsed = _parse_skill_file(skill_file, SKILLS_DIR)
        if not parsed:
            continue

        skill_entries.append(parsed)

        # Filter by platform
        if not skill_matches_platform({"platforms": parsed["platforms"]}, current_platform):
            continue

        # Filter by conditions
        if not _skill_should_show(parsed["conditions"], available_tools, available_toolsets):
            continue

        category = parsed["category"]
        name = parsed["name"]
        desc = parsed["description"]

        skills_by_category.setdefault(category, []).append((name, desc))

    # Build index string
    if not skills_by_category:
        result = ""

    else:
        lines = [
            "## Skills (mandatory)",
            "Before replying, scan the skills below. If a skill matches or is even partially relevant ",
            "to your task, you MUST load it with skill_view(name) and follow its instructions. ",
            "Err on the side of loading -- it is always better to have context you don't need ",
            "than to miss critical steps, pitfalls, or established workflows.",
            "",
            "<available_skills>",
        ]

        for category in sorted(skills_by_category.keys()):
            lines.append(f"  {category}:")
            for name, desc in sorted(skills_by_category[category], key=lambda x: x[0]):
                if desc:
                    lines.append(f"    - {name}: {desc}")
                else:
                    lines.append(f"    - {name}")

        lines.append("</available_skills>")
        lines.append("")
        lines.append("Only proceed without loading a skill if genuinely none are relevant to the task.")

        result = "\n".join(lines)

    # Write snapshot
    if skill_entries:
        manifest = _build_manifest(SKILLS_DIR)
        _write_snapshot({
            "version": _SNAPSHOT_VERSION,
            "manifest": manifest,
            "skills": skill_entries,
        })

    # Update cache
    with _CACHE_LOCK:
        _cache[cache_key] = result
        _cache.move_to_end(cache_key)
        while len(_cache) > _CACHE_MAX:
            _cache.popitem(last=False)

    return result


def _build_index_from_snapshot(
    snapshot: Dict,
    available_tools: Optional[Set[str]],
    available_toolsets: Optional[Set[str]],
    current_platform: Optional[str],
) -> str:
    """Build index string from disk snapshot."""
    skills_by_category: Dict[str, List[Tuple[str, str]]] = {}

    for entry in snapshot.get("skills", []):
        if not isinstance(entry, dict):
            continue

        name = entry.get("name", "")
        category = entry.get("category", "general")
        platforms = entry.get("platforms", [])
        conditions = entry.get("conditions", {})

        # Filter by platform
        if not skill_matches_platform({"platforms": platforms}, current_platform):
            continue

        # Filter by conditions
        if not _skill_should_show(conditions, available_tools, available_toolsets):
            continue

        desc = entry.get("description", "")
        skills_by_category.setdefault(category, []).append((name, desc))

    if not skills_by_category:
        return ""

    lines = [
        "## Skills (mandatory)",
        "Before replying, scan the skills below. If a skill matches or is even partially relevant ",
        "to your task, you MUST load it with skill_view(name) and follow its instructions.",
        "",
        "<available_skills>",
    ]

    for category in sorted(skills_by_category.keys()):
        lines.append(f"  {category}:")
        for name, desc in sorted(skills_by_category[category], key=lambda x: x[0]):
            if desc:
                lines.append(f"    - {name}: {desc}")
            else:
                lines.append(f"    - {name}")

    lines.append("</available_skills>")
    lines.append("")
    lines.append("Only proceed without loading a skill if genuinely none are relevant.")

    return "\n".join(lines)


def clear_cache(clear_snapshot: bool = False) -> None:
    """Clear the skills index cache."""
    global _cache
    with _CACHE_LOCK:
        _cache.clear()
    if clear_snapshot and SNAPSHOT_FILE.exists():
        try:
            SNAPSHOT_FILE.unlink()
        except OSError:
            pass
