"""
Step output storage in Qdrant for resuming workflows.
"""
from typing import Dict, Any, Optional, List
from qdrant_client.models import PointStruct, Filter, FieldCondition, MatchValue
import json
import uuid
from datetime import datetime
from .qdrant_store import QdrantStore
from ..embeddings.embedder import Embedder


class StepStorage:
    def __init__(self):
        self.qdrant_store = QdrantStore(collection_name="meetings")
        self.embedder = Embedder()
    
    def save_step_output(
        self,
        url: str,
        step_name: str,
        output: Dict[str, Any],
        summary: str = None,
        next_steps: List[str] = None,
        decisions: Dict[str, Any] = None
    ) -> str:
        """Save step output with AI-generated summary and next steps."""
        from ..llm_provider import get_gemini_client
        client = get_gemini_client()
        
        output_json = json.dumps(output, indent=2, default=str)
        
        if not summary:
            prompt = f"""Summarize this step output and suggest next steps:

**Step:** {step_name}
**URL:** {url}
**Output:**
{output_json[:2000]}

Provide:
1. Brief summary (2-3 sentences)
2. Next steps (list of actions)
3. Key decisions made

Respond in JSON:
{{
    "summary": "brief summary",
    "next_steps": ["step1", "step2"],
    "decisions": {{"key": "value"}}
}}
"""
            try:
                provider = os.environ.get("LLM_PROVIDER", "gemini")
                model = "gpt-4o" if provider.lower() == "openai" else "gemini-3-flash-preview"
                
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are a workflow analyzer. Summarize steps and suggest next actions."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3
                )
                
                response_text = response.choices[0].message.content
                if response_text.strip().startswith("```json"):
                    response_text = response_text.strip().replace("```json", "").replace("```", "").strip()
                elif response_text.strip().startswith("```"):
                    response_text = response_text.strip().replace("```", "").strip()
                
                ai_data = json.loads(response_text)
                summary = ai_data.get("summary", "")
                next_steps = ai_data.get("next_steps", [])
                decisions = ai_data.get("decisions", {})
            except Exception as e:
                summary = f"Step {step_name} completed for {url}"
                next_steps = []
                decisions = {}
        
        text_for_embedding = f"{step_name} {url} {summary} {json.dumps(output, default=str)[:500]}"
        embedding = self.embedder.embed(text_for_embedding)
        
        point_id = str(uuid.uuid4())
        payload = {
            "url": url,
            "step_name": step_name,
            "output": output,
            "summary": summary,
            "next_steps": next_steps or [],
            "decisions": decisions or {},
            "timestamp": datetime.now().isoformat(),
            "type": "step_output"
        }
        
        self.qdrant_store.client.upsert(
            collection_name=self.qdrant_store.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            ]
        )
        
        return point_id
    
    def get_step_output(self, url: str, step_name: str) -> Optional[Dict[str, Any]]:
        """Get previous step output for a URL."""
        query_filter = Filter(
            must=[
                FieldCondition(key="url", match=MatchValue(value=url)),
                FieldCondition(key="step_name", match=MatchValue(value=step_name)),
                FieldCondition(key="type", match=MatchValue(value="step_output"))
            ]
        )
        
        query_text = f"{step_name} {url}"
        query_embedding = self.embedder.embed(query_text)
        
        try:
            result = self.qdrant_store.client.query_points(
                collection_name=self.qdrant_store.collection_name,
                query=query_embedding,
                limit=1,
                query_filter=query_filter
            )
            
            if result.points:
                return result.points[0].payload
            return None
        except Exception:
            return None
    
    def get_workflow_history(self, url: str) -> List[Dict[str, Any]]:
        """Get all step outputs for a URL in order."""
        query_filter = Filter(
            must=[
                FieldCondition(key="url", match=MatchValue(value=url)),
                FieldCondition(key="type", match=MatchValue(value="step_output"))
            ]
        )
        
        query_text = f"workflow {url}"
        query_embedding = self.embedder.embed(query_text)
        
        try:
            result = self.qdrant_store.client.query_points(
                collection_name=self.qdrant_store.collection_name,
                query=query_embedding,
                limit=10,
                query_filter=query_filter
            )
            
            steps = []
            for point in result.points:
                payload = point.payload
                steps.append({
                    "step_name": payload.get("step_name"),
                    "summary": payload.get("summary"),
                    "next_steps": payload.get("next_steps", []),
                    "decisions": payload.get("decisions", {}),
                    "timestamp": payload.get("timestamp"),
                    "output": payload.get("output")
                })
            
            return sorted(steps, key=lambda x: x.get("timestamp", ""))
        except Exception:
            return []

