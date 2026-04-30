"""memory tool - Persistent memory management for user and environment facts."""

import json
from pathlib import Path
from typing import Dict, List

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.memory.memory_parser import (
    read_memory,
    update_memory,
    list_memories,
    search_memories,
    get_memory_index,
    MEMORIES_DIR,
)

TOOL_SCHEMA = {
    "name": "memory",
    "description": (
        "Save durable information to persistent memory that survives across sessions. "
        "Memory is injected into every turn, so keep it compact and focused on facts "
        "that will still matter later.\n\n"
        "WHEN TO SAVE (do this proactively, don't wait to be asked):\n"
        "- User corrects you or says 'remember this' / 'don't do that again'\n"
        "- User shares a preference, habit, or personal detail (name, role, timezone, coding style)\n"
        "- You discover something about the environment (OS, installed tools, project structure)\n"
        "- You learn a convention, API quirk, or workflow specific to this user's setup\n"
        "- You identify a stable fact that will be useful again in future sessions\n\n"
        "PRIORITY: User preferences and corrections > environment facts > procedural knowledge. "
        "The most valuable memory prevents the user from having to repeat themselves.\n\n"
        "Do NOT save task progress, session outcomes, completed-work logs, or temporary TODO state "
        "to memory; use session_search to recall those from past transcripts. "
        "If you've discovered a new way to do something, solved a problem that could be necessary "
        "later, save it as a skill with skill_manage instead.\n\n"
        "TWO TARGETS:\n"
        "- 'user': who the user is -- name, role, preferences, communication style, pet peeves\n"
        "- 'memory': your notes -- environment facts, project conventions, tool quirks, lessons learned\n\n"
        "ACTIONS: add (new entry), replace (update existing -- old_text identifies it), "
        "remove (delete -- old_text identifies it)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["add", "replace", "remove"],
                "description": "The action to perform."
            },
            "target": {
                "type": "string",
                "enum": ["memory", "user"],
                "description": "Which memory store: 'memory' for personal notes, 'user' for user profile."
            },
            "content": {
                "type": "string",
                "description": "The entry content. Required for 'add' and 'replace'."
            },
            "old_text": {
                "type": "string",
                "description": "Short unique substring identifying the entry to replace or remove."
            }
        },
        "required": ["action", "target"]
    }
}


def memory_impl(args: dict) -> str:
    """Handle memory operations."""
    action = args.get("action", "")
    target = args.get("target", "")
    content = args.get("content", "")
    old_text = args.get("old_text", "")

    if action in ("add", "replace") and not content:
        return json.dumps({"success": False, "error": f"action '{action}' requires 'content'."})
    if action in ("replace", "remove") and not old_text:
        return json.dumps({"success": False, "error": f"action '{action}' requires 'old_text'."})

    category = target  # 'user' or 'memory'
    filename = "profile.md" if category == "user" else "notes.md"
    path = MEMORIES_DIR / category / filename

    if action == "add":
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        new_entry = f"\n## {timestamp}\n{content}\n"
        result = update_memory(category, filename, new_entry, append=True)
        return result

    if action == "replace":
        if not path.exists():
            return json.dumps({"success": False, "error": f"No existing entry found for '{category}'."})
        try:
            text = path.read_text(encoding="utf-8")
            if old_text not in text:
                return json.dumps({"success": False, "error": "'old_text' not found in memory."})
            text = text.replace(old_text, content, 1)
            path.write_text(text, encoding="utf-8")
            return json.dumps({"success": True, "action": "replaced"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    if action == "remove":
        if not path.exists():
            return json.dumps({"success": False, "error": f"No memory found for '{category}'."})
        try:
            text = path.read_text(encoding="utf-8")
            if old_text not in text:
                return json.dumps({"success": False, "error": "'old_text' not found in memory."})
            text = text.replace(old_text, "", 1)
            # Clean up empty sections
            text = text.replace("\n\n\n", "\n\n").strip()
            path.write_text(text, encoding="utf-8")
            return json.dumps({"success": True, "action": "removed"})
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    return json.dumps({"success": False, "error": f"Unknown action: '{action}'."})
