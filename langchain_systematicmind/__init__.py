"""
langchain-systematicmind
========================
LangChain tools for SystematicMind Signal Intelligence.

Quick start:
    pip install langchain-systematicmind

    export SYSTEMATICMIND_API_KEY="sk_live_..."

    from langchain_systematicmind import SYSTEMATICMIND_TOOLS
"""

from langchain_systematicmind.tools import (
    SYSTEMATICMIND_TOOLS,
    SYSTEMATICMIND_X402_TOOLS,
    SystematicMindRegimeCheckTool,
    SystematicMindHistoryTool,
    SystematicMindMacroTool,
    SystematicMindSignalsTool,
)

__version__ = "0.2.0"
__all__ = [
    "SYSTEMATICMIND_TOOLS",
    "SYSTEMATICMIND_X402_TOOLS",
    "SystematicMindRegimeCheckTool",
    "SystematicMindSignalsTool",
    "SystematicMindMacroTool",
    "SystematicMindHistoryTool",
]
