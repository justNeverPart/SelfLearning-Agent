"""Tool registry - automatically discovers and registers all tools."""

from typing import Any, Dict, List, Optional


class Registry:
    """Singleton registry for tools."""

    _instance: Optional['Registry'] = None
    _tools: Dict[str, Dict[str, Any]] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def register(cls, name: str, schema: Dict[str, Any], handler: callable) -> None:
        """Register a tool with its schema and handler function."""
        cls._tools[name] = {
            "name": name,
            "schema": schema,
            "handler": handler
        }

    @classmethod
    def get(cls, name: str) -> Optional[Dict[str, Any]]:
        """Get a tool by name."""
        return cls._tools.get(name)

    @classmethod
    def list_all(cls) -> List[Dict[str, Any]]:
        """List all registered tool schemas."""
        return [tool["schema"] for tool in cls._tools.values()]

    @classmethod
    def handle_function_call(cls, name: str, args: Dict[str, Any]) -> str:
        """Dispatch a function call to the appropriate handler."""
        tool = cls.get(name)
        if not tool:
            return f"Error: Unknown tool '{name}'"
        try:
            return tool["handler"](args)
        except Exception as e:
            return f"Error executing tool '{name}': {str(e)}"


def handle_function_call(name: str, args: Dict[str, Any]) -> str:
    """Global dispatch function for tool calls."""
    return Registry.handle_function_call(name, args)