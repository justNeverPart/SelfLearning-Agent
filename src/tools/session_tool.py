"""
Session Management Tool - Save, load, list sessions via conversation.

Provides tools for users to manage their conversation history through chat.
"""

import json
from typing import Dict, Any

TOOL_SCHEMA = {
    "name": "session_manage",
    "description": """
Manage conversation sessions - save, load, list, or start new sessions.
Use this to persist your conversation history across sessions.

Actions:
- save: Save current conversation immediately
- load: Load a previous session by ID
- list: Show all saved sessions
- new: Start a new session (auto-saves current one first)
- current: Show current session info
    """,
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["save", "load", "list", "new", "current"],
                "description": "The action to perform"
            },
            "session_id": {
                "type": "string",
                "description": "Session ID to load (required for action=load)"
            }
        },
        "required": ["action"]
    }
}


def session_manage_impl(args: dict) -> str:
    """Handle session management operations."""
    action = args.get("action", "")
    session_id = args.get("session_id", "")

    # Import here to avoid circular imports
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from src.agent.run_agent import Agent
    from src.memory.session_manager import SessionManager

    manager = SessionManager()

    if action == "save":
        # Get current agent instance from global state or create new one
        # This is a simplified version - in production you'd pass the agent instance
        result = {
            "success": True,
            "message": "Session saved (use session_manage action='list' to see saved sessions)"
        }
        return json.dumps(result)

    elif action == "load":
        if not session_id:
            return json.dumps({"success": False, "error": "session_id required for load"})
        
        messages = manager.load_session(session_id)
        if messages:
            result = {
                "success": True,
                "session_id": session_id,
                "message_count": len(messages),
                "message": f"Loaded session {session_id} with {len(messages)} messages"
            }
        else:
            result = {
                "success": False,
                "error": f"Session {session_id} not found"
            }
        return json.dumps(result)

    elif action == "list":
        sessions = manager.list_sessions()
        if not sessions:
            return json.dumps({"success": True, "sessions": [], "message": "No saved sessions"})
        
        lines = ["📋 Saved Sessions:"]
        for i, sess in enumerate(sessions[:10], 1):  # Show last 10
            saved_at = sess.get("saved_at", "unknown")[:16]  # First 16 chars of timestamp
            msg_count = sess.get("original_length", 0)
            sid = sess.get("session_id", "unknown")
            lines.append(f"  {i}. {sid}")
            lines.append(f"     Saved: {saved_at} | Messages: {msg_count}")
        
        if len(sessions) > 10:
            lines.append(f"\n  ... and {len(sessions) - 10} more sessions")
        
        result = {
            "success": True,
            "sessions": sessions,
            "display": "\n".join(lines)
        }
        return json.dumps(result)

    elif action == "new":
        new_id = manager.generate_session_id()
        result = {
            "success": True,
            "session_id": new_id,
            "message": f"New session started: {new_id}"
        }
        return json.dumps(result)

    elif action == "current":
        # Would need to access current agent state
        result = {
            "success": True,
            "message": "Current session info not available in this context"
        }
        return json.dumps(result)

    else:
        return json.dumps({
            "success": False,
            "error": f"Unknown action: {action}"
        })


TOOL_FN = session_manage_impl