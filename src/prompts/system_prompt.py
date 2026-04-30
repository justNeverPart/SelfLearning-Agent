"""
System Prompt Builder - Assemble system prompt from components.

Three-layer composition:
1. Base role prompt (always the same)
2. Memory index (user + environment facts, from memory_parser)
3. Skills index (from skill_indexer)
4. Self-learning guidance (from self_learning_guidance)
"""

import sys
from pathlib import Path
from typing import Optional, Set, List

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.memory.memory_parser import get_memory_index
from src.skills.skill_indexer import build_skills_index
from src.self_learning.self_learning_guidance import get_self_learning_guidance

# Base system prompt
BASE_PROMPT = """You are a CLI AI Agent. Try not to use markdown but simple text renderable inside a terminal. File delivery: there is no attachment channel -- the user reads your response directly in their terminal. Do NOT emit MEDIA:/path tags (those are only intercepted on messaging platforms like Telegram, Discord, Slack, etc.; on the CLI they render as literal text). When referring to a file you created or changed, just state its absolute path in plain text; the user can open it from there."""


class SystemPromptBuilder:
    """Build system prompt dynamically from components."""

    def __init__(
        self,
        base_prompt: Optional[str] = None,
        skills_dir: Optional[Path] = None,
        memories_dir: Optional[Path] = None,
    ):
        self.base_prompt = base_prompt or BASE_PROMPT
        self.skills_dir = skills_dir or Path("skills")
        self.memories_dir = memories_dir or Path("memories")

    def build(
        self,
        available_tools: Optional[Set[str]] = None,
        available_toolsets: Optional[Set[str]] = None,
        include_memory: bool = True,
        include_skills: bool = True,
        include_self_learning: bool = True,
        memory_index: Optional[str] = None,
        skills_index: Optional[str] = None,
    ) -> str:
        """Build full system prompt from components."""
        parts = [self.base_prompt]

        # Memory layer
        if include_memory:
            mem_idx = memory_index if memory_index is not None else get_memory_index()
            if mem_idx:
                parts.append("\n\n" + mem_idx)

        # Skills layer
        if include_skills:
            skills_idx = skills_index if skills_index is not None else build_skills_index(
                available_tools=available_tools,
                available_toolsets=available_toolsets,
            )
            if skills_idx:
                parts.append("\n\n" + skills_idx)

        # Self-learning guidance
        if include_self_learning:
            parts.append("\n\n" + get_self_learning_guidance())

        return "\n\n".join(parts)

    def build_skills_only(self, available_toolsets: Optional[Set[str]] = None) -> str:
        """Build skills index only (for refreshing skills prompt)."""
        return build_skills_index(available_toolsets=available_toolsets)
