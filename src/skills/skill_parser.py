"""
Skill Parser - Parse SKILL.md YAML frontmatter and body.

SKILL.md format:
---
name: skill-name
description: Brief description
version: 1.0.0
category: category-name
platforms: [linux, macos]
conditions:
  requires_tools: [terminal]
---
# Skill Title

Full instructions here...
"""

import re
import yaml
from pathlib import Path
from typing import Dict, Tuple, Optional, List, Any


# Regex to extract YAML frontmatter
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def parse_frontmatter(content: str) -> Tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter from SKILL.md content.

    Args:
        content: Full SKILL.md file content

    Returns:
        Tuple of (frontmatter_dict, body_text)
    """
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}, content

    yaml_content = match.group(1)
    body = content[match.end():]

    try:
        frontmatter = yaml.safe_load(yaml_content) or {}
    except Exception:
        frontmatter = {}

    return frontmatter, body


def get_skill_name(frontmatter: Dict, dir_name: str) -> str:
    """Get skill name from frontmatter, fallback to directory name."""
    return frontmatter.get("name", dir_name)


def get_skill_description(frontmatter: Dict, body: str) -> str:
    """Get skill description from frontmatter or body content."""
    if frontmatter.get("description"):
        return frontmatter["description"]

    # Try to extract from body - first non-heading line
    for line in body.strip().split("\n"):
        line = line.strip()
        if line and not line.startswith("#"):
            return line[:200]

    return ""


def parse_conditions(frontmatter: Dict) -> Dict[str, Any]:
    """Extract conditions from frontmatter."""
    return frontmatter.get("conditions", {})


def parse_metadata(frontmatter: Dict) -> Dict[str, Any]:
    """Extract metadata from frontmatter."""
    return frontmatter.get("metadata", {})


def get_platforms(frontmatter: Dict) -> List[str]:
    """Get supported platforms from frontmatter."""
    platforms = frontmatter.get("platforms", [])
    if isinstance(platforms, str):
        platforms = [platforms]
    return [str(p).strip() for p in platforms if str(p).strip()]


def skill_matches_platform(frontmatter: Dict, current_platform: str = None) -> bool:
    """Check if skill is compatible with current platform.

    Args:
        frontmatter: Parsed frontmatter dict
        current_platform: Current platform (e.g. 'linux', 'darwin', 'win32')
                         If None, returns True (no filtering)

    Returns:
        True if skill should be shown on this platform
    """
    if current_platform is None:
        return True

    platforms = get_platforms(frontmatter)
    if not platforms:
        return True  # No restriction means all platforms

    return current_platform in platforms


def extract_conditions(frontmatter: Dict) -> Dict[str, Any]:
    """Alias for parse_conditions for compatibility."""
    return parse_conditions(frontmatter)


def extract_skill_description(frontmatter: Dict, body: str = "") -> str:
    """Alias for get_skill_description for compatibility."""
    return get_skill_description(frontmatter, body)
