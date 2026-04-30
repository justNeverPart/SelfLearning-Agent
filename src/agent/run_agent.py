"""Agent execution module for Hermes Learning Demo."""

import sys
import time
import os
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.llm.client import LLMClient, Message, create_llm_client
from src.tools.registry import Registry

# Import tools to trigger registration
from src.tools import (
    terminal_tool,
    file_tools,
    skill_view_tool,
    skill_manage_tool,
    memory_tool,
)

# Import prompt builder components
from src.prompts.system_prompt import SystemPromptBuilder

# Import self-learning components
from src.self_learning.complexity_detector import detect_complexity, is_complex_task
from src.memory.session_manager import SessionManager


class AgentState(Enum):
    """Agent execution states."""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    OBSERVING = "observing"
    FINISHED = "finished"
    ERROR = "error"


@dataclass
class AgentConfig:
    """Configuration for the agent."""
    name: str = "Hermes"
    model: str = "MiniMax-M2.7"
    provider: str = "minimax"
    temperature: float = 0.7
    max_tokens: int = 2048
    max_iterations: int = 10
    tool_timeout: int = 30
    verbose: bool = False
    stream: bool = False  # Enable streaming output
    skills_dir: str = "./skills"
    memories_dir: str = "./memories"
    api_key: str = ""
    base_url: str = ""
    mcp_servers: List[Dict[str, Any]] = field(default_factory=list)  # MCP server configurations

    @classmethod
    def from_dict(cls, config: Dict[str, Any]) -> "AgentConfig":
        """Create config from dictionary."""
        return cls(**{k: v for k, v in config.items() if k in cls.__dataclass_fields__})


@dataclass
class AgentResponse:
    """Response from agent execution."""
    success: bool
    message: str
    state: AgentState
    steps: List[Dict[str, Any]] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "message": self.message,
            "state": self.state.value,
            "steps": self.steps,
            "tools_used": self.tools_used,
            "error": self.error
        }


