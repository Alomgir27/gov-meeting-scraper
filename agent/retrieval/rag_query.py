from typing import Dict, Any, Optional
from ..llm_provider import get_llm_client
import os
from dotenv import load_dotenv

from ..embeddings.embedder import Embedder
from ..storage.qdrant_store import QdrantStore

load_dotenv()


class RAGQuery:
    def __init__(self, qdrant_store: QdrantStore):
        self.embedder = Embedder()
        self.qdrant_store = qdrant_store
        self.client = get_llm_client()  # ✅ Use unified LLM client

    def _generate_search_text(self, question: str) -> str:
        prompt = f"""Generate an optimized search query text for finding meeting information in a government website database.

User Question: {question}

Create a search query that combines:
- The user's question
- Relevant meeting-related terms (agenda, date, title, meeting, support documents, minutes, video, packet, etc.)
- Context about what type of meeting data to find

Return a single optimized search query string that would best match meeting-related content."""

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
                    {"role": "system", "content": "You are a search query optimization expert. Generate optimized search queries for meeting data."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=100
            )
            
            search_text = response.choices[0].message.content.strip()
            return search_text
        except Exception as e:
            return f"meeting agenda date title board commission {question}"

    def query(self, question: str, type_filter: Optional[str] = None, limit: int = 20, enhanced_query: str = None) -> Dict[str, Any]:
        if enhanced_query:
            search_text = enhanced_query
        else:
            search_text = self._generate_search_text(question)
        
        query_embedding = self.embedder.embed(search_text)
        
        results = self.qdrant_store.search(
            query_vector=query_embedding,
            limit=limit * 2,
            type_filter=type_filter
        )
        
        filtered_results = []
        for r in results:
            value = r.get("value", "")
            if value:
                value_lower = value.lower()
                noise = any(x in value_lower for x in [
                    "data:image", "base64", ".jpeg", ".jpg", ".png", ".gif",
                    "cdn.bubble.io", "cdn-cgi/image", "javascript:", "void(0)"
                ])
                if not noise:
                    filtered_results.append(r)
                    if len(filtered_results) >= limit:
                        break
        
        results = filtered_results[:limit]

        context_parts = []
        for r in results:
            if r.get("type") == "tree_node":
                value = r.get("value", "")
                tag = r.get("tag", "")
                selector = r.get("selector", "")
                url = r.get("url", "")
                score = r.get("score", 0)
                context_parts.append(f"Value: {value}\nTag: {tag}\nSelector: {selector}\nURL: {url}\nRelevance: {score:.3f}")
            elif r.get("title"):
                context_parts.append(f"Title: {r['title']}\nType: {r.get('type', 'N/A')}\nDate: {r.get('date', 'N/A')}\nURL: {r['url']}")
            elif r.get("url"):
                context_parts.append(f"URL: {r['url']}\nHTML Size: {r.get('html_size', 'N/A')} chars\nText Size: {r.get('text_size', 'N/A')} chars")
        
        context = "\n\n".join(context_parts) if context_parts else "No data found in storage."

        prompt = f"""You are a helpful assistant that answers questions about scraped web content.

Context from stored data:
{context}

Question: {question}

Answer based only on the context provided. If the answer is not in the context, say so."""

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
                {"role": "system", "content": "You are a helpful assistant for web scraped content information."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )

        answer = response.choices[0].message.content

        return {
            "answer": answer,
            "sources": results,
            "context_used": len(results)
        }

