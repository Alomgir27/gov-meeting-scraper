"""
Government Meeting Scraper Agent Package

A LangGraph-based autonomous agent for extracting meeting data
from government websites.

Usage:
    from agent import GovMeetingAgent, create_agent
    
    # Create and run agent
    agent = create_agent()
    result = agent.run("https://example.gov/meetings")
    
    # Or use tools directly
    from agent.tools import browser_navigate, browser_evaluate
"""

from .agent import GovMeetingAgent, create_agent, main
from .config import settings, Settings
from .tools import ALL_TOOLS

# Version
__version__ = "2.0.0"

# Main exports
__all__ = [
    # Agent
    "GovMeetingAgent",
    "create_agent",
    "main",
    
    # Config
    "settings",
    "Settings",
    
    # Tools
    "ALL_TOOLS",
]
