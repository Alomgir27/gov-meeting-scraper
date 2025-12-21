import hashlib
import uuid
from datetime import datetime
from typing import Any, Dict, Optional, List

from pydantic import BaseModel, Field, field_validator

from tsg_pyscrape.base.utils.source_type import SourceType, ScrapedCategoryType


class LinkInfo(BaseModel):
    """
    Represents information about a scraped link with validation.
    """

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique identifier for the link",
    )
    url: str = Field(..., description="URL of the content")
    scraped_category_type: ScrapedCategoryType = Field(
        default=ScrapedCategoryType.MEETING, description="Type of content"
    )
    source_type: SourceType = Field(
        default=SourceType.UNKNOWN, description="Source type"
    )
    title: Optional[str] = Field(None, description="Title of the content")
    description: Optional[str] = Field(None, description="Description of the content")
    date: Optional[datetime] = Field(None, description="Publication date")
    extension: Optional[str] = Field(None, description="File extension")
    duration: Optional[float] = Field(None, ge=0, description="Duration in seconds")
    size: Optional[int] = Field(None, ge=0, description="Size in bytes")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")
    file_path: Optional[str] = Field(None, description="File path to tmp audio file")
    meeting_info_unique_id: Optional[str] = Field(
        default_factory=lambda: str(uuid.uuid4()), description="Meeting info id"
    )
    transcript_file_path: Optional[str] = Field(
        None, description="File path to the transcript if available"
    )
    transcript_sentences: Optional[List[Dict[str, Any]]] = Field(
        None, description="List of sentences with start and end times"
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.source_type is SourceType.UNKNOWN:
            self.source_type = SourceType.from_category_type(self.scraped_category_type)

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str, values) -> str:
        """Ensure ID is not empty and generate if not provided."""
        if not v.strip():
            url = values.get("url")
            if url:
                return hashlib.sha256(url.encode()).hexdigest()
            return str(uuid.uuid4())
        return v.strip()

    @field_validator("extension")
    @classmethod
    def validate_extension(cls, v: Optional[str]) -> Optional[str]:
        """Normalize extension format."""
        if v:
            return v.lower().lstrip(".")
        return v

    # @property
    # def source_type(self) -> SourceType:
    #     """Derive source type from category, extension, or metadata (mime_type)."""
    #     mime_type = self.metadata.get("mime_type")
    #     return SourceType.from_category_type(
    #         self.scraped_category_type,
    #         extension=self.extension,
    #         mime_type=mime_type,
    #     )

    class ConfigDict:
        """Pydantic model configuration."""

        validate_assignment = True

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return self.model_dump(exclude_none=True)

    def to_json(self) -> str:
        """Convert to JSON string."""
        return self.model_dump_json(exclude_none=True)

    def __json_encoder__(self, obj):
        """Custom JSON encoder for datetime objects."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    def __str__(self) -> str:
        return f"LinkInfo(url={self.url}, title={self.title}, date={self.date}, source_type={self.source_type} scraped_category_type={self.scraped_category_type} meeting_info_unique_id={self.meeting_info_unique_id})"