class Agent:
    """Self-learning agent with tool execution capabilities."""

    def __init__(
        self,
        config: AgentConfig = None,
        llm_client: LLMClient = None,
        system_prompt: str = None
    ):
        """Initialize the agent."""
        self.config = config or AgentConfig()
        self.llm = llm_client or create_llm_client(
            provider=self.config.provider,
            model=self.config.model,
            api_key=self.config.api_key,
            base_url=self.config.base_url,
        )

        # Determine paths
        project_root = Path(__file__).parent.parent.parent
        skills_dir = project_root / self.config.skills_dir
        memories_dir = project_root / self.config.memories_dir

        # Initialize MCP servers FIRST so their tools are available for prompt building
        self._init_mcp_servers()

        # Build system prompt using SystemPromptBuilder
        self.prompt_builder = SystemPromptBuilder(
            skills_dir=skills_dir,
            memories_dir=memories_dir,
        )
        self.system_prompt = system_prompt or self._build_system_prompt()

        # Initialize session manager for conversation persistence
        self.session_manager = SessionManager(sessions_dir=memories_dir / "sessions")
        self.current_session_id: Optional[str] = None

        # Initialize and update environment memory
        self._update_environment_memory()

        self.state = AgentState.IDLE
        self.conversation_history: List[Message] = []
        self._setup_system_prompt()

    def _init_mcp_servers(self) -> None:
        """Initialize MCP servers from config and register their tools."""
        # MCP is optional - only initialize if mcp_integration is available
        try:
            from mcp_integration.client_manager import get_mcp_manager, initialize_mcpServers
        except ImportError:
            print("MCP integration not available, skipping MCP server initialization")
            return

        import asyncio

        mcp_servers = self.config.mcp_servers
        if not mcp_servers:
            return

        # Run async initialization
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        for server_config in mcp_servers:
            name = server_config.get('name', '')
            command = server_config.get('command', [])
            env = server_config.get('env', {})

            if not name or not command:
                continue

            # Make command paths relative to project root
            project_root = Path(__file__).parent.parent.parent
            if isinstance(command, list):
                command = [
                    str(project_root / c) if i > 0 and not Path(c).is_absolute() else c
                    for i, c in enumerate(command)
                ]

            try:
                manager = get_mcp_manager()
                success = loop.run_until_complete(
                    manager.connect_server(name, command, env)
                )
                if success:
                    print(f"MCP server connected successfully")
                    # Register MCP tools to Registry
                    for tool_name, tool in manager.tools.items():
                        schema = {
                            "name": tool_name,
                            "description": tool.description,
                            "parameters": tool.input_schema if tool.input_schema else {"type": "object"}
                        }
                        # Create async wrapper for sync registry
                        async def create_handler(tname):
                            async def handler(args):
                                return await manager.call_tool(tname, args)
                            return handler
                        
                        # Wrap in sync handler using asyncio
                        def make_sync_handler(tname):
                            def handler(args):
                                try:
                                    loop = asyncio.get_event_loop()
                                except RuntimeError:
                                    loop = asyncio.new_event_loop()
                                    asyncio.set_event_loop(loop)
                                return loop.run_until_complete(manager.call_tool(tname, args))
                            return handler
                        
                        Registry.register(tool_name, schema, make_sync_handler(tool_name))
                else:
                    print(f"Failed to connect MCP server '{name}'")
            except Exception as e:
                print(f"Error connecting MCP server '{name}': {e}")

    def _build_system_prompt(self) -> str:
        """Build system prompt using SystemPromptBuilder."""
        available_tools = set()
        for t in Registry.list_all():
            if "function" in t:
                available_tools.add(t["function"].get("name", ""))
            else:
                available_tools.add(t.get("name", ""))
        return self.prompt_builder.build(
            available_tools=available_tools,
            available_toolsets=set(),
        )

    def _get_tools_schema(self) -> List[Dict]:
        """Get all registered tool schemas (OpenAI tool format)."""
        schemas = []
        for tool_dict in Registry.list_all():
            # Handle both formats: OpenAI {'type': 'function', 'function': {...}} and flat {'name': ...}
            if "function" in tool_dict:
                schemas.append(tool_dict)
            else:
                schemas.append({"type": "function", "function": tool_dict})
        return schemas

    def _setup_system_prompt(self):
        """Initialize conversation with system prompt."""
        self.conversation_history = [
            Message(role="system", content=self.system_prompt)
        ]

    def _update_environment_memory(self) -> None:
        """Detect and update environment information in memory."""
        import platform
        import sys
        import os
        from datetime import datetime
        
        # Detect system information
        os_info = platform.platform()
        python_version = sys.version
        cpu_count = os.cpu_count() or 0
        
        # Detect memory
        try:
            import psutil
            mem = psutil.virtual_memory()
            mem_total_gb = mem.total / (1024**3)
            mem_available_gb = mem.available / (1024**3)
            memory_info = f"总内存: {mem_total_gb:.1f}GB, 可用: {mem_available_gb:.1f}GB"
        except ImportError:
            memory_info = "无法获取（psutil 未安装）"
        
        # Detect hostname
        hostname = platform.node()
        
        # Build content
        content = f"""---
name: system-environment
category: environment
last_updated: {datetime.now().strftime("%Y-%m-%d")}
---
# 系统环境信息

## 主机信息
- 主机名: {hostname}
- 操作系统: {os_info}
- Python 版本: {python_version.split()[0]}

## 硬件资源
- CPU 核心数: {cpu_count}
- 内存: {memory_info}

## 项目路径
- 项目根目录: {Path(__file__).parent.parent.parent}
- 技能目录: skills/
- 记忆目录: memories/

## 已安装工具
- Python 标准库: sys, os, pathlib, json, re, datetime
- 可用工具: terminal, read_file, write_file, search_files

## MCP 服务器
- weather_server: 天气查询
- news_server: 微博热搜查询
- api_server: FastAPI Web 接口
"""
        
        # Write to memory file
        from src.memory.memory_parser import update_memory
        result = update_memory("environment", "system.md", content)
        print(f"Environment memory updated: {result}")

    def reset(self):
        """Reset the agent state and conversation."""
        # Save current session before resetting
        if self.conversation_history:
            self._save_session()
        
        self.state = AgentState.IDLE
        self.conversation_history = [
            Message(role="system", content=self.system_prompt)
        ]
        self.current_session_id = None

    def _save_session(self) -> None:
        """Save current conversation history to disk with compression."""
        if not self.conversation_history or len(self.conversation_history) <= 1:
            return
        
        # Generate session ID if not exists
        if not self.current_session_id:
            self.current_session_id = self.session_manager.generate_session_id()
        
        # Build metadata
        metadata = {
            "message_count": len(self.conversation_history),
            "first_message_at": self.conversation_history[0].content[:100] if self.conversation_history else "",
        }
        
        # Save with compression (both to disk AND to memory if over threshold)
        try:
            from src.memory.session_manager import count_chars
            
            # Check if short-term memory (conversation_history) needs compression
            total_chars = count_chars(self.conversation_history)
            if total_chars > self.session_manager.char_threshold:
                # Compress short-term memory in place
                compressed = self.session_manager.compression_strategy.compress(
                    self.conversation_history, 
                    self.session_manager.char_threshold
                )
                self.conversation_history = compressed
            
            # Save to disk
            self.session_manager.save_session(
                session_id=self.current_session_id,
                messages=self.conversation_history,
                metadata=metadata
            )
        except Exception as e:
            print(f"Failed to save session: {e}")

    def load_session(self, session_id: str) -> bool:
        """Load a session from disk and restore conversation history.
        
        Args:
            session_id: ID of session to load
        
        Returns:
            True if loaded successfully, False otherwise
        """
        messages = self.session_manager.load_session(session_id)
        if messages:
            self.conversation_history = messages
            self.current_session_id = session_id
            return True
        return False

    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all saved sessions."""
        return self.session_manager.list_sessions()

    def new_session(self) -> str:
        """Start a new session, saving the current one first."""
        if self.conversation_history:
            self._save_session()
        
        self.current_session_id = self.session_manager.generate_session_id()
        self.conversation_history = [
            Message(role="system", content=self.system_prompt)
        ]
        return self.current_session_id

    def add_message(self, role: str, content: str, tool_calls: List[Dict] = None) -> None:
        """Add a message to conversation history.
        
        Args:
            role: Message role (user, assistant, system)
            content: Message content
            tool_calls: Internal storage for tool calls (not sent to API)
        """
        msg = Message(role=role, content=content, tool_calls=tool_calls)
        self.conversation_history.append(msg)
        
        # Real-time save: append message to session file immediately
        self._save_session()

    def _execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Execute a tool via Registry and return result."""
        result = Registry.handle_function_call(tool_name, arguments)
        self.state = AgentState.OBSERVING
        return result

    def _call_llm(self, messages: List[Message]) -> Dict[str, Any]:
        """Call LLM with tool schemas and return parsed response."""
        tool_schemas = self._get_tools_schema()

        try:
            # Use OpenAI-compatible tool calling
            response = self.llm.chat(
                messages=[msg.to_dict() for msg in messages],
                tools=tool_schemas if tool_schemas else None,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )
            # Handle v1 response which returns dict with content and tool_calls
            if isinstance(response, dict):
                return {
                    "content": response.get("content", ""),
                    "tool_calls": response.get("tool_calls")
                }
            return {"content": response, "tool_calls": None}
        except TypeError:
            # Provider doesn't support tools parameter, fall back to text
            response = self.llm.chat(
                messages=[msg.to_dict() for msg in messages],
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )
            if isinstance(response, dict):
                return {
                    "content": response.get("content", ""),
                    "tool_calls": response.get("tool_calls")
                }
            return {"content": response, "tool_calls": None}

    def step(self, user_input: str) -> AgentResponse:
        """Execute a single step of the agent."""
        self.add_message("user", user_input)
        self.state = AgentState.THINKING

        steps = []
        tools_used = []

        try:
            # Get LLM response
            llm_response = self._call_llm(self.conversation_history)
            response_text = llm_response.get("content", "")
            tool_calls = llm_response.get("tool_calls")

            self.add_message("assistant", response_text, tool_calls=tool_calls)
            steps.append({
                "type": "llm_response",
                "content": response_text,
                "timestamp": time.time()
            })

            # Try to parse tool call from v1 API response first, then fall back to text parsing
            tool_calls = llm_response.get("tool_calls")

            if tool_calls and len(tool_calls) > 0:
                # Handle v1 API tool_calls format - process ALL tool calls
                for tc in tool_calls:
                    if hasattr(tc, 'function'):
                        tool_name = tc.function.name
                        arguments = json.loads(tc.function.arguments) if isinstance(tc.function.arguments, str) else tc.function.arguments
                        tool_call_id = tc.id if hasattr(tc, 'id') else None
                        tools_used.append(tool_name)

                        if self.config.verbose:
                            print(f"[TOOL] Executing: {tool_name} with args: {arguments}")

                        tool_result = self._execute_tool(tool_name, arguments)

                        steps.append({
                            "type": "tool_execution",
                            "tool": tool_name,
                            "arguments": arguments,
                            "result": str(tool_result)[:500],
                            "timestamp": time.time()
                        })

                        # Add tool result to conversation with proper tool_call_id
                        self.add_message(
                            "user", 
                            f"Tool result: {tool_result}",
                            tool_call_id=tool_call_id,
                            tool_name=tool_name
                        )

                # After executing all tools, get follow-up response
                follow_up = self._call_llm(self.conversation_history)
                follow_up_text = follow_up.get("content", "")
                follow_up_tool_calls = follow_up.get("tool_calls")
                self.add_message("assistant", follow_up_text, tool_calls=follow_up_tool_calls)
                steps.append({
                    "type": "follow_up_response",
                    "content": follow_up_text,
                    "timestamp": time.time()
                })
                response_text = follow_up_text

            elif not tool_calls:
                # No v1 tool_calls, try text parsing for v0 or other providers
                tool_call = self._parse_tool_response(response_text)

                if tool_call:
                    tool_name, arguments = tool_call
                    tools_used.append(tool_name)

                    if self.config.verbose:
                        print(f"[TOOL] Executing: {tool_name} with args: {arguments}")

                    tool_result = self._execute_tool(tool_name, arguments)

                    steps.append({
                        "type": "tool_execution",
                        "tool": tool_name,
                        "arguments": arguments,
                        "result": str(tool_result)[:500],
                        "timestamp": time.time()
                    })

                    # Add tool result to conversation
                    self.add_message("user", f"Tool result: {tool_result}")

                    # Get follow-up response
                    follow_up = self._call_llm(self.conversation_history)
                    follow_up_text = follow_up.get("content", "")
                    follow_up_tool_calls = follow_up.get("tool_calls")
                    self.add_message("assistant", follow_up_text, tool_calls=follow_up_tool_calls)
                    steps.append({
                        "type": "follow_up_response",
                        "content": follow_up_text,
                        "timestamp": time.time()
                    })
                    response_text = follow_up_text

            self.state = AgentState.FINISHED
            return AgentResponse(
                success=True,
                message=response_text,
                state=self.state,
                steps=steps,
                tools_used=tools_used
            )

        except Exception as e:
            self.state = AgentState.ERROR
            return AgentResponse(
                success=False,
                message="",
                state=self.state,
                steps=steps,
                tools_used=tools_used,
                error=str(e)
            )

    def _parse_tool_response(self, text: str) -> Optional[tuple]:
        """Parse tool call from response text.

        Returns:
            Tuple of (tool_name, arguments) or None
        """
        import re

        # Try TOOL:/INPUT: pattern
        tool_match = re.search(r'TOOL:\s*(\w+)', text)
        input_match = re.search(r'INPUT:\s*(\{.*?\})', text, re.DOTALL)

        if tool_match:
            tool_name = tool_match.group(1)
            args = {}
            if input_match:
                try:
                    args = json.loads(input_match.group(1))
                except json.JSONDecodeError:
                    pass
            return tool_name, args
        return None

    def run(self, user_input: str, max_iterations: int = None) -> AgentResponse:
        """Run the agent with given input."""
        max_iters = max_iterations or self.config.max_iterations
        all_steps = []
        all_tools = []
        last_response_content = ""

        current_input = user_input

        for iteration in range(max_iters):
            response = self.step(current_input)
            all_steps.extend(response.steps)
            all_tools.extend(response.tools_used)

            if response.state == AgentState.FINISHED:
                # Check complexity first - if 5+ tools AND is_complex, trigger skill creation
                if len(all_tools) >= 5:
                    from src.self_learning.complexity_detector import detect_complexity, is_complex_task
                    final_response = self._check_and_suggest_skill(
                            response=response,
                            all_steps=all_steps,
                            all_tools=all_tools)
                    self._save_session()
                    return final_response

                # Check if the response suggests more work needs to be done
                if self._has_pending_work(response.message):
                    current_input = response.message
                    continue

                # Detect duplicates: if same response as last iteration, we're looping
                response_content = response.message.strip()
                if last_response_content and response_content == last_response_content:
                    self._save_session()
                    return response
                last_response_content = response_content

                self._save_session()
                return response

            if response.state in (AgentState.FINISHED, AgentState.ERROR):
                self._save_session()
                break

            current_input = response.message

        # Check complexity even on max iterations reached
        if len(all_tools) >= 5:
            response = AgentResponse(
                success=False,
                message="Max iterations reached",
                state=self.state,
                steps=all_steps,
                tools_used=list(set(all_tools)),
                error="Max iterations reached without final response"
            )
            final_response = self._check_and_suggest_skill(
                response=response,
                all_steps=all_steps,
                all_tools=all_tools
            )
            return final_response

        return AgentResponse(
            success=False,
            message="Max iterations reached",
            state=self.state,
            steps=all_steps,
            tools_used=list(set(all_tools)),
            error="Max iterations reached without final response"
        )

    def run_stream(self, user_input: str, max_iterations: int = None,
                   stream_callback=None, tool_callback=None, step_callback=None) -> AgentResponse:
        """Run the agent with streaming output for real-time visibility.

        Args:
            user_input: User's input message
            max_iterations: Max iterations override
            stream_callback: Called with each LLM output chunk (chunk_text)
            tool_callback: Called when a tool is being executed (tool_name, args)
            step_callback: Called when a step completes (step_info)

        Returns:
            Final AgentResponse
        """
        import sys

        max_iters = max_iterations or self.config.max_iterations
        all_steps = []
        all_tools = []
        last_response_content = ""
        min_iterations_before_stop = 3  # Always run at least 3 iterations  # Track for duplicate detection

        current_input = user_input

        def _print_progress(iteration, total_tools, state_label="thinking"):
            """Print iteration progress."""
            bar_len = 20
            filled = int(bar_len * (iteration + 1) / max_iters)
            bar = "=" * filled + "-" * (bar_len - filled)
            print(f"\r[{bar}] iter {iteration + 1}/{max_iters} [{state_label}] tools:{total_tools}", end="", flush=True)

        for iteration in range(max_iters):
            _print_progress(iteration, len(all_tools), "thinking")
            self.state = AgentState.THINKING

            # Execute step with streaming
            step_response = self._step_stream(
                current_input,
                stream_callback=stream_callback,
                tool_callback=tool_callback
            )

            all_steps.extend(step_response.steps)
            all_tools.extend(step_response.tools_used)

            if step_callback:
                step_callback(step_response)

            if step_response.state == AgentState.FINISHED:
                _print_progress(iteration, len(all_tools), "done")
                print()  # newline after progress bar

                # Check if response suggests more work
                if self._has_pending_work(step_response.message):
                    current_input = step_response.message
                    continue

                # Check complexity and skill creation
                if len(all_tools) >= 5:
                    from src.self_learning.complexity_detector import detect_complexity, is_complex_task
                    messages = [msg.to_dict() for msg in self.conversation_history]
                    # signals = detect_complexity(messages)

                    # if is_complex_task(signals):
                    #     final_response = self._check_and_suggest_skill(
                    #         response=step_response,
                    #         all_steps=all_steps,
                    #         all_tools=all_tools
                    #     )
                    final_response = self._check_and_suggest_skill(
                    response=step_response,
                    all_steps=all_steps,
                    all_tools=all_tools)
                
                    return final_response

                # # Check if response suggests more work
                # if self._has_pending_work(step_response.message):
                #     current_input = step_response.message
                #     continue

                # Detect duplicates: if response is same as last iteration, we're looping
                # But only stop early if we've done at least min_iterations
                response_content = step_response.message.strip()
                if iteration >= min_iterations_before_stop - 1 and last_response_content and response_content == last_response_content:
                    # Same response twice in a row - agent is looping, return
                    return step_response
                last_response_content = response_content

                return step_response

            if step_response.state == AgentState.ERROR:
                _print_progress(iteration, len(all_tools), "error")
                print()
                break

            current_input = step_response.message

        # Max iterations reached
        print(f"\n[Max iterations ({max_iters}) reached]")
        if len(all_tools) >= 5:
            response = AgentResponse(
                success=False,
                message="Max iterations reached",
                state=self.state,
                steps=all_steps,
                tools_used=list(set(all_tools)),
                error="Max iterations reached without final response"
            )
            final_response = self._check_and_suggest_skill(
                response=response,
                all_steps=all_steps,
                all_tools=all_tools
            )
            return final_response

        return AgentResponse(
            success=False,
            message="Max iterations reached",
            state=self.state,
            steps=all_steps,
            tools_used=list(set(all_tools)),
            error="Max iterations reached without final response"
        )

    def _step_stream(self, user_input: str, stream_callback=None, tool_callback=None) -> AgentResponse:
        """Execute a single step with streaming support."""
        self.add_message("user", user_input)
        self.state = AgentState.THINKING

        steps = []
        tools_used = []

        try:
            # Get LLM response with streaming
            llm_response = self._call_llm_stream(
                self.conversation_history,
                stream_callback=stream_callback
            )
            response_text = llm_response.get("content", "")
            tool_calls = llm_response.get("tool_calls")

            self.add_message("assistant", response_text, tool_calls=tool_calls)
            steps.append({
                "type": "llm_response",
                "content": response_text,
                "timestamp": time.time()
            })

            tool_calls = llm_response.get("tool_calls")

            if tool_calls and len(tool_calls) > 0:
                # Process all tool calls
                for tc in tool_calls:
                    if hasattr(tc, 'function'):
                        tool_name = tc.function.name
                        arguments = json.loads(tc.function.arguments) if isinstance(tc.function.arguments, str) else tc.function.arguments
                        tools_used.append(tool_name)

                        if tool_callback:
                            tool_callback(tool_name, arguments)
                        elif self.config.verbose:
                            print(f"\n[TOOL] Executing: {tool_name} with args: {arguments}")

                        tool_result = self._execute_tool(tool_name, arguments)

                        steps.append({
                            "type": "tool_execution",
                            "tool": tool_name,
                            "arguments": arguments,
                            "result": str(tool_result)[:500],
                            "timestamp": time.time()
                        })

                        self.add_message("user", f"Tool result: {tool_result}")

                # Get follow-up response with streaming
                if stream_callback:
                    stream_callback("\n")  # newline before follow-up
                follow_up = self._call_llm_stream(
                    self.conversation_history,
                    stream_callback=stream_callback
                )
                follow_up_text = follow_up.get("content", "")
                follow_up_tool_calls = follow_up.get("tool_calls")
                self.add_message("assistant", follow_up_text, tool_calls=follow_up_tool_calls)
                steps.append({
                    "type": "follow_up_response",
                    "content": follow_up_text,
                    "timestamp": time.time()
                })
                response_text = follow_up_text

            elif not tool_calls:
                # Try text parsing
                tool_call = self._parse_tool_response(response_text)
                if tool_call:
                    tool_name, arguments = tool_call
                    tools_used.append(tool_name)

                    if tool_callback:
                        tool_callback(tool_name, arguments)
                    elif self.config.verbose:
                        print(f"\n[TOOL] Executing: {tool_name} with args: {arguments}")

                    tool_result = self._execute_tool(tool_name, arguments)

                    steps.append({
                        "type": "tool_execution",
                        "tool": tool_name,
                        "arguments": arguments,
                        "result": str(tool_result)[:500],
                        "timestamp": time.time()
                    })

                    self.add_message("user", f"Tool result: {tool_result}")

                    # Follow-up response
                    follow_up = self._call_llm_stream(
                        self.conversation_history,
                        stream_callback=stream_callback
                    )
                    follow_up_text = follow_up.get("content", "")
                    follow_up_tool_calls = follow_up.get("tool_calls")
                    self.add_message("assistant", follow_up_text, tool_calls=follow_up_tool_calls)
                    steps.append({
                        "type": "follow_up_response",
                        "content": follow_up_text,
                        "timestamp": time.time()
                    })
                    response_text = follow_up_text

            self.state = AgentState.FINISHED
            return AgentResponse(
                success=True,
                message=response_text,
                state=self.state,
                steps=steps,
                tools_used=tools_used
            )

        except Exception as e:
            self.state = AgentState.ERROR
            return AgentResponse(
                success=False,
                message="",
                state=self.state,
                steps=steps,
                tools_used=tools_used,
                error=str(e)
            )

    def _call_llm_stream(self, messages: List[Message], stream_callback=None) -> Dict[str, Any]:
        """Call LLM with streaming support."""
        tool_schemas = self._get_tools_schema()

        try:
            result = self.llm.chat_stream(
                messages=[msg.to_dict() for msg in messages],
                tools=tool_schemas if tool_schemas else None,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream_callback=stream_callback
            )

            # result is StreamingResponse with content and tool_calls
            if hasattr(result, 'content'):
                return {
                    "content": result.content,
                    "tool_calls": result.tool_calls
                }
            elif isinstance(result, dict):
                return result
            else:
                return {"content": str(result) if result else "", "tool_calls": None}

        except (TypeError, AttributeError) as e:
            # Provider doesn't support streaming, fall back to regular
            return self._call_llm(messages)

    def _has_pending_work(self, message: str) -> bool:
        """Check if response indicates more work needs to be done.

        Returns True only if the response clearly indicates MORE work remains.
        A clean completion message (e.g. '已完成', '分析完毕') returns False.
        """
        if not message:
            return True  # No response means incomplete

        msg = message.strip()

        # Signals of COMPLETION (no more work)
        completion_signals = [
            "分析完成", "整理完成", "任务完成", "已完成",
            "分析完毕", "整理完毕", "完毕", "全部完成",
            "没有其他需要", "不需要再做", "任务已结束",
            "analysis complete", "task complete", "done", "finished",
            "finished", "all done"
        ]
        for sig in completion_signals:
            if sig in msg:
                if "未" in msg or "not " in msg.lower():
                    continue
                return False

        # Incomplete announcement patterns - agent is just starting/announcing
        # These indicate the task is NOT complete
        incomplete_announcements = [
            "让我先", "我来先", "先让我", "我先",
            "让我看看", "我先查一下",
            "让我分析", "让我查看", "让我检查",
            "我来看看", "我来查查", "我来分析",
            "let me check", "let me look", "let me analyze",
            "先了解一下"
        ]
        for sig in incomplete_announcements:
            if sig in msg.lower():
                return True

        # Short responses that just state intent (no real result)
        # are likely incomplete
        if len(msg) < 100:
            # Check if it's a simple intent statement
            intent_words = ["先", "让我", "我来", "我要", "我想", "需要先"]
            if any(w in msg for w in intent_words):
                return True
            # Also consider short responses with no real content as potentially incomplete
            # unless they clearly answer the question
            if len(msg) < 30:
                return True

        # Signals of MORE work needed (strong signals)
        pending_signals = [
            "还需要", "还需要继续", "还有更多",
            "下一步是", "接下来要", "然后需要",
            "还需要进行", "还需要完成",
            "next step is", "now i need to", "then i'll"
        ]
        for sig in pending_signals:
            if sig.lower() in msg.lower():
                return True

        # Multi-sentence responses that are short and don't have pending signals
        # are likely complete summaries
        lines = msg.split('。')
        if len(lines) >= 2:
            # Multiple sentences with no pending signals = likely complete
            return False

        # Check for question-answer pattern - if the response just answers
        # and doesn't suggest more work, it's probably complete
        # (simple Q&A that doesn't require multi-step work)
        if len(msg) < 200:
            # Short response without intent words = likely complete
            intent_patterns = ["先", "让我", "我来", "接下来", "下一步", "然后", "继续"]
            if not any(p in msg for p in intent_patterns):
                return False

        return False

    def _check_and_suggest_skill(
        self,
        response: AgentResponse,
        all_steps: List[Dict[str, Any]],
        all_tools: List[str]
    ) -> AgentResponse:
        """Check complexity and ask user if they want to create a skill.

        If tool_count >= 5, ask user directly whether to save this workflow as a skill.
        User only needs to confirm '是' or '否' - LLM generates the skill content.
        """
        tool_count = len(all_tools)
        COMPLEX_TASK_THRESHOLD = 5

        if tool_count < COMPLEX_TASK_THRESHOLD:
            return response

        # Simple prompt - just ask user if they want to create a skill
        skill_prompt = f"""

---

## 是否要创建技能？

刚才的任务使用了 {tool_count} 个工具调用，完成了复杂工作。
回复 '是' 或 'y' → 自动生成技能
回复 '否' 或 'n' → 跳过
"""

        response.message += skill_prompt
        return response

    def create_skill_from_history(
        self,
        skill_name: str = None,
        category: str = "general"
    ) -> str:
        """Create a skill from conversation history using LLM-generated content.

        Called when user confirms they want to save the workflow.
        LLM generates: name, description, trigger, steps, verification.
        """
        from src.tools.skill_manage_tool import skill_manage_impl
        from src.self_learning.complexity_detector import detect_complexity

        # Extract tool calls and messages directly from conversation_history
        # (don't use to_dict() since tool_calls are filtered out for API compatibility)
        tool_calls = []
        conversation_for_llm = []
        
        for msg in self.conversation_history:
            if msg.role == "system":
                continue
            
            # Extract tool calls from assistant messages
            if msg.role == "assistant" and msg.tool_calls:
                for tc in msg.tool_calls:
                    if hasattr(tc, 'function'):
                        tool_calls.append({
                            "name": tc.function.name,
                            "arguments": tc.function.arguments if isinstance(tc.function.arguments, str) else str(tc.function.arguments)
                        })
            
            # Build conversation for skill generation (include tool results)
            if msg.role in ("user", "assistant") and msg.content:
                conversation_for_llm.append({
                    "role": msg.role,
                    "content": msg.content
                })

        # Build skill generation prompt
        skill_generation_prompt = f"""
我需要你根据以下对话记录，生成一个 SKILL.md 文件的内容。

## 工具调用记录
{json.dumps([tc["name"] for tc in tool_calls], ensure_ascii=False, indent=2)}

## 对话历史
"""
        for msg_dict in conversation_for_llm:
            skill_generation_prompt += f"\n[{msg_dict['role'].upper()}]: {msg_dict['content'][:300]}"

        skill_generation_prompt += """

请生成一个完整的 SKILL.md，内容必须包含：
1. frontmatter: name, description, version, category, platforms
2. 触发条件 (trigger): 何时使用这个技能
3. 标准步骤 (steps): 具体执行流程
4. 验证 (verification): 如何验证结果

只输出 SKILL.md 的内容，不要其他解释。
"""

        # Add prompt to conversation and get LLM to generate
        self.add_message("user", skill_generation_prompt)

        try:
            follow_up = self._call_llm(self.conversation_history)
            follow_up_text = follow_up.get("content", "")

            # Try to extract skill name from the generated content
            if not skill_name:
                import re
                name_match = None
                name_patterns = [
                    r'^name:\s*(.+)$',
                    r'^#\s*(.+)$',
                ]
                for line in follow_up_text.split('\n'):
                    for pattern in name_patterns:
                        m = re.match(pattern, line.strip(), re.MULTILINE)
                        if m:
                            name_match = m.group(1).strip().lower().replace(' ', '-')
                            break
                    if name_match:
                        break
                skill_name = name_match or f"auto-skill-{int(time.time())}"

            # Extract content (remove any extra text before --- or # )
            content_start = follow_up_text.find('---')
            if content_start == -1:
                content_start = follow_up_text.find('# ')
            skill_content = follow_up_text[content_start:] if content_start != -1 else follow_up_text

            # Create the skill
            result = skill_manage_impl({
                "action": "create",
                "name": skill_name,
                "content": skill_content,
                "category": category
            })

            # Clean up the conversation
            self.conversation_history = self.conversation_history[:-2]

            return result

        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})

    def get_conversation_history(self) -> List[Dict[str, str]]:
        """Get conversation history as list of dicts."""
        return [{"role": msg.role, "content": msg.content} for msg in self.conversation_history]


