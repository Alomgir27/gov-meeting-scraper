from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class Meeting(BaseModel):
    id: str = Field(..., description="Unique meeting identifier")
    date: Optional[datetime] = Field(None, description="Meeting date")
    title: str = Field(..., description="Meeting title")
    url: str = Field(..., description="Meeting URL or video URL")
    type: str = Field(..., description="Meeting type/board")

    def to_chunk_text(self) -> str:
        """Convert meeting to chunk text for embedding"""
        parts = [f"Title: {self.title}", f"Type: {self.type}"]
        if self.date:
            parts.append(f"Date: {self.date.strftime('%Y-%m-%d')}")
        parts.append(f"URL: {self.url}")
        return "\n".join(parts)

    def to_dict(self) -> dict:
        """Convert to dictionary for storage"""
        data = self.model_dump()
        if self.date:
            data["date"] = self.date.isoformat()
        return data

