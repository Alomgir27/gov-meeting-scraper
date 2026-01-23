"""
Meeting Schema - Data models for extracted meeting information.
"""
from typing import Optional, List, Dict, Any
from datetime import date, datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl, field_validator


class MeetingType(str, Enum):
    """Types of meeting content."""
    MEETING = "MEETING"
    AGENDA = "AGENDA"
    MINUTES = "MINUTES"
    AGENDA_PACKET = "AGENDA_PACKET"
    MINUTES_PACKET = "MINUTES_PACKET"
    SUPPORTING_DOCUMENT = "SUPPORTING_DOCUMENT"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    OTHER = "OTHER"


class Meeting(BaseModel):
    """
    Extracted meeting data model.
    
    Represents a single meeting document or resource extracted from
    a government website.
    """
    # Core identifiers
    id: str = Field(default_factory=lambda: str(uuid4()), description="Unique identifier")
    group_id: Optional[UUID] = Field(default=None, description="Shared ID for related items")
    
    # Content fields
    title: Optional[str] = Field(default=None, description="Meeting title")
    meeting_title: Optional[str] = Field(default=None, description="Alternative: Meeting title")
    meeting_type: MeetingType = Field(default=MeetingType.OTHER, description="Type of content")
    
    # Date handling
    meeting_date: Optional[date] = Field(default=None, description="Meeting date")
    date_raw: Optional[str] = Field(default=None, description="Original date string")
    
    # URLs
    source_url: str = Field(..., description="Page URL where item was found")
    document_url: Optional[str] = Field(default=None, description="Direct document URL")
    
    # Metadata
    description: Optional[str] = Field(default=None, description="Additional description")
    board_name: Optional[str] = Field(default=None, description="Board or committee name")
    
    # Extraction metadata
    extracted_at: datetime = Field(default_factory=datetime.now)
    selector_used: Optional[str] = Field(default=None, description="CSS selector used")
    
    @property
    def display_title(self) -> str:
        """Get the title from either title or meeting_title field."""
        return self.title or self.meeting_title or "Untitled"
    
    @field_validator("meeting_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        """Parse various date formats."""
        if v is None:
            return None
        if isinstance(v, date):
            return v
        if isinstance(v, str):
            # Try common formats
            from dateutil import parser
            try:
                return parser.parse(v).date()
            except:
                return None
        return None
    
    @field_validator("meeting_type", mode="before")
    @classmethod
    def normalize_type(cls, v):
        """Normalize meeting type strings."""
        if isinstance(v, MeetingType):
            return v
        if isinstance(v, str):
            v_upper = v.upper().replace(" ", "_").replace("-", "_")
            try:
                return MeetingType(v_upper)
            except ValueError:
                # Map common variations
                type_map = {
                    "AGENDA": MeetingType.AGENDA,
                    "AGENDAS": MeetingType.AGENDA,
                    "MINUTES": MeetingType.MINUTES,
                    "MINUTE": MeetingType.MINUTES,
                    "VIDEO": MeetingType.VIDEO,
                    "RECORDING": MeetingType.VIDEO,
                    "AUDIO": MeetingType.AUDIO,
                    "PACKET": MeetingType.AGENDA_PACKET,
                }
                return type_map.get(v_upper, MeetingType.OTHER)
        return MeetingType.OTHER
    
    def to_output_dict(self) -> Dict[str, Any]:
        """Convert to output format for JSON export."""
        return {
            "source_url": self.source_url,
            "meeting_date": self.meeting_date.isoformat() if self.meeting_date else None,
            "meeting_title": self.title,
            "meeting_type": self.meeting_type.value,
            "document_url": self.document_url,
            "board_name": self.board_name,
        }
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Regular Board Meeting",
                "meeting_date": "2024-01-15",
                "source_url": "https://example.gov/meetings",
                "document_url": "https://example.gov/agenda.pdf",
                "meeting_type": "AGENDA",
            }
        }


class ExtractionResult(BaseModel):
    """
    Result of an extraction operation.
    """
    success: bool = Field(..., description="Whether extraction succeeded")
    items: List[Dict[str, Any]] = Field(default_factory=list, description="Extracted items as dicts")
    errors: List[str] = Field(default_factory=list, description="Errors encountered")
    
    # Metadata
    source_url: str = Field(..., description="URL that was scraped")
    domain_folder: str = Field(..., description="Domain folder name")
    extracted_at: datetime = Field(default_factory=datetime.now)
    
    # Statistics
    total_found: int = Field(default=0, description="Total items found on page")
    total_extracted: int = Field(default=0, description="Items successfully extracted")
    
    @property
    @property
    def output_data(self) -> List[Dict[str, Any]]:
        """Get items in output format."""
        return self.items
    
    def save_to_file(self, output_dir: str = None) -> str:
        """Save extraction results to output.json."""
        import json
        from pathlib import Path
        
        if output_dir is None:
            output_dir = f"output/domains/{self.domain_folder}"
        
        path = Path(output_dir)
        path.mkdir(parents=True, exist_ok=True)
        output_path = path / "output.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.output_data, f, indent=2, ensure_ascii=False, default=str)
        
        return str(output_path)
