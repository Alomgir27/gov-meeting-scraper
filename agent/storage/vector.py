"""
Vector Store - Qdrant-based vector storage for RAG.
"""
from typing import List, Dict, Any, Optional
import uuid
import os

from ..config import settings


# Lazy imports for Qdrant
_qdrant_client_class = None
_qdrant_models = None


def _get_qdrant_client_class():
    """Lazy import QdrantClient."""
    global _qdrant_client_class
    if _qdrant_client_class is None:
        try:
            from qdrant_client import QdrantClient
            _qdrant_client_class = QdrantClient
        except ImportError:
            raise ImportError("qdrant-client required: pip install qdrant-client")
    return _qdrant_client_class


def _get_qdrant_models():
    """Lazy import Qdrant models."""
    global _qdrant_models
    if _qdrant_models is None:
        try:
            from qdrant_client.models import (
                Distance, VectorParams, PointStruct, Filter,
                FieldCondition, MatchValue, FilterSelector
            )
            _qdrant_models = {
                "Distance": Distance,
                "VectorParams": VectorParams,
                "PointStruct": PointStruct,
                "Filter": Filter,
                "FieldCondition": FieldCondition,
                "MatchValue": MatchValue,
                "FilterSelector": FilterSelector,
            }
        except ImportError:
            raise ImportError("qdrant-client required: pip install qdrant-client")
    return _qdrant_models


