"""
Skill Security Scanner - Validate skill content before creation.

Checks:
- No destructive commands without confirmation
- No credential exfiltration patterns
- No excessive file permissions
"""

import re
from typing import List, Tuple


DANGEROUS_PATTERNS = [
    (r"rm\s+-rf\s+/", "Recursive root delete"),
    (r"chmod\s+777", "World-writable permissions"),
    (r">\s*/etc/passwd", "Writing to system passwd file"),
    (r"curl.*-H.*Authorization.*>", "Potential credential exfiltration"),
    (r"wget.*--password=", "Password in wget"),
    (r"eval\s+\$", "Dangerous eval of variable"),
    (r"exec\s+>", "Exec with output redirect"),
]


WARNING_PATTERNS = [
    (r"chmod\s+[0-7][0-7][0-7]", "File permission changes"),
    (r"sudo\s+", "Superuser command"),
    (r"apt-get\s+install", "Package installation"),
    (r"pip\s+install", "Python package installation"),
    (r"npm\s+install", "Node package installation"),
]


def scan_skill_content(content: str) -> Tuple[List[str], List[str]]:
    """Scan skill content for security issues."""
    errors = []
    warnings = []

    for pattern, description in DANGEROUS_PATTERNS:
        if re.search(pattern, content):
            errors.append(f"Security error: {description}")

    for pattern, description in WARNING_PATTERNS:
        if re.search(pattern, content):
            warnings.append(f"Warning: {description}")

    return errors, warnings


def validate_skill_safe(content: str) -> Tuple[bool, str]:
    """Validate skill content is safe."""
    errors, warnings = scan_skill_content(content)

    if errors:
        return False, "Skill content failed security scan:\n" + "\n".join(errors)
    if warnings:
        return True, "Skill content passed scan with warnings:\n" + "\n".join(warnings)

    return True, "Skill content passed security scan."
