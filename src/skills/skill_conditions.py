"""
Skill Conditions - Conditional skill activation based on context.

Skills can have conditions in their YAML frontmatter:
- requires_tools: [terminal, file]      -- only show when ALL tools available
- requires_toolsets: [browser]          -- only show when toolset available
- fallback_for_tools: [claude-code]    -- show when tool NOT available
- fallback_for_toolsets: [claude]      -- show when toolset NOT available
"""

from typing import Dict, Set, Optional, List


def evaluate_conditions(
    conditions: Dict,
    available_tools: Optional[Set[str]] = None,
    available_toolsets: Optional[Set[str]] = None,
) -> bool:
    """Evaluate if skill conditions are satisfied."""
    at = available_tools or set()
    ats = available_toolsets or set()

    # fallback_for: hide when primary is available
    for ts in conditions.get("fallback_for_toolsets", []):
        if ts in ats:
            return False
    for t in conditions.get("fallback_for_tools", []):
        if t in at:
            return False

    # requires: hide when required is NOT available
    for ts in conditions.get("requires_toolsets", []):
        if ts not in ats:
            return False
    for t in conditions.get("requires_tools", []):
        if t not in at:
            return False

    return True


def get_activator_tools(
    conditions: Dict,
    available_tools: Optional[Set[str]] = None,
) -> List[str]:
    """Get the list of tools that would activate this skill."""
    return conditions.get("requires_tools", [])


def get_fallback_hints(conditions: Dict) -> List[str]:
    """Get fallback tool hints from conditions."""
    return conditions.get("fallback_for_tools", [])
