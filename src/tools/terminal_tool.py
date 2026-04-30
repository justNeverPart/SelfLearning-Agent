"""Terminal tool for executing shell commands."""

import subprocess
from typing import Any, Dict

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "terminal",
        "description": "Execute a shell command in the terminal. Returns stdout and stderr output.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute."
                },
                "timeout": {
                    "type": "integer",
                    "description": "Maximum time in seconds to wait (default: 60).",
                    "default": 60
                },
                "workdir": {
                    "type": "string",
                    "description": "Working directory for the command."
                }
            },
            "required": ["command"]
        }
    }
}


def handle_terminal_impl(args: Dict[str, Any]) -> str:
    """Execute a shell command and return output."""
    command = args.get("command", "")
    timeout = args.get("timeout", 60)
    workdir = args.get("workdir")

    if not command:
        return "Error: command is required."

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=min(timeout, 300),
            cwd=workdir
        )
        output = result.stdout + result.stderr
        return output[:10000]  # Cap output
    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {timeout} seconds."
    except Exception as e:
        return f"Error executing command: {e}"
