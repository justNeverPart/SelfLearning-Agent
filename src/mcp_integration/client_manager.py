"""
MCP Client Manager - Connect to MCP servers and expose their tools.

This module provides integration with the Model Context Protocol (MCP),
allowing the agent to use tools from external MCP servers.

This implementation uses manual JSON-RPC over stdio to avoid depending
on the official MCP Python SDK (which requires Python 3.10+).
"""

import os
import json
import asyncio
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from pathlib import Path
import subprocess
import threading


@dataclass
class MCPTool:
    """Represents a tool from an MCP server."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    server_name: str


class MCPClientManager:
    """Manages connections to MCP servers and their tools."""

    def __init__(self):
        self.servers: Dict[str, dict] = {}  # server_name -> config
        self.tools: Dict[str, MCPTool] = {}  # tool_name -> MCPTool
        self._server_processes: Dict[str, subprocess.Popen] = {}
        self._lock = threading.Lock()

    async def connect_server(
        self,
        server_name: str,
        command: List[str],
        env: Optional[Dict[str, str]] = None
    ) -> bool:
        """Connect to an MCP server via stdio.

        Args:
            server_name: Unique name for this server
            command: Command to launch the server (e.g., ['python', 'weather_server.py'])
            env: Optional environment variables

        Returns:
            True if connection successful
        """
        try:
            # Merge env with current environment
            full_env = dict(os.environ) if env else None
            if env:
                full_env = dict(os.environ)
                full_env.update(env)

            # Start the MCP server process
            cmd = command[0] if command else ""
            args = command[1:] if len(command) > 1 else []

            process = subprocess.Popen(
                [cmd] + args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=full_env,
                text=True,
                bufsize=1  # Line buffered
            )

            self._server_processes[server_name] = process

            # Send initialize request
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "hermes-agent",
                        "version": "1.0.0"
                    }
                }
            }

            # Wait for initialize response
            response = await self._send_request(server_name, init_request, timeout=10)
            if not response or "error" in response:
                print(f"Failed to initialize MCP server '{server_name}'")
                return False

            # Send notifications/initialized
            notif = {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {}
            }
            await self._send_notification(server_name, notif)

            # List and register tools from this server
            list_request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {}
            }
            list_response = await self._send_request(server_name, list_request, timeout=10)

            if list_response and "result" in list_response:
                tools = list_response["result"].get("tools", [])
                for tool in tools:
                    mcp_tool = MCPTool(
                        name=tool["name"],
                        description=tool.get("description", ""),
                        input_schema=tool.get("inputSchema", {}),
                        server_name=server_name
                    )
                    self.tools[tool["name"]] = mcp_tool

            self.servers[server_name] = {
                "command": command,
                "env": env or {}
            }

            return True

        except Exception as e:
            print(f"Failed to connect to MCP server '{server_name}': {e}")
            return False

    async def _send_request(self, server_name: str, request: dict, timeout: float = 30) -> Optional[dict]:
        """Send a JSON-RPC request and wait for response."""
        process = self._server_processes.get(server_name)
        if not process or process.poll() is not None:
            return None

        request_id = request.get("id")

        try:
            # Write request
            self._server_processes[server_name].stdin.write(json.dumps(request) + "\n")
            self._server_processes[server_name].stdin.flush()

            # Wait for response with timeout
            import time
            start = time.time()
            while time.time() - start < timeout:
                # Check if process is still alive
                if process.poll() is not None:
                    return None

                # Try to read a line (non-blocking)
                import select
                readable, _, _ = select.select([process.stdout], [], [], 0.1)
                if readable:
                    line = process.stdout.readline()
                    if line:
                        try:
                            response = json.loads(line.strip())
                            # Match by ID (numeric IDs only for now)
                            if response.get("id") == request_id:
                                return response
                            # Handle error response
                            elif "error" in response:
                                return response
                        except json.JSONDecodeError:
                            continue
                await asyncio.sleep(0.05)
        except Exception as e:
            print(f"Error sending request to {server_name}: {e}")
            return None

        return None

    async def _send_notification(self, server_name: str, notification: dict) -> None:
        """Send a JSON-RPC notification (no response expected)."""
        process = self._server_processes.get(server_name)
        if not process or process.poll() is not None:
            return

        try:
            process.stdin.write(json.dumps(notification) + "\n")
            process.stdin.flush()
        except Exception:
            pass

    async def disconnect_server(self, server_name: str) -> None:
        """Disconnect from an MCP server."""
        if server_name in self._server_processes:
            process = self._server_processes[server_name]
            try:
                process.terminate()
                process.wait(timeout=5)
            except Exception:
                process.kill()
            del self._server_processes[server_name]

        if server_name in self.servers:
            del self.servers[server_name]

        # Remove tools from this server
        tools_to_remove = [
            name for name, tool in self.tools.items()
            if tool.server_name == server_name
        ]
        for name in tools_to_remove:
            del self.tools[name]

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Call a tool from an MCP server.

        Args:
            tool_name: Name of the tool to call
            arguments: Tool arguments

        Returns:
            Tool result

        Raises:
            ValueError: If tool not found
        """
        if tool_name not in self.tools:
            raise ValueError(f"Tool '{tool_name}' not found")

        tool = self.tools[tool_name]
        server_name = tool.server_name

        if server_name not in self._server_processes:
            raise ValueError(f"Server '{server_name}' not connected")

        # Send tool call request
        request = {
            "jsonrpc": "2.0",
            "id": 100,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments or {}
            }
        }

        response = await self._send_request(server_name, request, timeout=30)

        if not response:
            return f"Error: No response from server '{server_name}'"

        if "error" in response:
            return f"Error: {response['error'].get('message', 'Unknown error')}"

        if "result" in response:
            result = response["result"]
            # Parse content
            if isinstance(result, dict) and "content" in result:
                contents = result["content"]
                if isinstance(contents, list):
                    text_parts = []
                    for item in contents:
                        if isinstance(item, dict) and item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                    return "\n".join(text_parts) if text_parts else str(result)
            return str(result)

        return str(result)

    def get_tool_schemas(self) -> List[Dict[str, Any]]:
        """Get schemas for all MCP tools in OpenAI function format."""
        schemas = []
        for tool_name, tool in self.tools.items():
            schema = {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": tool.description,
                    "parameters": tool.input_schema if tool.input_schema else {"type": "object"}
                }
            }
            schemas.append(schema)
        return schemas

    def list_tools(self) -> List[str]:
        """List all available tool names."""
        return list(self.tools.keys())

    def get_tool_info(self, tool_name: str) -> Optional[MCPTool]:
        """Get information about a specific tool."""
        return self.tools.get(tool_name)


# Global MCP client manager instance
_mcp_manager: Optional[MCPClientManager] = None


def get_mcp_manager() -> MCPClientManager:
    """Get the global MCP client manager instance."""
    global _mcp_manager
    if _mcp_manager is None:
        _mcp_manager = MCPClientManager()
    return _mcp_manager


async def initialize_mcpServers(config: Dict[str, Any]) -> MCPClientManager:
    """Initialize MCP servers from config.

    Args:
        config: Configuration dict with 'mcp_servers' key
            Example:
            {
                'mcp_servers': [
                    {
                        'name': 'weather',
                        'command': ['python', 'servers/weather_server.py']
                    }
                ]
            }

    Returns:
        Configured MCPClientManager
    """
    manager = get_mcp_manager()

    servers = config.get('mcp_servers', [])
    for server_config in servers:
        name = server_config.get('name')
        command = server_config.get('command')
        env = server_config.get('env')

        if name and command:
            success = await manager.connect_server(name, command, env)
            if success:
                print(f"MCP serve connected successfully")
                print(f"  Tools: {manager.list_tools()}")
            else:
                print(f"Failed to connect MCP server '{name}'")

    return manager


# Import os for environment handling
import os