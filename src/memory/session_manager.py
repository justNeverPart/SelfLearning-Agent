"""
Session Manager - Persistent conversation history with compression strategies.

Saves conversation_history to memories/sessions/ with compression based on character count.
Supports real-time saving after each message.
"""

import json
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.llm.client import Message

SESSIONS_DIR = Path("memories/sessions")
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def count_chars(messages: List[Message]) -> int:
    """Count total characters in all messages."""
    return sum(len(msg.content or "") for msg in messages)


class CompressionStrategy:
    """Base class for session compression strategies."""
    
    def compress(self, messages: List[Message], threshold: int) -> List[Message]:
        """Compress messages if character count exceeds threshold."""
        raise NotImplementedError


class RemoveToolResults(CompressionStrategy):
    """Remove detailed tool results, keeping only tool names."""
    
    def compress(self, messages: List[Message], threshold: int) -> List[Message]:
        total_chars = count_chars(messages)
        if total_chars <= threshold:
            return messages
        
        compressed = []
        for msg in messages:
            content = msg.content or ""
            
            # Check if this is a tool result message
            if content.startswith("Tool result:"):
                # Truncate long results
                if len(content) > 300:
                    content = content[:300] + f"\n... [truncated, original: {len(content)} chars]"
            
            compressed.append(Message(
                role=msg.role,
                content=content,
                tool_calls=msg.tool_calls
            ))
        
        return compressed


class SummarizeOldMessages(CompressionStrategy):
    """Compress old messages by summarizing turns and truncating content."""
    
    def compress(self, messages: List[Message], threshold: int) -> List[Message]:
        total_chars = count_chars(messages)
        if total_chars <= threshold:
            return messages
        
        # Keep system prompt, truncate it if needed
        compressed = []
        system_msg = messages[0]
        system_content = system_msg.content or ""
        
        # Reserve space for system: use 40% of threshold for system content
        system_budget = int(threshold * 0.4)
        if len(system_content) > system_budget:
            system_content = system_content[:system_budget] + f"\n...[truncated from {len(system_content)} chars]"
        
        compressed.append(Message(role="system", content=system_content))
        
        # Remaining budget for other messages
        remaining_budget = threshold - count_chars(compressed)
        
        # Identify turns (user + assistant pairs)
        turns = []
        current_turn = []
        
        for msg in messages[1:]:
            if msg.role == "user" and not msg.content.startswith("Tool result:"):
                if current_turn:
                    turns.append(current_turn)
                current_turn = [msg]
            else:
                current_turn.append(msg)
        
        if current_turn:
            turns.append(current_turn)
        
        # Keep first 1 turn and last 1 turn, summarize the rest
        if len(turns) <= 2:
            for turn in turns:
                for msg in turn:
                    msg_content = msg.content or ""
                    if len(msg_content) > remaining_budget:
                        # Truncate to fit budget
                        msg_content = msg_content[:remaining_budget] + f"\n...[truncated]"
                    compressed.append(Message(role=msg.role, content=msg_content))
                    remaining_budget -= len(msg_content)
                    if remaining_budget <= 0:
                        break
                if remaining_budget <= 0:
                    break
        else:
            # First 1 turn
            for turn in turns[:1]:
                for msg in turn:
                    msg_content = msg.content or ""
                    if len(msg_content) > remaining_budget:
                        msg_content = msg_content[:remaining_budget] + f"\n...[truncated]"
                    compressed.append(Message(role=msg.role, content=msg_content))
                    remaining_budget -= len(msg_content)
                    if remaining_budget <= 0:
                        break
                if remaining_budget <= 0:
                    break
            
            # Summarize middle turns
            if remaining_budget > 0:
                middle_turns = turns[1:-1]
                summary_content = self._summarize_turns(middle_turns)
                if len(summary_content) > remaining_budget:
                    summary_content = summary_content[:remaining_budget] + "...[truncated]"
                compressed.append(Message(role="system", content=f"[Previous {len(middle_turns)} turns summarized]: {summary_content}"))
            
            # Last 1 turn
            if remaining_budget > 0:
                for turn in turns[-1:]:
                    for msg in turn:
                        msg_content = msg.content or ""
                        if len(msg_content) > remaining_budget:
                            msg_content = msg_content[:remaining_budget] + f"\n...[truncated]"
                        compressed.append(Message(role=msg.role, content=msg_content))
                        remaining_budget -= len(msg_content)
                        if remaining_budget <= 0:
                            break
        
        return compressed
    
    def _summarize_turns(self, turns: List[List[Message]]) -> str:
        """Summarize multiple turns into a brief description."""
        topics = []
        for turn in turns:
            for msg in turn:
                if msg.role == "user" and len(msg.content) > 50:
                    topic = msg.content[:50].replace("\n", " ")
                    topics.append(topic)
        
        if not topics:
            return "Multiple tool-use exchanges"
        
        return f"{len(turns)} turns covering: {'; '.join(topics[:3])}"


class HybridStrategy(CompressionStrategy):
    """Combine multiple strategies: summarize old + prune tool results."""
    
    def __init__(self):
        self.summarize = SummarizeOldMessages()
        self.prune_tools = RemoveToolResults()
    
    def compress(self, messages: List[Message], threshold: int) -> List[Message]:
        total_chars = count_chars(messages)
        if total_chars <= threshold:
            return messages
        
        compressed = messages
        max_iterations = 5  # Safety limit
        
        for _ in range(max_iterations):
            # First, prune tool results
            pruned = self.prune_tools.compress(compressed, threshold)
            
            # Check if still above threshold after pruning
            if count_chars(pruned) > threshold:
                # Then summarize
                compressed = self.summarize.compress(pruned, threshold)
            else:
                compressed = pruned
            
            # Check if now under threshold
            if count_chars(compressed) <= threshold:
                break
        
        return compressed


