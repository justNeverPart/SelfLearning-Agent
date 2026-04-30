#!/usr/bin/env python3
"""
SelfLearning Agent - Main Entry Point

Self-learning AI agent with persistent memory, skills, and self-learning capabilities.
Based on Hermes Agent architecture.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.agent.run_agent import main

if __name__ == "__main__":
    main()
