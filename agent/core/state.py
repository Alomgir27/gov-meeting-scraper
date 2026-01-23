"""
Agent State Management - Type-safe state for LangGraph workflows.
"""
from typing import TypedDict, Annotated, Sequence, Optional, Any, List, Dict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import operator


class StageStatus(str, Enum):
    """Workflow stage status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ToolCall:
    """Represents a tool call made by the agent."""
    name: str
    arguments: Dict[str, Any]
    result: Optional[Any] = None
    timestamp: datetime = field(default_factory=datetime.now)
    success: bool = True
    error: Optional[str] = None


@dataclass
class Message:
    """Chat message with role and content."""
    role: str  # "system", "user", "assistant", "tool"
    content: str
    tool_calls: List[ToolCall] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class NavigationState:
    """Browser navigation state tracking."""
    current_url: str = ""
    page_title: str = ""
    page_loaded: bool = False
    last_navigation: Optional[datetime] = None
    discovered_selectors: Dict[str, str] = field(default_factory=dict)
    failed_selectors: List[str] = field(default_factory=list)


@dataclass 
class ExtractionState:
    """Extraction progress tracking."""
    items_found: int = 0
    items_extracted: int = 0
    selectors_used: Dict[str, str] = field(default_factory=dict)
    extraction_script: Optional[str] = None
    last_extraction: Optional[datetime] = None


class AgentState(TypedDict):
    """
    LangGraph-compatible agent state.
    
    Uses TypedDict for compatibility with LangGraph's state management.
    The Annotated[..., operator.add] pattern allows message accumulation.
    """
    # Core conversation state
    messages: Annotated[Sequence[Any], operator.add]
    
    # Task information
    task_url: str
    domain_folder: str
    
    # Date range filters
    start_date: Optional[str]  # YYYY-MM-DD format
    end_date: Optional[str]    # YYYY-MM-DD format
    
    # Workflow stage tracking
    current_stage: str
    stage_history: Annotated[List[str], operator.add]
    
    # Navigation context
    navigation: Dict[str, Any]
    
    # Extraction results
    extraction: Dict[str, Any]
    extracted_data: List[Dict[str, Any]]
    
    # Session metadata
    session_id: str
    started_at: str
    iteration_count: int
    
    # Error tracking
    errors: Annotated[List[str], operator.add]
    last_error: Optional[str]
    
    # Completion status
    is_complete: bool
    exit_reason: Optional[str]


def create_initial_state(
    url: str, 
    session_id: str = None,
    start_date: str = None,
    end_date: str = None,
) -> AgentState:
    """Create initial agent state for a scraping task.
    
    Args:
        url: Target URL to scrape
        session_id: Optional session identifier
        start_date: Filter start date (YYYY-MM-DD) - only extract items on or after this date
        end_date: Filter end date (YYYY-MM-DD) - only extract items on or before this date
    """
    from uuid import uuid4
    from src.utils.helpers import get_domain_folder_name
    
    return AgentState(
        messages=[],
        task_url=url,
        domain_folder=get_domain_folder_name(url),
        start_date=start_date,
        end_date=end_date,
        current_stage="init",
        stage_history=[],
        navigation={
            "current_url": "",
            "page_title": "",
            "page_loaded": False,
            "last_navigation": None,
            "discovered_selectors": {},
            "failed_selectors": [],
        },
        extraction={
            "items_found": 0,
            "items_extracted": 0,
            "selectors_used": {},
            "extraction_script": None,
            "last_extraction": None,
        },
        extracted_data=[],
        session_id=session_id or str(uuid4()),
        started_at=datetime.now().isoformat(),
        iteration_count=0,
        errors=[],
        last_error=None,
        is_complete=False,
        exit_reason=None,
    )


def update_stage(state: AgentState, new_stage: str) -> Dict[str, Any]:
    """Create state update for stage transition."""
    return {
        "current_stage": new_stage,
        "stage_history": [new_stage],
    }


def record_error(state: AgentState, error: str) -> Dict[str, Any]:
    """Create state update for recording an error."""
    return {
        "errors": [error],
        "last_error": error,
    }


def mark_complete(state: AgentState, reason: str = "success") -> Dict[str, Any]:
    """Create state update for marking task complete."""
    return {
        "is_complete": True,
        "exit_reason": reason,
    }
