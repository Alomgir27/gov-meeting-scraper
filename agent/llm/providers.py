"""
LLM Providers - Factory functions for different LLM backends.
"""
from typing import Optional, Union, List
from enum import Enum
from functools import lru_cache

from langchain_core.language_models import BaseChatModel
from langchain_core.embeddings import Embeddings

from ..config import settings


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    AZURE = "azure"
    GEMINI = "gemini"


def get_anthropic_model(model: str = None) -> BaseChatModel:
    """Get Anthropic Claude model."""
    from langchain_anthropic import ChatAnthropic
    
    if not settings.anthropic_api_key:
        raise ValueError("ANTHROPIC_API_KEY not configured")
    
    return ChatAnthropic(
        model=model or settings.anthropic_model,
        anthropic_api_key=settings.anthropic_api_key,
        temperature=0,
        max_tokens=8192,
    )


def get_openai_model(model: str = None) -> BaseChatModel:
    """Get OpenAI GPT model."""
    from langchain_openai import ChatOpenAI
    
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY not configured")
    
    model_name = model or settings.openai_model
    
    # Reasoning models (o1, o3, etc.) don't support temperature
    reasoning_patterns = ["o1", "o3", "gpt-5"]
    is_reasoning = any(p in model_name.lower() for p in reasoning_patterns)
    
    params = {
        "model": model_name,
        "api_key": settings.openai_api_key,
    }
    
    if not is_reasoning:
        params["temperature"] = 0
    
    return ChatOpenAI(**params)


def get_azure_model(model: str = None) -> BaseChatModel:
    """Get Azure OpenAI model."""
    from langchain_openai import AzureChatOpenAI
    
    if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
        raise ValueError("Azure OpenAI credentials not configured")
    
    return AzureChatOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_api_key,
        api_version=settings.azure_openai_api_version,
        azure_deployment=model or settings.azure_openai_deployment,
        temperature=0,
    )


def get_gemini_model(model: str = None) -> BaseChatModel:
    """Get Google Gemini model."""
    from langchain_google_genai import ChatGoogleGenerativeAI
    
    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY not configured")
    
    return ChatGoogleGenerativeAI(
        model=model or settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0,
    )


def get_chat_model(
    provider: Optional[str] = None, 
    model: Optional[str] = None
) -> BaseChatModel:
    """
    Get a chat model based on provider.
    
    Args:
        provider: LLM provider name (anthropic, openai, azure, gemini)
        model: Specific model name to use
        
    Returns:
        LangChain chat model instance
    """
    provider = provider or settings.llm_provider
    
    providers = {
        "anthropic": get_anthropic_model,
        "openai": get_openai_model,
        "azure": get_azure_model,
        "azure-openai": get_azure_model,
        "gemini": get_gemini_model,
        "google": get_gemini_model,
    }
    
    factory = providers.get(provider.lower())
    if not factory:
        raise ValueError(f"Unknown provider: {provider}. Supported: {list(providers.keys())}")
    
    return factory(model)


# Alias for backward compatibility
def get_llm(model: Optional[str] = None) -> BaseChatModel:
    """Get default LLM based on settings."""
    return get_chat_model(model=model)


class MultiProviderEmbeddings(Embeddings):
    """
    Embeddings class that supports multiple providers.
    """
    
    def __init__(self, provider: str = None, model: str = None):
        self.provider = provider or settings.llm_provider
        self.model = model or settings.embedding_model
        self._client = None
        self._setup_client()
    
    def _setup_client(self):
        """Initialize the embedding client based on provider."""
        if self.provider in ["openai", "azure"]:
            import openai
            
            if self.provider == "azure":
                self._client = openai.AzureOpenAI(
                    azure_endpoint=settings.azure_openai_endpoint,
                    api_key=settings.azure_openai_api_key,
                    api_version=settings.azure_openai_api_version,
                )
                self.model = self.model or "text-embedding-3-small"
            else:
                self._client = openai.OpenAI(api_key=settings.openai_api_key)
                self.model = self.model or "text-embedding-3-small"
                
        elif self.provider in ["gemini", "google"]:
            import google.generativeai as genai
            genai.configure(api_key=settings.gemini_api_key)
            self._client = genai
            self.model = self.model or "models/text-embedding-004"
        else:
            # Default to OpenAI embeddings
            import openai
            self._client = openai.OpenAI(api_key=settings.openai_api_key)
            self.model = self.model or "text-embedding-3-small"
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of documents."""
        if self.provider in ["openai", "azure"]:
            response = self._client.embeddings.create(
                input=texts,
                model=self.model,
            )
            return [data.embedding for data in response.data]
        else:
            # Gemini
            result = self._client.embed_content(
                model=self.model,
                content=texts,
                task_type="retrieval_document",
            )
            embeddings = result.get("embedding", [])
            if embeddings and not isinstance(embeddings[0], list):
                return [embeddings]
            return embeddings
    
    def embed_query(self, text: str) -> List[float]:
        """Embed a query string."""
        if self.provider in ["openai", "azure"]:
            response = self._client.embeddings.create(
                input=text,
                model=self.model,
            )
            return response.data[0].embedding
        else:
            # Gemini
            result = self._client.embed_content(
                model=self.model,
                content=text,
                task_type="retrieval_query",
            )
            return result.get("embedding", [])


@lru_cache()
def get_embeddings(provider: str = None) -> Embeddings:
    """Get embeddings instance for the given provider."""
    return MultiProviderEmbeddings(provider=provider or settings.llm_provider)