class SessionManager:
    """Manage session persistence with compression.
    
    Real-time saving: saves after each message addition.
    Compression triggers when total character count exceeds threshold.
    """
    
    def __init__(self, sessions_dir: Path = SESSIONS_DIR, char_threshold: int = 10000):
        """
        Args:
            sessions_dir: Directory to store session files
            char_threshold: Character count threshold to trigger compression (default 10000)
        """
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.char_threshold = char_threshold
        self.compression_strategy = HybridStrategy()
    
    def save_session(
        self,
        session_id: str,
        messages: List[Message],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Save session to disk with compression.
        
        Args:
            session_id: Unique session identifier
            messages: Conversation history
            metadata: Optional metadata (user info, session title, etc.)
        
        Returns:
            Path to saved session file
        """
        total_chars = count_chars(messages)
        
        # Apply compression only if above threshold
        if total_chars > self.char_threshold:
            compressed = self.compression_strategy.compress(messages, self.char_threshold)
        else:
            compressed = messages
        
        # Build session data
        session_data = {
            "session_id": session_id,
            "saved_at": datetime.now().isoformat(),
            "char_count": total_chars,
            "compressed_char_count": count_chars(compressed),
            "char_threshold": self.char_threshold,
            "was_compressed": total_chars > self.char_threshold,
            "metadata": metadata or {},
            "messages": [self._message_to_dict(msg) for msg in compressed]
        }
        
        # Save as JSON (readable format)
        session_file = self.sessions_dir / f"{session_id}.json"
        
        with open(session_file, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)
        
        return str(session_file)
    
    def append_message(
        self,
        session_id: str,
        message: Message,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Append a single message to session file (real-time saving).
        
        Args:
            session_id: Session identifier
            message: Message to append
            metadata: Optional metadata to update
        
        Returns:
            Path to saved session file
        """
        session_file = self.sessions_dir / f"{session_id}.json"
        
        # Load existing or create new
        if session_file.exists():
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session_data = json.load(f)
                messages = [self._dict_to_message(msg_dict) for msg_dict in session_data.get("messages", [])]
            except Exception:
                messages = []
        else:
            messages = []
        
        # Append new message
        messages.append(message)
        
        # Save with compression check
        return self.save_session(session_id, messages, metadata)
    
    def load_session(self, session_id: str) -> Optional[List[Message]]:
        """Load session from disk.
        
        Args:
            session_id: Session identifier
        
        Returns:
            List of Messages or None if not found
        """
        session_file = self.sessions_dir / f"{session_id}.json"
        
        if not session_file.exists():
            return None
        
        try:
            with open(session_file, 'r', encoding='utf-8') as f:
                session_data = json.load(f)
            
            messages = [self._dict_to_message(msg_dict) for msg_dict in session_data.get("messages", [])]
            return messages
        
        except Exception as e:
            print(f"Error loading session {session_id}: {e}")
            return None
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all saved sessions with metadata."""
        sessions = []
        
        for session_file in self.sessions_dir.glob("*.json"):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                sessions.append({
                    "session_id": data.get("session_id", session_file.stem),
                    "saved_at": data.get("saved_at", "unknown"),
                    "char_count": data.get("char_count", 0),
                    "compressed_char_count": data.get("compressed_char_count", 0),
                    "was_compressed": data.get("was_compressed", False),
                    "metadata": data.get("metadata", {})
                })
            except Exception:
                continue
        
        return sorted(sessions, key=lambda x: x.get("saved_at", ""), reverse=True)
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session file."""
        session_file = self.sessions_dir / f"{session_id}.json"
        if session_file.exists():
            session_file.unlink()
            return True
        return False
    
    def generate_session_id(self, seed: Optional[str] = None) -> str:
        """Generate a unique session ID based on timestamp + hash."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if seed:
            hash_suffix = hashlib.md5(seed.encode()).hexdigest()[:6]
        else:
            hash_suffix = hashlib.md5(timestamp.encode()).hexdigest()[:6]
        
        return f"session_{timestamp}_{hash_suffix}"
    
    def _message_to_dict(self, msg: Message) -> Dict[str, Any]:
        """Convert Message to dict for JSON serialization."""
        result = {
            "role": msg.role,
            "content": msg.content or ""
        }
        if msg.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                }
                for tc in msg.tool_calls
            ]
        return result
    
    def _dict_to_message(self, d: Dict[str, Any]) -> Message:
        """Convert dict back to Message."""
        tool_calls = None
        if "tool_calls" in d:
            tool_calls = []
            for tc in d["tool_calls"]:
                tool_calls.append(Message.ToolCall(
                    id=tc.get("id", ""),
                    type=tc.get("type", "function"),
                    function=Message.ToolCall.Function(
                        name=tc.get("function", {}).get("name", ""),
                        arguments=tc.get("function", {}).get("arguments", "{}")
                    )
                ))
        
        return Message(
            role=d.get("role", "user"),
            content=d.get("content", ""),
            tool_calls=tool_calls
        )


def save_session(session_id: str, messages: List[Message], metadata: Optional[Dict[str, Any]] = None) -> str:
    """Convenience function to save a session."""
    manager = SessionManager()
    return manager.save_session(session_id, messages, metadata)


def load_session(session_id: str) -> Optional[List[Message]]:
    """Convenience function to load a session."""
    manager = SessionManager()
    return manager.load_session(session_id)