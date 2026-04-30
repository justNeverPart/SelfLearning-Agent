"""LLM Client for interacting with language models."""

import os
import openai as _openai_pkg
from packaging import version

_openai_version = getattr(_openai_pkg, "VERSION", "0.0.0")
_IS_V1 = version.parse(_openai_version) >= version.parse("1.0.0")
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from abc import ABC, abstractmethod


@dataclass
class Message:
    """Represents a chat message."""
    role: str  # "system", "user", "assistant"
    content: str
    name: Optional[str] = None
    # Internal storage for tool calls (not sent to API, used for skill generation)
    tool_calls: Optional[List[Dict]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary format for API.
        
        Note: tool_calls are NOT included to maintain MiniMax API compatibility.
        Use conversation_history directly to access tool_calls for skill generation.
        """
        result = {"role": self.role, "content": self.content}
        if self.name:
            result["name"] = self.name
        return result


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    def chat(self, messages: List[Message], **kwargs) -> str:
        """Send a chat request and return the response text."""
        pass

    @abstractmethod
    def chat_with_json(self, messages: List[Message], **kwargs) -> Dict[str, Any]:
        """Send a chat request and return a parsed JSON response."""
        pass


class LLMClient(BaseLLMClient):
    """Client for interacting with LLM APIs.
    
    Supports multiple providers: OpenAI, Anthropic, Ollama, etc.
    """

    PROVIDER_OPENAI = "openai"
    PROVIDER_ANTHROPIC = "anthropic"
    PROVIDER_OLLAMA = "ollama"
    PROVIDER_LOCAL = "local"
    PROVIDER_MINIMAX = "minimax"

    def __init__(
        self,
        provider: str = None,
        model: str = None,
        api_key: str = None,
        base_url: str = None,
        **kwargs
    ):
        """Initialize the LLM client.
        
        Args:
            provider: LLM provider name (openai, anthropic, ollama, local)
            model: Model name to use
            api_key: API key for authentication
            base_url: Base URL for the API endpoint
            **kwargs: Additional provider-specific options
        """
        self.provider = provider or os.environ.get("LLM_PROVIDER", self.PROVIDER_OPENAI)
        self.model = model or os.environ.get("LLM_MODEL", "gpt-4")
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "")
        self.base_url = base_url or os.environ.get("LLM_BASE_URL", "")
        # self.api_key = api_key or os.environ.get("ANTHROPIC_AUTH_TOKEN=", "")
        # self.base_url = base_url or os.environ.get("ANTHROPIC_BASE_URL=", "")
        self.extra_kwargs = kwargs

        self._client = self._initialize_client()

    def _initialize_client(self):
        """Return (api_style, client_or_config) based on openai version and provider."""
        if self.provider == self.PROVIDER_OPENAI:
            if _IS_V1:
                try:
                    from openai import OpenAI
                    return ("v1", OpenAI(api_key=self.api_key, base_url=self.base_url or None))
                except ImportError:
                    raise ImportError("openai>=1.0.0 package is required for OpenAI provider")
            else:
                # v0: set module-level config
                _openai_pkg.api_key = self.api_key
                if self.base_url:
                    _openai_pkg.api_base = self.base_url
                return ("v0", None)

        elif self.provider == self.PROVIDER_ANTHROPIC:
            try:
                from anthropic import Anthropic
                return ("anthropic", Anthropic(api_key=self.api_key))
            except ImportError:
                raise ImportError("anthropic package is required for Anthropic provider")

        elif self.provider == self.PROVIDER_OLLAMA:
            if _IS_V1:
                try:
                    from openai import OpenAI
                    return ("v1", OpenAI(
                        base_url=self.base_url or "http://localhost:11434/v1",
                        api_key="ollama"
                    ))
                except ImportError:
                    raise ImportError("openai>=1.0.0 package is required for Ollama provider")
            else:
                _openai_pkg.api_base = self.base_url or "http://localhost:11434/v1"
                _openai_pkg.api_key = "ollama"
                return ("v0", None)

        elif self.provider == self.PROVIDER_LOCAL:
            if _IS_V1:
                try:
                    from openai import OpenAI
                    return ("v1", OpenAI(
                        base_url=self.base_url or "http://localhost:8000/v1",
                        api_key="local"
                    ))
                except ImportError:
                    raise ImportError("openai>=1.0.0 package is required for local provider")
            else:
                _openai_pkg.api_base = self.base_url or "http://localhost:8000/v1"
                _openai_pkg.api_key = "local"
                return ("v0", None)

        elif self.provider == self.PROVIDER_MINIMAX:
            if _IS_V1:
                try:
                    from openai import OpenAI
                    return ("v1", OpenAI(
                        base_url=self.base_url or "https://api.minimax.chat/v1",
                        api_key=self.api_key
                    ))
                except ImportError:
                    raise ImportError("openai>=1.0.0 package is required for MiniMax provider")
            else:
                _openai_pkg.api_key = self.api_key
                _openai_pkg.api_base = self.base_url or "https://api.minimax.chat/v1"
                return ("v0", None)

        else:
            raise ValueError(f"Unknown provider: {self.provider}")

    def _msg_to_dict(self, msg) -> Dict[str, Any]:
        """Convert a message to dict, handling both dict and Message inputs."""
        if isinstance(msg, dict):
            return msg
        return msg.to_dict()

    def chat(self, messages: List[Message], **kwargs) -> str:
        """Send a chat request and return the response text.

        Args:
            messages: List of Message objects representing the conversation
            **kwargs: Additional parameters (temperature, max_tokens, etc.)

        Returns:
            The assistant's response text
        """
        # Unpack api_style and client
        api_style, client = self._client

        if api_style == "anthropic":
            system_msg = ""
            formatted_messages = []
            for msg in messages:
                msg_dict = self._msg_to_dict(msg)
                if msg_dict.get("role") == "system":
                    system_msg = msg_dict.get("content", "")
                else:
                    formatted_messages.append(msg_dict)

            response = client.messages.create(
                model=self.model,
                messages=formatted_messages,
                system=system_msg,
                **{k: v for k, v in kwargs.items() if k not in ["n"]}
            )
            return response.content[0].text

        elif api_style == "v1":
            # OpenAI v1+ SDK
            response = client.chat.completions.create(
                model=self.model,
                messages=[self._msg_to_dict(msg) for msg in messages],
                **kwargs
            )
            message = response.choices[0].message
            # Return both content and tool_calls for agent to process
            return {
                "content": message.content,
                "tool_calls": message.tool_calls
            }

        else:
            # v0: use openai.ChatCompletion
            import openai
            # Strip unsupported kwargs for v0
            v0_kwargs = {k: v for k, v in kwargs.items()
                         if k not in ("tools", "tool_choice", "stream")}
            response = _openai_pkg.ChatCompletion.create(
                model=self.model,
                messages=[self._msg_to_dict(msg) for msg in messages],
                **v0_kwargs
            )
            return response.choices[0].message.content

    def chat_stream(self, messages: List[Message], stream_callback=None, **kwargs):
        """Send a chat request with streaming.

        Args:
            messages: List of Message objects
            stream_callback: Called with each text chunk
            **kwargs: Additional parameters

        Returns:
            StreamingResponse object with accumulated content and tool_calls
        """
        api_style, client = self._client

        if api_style == "anthropic":
            system_msg = ""
            formatted_messages = []
            for msg in messages:
                msg_dict = self._msg_to_dict(msg)
                if msg_dict.get("role") == "system":
                    system_msg = msg_dict.get("content", "")
                else:
                    formatted_messages.append(msg_dict)

            accumulated = ""
            with client.messages.stream(
                model=self.model,
                messages=formatted_messages,
                system=system_msg,
                **{k: v for k, v in kwargs.items() if k not in ["n"]}
            ) as stream:
                for text_chunk in stream.text_stream:
                    accumulated += text_chunk
                    if stream_callback:
                        stream_callback(text_chunk)

            final = stream.get_final_message()
            return StreamingResponse(
                content=final.content[0].text if final.content else accumulated,
                tool_calls=None
            )

        elif api_style == "v1":
            response = client.chat.completions.create(
                model=self.model,
                messages=[self._msg_to_dict(msg) for msg in messages],
                stream=True,
                **kwargs
            )

            accumulated_content = ""
            tool_calls = []
            current_tool_call = None

            for chunk in response:
                delta = chunk.choices[0].delta

                if delta.content:
                    accumulated_content += delta.content
                    if stream_callback:
                        stream_callback(delta.content)

                if delta.tool_calls:
                    for tool_chunk in delta.tool_calls:
                        if current_tool_call is None or current_tool_call.get("index") != tool_chunk.index:
                            if current_tool_call is not None:
                                tool_calls.append(current_tool_call)
                            current_tool_call = {
                                "index": tool_chunk.index,
                                "id": tool_chunk.id,
                                "type": tool_chunk.type,
                                "function": {
                                    "name": "",
                                    "arguments": ""
                                }
                            }
                        if tool_chunk.function.name:
                            current_tool_call["function"]["name"] += tool_chunk.function.name
                        if tool_chunk.function.arguments:
                            current_tool_call["function"]["arguments"] += tool_chunk.function.arguments

            if current_tool_call is not None:
                tool_calls.append(current_tool_call)

            # Convert to tool call objects
            openai_tool_calls = None
            if tool_calls:
                openai_tool_calls = []
                for tc in tool_calls:
                    class ToolCall:
                        def __init__(self, tc_dict):
                            self.id = tc_dict.get("id", "")
                            self.type = tc_dict.get("type", "function")
                            self.function = type('obj', (object,), {
                                "name": tc_dict["function"]["name"],
                                "arguments": tc_dict["function"]["arguments"]
                            })()
                    openai_tool_calls.append(ToolCall(tc))

            return StreamingResponse(
                content=accumulated_content,
                tool_calls=openai_tool_calls
            )

        else:
            # v0 fallback
            result = self.chat(messages, **kwargs)
            if stream_callback:
                stream_callback(result.get("content", result) if isinstance(result, dict) else result)
            content = result.get("content", result) if isinstance(result, dict) else result
            return StreamingResponse(content=content, tool_calls=None)


    def chat_with_json(self, messages: List[Message], **kwargs) -> Dict[str, Any]:
        """Send a chat request and parse the response as JSON.

        Args:
            messages: List of Message objects representing the conversation
            **kwargs: Additional parameters

        Returns:
            Parsed JSON response as a dictionary
        """
        import json
        import re

        response_text = self.chat(messages, **kwargs)

        # Try to extract JSON from the response
        json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())

        # Try parsing the whole response as JSON
        return json.loads(response_text)

    @property
    def is_available(self) -> bool:
        """Check if the LLM client is properly configured and available."""
        try:
            api_style, _ = self._client
            if api_style == "anthropic":
                return bool(self.api_key)
            elif api_style == "v1":
                if self.provider in (self.PROVIDER_OLLAMA, self.PROVIDER_LOCAL):
                    return True
                return bool(self.api_key)
            else:
                # v0
                if self.provider in (self.PROVIDER_OLLAMA, self.PROVIDER_LOCAL):
                    return True
                return bool(self.api_key)
        except Exception:
            return False


class StreamingResponse:
    """Container for streaming response results."""
    def __init__(self, content: str, tool_calls):
        self.content = content
        self.tool_calls = tool_calls


def create_llm_client(
    provider: str = None,
    model: str = None,
    **kwargs
) -> LLMClient:
    """Factory function to create an LLM client."""
    return LLMClient(provider=provider, model=model, **kwargs)