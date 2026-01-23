"""
Database Tools - MongoDB and Vector database queries.
"""
import json
from typing import Dict, Any, Optional, List, Literal

from langchain_core.tools import tool

from ..config import settings


# Lazy MongoDB client
_mongo_client = None


def _get_mongo_client():
    """Get or create MongoDB client."""
    global _mongo_client
    if _mongo_client is None:
        try:
            from pymongo import MongoClient
            _mongo_client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=5000,
                tlsAllowInvalidCertificates=True,
            )
        except ImportError:
            raise ImportError("pymongo is required: pip install pymongo")
    return _mongo_client


def _get_qdrant_store():
    """Get QdrantStore instance."""
    from ..storage.vector import VectorStore
    return VectorStore()


@tool
def query_database(
    query: str,
    collection: str = "meetings",
    operation: Literal["find", "count", "aggregate", "insert", "update", "delete"] = "find",
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Query MongoDB database.
    
    Args:
        query: JSON string with query filter or pipeline
        collection: Collection name (default: "meetings")
        operation: Database operation to perform
        limit: Maximum results to return
        
    Returns:
        Dict with query results
        
    Examples:
        - Find pending domains: query='{"status": "pending"}', collection="domains"
        - Count meetings: query='{}', operation="count"
        - Aggregate: query='[{"$group": {"_id": "$type", "count": {"$sum": 1}}}]'
    """
    try:
        client = _get_mongo_client()
        db = client.get_database(settings.mongodb_database)
        coll = db[collection]
        
        # Parse query JSON
        try:
            data = json.loads(query) if query else {}
        except json.JSONDecodeError:
            if operation == "find":
                data = {"$text": {"$search": query}}
            else:
                return {"success": False, "error": f"Invalid JSON for {operation}"}
        
        result_data = {}
        
        if operation == "find":
            cursor = coll.find(data).limit(limit)
            results = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                results.append(doc)
            result_data = {"results": results, "count": len(results)}
            
        elif operation == "count":
            count = coll.count_documents(data)
            result_data = {"count": count}
            
        elif operation == "aggregate":
            if not isinstance(data, list):
                return {"success": False, "error": "Aggregate requires a list of stages"}
            cursor = coll.aggregate(data)
            results = []
            for doc in cursor:
                if "_id" in doc:
                    doc["_id"] = str(doc["_id"])
                results.append(doc)
            result_data = {"results": results, "count": len(results)}
            
        elif operation == "insert":
            if isinstance(data, list):
                res = coll.insert_many(data)
                result_data = {"inserted_ids": [str(i) for i in res.inserted_ids]}
            else:
                res = coll.insert_one(data)
                result_data = {"inserted_id": str(res.inserted_id)}
                
        elif operation == "update":
            if "filter" not in data or "update" not in data:
                return {"success": False, "error": "Update requires 'filter' and 'update' keys"}
            res = coll.update_many(data["filter"], data["update"])
            result_data = {
                "matched_count": res.matched_count,
                "modified_count": res.modified_count,
            }
            
        elif operation == "delete":
            res = coll.delete_many(data)
            result_data = {"deleted_count": res.deleted_count}
            
        else:
            return {"success": False, "error": f"Unknown operation: {operation}"}
        
        return {
            "success": True,
            "operation": operation,
            "collection": collection,
            **result_data,
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def query_rag(
    question: str,
    limit: int = 10,
    type_filter: str = None,
) -> Dict[str, Any]:
    """
    Query the RAG (Retrieval Augmented Generation) system.
    Searches vector database for relevant content based on semantic similarity.
    
    Args:
        question: Natural language question or search query
        limit: Maximum results to return
        type_filter: Filter by content type (e.g., "tree_node", "meeting")
        
    Returns:
        Dict with search results and AI-generated answer
        
    Examples:
        - Find selectors: "What CSS selector should I use for meeting rows?"
        - Find patterns: "How are dates formatted on this page?"
        - Get context: "What types of documents are available?"
    """
    try:
        vector_store = _get_qdrant_store()
        
        # Get embeddings
        from ..llm import get_embeddings
        embeddings = get_embeddings()
        query_vector = embeddings.embed_query(question)
        
        # Search vector store
        results = vector_store.search(
            query_vector=query_vector,
            limit=limit,
            type_filter=type_filter,
        )
        
        # Build context from results
        context_parts = []
        for r in results:
            res_type = r.get("type", "unknown")
            
            if res_type == "tree_node":
                tag = r.get("tag", "")
                value = r.get("value", "")[:500]
                selector = r.get("selector", "")
                attrs = r.get("attrs", {})
                score = r.get("score", 0)
                context_parts.append(
                    f"[DOM Node] Tag: <{tag}> | Value: {value} | "
                    f"Selector: {selector} | Attrs: {attrs} | Score: {score:.3f}"
                )
            elif r.get("title"):
                context_parts.append(
                    f"[Meeting] Title: {r['title']} | Date: {r.get('date', 'N/A')} | "
                    f"URL: {r.get('url', 'N/A')}"
                )
            else:
                context_parts.append(f"[Data] {json.dumps(r, default=str)[:500]}")
        
        context = "\n".join(context_parts) if context_parts else "No relevant data found."
        
        # Generate answer using LLM
        from ..llm import get_llm
        from langchain_core.messages import HumanMessage
        
        llm = get_llm()
        prompt = f"""Based on the following context from a scraped website, answer the question.

Context:
{context}

Question: {question}

Provide a concise, helpful answer based only on the context provided."""

        response = llm.invoke([HumanMessage(content=prompt)])
        
        return {
            "success": True,
            "answer": response.content,
            "sources": results[:5],  # Top 5 sources
            "total_results": len(results),
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}