def create_agent(
    config: Dict[str, Any] = None,
    system_prompt: str = None,
) -> Agent:
    """Factory function to create an agent."""
    agent_config = AgentConfig.from_dict(config) if config else AgentConfig()
    return Agent(
        config=agent_config,
        system_prompt=system_prompt,
    )


def main():
    """Main entry point for the agent REPL with streaming output."""
    import yaml
    import sys

    # Load config
    project_root = Path(__file__).parent.parent.parent
    config_path = project_root / "config" / "agent.yaml"

    config_data = {}
    if config_path.exists():
        with open(config_path, "r") as f:
            yaml_data = yaml.safe_load(f)
            if yaml_data:
                config_data = dict(yaml_data.get("agent", {}))
                # Merge execution section (max_iterations, tool_timeout, verbose)
                exec_data = yaml_data.get("execution", {})
                if exec_data:
                    config_data.update(exec_data)
                llm_data = yaml_data.get("llm", {})
                if llm_data:
                    config_data.update(llm_data)
                mcp_servers = yaml_data.get("mcp_servers", [])
                if mcp_servers:
                    config_data["mcp_servers"] = mcp_servers

    # Enable streaming by default
    config_data.setdefault("stream", True)

    # Create agent
    agent = create_agent(config=config_data)

    print(f"Hermes Learning Demo Agent started.")
    print(f"Model: {agent.config.provider}/{agent.config.model}")
    print(f"Streaming: {'ON' if agent.config.stream else 'OFF'}")
    print(f"Type 'quit' or 'exit' to stop.\n")

    # REPL loop
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        print()

        if agent.config.stream:
            # Use streaming mode
            collected_response = []
            total_tools = [0]  # Use list to allow mutation in callback

            def stream_cb(chunk):
                """Accumulate streamed content and print immediately."""
                if chunk:
                    collected_response.append(chunk)
                    print(chunk, end="", flush=True)

            def tool_cb(tool_name, args):
                """Print tool execution immediately."""
                total_tools[0] += 1
                print(f"\n\n🔧 [{total_tools[0]}] Tool: {tool_name}")
                if agent.config.verbose:
                    import json
                    print(f"   Args: {json.dumps(args, ensure_ascii=False)[:200]}")

            response = agent.run_stream(
                user_input,
                stream_callback=stream_cb,
                tool_callback=tool_cb
            )
            print()  # newline after streaming finishes

            # Check if skill creation was suggested (prompt ends with ---
            if response.message and "是否要创建技能" in response.message:
                confirm = input("\n是否创建技能？ (是/否): ").strip().lower()
                if confirm in ("是", "y", "yes", "是"):
                    # Create the skill - LLM will generate content automatically
                    print("\n🔄 正在生成技能...")
                    result = agent.create_skill_from_history(category="general")
                    print(f"\n✅ {result}")
                elif confirm in ("否", "n", "no", "q", "quit"):
                    print("\n⏭️ 跳过技能创建")
                else:
                    print("\n⚠️ 无效输入，跳过技能创建")
        else:
            response = agent.run(user_input)
            print(f"\nAgent: {response.message}")

        if response.steps and agent.config.verbose:
            print(f"\n  Steps: {len(response.steps)}")

        if response.error:
            print(f"  Error: {response.error}")

        print()


if __name__ == "__main__":
    main()
