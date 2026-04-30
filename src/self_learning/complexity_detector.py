"""
Complexity Detector - Heuristics to detect complex tasks worth saving as skills.

This is NOT a hard filter -- it's advisory information surfaced to the LLM
to help it make better self-learning decisions.
"""

from dataclasses import dataclass
from typing import List


@dataclass
class ComplexitySignals:
    """Signals detected in a task/turn."""
    tool_count: int = 0
    tool_diversity: int = 0
    has_error_recovery: bool = False
    has_multi_step_planning: bool = False
    has_search_or_research: bool = False
    file_count: int = 0
    line_count: int = 0


COMPLEXITY_THRESHOLDS = {
    "tool_count": 4,
    "tool_diversity": 3,
    "file_count": 3,
    "line_count": 200,
}


def detect_complexity(messages: List[dict]) -> ComplexitySignals:
    """Analyze recent messages to detect complexity signals."""
    signals = ComplexitySignals()

    tool_calls = []
    for msg in messages:
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            tool_calls.extend(msg["tool_calls"])

    # Count unique tools used
    tool_names = set()
    for tc in tool_calls:
        if isinstance(tc, dict) and "function" in tc:
            tool_names.add(tc["function"].get("name", ""))
        elif isinstance(tc, dict):
            tool_names.add(tc.get("name", ""))

    signals.tool_count = len(tool_calls)
    signals.tool_diversity = len(tool_names)

    # Check for error recovery patterns
    for msg in messages:
        content = str(msg.get("content", "")).lower()
        if any(kw in content for kw in ["error", "exception", "failed", "traceback"]):
            signals.has_error_recovery = True
        if "retry" in content or "attempt" in content:
            signals.has_error_recovery = True

    # Multi-step planning indicators
    planning_keywords = ["first", "then", "next", "finally", "step", "plan", "approach"]
    for msg in messages:
        content = str(msg.get("content", "")).lower()
        if any(kw in content for kw in planning_keywords):
            matches = sum(1 for kw in planning_keywords if kw in content)
            if matches >= 3:
                signals.has_multi_step_planning = True
                break

    # Search/research patterns
    search_keywords = ["search", "find", "lookup", "query", "browse", "research"]
    for msg in messages:
        content = str(msg.get("content", "")).lower()
        if any(kw in content for kw in search_keywords):
            signals.has_search_or_research = True
            break

    # File operations count
    file_ops = [tc for tc in tool_calls
                if any(n in str(tc) for n in ["read_file", "write_file", "terminal"])]
    signals.file_count = len(file_ops)

    return signals


def is_complex_task(signals: ComplexitySignals) -> bool:
    """Determine if a task is complex enough to warrant skill-saving consideration.

    Rule: If tool_count >= 5, the task is considered complex enough.
    """
    # Simple threshold: 5+ tool calls = complex enough to save as skill
    if signals.tool_count >= 5:
        return True

    # Fallback scoring for borderline cases (3-4 tools)
    score = 0

    if signals.tool_diversity >= COMPLEXITY_THRESHOLDS["tool_diversity"]:
        score += 2
    elif signals.tool_diversity >= 2:
        score += 1

    if signals.has_error_recovery:
        score += 1

    if signals.has_multi_step_planning:
        score += 1

    if signals.has_search_or_research:
        score += 1

    if signals.file_count >= COMPLEXITY_THRESHOLDS["file_count"]:
        score += 1

    return score >= 3


def get_complexity_advice(signals: ComplexitySignals) -> str:
    """Get human-readable complexity assessment."""
    if is_complex_task(signals):
        return (
            "This task appears complex (multi-step, multi-tool, or involved error recovery). "
            "Consider saving the approach as a reusable skill."
        )
    return ""
