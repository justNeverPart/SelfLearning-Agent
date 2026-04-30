"""Tools package - auto-discovers and registers all tools."""

from .registry import Registry

# Import tool modules
from . import terminal_tool
from . import file_tools
from . import skill_view_tool
from . import skill_manage_tool
from . import memory_tool
from . import session_tool

# MCP is optional - if SDK not available, skip it
try:
    from . import mcp_tools
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    mcp_tools = None

# Register terminal tool
Registry.register(
    "terminal",
    terminal_tool.TOOL_SCHEMA,
    terminal_tool.handle_terminal_impl
)

# Register file tools
Registry.register(
    "read_file",
    file_tools.TOOL_SCHEMA_READ,
    file_tools.handle_read_file_impl
)

Registry.register(
    "write_file",
    file_tools.TOOL_SCHEMA_WRITE,
    file_tools.handle_write_file_impl
)

Registry.register(
    "search_files",
    file_tools.TOOL_SCHEMA_SEARCH,
    file_tools.handle_search_files_impl
)

# Register skill tools
Registry.register(
    "skill_view",
    skill_view_tool.TOOL_SCHEMA,
    skill_view_tool.skill_view_impl
)

Registry.register(
    "skill_manage",
    skill_manage_tool.TOOL_SCHEMA,
    skill_manage_tool.skill_manage_impl
)

# Register memory tool
Registry.register(
    "memory",
    memory_tool.TOOL_SCHEMA,
    memory_tool.memory_impl
)

# Register session management tool
Registry.register(
    "session_manage",
    session_tool.TOOL_SCHEMA,
    session_tool.TOOL_FN
)

# Register MCP tools (dynamic - tools loaded when MCP servers connect)
# MCP tools are registered during agent initialization via register_mcp_tools()

__all__ = [
    "terminal_tool",
    "file_tools",
    "skill_view_tool",
    "skill_manage_tool",
    "memory_tool",
    "session_tool",
    "mcp_tools",
    "Registry",
]