class VectorStore:
    """
    Qdrant vector store wrapper for semantic search and RAG.
    
    Implements a singleton pattern to reuse the same client connection.
    """
    _client_instance = None
    
    def __init__(self, collection_name: str = None):
        self.collection_name = collection_name or settings.qdrant_collection
        self._ensure_client()
        self._ensure_collection()
    
    def _ensure_client(self):
        """Initialize Qdrant client if not already done."""
        if VectorStore._client_instance is None:
            QdrantClient = _get_qdrant_client_class()
            
            if settings.qdrant_use_local:
                # Use local file-based storage
                storage_path = settings.qdrant_path
                if not os.path.isabs(storage_path):
                    storage_path = os.path.join(os.getcwd(), storage_path)
                
                try:
                    VectorStore._client_instance = QdrantClient(path=storage_path)
                except Exception:
                    # Fall back to in-memory if locked
                    VectorStore._client_instance = QdrantClient(location=":memory:")
            else:
                # Use remote Qdrant server
                VectorStore._client_instance = QdrantClient(
                    url=settings.qdrant_url,
                    port=settings.qdrant_port,
                )
        
        self.client = VectorStore._client_instance
    
    def _ensure_collection(self):
        """Create collection if it doesn't exist."""
        try:
            self.client.get_collection(self.collection_name)
        except Exception:
            models = _get_qdrant_models()
            
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models["VectorParams"](
                    size=settings.embedding_size,
                    distance=models["Distance"].COSINE,
                ),
            )
    
    def store(
        self,
        texts: List[str],
        embeddings: List[List[float]],
        payloads: List[Dict[str, Any]] = None,
    ) -> List[str]:
        """
        Store documents with their embeddings.
        
        Args:
            texts: Document texts
            embeddings: Vector embeddings
            payloads: Optional metadata for each document
            
        Returns:
            List of point IDs
        """
        models = _get_qdrant_models()
        PointStruct = models["PointStruct"]
        
        points = []
        point_ids = []
        
        for i, (text, embedding) in enumerate(zip(texts, embeddings)):
            point_id = str(uuid.uuid4())
            point_ids.append(point_id)
            
            payload = payloads[i] if payloads else {}
            payload["content"] = text[:5000]  # Store truncated text
            
            points.append(
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload,
                )
            )
        
        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
        )
        
        return point_ids
    
    def search(
        self,
        query_vector: List[float],
        limit: int = 10,
        type_filter: str = None,
        url_filter: str = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents.
        
        Args:
            query_vector: Query embedding
            limit: Maximum results
            type_filter: Filter by content type
            url_filter: Filter by source URL
            
        Returns:
            List of matching documents with scores
        """
        if not query_vector:
            return []
        
        models = _get_qdrant_models()
        
        # Build filter
        query_filter = None
        filter_conditions = []
        
        if type_filter:
            filter_conditions.append(
                models["FieldCondition"](
                    key="type",
                    match=models["MatchValue"](value=type_filter),
                )
            )
        
        if url_filter:
            filter_conditions.append(
                models["FieldCondition"](
                    key="url",
                    match=models["MatchValue"](value=url_filter),
                )
            )
        
        if filter_conditions:
            query_filter = models["Filter"](must=filter_conditions)
        
        try:
            result = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=limit,
                query_filter=query_filter,
            )
            
            if not result or not hasattr(result, "points"):
                return []
            
            results = []
            for hit in result.points:
                if hit and hasattr(hit, "payload"):
                    item = hit.payload.copy() if hit.payload else {}
                    item["score"] = float(hit.score) if hasattr(hit, "score") else 0.0
                    results.append(item)
            
            return results
            
        except Exception as e:
            print(f"Vector search error: {e}")
            return []
    
    def delete_by_url(self, url: str) -> int:
        """Delete all documents from a specific URL."""
        models = _get_qdrant_models()
        
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models["FilterSelector"](
                    filter=models["Filter"](
                        must=[
                            models["FieldCondition"](
                                key="url",
                                match=models["MatchValue"](value=url),
                            )
                        ]
                    )
                ),
            )
            return 1
        except Exception:
            return 0
    
    def store_dom_nodes(
        self,
        url: str,
        nodes: List[Dict[str, Any]],
        embeddings: List[List[float]],
    ) -> int:
        """
        Store DOM nodes for a page.
        
        Args:
            url: Source page URL
            nodes: DOM node data
            embeddings: Embeddings for each node
            
        Returns:
            Number of nodes stored
        """
        models = _get_qdrant_models()
        PointStruct = models["PointStruct"]
        
        points = []
        for node, embedding in zip(nodes, embeddings):
            if not embedding:
                continue
            
            points.append(
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=embedding,
                    payload={
                        "url": url,
                        "type": "tree_node",
                        "tag": node.get("tag", ""),
                        "value": node.get("text", "")[:3000],
                        "attrs": node.get("attrs", {}),
                        "selector": node.get("selector", ""),
                        "content": node.get("content", "")[:5000],
                    },
                )
            )
        
        if points:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )
        
        return len(points)


class RAGQueryEngine:
    """
    RAG query engine for answering questions about scraped content.
    """
    
    def __init__(self, vector_store: VectorStore = None):
        self.vector_store = vector_store or VectorStore()
    
    def query(
        self,
        question: str,
        limit: int = 10,
        type_filter: str = None,
    ) -> Dict[str, Any]:
        """
        Answer a question using RAG.
        
        Args:
            question: Natural language question
            limit: Maximum context items
            type_filter: Filter results by type
            
        Returns:
            Dict with answer and sources
        """
        from ..llm import get_llm, get_embeddings
        from langchain_core.messages import HumanMessage
        
        # Get query embedding
        embeddings = get_embeddings()
        query_vector = embeddings.embed_query(question)
        
        # Search for relevant context
        results = self.vector_store.search(
            query_vector=query_vector,
            limit=limit,
            type_filter=type_filter,
        )
        
        # Build context
        context_parts = []
        for r in results:
            if r.get("type") == "tree_node":
                context_parts.append(
                    f"[{r.get('tag', 'element')}] {r.get('value', '')[:500]} "
                    f"(selector: {r.get('selector', 'unknown')})"
                )
            elif r.get("title"):
                context_parts.append(
                    f"[Meeting] {r['title']} - {r.get('date', 'No date')}"
                )
            else:
                context_parts.append(str(r)[:500])
        
        context = "\n".join(context_parts) or "No relevant context found."
        
        # Generate answer
        llm = get_llm()
        prompt = f"""Answer based on this context from a government website:

Context:
{context}

Question: {question}

Answer concisely based only on the context provided."""

        response = llm.invoke([HumanMessage(content=prompt)])
        
        return {
            "answer": response.content,
            "sources": results[:5],
            "context_items": len(results),
        }
