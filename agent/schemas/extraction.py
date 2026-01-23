"""
Extraction Schema - Models for government item extraction.
"""
from typing import Optional, List, Dict, Any
from datetime import date as DateType
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl, field_validator


class ScrapedCategoryType(str, Enum):
    """Category types for scraped government meeting content."""
    MEETING = "MEETING"
    AGENDA = "AGENDA"
    MINUTES = "MINUTES"
    AGENDA_PACKET = "AGENDA_PACKET"
    MINUTES_PACKET = "MINUTES_PACKET"
    SUPPORTING_DOCUMENT = "SUPPORTING_DOCUMENT"
    DOCKET = "DOCKET"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    OTHER = "OTHER"


class GovItem(BaseModel):
    """
    Schema for government meeting items.
    
    This is the target schema for extraction - each item represents
    a single document or resource from a government meeting.
    """
    # Required fields
    title: str = Field(..., min_length=1, description="Meeting/document title")
    meeting_date: DateType = Field(..., description="Meeting date (YYYY-MM-DD)")
    url: str = Field(..., description="Document URL")
    
    # Type categorization
    type: ScrapedCategoryType = Field(
        default=ScrapedCategoryType.OTHER,
        description="Category type of the content"
    )
    
    # Group identifier - shared by items from the same meeting
    uuid: UUID = Field(
        default_factory=uuid4,
        description="Group/Meeting UUID (shared by related items)"
    )
    
    # Optional metadata
    board_name: Optional[str] = Field(default=None, description="Board or committee name")
    description: Optional[str] = Field(default=None, description="Item description")
    source_url: Optional[str] = Field(default=None, description="Page where item was found")
    
    @field_validator("meeting_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        """Parse various date formats into date object."""
        if isinstance(v, DateType):
            return v
        if isinstance(v, str):
            from dateutil import parser
            try:
                return parser.parse(v).date()
            except Exception:
                # Return as-is, validation will fail if invalid
                return v
        return v
    
    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v):
        """Normalize type string to enum."""
        if isinstance(v, ScrapedCategoryType):
            return v
        if isinstance(v, str):
            v_normalized = v.upper().replace(" ", "_").replace("-", "_")
            try:
                return ScrapedCategoryType(v_normalized)
            except ValueError:
                return ScrapedCategoryType.OTHER
        return ScrapedCategoryType.OTHER
    
    @field_validator("url")
    @classmethod
    def validate_url(cls, v):
        """Ensure URL is absolute."""
        if v and not v.startswith(("http://", "https://")):
            raise ValueError(f"URL must be absolute: {v}")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Regular Board Meeting",
                "date": "2024-01-15",
                "url": "https://example.gov/agenda.pdf",
                "type": "AGENDA",
                "uuid": "123e4567-e89b-12d3-a456-426614174000",
            }
        }


class SelectorConfig(BaseModel):
    """Configuration for CSS selectors used in extraction."""
    container: str = Field(..., description="Selector for meeting container")
    item: str = Field(..., description="Selector for individual items")
    date: Optional[str] = Field(default=None, description="Selector for date")
    title: Optional[str] = Field(default=None, description="Selector for title")
    link: Optional[str] = Field(default=None, description="Selector for document link")
    type: Optional[str] = Field(default=None, description="Selector for item type")
    
    # Extraction hints
    date_format: Optional[str] = Field(default=None, description="Expected date format")
    base_url: Optional[str] = Field(default=None, description="Base URL for relative links")


class ExtractionPlan(BaseModel):
    """Plan for extracting data from a page."""
    url: str = Field(..., description="Target URL")
    selectors: SelectorConfig = Field(..., description="CSS selectors")
    
    # Page interaction
    needs_scroll: bool = Field(default=False, description="Page requires scrolling")
    needs_click: Optional[str] = Field(default=None, description="Selector to click first")
    wait_after_load: int = Field(default=2, description="Seconds to wait after load")
    
    # Pagination
    has_pagination: bool = Field(default=False)
    pagination_type: Optional[str] = Field(default=None)  # "buttons", "infinite_scroll"
    next_button: Optional[str] = Field(default=None, description="Next page selector")
    max_pages: int = Field(default=10, description="Maximum pages to scrape")
    
    # Validation
    expected_min_items: int = Field(default=1, description="Minimum expected items")
    
    def to_javascript(self) -> str:
        """Generate JavaScript extraction code from this plan."""
        return f"""
(function() {{
    const items = [];
    const containers = document.querySelectorAll('{self.selectors.container}');
    
    containers.forEach(container => {{
        const itemElements = container.querySelectorAll('{self.selectors.item}');
        
        itemElements.forEach(el => {{
            const item = {{}};
            
            // Extract title
            const titleEl = el.querySelector('{self.selectors.title or "a, h2, h3, .title"}');
            item.title = titleEl ? titleEl.textContent.trim() : '';
            
            // Extract date
            const dateEl = el.querySelector('{self.selectors.date or ".date, time, [datetime]"}');
            item.date = dateEl ? (dateEl.getAttribute('datetime') || dateEl.textContent.trim()) : '';
            
            // Extract link
            const linkEl = el.querySelector('{self.selectors.link or "a[href]"}');
            if (linkEl) {{
                item.url = linkEl.href;
            }}
            
            if (item.title || item.date || item.url) {{
                items.push(item);
            }}
        }});
    }});
    
    return items;
}})()
"""
