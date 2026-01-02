from typing import Dict, Any, Optional
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.retrieval.rag_query import RAGQuery
from agent.storage.qdrant_store import QdrantStore
from agent.logger import Logger
from agent.llm_provider import get_llm_client
import os
from dotenv import load_dotenv

load_dotenv()


class Step3Query:
    def __init__(self):
        self.logger = Logger("Step3Query")
        self.qdrant_store = QdrantStore()
        self.rag_query = RAGQuery(self.qdrant_store)
        self.client = get_llm_client()  # ✅ Use unified LLM client

    def _is_meeting_related(self, value: str) -> bool:
        if not value:
            return False
        
        value_lower = value.lower()
        
        noise_patterns = [
            "data:image", "base64", ".jpeg", ".jpg", ".png", ".gif", ".svg",
            "cdn.bubble.io", "cdn-cgi/image", "contact support",
            "javascript:", "void(0)", "#", "mailto:"
        ]
        
        if any(pattern in value_lower for pattern in noise_patterns):
            return False
        
        meeting_keywords = [
            "meeting", "agenda", "minutes", "board", "commission",
            "council", "hearing", "session", "planning", "zoning",
            "date", "time", "location", "video", "packet", "document"
        ]
        
        return any(keyword in value_lower for keyword in meeting_keywords)

    def _generate_search_keywords(self, question: str) -> str:
        prompt = f"""Generate optimized search keywords for finding meeting-related information in a government website database.

User Question: {question}

Generate 5-10 relevant keywords that would help find:
- Meeting dates, times, locations
- Meeting titles and agendas
- Board/commission names
- Document types (agenda, minutes, video, packet)
- Meeting-related content

Return ONLY a space-separated list of keywords, nothing else. Focus on terms that would appear in meeting data."""

        try:
            provider = os.environ.get("LLM_PROVIDER", "anthropic").lower()
            
            # ✅ Use correct model for each provider
            if provider == "openai":
                model = "gpt-4o"
            elif provider == "anthropic":
                model = "claude-sonnet-4-20250514"
            else:  # gemini
                model = "gemini-2.0-flash-exp"
            
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a search optimization expert. Generate concise, relevant keywords for meeting data searches."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=50
            )
            
            keywords = response.choices[0].message.content.strip()
            self.logger.info(f"AI-generated keywords: {keywords}")
            return keywords
        except Exception as e:
            self.logger.error(f"Failed to generate keywords: {str(e)}")
            return "meeting agenda date title board commission"

    def _enhance_query(self, question: str) -> str:
        keywords = self._generate_search_keywords(question)
        enhanced = f"{keywords} {question}"
        return enhanced.strip()

    def execute(self, question: str, type_filter: Optional[str] = None, limit: int = 20) -> Dict[str, Any]:
        self.logger.info("=" * 60, separator=False)
        self.logger.info("QUERY REQUEST", separator=False)
        self.logger.info("=" * 60, separator=False)
        self.logger.info(f"Original Question: {question}")
        self.logger.info("Generating AI-optimized search keywords...")
        
        enhanced_question = self._enhance_query(question)
        
        self.logger.info(f"AI-Enhanced Query: {enhanced_question}")
        if type_filter:
            self.logger.info(f"Type Filter: {type_filter}")
        self.logger.info(f"Limit: {limit}")
        self.logger.info("=" * 60, separator=False)
        
        try:
            result = self.rag_query.query(question, type_filter=type_filter, limit=limit, enhanced_query=enhanced_question)
            
            sources = result.get("sources", [])
            sources_count = result.get("context_used", 0)
            answer = result.get("answer", "")
            
            self.logger.info(f"Query completed: {sources_count} sources used")
            
            if sources:
                self.logger.info("QUERY RESULTS", separator=True)
                
                seen_values = set()
                meeting_sources = []
                other_sources = []
                
                for source in sources:
                    if source.get("type") == "tree_node":
                        value = source.get("value", "").strip()
                        value_normalized = value[:100].lower()
                        
                        if value and value_normalized not in seen_values:
                            seen_values.add(value_normalized)
                            
                            if self._is_meeting_related(value) or source.get("is_meaningful", False):
                                meeting_sources.append(source)
                            else:
                                other_sources.append(source)
                    else:
                        other_sources.append(source)
                
                prioritized_sources = meeting_sources + other_sources
                
                self.logger.info(f"Found {len(meeting_sources)} meeting-related items, {len(other_sources)} other items")
                
                for i, source in enumerate(prioritized_sources[:10], 1):
                    if source.get("type") == "tree_node":
                        value = source.get("value", "")[:200]
                        tag = source.get("tag", "")
                        selector = source.get("selector", "")
                        score = source.get("score", 0)
                        is_meaningful = source.get("is_meaningful", False)
                        meaningful_marker = " ⭐" if is_meaningful else ""
                        self.logger.info(f"[{i}] Score: {score:.3f}{meaningful_marker}")
                        self.logger.info(f"  Value: {value}")
                        self.logger.info(f"  Tag: {tag} | Selector: {selector[:80]}")
                    elif source.get("title"):
                        self.logger.info(f"[{i}] {source.get('title')}")
                        self.logger.info(f"  URL: {source.get('url')}")
                        self.logger.info(f"  Type: {source.get('type')} | Date: {source.get('date')}")
                    else:
                        self.logger.info(f"[{i}] URL: {source.get('url')}")
                        self.logger.info(f"  Type: {source.get('type')}")
                
                self.logger.info("AI ANSWER:", separator=True)
                self.logger.info(answer)
                self.logger.info("=" * 60, separator=False)
            
            return {
                "success": True,
                "answer": answer,
                "sources": sources,
                "sources_count": sources_count
            }
            
        except Exception as e:
            self.logger.error(f"Query failed: {str(e)}")
            return {"success": False, "error": str(e)}

