from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue, Query
from typing import List, Dict, Any, Optional
from pathlib import Path
import json
import uuid
import os
from dotenv import load_dotenv

from ..schemas.meeting import Meeting

load_dotenv()


class QdrantStore:
    _client_instance = None

    def __init__(self, collection_name: str = "meetings", url: str = None, port: int = None):
        if QdrantStore._client_instance is None:
            use_local = os.getenv("QDRANT_USE_LOCAL", "false").lower() == "true"
            
            if use_local:
                storage_path = os.getenv("QDRANT_PATH", "./qdrant_storage")
                # Ensure proper absolute path
                if not os.path.isabs(storage_path):
                    storage_path = os.path.join(os.getcwd(), storage_path)
                
                try:
                    QdrantStore._client_instance = QdrantClient(path=storage_path)
                except Exception as e:
                    # If locked, fall back to in-memory mode
                    print(f"⚠️  Qdrant storage locked, using in-memory mode")
                    QdrantStore._client_instance = QdrantClient(location=":memory:")
            else:
                url = url or os.getenv("QDRANT_URL", "localhost")
                port = port or int(os.getenv("QDRANT_PORT", "6333"))
                QdrantStore._client_instance = QdrantClient(url=url, port=port)
        
        self.client = QdrantStore._client_instance
        self.collection_name = collection_name
        self._ensure_collection()

    def _ensure_collection(self):
        try:
            self.client.get_collection(self.collection_name)
        except:
            # Determine vector size based on provider
            provider = os.getenv("LLM_PROVIDER", "gemini").lower()
            vector_size = 1536 if provider == "openai" else 768
            
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def store_meeting(self, meeting: Meeting, embedding: List[float]) -> str:
        point_id = str(uuid.uuid4())
        
        payload = {
            "id": meeting.id,
            "title": meeting.title,
            "url": meeting.url,
            "type": meeting.type,
            "date": meeting.date.isoformat() if meeting.date else None,
        }

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            ]
        )

        return point_id

    def store_meetings_batch(self, meetings: List[Meeting], embeddings: List[List[float]]):
        points = []
        for meeting, embedding in zip(meetings, embeddings):
            point_id = str(uuid.uuid4())
            payload = {
                "id": meeting.id,
                "title": meeting.title,
                "url": meeting.url,
                "type": meeting.type,
                "date": meeting.date.isoformat() if meeting.date else None,
            }
            points.append(
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            )

        self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )

    def search(self, query_vector: List[float], limit: int = 10, 
               type_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        from qdrant_client.models import Filter, FieldCondition, MatchValue, Query
        
        if not query_vector:
            return []
        
        if not isinstance(query_vector, list):
            return []
        
        if len(query_vector) == 0:
            return []
        
        query_filter = None
        if type_filter:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="type",
                        match=MatchValue(value=type_filter)
                    )
                ]
            )

        try:
            query_result = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=limit,
                query_filter=query_filter
            )

            if query_result is None:
                return []

            if not hasattr(query_result, 'points'):
                return []

            points_list = query_result.points
            if points_list is None:
                return []

            if not points_list:
                return []

            results = []
            for hit in points_list:
                try:
                    if hit is None:
                        continue
                    
                    if not hasattr(hit, 'payload'):
                        continue
                    
                    payload = hit.payload if hit.payload is not None else {}
                    
                    if not isinstance(payload, dict):
                        continue
                    
                    score = 0.0
                    if hasattr(hit, 'score'):
                        try:
                            score_val = hit.score
                            if score_val is not None:
                                score = float(score_val)
                        except (TypeError, ValueError, AttributeError):
                            score = 0.0
                    
                    content = payload.get("content", payload.get("text", payload.get("value", "")))
                    if content:
                        results.append({
                            "content": content,
                            "score": score
                        })
                except Exception as hit_error:
                    continue
            
            return results
        except Exception as e:
            import traceback
            print(f"Qdrant search error: {str(e)}")
            traceback.print_exc()
            return []

    def delete_by_url(self, url: str) -> int:
        from qdrant_client.models import FilterSelector
        
        query_filter = Filter(
            must=[
                FieldCondition(
                    key="url",
                    match=MatchValue(value=url)
                )
            ]
        )
        
        result = self.client.delete(
            collection_name=self.collection_name,
            points_selector=FilterSelector(filter=query_filter)
        )
        return result.operation_id if hasattr(result, 'operation_id') else 0

    def delete_by_type(self, data_type: str) -> int:
        from qdrant_client.models import FilterSelector
        
        query_filter = Filter(
            must=[
                FieldCondition(
                    key="type",
                    match=MatchValue(value=data_type)
                )
            ]
        )
        
        result = self.client.delete(
            collection_name=self.collection_name,
            points_selector=FilterSelector(filter=query_filter)
        )
        return result.operation_id if hasattr(result, 'operation_id') else 0

    def delete_all(self) -> bool:
        try:
            self.client.delete_collection(self.collection_name)
            self._ensure_collection()
            return True
        except Exception as e:
            print(f"Error deleting collection: {str(e)}")
            return False

    def get_collection_info(self) -> Dict[str, Any]:
        try:
            collection_info = self.client.get_collection(self.collection_name)
            points_count = collection_info.points_count
            
            status = "unknown"
            if hasattr(collection_info, 'status'):
                status = str(collection_info.status)
            
            return {
                "points_count": points_count,
                "vectors_count": points_count,
                "status": status
            }
        except Exception as e:
            return {"error": str(e)}

