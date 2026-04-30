"""
MCP (Model Context Protocol) integration module.

This module provides MCP client functionality to connect to external
MCP servers and expose their tools to the agent.
"""

from .client_manager import (
    MCPClientManager,
    MCPTool,
    get_mcp_manager,
    initialize_mcpServers
)

__all__ = [
    'MCPClientManager',
    'MCPTool',
    'get_mcp_manager',
    'initialize_mcpServers'
]