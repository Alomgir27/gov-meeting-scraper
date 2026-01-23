"""
Agent Configuration - Centralized settings management using Pydantic.
"""
from typing import Optional, Literal
from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # LLM Provider Settings
    llm_provider: Literal["anthropic", "openai", "azure", "gemini"] = Field(
        default="anthropic",
        alias="LLM_PROVIDER",
        description="LLM provider to use"
    )
    
    # Anthropic Settings
    anthropic_api_key: Optional[str] = Field(default=None, alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-sonnet-4-20250514", alias="ANTHROPIC_MODEL")
    
    # OpenAI Settings
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", alias="OPENAI_MODEL")
    
    # Azure OpenAI Settings
    azure_openai_endpoint: Optional[str] = Field(default=None, alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: Optional[str] = Field(default=None, alias="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(default="2024-02-15-preview", alias="AZURE_OPENAI_API_VERSION")
    azure_openai_deployment: str = Field(default="gpt-4o", alias="AZURE_OPENAI_DEPLOYMENT")
    
    # Gemini Settings
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-pro", alias="GEMINI_MODEL")
    
    # Browser Settings
    headless: bool = Field(default=True, alias="HEADLESS")
    browser_timeout: int = Field(default=60000, alias="BROWSER_TIMEOUT")
    
    # Database Settings
    mongodb_uri: str = Field(default="mongodb://localhost:27017", alias="MONGODB_URI")
    mongodb_database: str = Field(default="gov_meetings", alias="MONGODB_DATABASE")
    
    # Vector Store Settings
    qdrant_url: str = Field(default="localhost", alias="QDRANT_URL")
    qdrant_port: int = Field(default=6333, alias="QDRANT_PORT")
    qdrant_collection: str = Field(default="meetings", alias="QDRANT_COLLECTION_NAME")
    qdrant_use_local: bool = Field(default=False, alias="QDRANT_USE_LOCAL")
    qdrant_path: str = Field(default="./qdrant_storage", alias="QDRANT_PATH")
    
    # Embedding Settings
    embedding_model: Optional[str] = Field(default=None, alias="EMBEDDING_MODEL")
    embedding_dimension: int = Field(default=1536, alias="EMBEDDING_DIMENSION")
    
    # Agent Settings
    max_iterations: int = Field(default=50, alias="MAX_ITERATIONS")
    max_retries: int = Field(default=3, alias="MAX_RETRIES")
    
    # Output Settings
    output_dir: str = Field(default="output/domains", alias="OUTPUT_DIR")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
        populate_by_name = True

    @property
    def embedding_size(self) -> int:
        """Get embedding dimension based on provider."""
        if self.llm_provider in ["openai", "azure"]:
            return 1536
        elif self.llm_provider == "gemini":
            return 768
        return self.embedding_dimension


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience access
settings = get_settings()
