"""
Agent Tools Module - LangChain-compatible tools for the agent.
"""
from .browser import (
    browser_navigate,
    browser_action,
    browser_evaluate,
    browser_screenshot,
    get_session_manager,
)
from .files import (
    file_read,
    file_write,
    file_delete,
    file_search,
)
from .database import (
    query_database,
    query_rag,
)
from .utils import (
    wait,
    shell_execute,
    finish_task,
    run_extractor_watched,
    check_extractor_status,
    stop_extractor,
)

# All available tools for the agent
ALL_TOOLS = [
    # Browser tools - primary extraction interface
    browser_navigate,
    browser_action,
    browser_evaluate,
    browser_screenshot,
    
    # File tools
    file_read,
    file_write,
    file_delete,
    
    # Database tools
    query_database,
    query_rag,
    
    # Utility tools
    wait,
    shell_execute,
    finish_task,
    
    # Extractor monitoring tools
    run_extractor_watched,
    check_extractor_status,
    stop_extractor,
]

__all__ = [
    # Browser
    "browser_navigate",
    "browser_action", 
    "browser_evaluate",
    "browser_screenshot",
    "get_session_manager",
    
    # Files
    "file_read",
    "file_write",
    "file_delete",
    "file_search",
    
    # Database
    "query_database",
    "query_rag",
    
    # Utils
    "wait",
    "shell_execute",
    "finish_task",
    
    # Extractor monitoring
    "run_extractor_watched",
    "check_extractor_status",
    "stop_extractor",
    
    # Collections
    "ALL_TOOLS",
]
