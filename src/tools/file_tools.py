"""File tools for reading, writing, and searching files."""

import os
import re
from typing import Any, Dict, List, Optional

TOOL_SCHEMA_READ = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read the contents of a file. Supports pagination via offset and limit.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute or relative path to the file to read."
                },
                "offset": {
                    "type": "integer",
                    "description": "Line number to start reading from (1-indexed, default: 1).",
                    "default": 1
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of lines to read (default: 500, max: 2000).",
                    "default": 500
                }
            },
            "required": ["path"]
        }
    }
}

TOOL_SCHEMA_WRITE = {
    "type": "function",
    "function": {
        "name": "write_file",
        "description": "Write content to a file. Creates parent directories automatically. Overwrites existing content.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to write (will be created if it doesn't exist)."
                },
                "content": {
                    "type": "string",
                    "description": "The content to write to the file."
                }
            },
            "required": ["path", "content"]
        }
    }
}

TOOL_SCHEMA_SEARCH = {
    "type": "function",
    "function": {
        "name": "search_files",
        "description": "Search for files by name pattern or search file contents using regex. Returns matching file paths or content with line numbers.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Regex pattern for content search, or glob pattern for file name search."
                },
                "path": {
                    "type": "string",
                    "description": "Directory or file to search in (default: current working directory).",
                    "default": "."
                },
                "target": {
                    "type": "string",
                    "description": "'content' searches inside file contents, 'files' searches for files by name.",
                    "enum": ["content", "files"],
                    "default": "content"
                },
                "file_glob": {
                    "type": "string",
                    "description": "Filter files by pattern in grep mode (e.g., '*.py' to only search Python files)."
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default: 50).",
                    "default": 50
                },
                "output_mode": {
                    "type": "string",
                    "description": "'content' shows matching lines with line numbers, 'files_only' lists file paths, 'count' shows match counts per file.",
                    "enum": ["content", "files_only", "count"],
                    "default": "content"
                }
            },
            "required": ["pattern"]
        }
    }
}


def handle_read_file_impl(args: Dict[str, Any]) -> str:
    """Read a file and return its contents with pagination."""
    path = args.get("path")
    if not path:
        return "Error: No path provided"

    offset = args.get("offset", 1)
    limit = args.get("limit", 500)

    try:
        if not os.path.exists(path):
            return f"Error: File not found: {path}"

        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        total_lines = len(lines)
        start_idx = max(0, offset - 1)
        end_idx = min(start_idx + limit, total_lines)

        if start_idx >= total_lines:
            return f"Error: Offset {offset} exceeds file length ({total_lines} lines)"

        content = ''.join(lines[start_idx:end_idx])
        header = f"--- File: {path} (lines {offset}-{end_idx} of {total_lines}) ---\n"
        return header + content

    except UnicodeDecodeError:
        return f"Error: Cannot read file (binary or non-UTF-8 encoding): {path}"
    except Exception as e:
        return f"Error reading file: {str(e)}"


def handle_write_file_impl(args: Dict[str, Any]) -> str:
    """Write content to a file."""
    path = args.get("path")
    content = args.get("content")

    if not path:
        return "Error: No path provided"
    if content is None:
        return "Error: No content provided"

    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Successfully wrote to {path}"
    except Exception as e:
        return f"Error writing file: {str(e)}"


def handle_search_files_impl(args: Dict[str, Any]) -> str:
    """Search files by content or filename pattern."""
    pattern = args.get("pattern")
    if not pattern:
        return "Error: No pattern provided"

    path = args.get("path", ".")
    target = args.get("target", "content")
    file_glob = args.get("file_glob")
    limit = args.get("limit", 50)
    output_mode = args.get("output_mode", "content")

    try:
        if target == "files":
            return _search_files_by_name(path, pattern, limit)
        else:
            return _search_files_by_content(path, pattern, file_glob, limit, output_mode)
    except Exception as e:
        return f"Error searching files: {str(e)}"


def _search_files_by_name(path: str, pattern: str, limit: int) -> str:
    """Search for files by name pattern."""
    import glob as glob_module

    if os.path.isfile(path):
        search_path = os.path.dirname(path) or "."
        base_name = os.path.basename(path)
        full_pattern = os.path.join(os.path.dirname(path), pattern if pattern else base_name)
    else:
        full_pattern = os.path.join(path, pattern if pattern else "*")

    matches = glob_module.glob(full_pattern)
    matches = [m for m in matches if os.path.isfile(m)]

    if not matches:
        return f"No files found matching: {pattern}"

    results = []
    for m in matches[:limit]:
        results.append(m)

    return "Found files:\n" + "\n".join(results)


def _search_files_by_content(path: str, pattern: str, file_glob: Optional[str], limit: int, output_mode: str) -> str:
    """Search file contents using regex."""
    regex = re.compile(pattern)
    results = []

    for root, dirs, files in os.walk(path):
        for filename in files:
            if file_glob and not filename.endswith(file_glob.replace("*", "")):
                continue

            filepath = os.path.join(root, filename)
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    for line_num, line in enumerate(f, 1):
                        if regex.search(line):
                            if output_mode == "content":
                                results.append(f"{filepath}:{line_num}: {line.rstrip()}")
                            elif output_mode == "files_only":
                                if filepath not in results:
                                    results.append(filepath)
                                break
                            else:
                                if filepath not in results:
                                    results.append(filepath)

                if len(results) >= limit:
                    break
            except (PermissionError, IsADirectoryError):
                continue

    if not results:
        return f"No matches found for pattern: {pattern}"

    if output_mode == "count":
        counted = {}
        for r in results:
            filepath = r.split(":")[0] if ":" in r else r
            counted[filepath] = counted.get(filepath, 0) + 1
        return "\n".join([f"{k}: {v} matches" for k, v in counted.items()])

    return "\n".join(results[:limit])