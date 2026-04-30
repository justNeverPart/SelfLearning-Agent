"""MCP Tools Integration - Expose MCP tools as local tools for the agent."""

import json
import asyncio
from typing import Dict, Any, Optional
from pathlib import Path

# Import MCP client manager - use mcp_integration (not src.mcp to avoid shadowing system mcp package)
import sys
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from mcp_integration.client_manager import get_mcp_manager, MCPClientManager


TOOL_SCHEMA = {
    "name": "mcp_tool",
    "description": (
        "Call a tool from an MCP (Model Context Protocol) server. "
        "MCP servers provide external tools like weather查询、信息搜索等。 "
        "Use this to access specialized functionality not available in built-in tools."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "server": {
                "type": "string",
                "description": "MCP server name (e.g., 'weather', 'search')"
            },
            "tool": {
                "type": "string",
                "description": "Tool name to call on the MCP server"
            },
            "arguments": {
                "type": "object",
                "description": "Arguments to pass to the tool"
            }
        },
        "required": ["server", "tool"]
    }
}


def mcp_tool_impl(args: dict) -> str:
    """Handle MCP tool call.

    This is a synchronous wrapper that runs the async MCP call in an event loop.
    """
    server = args.get("server", "")
    tool_name = args.get("tool", "")
    arguments = args.get("arguments", {})

    if not server:
        return json.dumps({"success": False, "error": "MCP server name is required"})

    if not tool_name:
        return json.dumps({"success": False, "error": "Tool name is required"})

    # Get the MCP manager
    manager = get_mcp_manager()

    # Check if server is connected
    if server not in manager.servers:
        return json.dumps({
            "success": False,
            "error": f"MCP server '{server}' is not connected",
            "available_servers": list(manager.sessions.keys())
        })

    # Check if tool exists
    full_tool_name = f"{server}:{tool_name}"
    if tool_name not in manager.tools and full_tool_name not in manager.tools:
        return json.dumps({
            "success": False,
            "error": f"Tool '{tool_name}' not found on server '{server}'",
            "available_tools": manager.list_tools()
        })

    # Run async call in sync context
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    try:
        result = loop.run_until_complete(manager.call_tool(tool_name, arguments))
        return json.dumps({
            "success": True,
            "result": result,
            "server": server,
            "tool": tool_name
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "server": server,
            "tool": tool_name
        })


def mcp_list_tools_impl(args: dict) -> str:
    """List all available MCP tools."""
    manager = get_mcp_manager()

    tools_info = []
    for tool_name, tool in manager.tools.items():
        tools_info.append({
            "name": tool_name,
            "description": tool.description,
            "server": tool.server_name,
            "input_schema": tool.input_schema
        })

    return json.dumps({
        "success": True,
        "servers": list(manager.servers.keys()),
        "tools": tools_info
    })


# MCP tool schema for direct MCP tool calls (without specifying server)
MCP_DIRECT_TOOL_SCHEMA = {
    "name": "mcp_call",
    "description": (
        "Directly call an MCP tool by name. Tools are automatically routed to the correct server. "
        "Use 'mcp_list_tools' first to see available tools."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "tool": {
                "type": "string",
                "description": "The MCP tool name to call"
            },
            "arguments": {
                "type": "object",
                "description": "Arguments for the tool"
            }
        },
        "required": ["tool"]
    }
}


def mcp_direct_tool_impl(args: dict) -> str:
    """Handle direct MCP tool call (tool name without server prefix)."""
    tool_name = args.get("tool", "")
    arguments = args.get("arguments", {})

    if not tool_name:
        return json.dumps({"success": False, "error": "Tool name is required"})

    manager = get_mcp_manager()

    if tool_name not in manager.tools:
        return json.dumps({
            "success": False,
            "error": f"Tool '{tool_name}' not found",
            "available_tools": manager.list_tools()
        })

    tool = manager.tools[tool_name]

    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    try:
        result = loop.run_until_complete(manager.call_tool(tool_name, arguments))
        return json.dumps({
            "success": True,
            "result": result
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        })


# List tools schema
MCP_LIST_TOOLS_SCHEMA = {
    "name": "mcp_list_tools",
    "description": "List all available tools from connected MCP servers",
    "parameters": {
        "type": "object",
        "properties": {}
    }
}


def register_mcp_tools(registry):
    """Register MCP tools to the global registry."""
    registry.register(
        MCP_DIRECT_TOOL_SCHEMA,
        mcp_direct_tool_impl
    )
    registry.register(
        MCP_LIST_TOOLS_SCHEMA,
        mcp_list_tools_impl
    )