"""
Memory Parser - Parse and manage memory files.

Memories are stored as Markdown files in memories/{category}/{filename}.
Each file can have YAML frontmatter for metadata.
"""

import re
from pathlib import Path
from typing import Optional, Dict, List, Tuple
import json

MEMORIES_DIR = Path("memories")
SNAPSHOT_FILE = Path(".memories_snapshot.json")

# Frontmatter regex
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)

# Two-layer cache
_cache: Dict[str, str] = {}
_CACHE_MAX = 10


def _parse_frontmatter(content: str) -> Tuple[Dict, str]:
    """Parse YAML frontmatter from markdown content."""
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}, content
    
    yaml_content = match.group(1)
    body = content[match.end():]
    
    try:
        import yaml
        frontmatter = yaml.safe_load(yaml_content) or {}
    except Exception:
        frontmatter = {}
    
    return frontmatter, body


def _get_cache_key(category: str, filename: str) -> str:
    return f"{category}/{filename}"


def read_memory(category: str, filename: str) -> str:
    """Read a specific memory file.
    
    Args:
        category: Category subdirectory (e.g. 'user', 'environment')
        filename: File name (e.g. 'preferences.md')
    
    Returns:
        File content as string, or error message.
    """
    path = MEMORIES_DIR / category / filename
    if not path.exists():
        return f"Error: memory file '{category}/{filename}' not found."
    
    try:
        content = path.read_text(encoding="utf-8")
        return content
    except Exception as e:
        return f"Error reading memory: {e}"


def update_memory(category: str, filename: str, content: str, append: bool = False) -> str:
    """Update or create a memory file.
    
    Args:
        category: Category subdirectory
        filename: File name
        content: Full file content
        append: If True, append to existing content instead of replacing
    
    Returns:
        JSON result string with success status and path.
    """
    path = MEMORIES_DIR / category / filename
    
    # Create directory if needed
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # If append mode, read existing content first
    if append and path.exists():
        try:
            existing = path.read_text(encoding="utf-8")
            content = existing + "\n" + content
        except Exception:
            pass
    
    try:
        path.write_text(content, encoding="utf-8")
        # Clear cache for this file
        cache_key = _get_cache_key(category, filename)
        if cache_key in _cache:
            del _cache[cache_key]
        
        return json.dumps({
            "success": True,
            "path": str(path),
            "action": "appended" if append else "written"
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


def list_memories() -> Dict[str, List[str]]:
    """List all memory categories and their files.
    
    Returns:
        Dict mapping category name to list of filenames.
    """
    if not MEMORIES_DIR.exists():
        return {"categories": {}}
    
    result: Dict[str, List[str]] = {}
    for cat_dir in sorted(MEMORIES_DIR.iterdir()):
        if not cat_dir.is_dir():
            continue
        files = sorted([f.name for f in cat_dir.iterdir() if f.is_file()])
        if files:
            result[cat_dir.name] = files
    
    return {"categories": result}


def search_memories(topic: str) -> str:
    """Search all memory files for a topic (keyword match).
    
    Args:
        topic: Keyword to search for
    
    Returns:
        Search results as formatted string.
    """
    if not MEMORIES_DIR.exists():
        return f"No memories found for topic '{topic}'."
    
    results = []
    topic_lower = topic.lower()
    
    for md_file in MEMORIES_DIR.rglob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            if topic_lower in content.lower():
                rel = md_file.relative_to(MEMORIES_DIR)
                # Find the line with the match
                for i, line in enumerate(content.split('\n'), 1):
                    if topic_lower in line.lower():
                        snippet = content[:500]
                        results.append(f"### {rel}\nFound in: {md_file}\n```\n{snippet}...\n```")
                        break
        except Exception:
            continue
    
    if not results:
        return f"No memories found for topic '{topic}'."
    
    return f"Found {len(results)} matches:\n\n" + "\n\n".join(results)


def get_memory_index() -> str:
    """Build a compact memory index for system prompt injection.
    
    Returns:
        Formatted string with all available memories.
    """
    listing = list_memories()
    categories = listing.get("categories", {})
    
    if not categories:
        return ""
    
    lines = [
        "## Memory (persistent facts)",
        "Use memory_read(category, filename) to load specific memories when needed.",
        "",
    ]
    
    for cat, files in sorted(categories.items()):
        lines.append(f"  {cat}:")
        for f in sorted(files):
            lines.append(f"    - {f}")
    
    return "\n".join(lines)


def clear_cache():
    """Clear the memory cache."""
    global _cache
    _cache.clear()
