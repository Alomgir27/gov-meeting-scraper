from typing import Dict, Any, List
from pathlib import Path
import sys
import uuid
import re
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.embeddings.embedder import Embedder
from agent.storage.qdrant_store import QdrantStore
from agent.logger import Logger
from qdrant_client.models import PointStruct


class Step2ChunkStore:
    def __init__(self):
        self.logger = Logger("Step2ChunkStore")
        self.embedder = Embedder()
        self.qdrant_store = QdrantStore()

    def _html_to_text(self, html: str) -> str:
        soup = BeautifulSoup(html, 'html.parser')
        
        for tag in soup(['script', 'style', 'noscript', 'svg', 'iframe', 'meta', 'link']):
            tag.decompose()
        
        text = soup.get_text(separator=' ', strip=True)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _chunk_text(self, text: str, chunk_size: int = 2000, overlap: int = 200) -> List[str]:
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            if end >= len(text):
                chunks.append(text[start:])
                break
            
            last_space = text.rfind(' ', start, end)
            if last_space > start:
                end = last_space
            
            chunks.append(text[start:end])
            start = end - overlap if overlap > 0 else end
        
        return chunks

    def execute(self, url: str, html: str = None, tree: Any = None) -> Dict[str, Any]:
        self.logger.info(f"Chunking and storing data for: {url}")
        
        try:
            if not html:
                from agent.storage.step_storage import StepStorage
                step_storage = StepStorage()
                step1_output = step_storage.get_step_output(url, "step1_scrape")
                if step1_output and step1_output.get("output", {}).get("html"):
                    html = step1_output["output"]["html"]
                    self.logger.info("Retrieved HTML from step1 output")
            
            if not html:
                return {"success": False, "error": "HTML must be provided or available from step1"}
            
            self.logger.info("Converting HTML to text and chunking...")
            html_text = self._html_to_text(html)
            chunks = self._chunk_text(html_text, chunk_size=2000, overlap=200)
            self.logger.info(f"Created {len(chunks)} HTML text chunks")
            
            if not chunks:
                return {"success": False, "error": "No chunks created from HTML"}
            
            texts = [chunk for chunk in chunks]
            embeddings = self.embedder.embed_batch(texts)
            
            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                point_id = str(uuid.uuid4())
                payload = {
                    "url": url,
                    "content": chunk,
                    "text": chunk,
                    "value": chunk,
                    "type": "html_chunk",
                    "chunk_index": i,
                    "total_chunks": len(chunks)
                }
                
                points.append(
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload=payload
                    )
                )
            
            self.qdrant_store.client.upsert(
                collection_name=self.qdrant_store.collection_name,
                points=points
            )
            
            self.logger.info(f"Stored {len(points)} chunks in Qdrant")
            
            return {
                "success": True,
                "chunks_count": len(chunks),
                "points_stored": len(points)
            }
            
        except Exception as e:
            self.logger.error(f"Chunk/store failed: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}

