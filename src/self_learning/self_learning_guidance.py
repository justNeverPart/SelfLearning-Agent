"""
Self-Learning Guidance - Inject learning reminders into system prompt.

Architectural principle: No new tools needed. We inject text guidance into
the system prompt that tells the LLM WHEN to suggest saving skills/memories.
Trigger conditions are soft -- described in prose, not hard-coded logic.
"""

from typing import List


# Guidance text injected into system prompt
SELF_LEARNING_GUIDANCE = """
## Self-Learning (automatic)

This agent has self-learning capabilities. After completing tasks, consider:

1. **Skill Worthy?** If the task was complex (5+ steps, multi-tool, non-obvious solution),
   proactively offer to save it as a reusable skill via skill_manage(action='create').

2. **Memory Worthy?** If you discovered a persistent fact about the user or environment
   (preference, convention, installed tool, project structure), save it via memory(action='add').

3. **Correction Learning?** If the user corrected your approach, save that correction
   so you won't repeat the same mistake.

Guidelines:
- Skills = "how to do X" (procedural knowledge)
- Memory = "facts about user/environment" (declarative knowledge)
- Do NOT save task progress, session logs, or transient state
- Prefer skills over memory for repeatable workflows
- Ask user confirmation before saving
"""


def get_self_learning_guidance() -> str:
    """Return the self-learning guidance text."""
    return SELF_LEARNING_GUIDANCE


def build_self_learning_section(
    complex_task_count: int = 0,
    skill_suggestions: List[str] = None,
    memory_suggestions: List[str] = None,
) -> str:
    """Build a dynamic self-learning section based on session activity."""
    if complex_task_count == 0 and not skill_suggestions and not memory_suggestions:
        return ""

    lines = ["\n## Session Self-Learning Summary\n"]

    if complex_task_count > 0:
        lines.append(f"- {complex_task_count} complex task(s) completed this session.")

    if skill_suggestions:
        lines.append("\nConsider saving as skills:")
        for s in skill_suggestions:
            lines.append(f"  - skill_manage(action='create', name='{s}', ...)")
        lines.append("")

    if memory_suggestions:
        lines.append("\nConsider saving to memory:")
        for m in memory_suggestions:
            lines.append(f"  - memory(action='add', target='memory', content='{m}')")
        lines.append("")

    return "\n".join(lines)
