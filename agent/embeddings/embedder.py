import openai
import google.generativeai as genai
from typing import List
import os
from dotenv import load_dotenv

load_dotenv()


class Embedder:
    def __init__(self, model: str = None):
        self.provider = os.getenv("LLM_PROVIDER", "gemini").lower()
        
        if self.provider == "openai":
            self.client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            self.model = model or "text-embedding-3-small"
        else:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found in environment")
            genai.configure(api_key=api_key)
            self.model = model or "models/text-embedding-004"

    def embed(self, text: str) -> List[float]:
        try:
            if self.provider == "openai":
                response = self.client.embeddings.create(
                    input=text,
                    model=self.model
                )
                return response.data[0].embedding
            else:
                result = genai.embed_content(
                    model=self.model,
                    content=text,
                    task_type="retrieval_document"
                )
                return result['embedding']
        except Exception as e:
            print(f"Embedding error: {e}")
            return []

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        try:
            if self.provider == "openai":
                response = self.client.embeddings.create(
                    input=texts,
                    model=self.model
                )
                return [data.embedding for data in response.data]
            else:
                result = genai.embed_content(
                    model=self.model,
                    content=texts,
                    task_type="retrieval_document"
                )
                return result['embedding']
        except Exception as e:
            print(f"Batch embedding error: {e}")
            return []

