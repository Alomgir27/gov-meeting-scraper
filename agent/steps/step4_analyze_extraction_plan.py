from typing import Dict, Any, List, Optional
from pathlib import Path
import sys
import json
from openai import OpenAI
import os
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.logger import Logger
from agent.scrapers.main_scraper import FirecrawlScraper
from agent.prompts import UNIFIED_ANALYSIS_PROMPT
from agent.embeddings.embedder import Embedder
from agent.storage.qdrant_store import QdrantStore
from agent.storage.step_storage import StepStorage

load_dotenv()


class Step4AnalyzeExtractionPlan:
    def __init__(self):
        self.logger = Logger("Step4AnalyzeExtractionPlan")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
        self.client = OpenAI(api_key=api_key)
        self.embedder = Embedder()
        self.qdrant_store = QdrantStore()
        self.step_storage = StepStorage()

    def _extract_text_from_tree(self, node: Dict[str, Any], max_depth: int = 5, current_depth: int = 0) -> str:
        if current_depth >= max_depth:
            return ""
        
        parts = []
        if node.get("value"):
            parts.append(node["value"])
        
        if node.get("children") and current_depth < max_depth:
            for child in node.get("children", []):
                child_text = self._extract_text_from_tree(child, max_depth, current_depth + 1)
                if child_text:
                    parts.append(child_text)
        
        return " ".join(parts).strip()

    def _tree_to_markdown(self, tree: List[Dict[str, Any]]) -> str:
        markdown_parts = []
        
        def process_node(node: Dict[str, Any], indent: int = 0, max_depth: int = 6):
            if indent >= max_depth:
                return
            
            tag = node.get("tag", "")
            selector = node.get("selector", "")
            value = node.get("value", "")
            
            prefix = "  " * indent
            line = f"{prefix}- **{tag}**"
            if selector:
                line += f" `{selector[:80]}`"
            if value:
                value_clean = value.replace("\n", " ").strip()[:200]
                line += f": {value_clean}"
            
            markdown_parts.append(line)
            
            if node.get("children"):
                for child in node.get("children", []):
                    process_node(child, indent + 1, max_depth)
        
        for node in tree:
            process_node(node)
        
        return "\n".join(markdown_parts)

    def _query_embedding_database(self, url: str, limit: int = 20) -> List[Dict[str, Any]]:
        queries = [
            f"table tr td meeting agenda date title {url}",
            f"table row cell data meeting {url}",
            f"meeting agenda date title planning zoning board {url}",
            f"table structure rows columns {url}",
            f"tbody thead tfoot table data {url}"
        ]
        
        all_results = []
        seen_ids = set()
        
        for query_text in queries:
            self.logger.info(f"Querying embedding database: '{query_text}'")
            try:
                query_embedding = self.embedder.embed(query_text)
                
                if not query_embedding:
                    self.logger.warning(f"Empty embedding for query: '{query_text}'")
                    continue
                
                results = self.qdrant_store.search(
                    query_vector=query_embedding,
                    limit=limit * 2,
                    type_filter=None
                )
                
                if results:
                    self.logger.info(f"Found {len(results)} results for query: '{query_text}'")
                    for r in results:
                        if r and isinstance(r, dict) and r.get("content"):
                            content = r.get("content", "")
                            result_id = content[:100]
                            if result_id not in seen_ids:
                                all_results.append(r)
                                seen_ids.add(result_id)
                else:
                    self.logger.info(f"No results found for query: '{query_text}'")
            except Exception as e:
                self.logger.error(f"Failed to query with '{query_text}': {str(e)}")
                import traceback
                self.logger.error(traceback.format_exc())
        
        combined = sorted(all_results, key=lambda x: x.get("score", 0), reverse=True)[:limit]
        
        self.logger.info(f"Found {len(combined)} items from embedding database")
        return combined

    def _analyze_with_llm(self, url: str, tree: List[Dict[str, Any]], context_items: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        page_content = self._tree_to_markdown(tree)
        
        context_section = ""
        if context_items:
            context_section = "\n\n**Context from Embedding Database (Top 20 Results):**\n"
            for i, item in enumerate(context_items, 1):
                content = item.get("content", "")
                score = item.get("score", 0)
                
                context_section += f"{i}. [Score: {score:.3f}]\n"
                context_section += f"   {content}\n\n"
        
        prompt = UNIFIED_ANALYSIS_PROMPT.format(
            url=url,
            page_content=page_content[:30000]
        )
        
        if context_section:
            prompt += context_section
        
        self.logger.info("=" * 60, separator=False)
        self.logger.info("LLM ANALYSIS PROMPT", separator=False)
        self.logger.info("=" * 60, separator=False)
        self.logger.info(f"URL: {url}")
        self.logger.info(f"Page Content Length: {len(page_content)} chars")
        self.logger.info(f"Context Items: {len(context_items) if context_items else 0}")
        self.logger.info("=" * 60, separator=False)
        
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert web scraping analyst. Analyze DOM structures and create extraction recipes."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        
        result_text = response.choices[0].message.content
        
        self.logger.info("LLM Response received, parsing...")
        
        try:
            if result_text.strip().startswith("```json"):
                result_text = result_text.strip().replace("```json", "").replace("```", "").strip()
            elif result_text.strip().startswith("```"):
                result_text = result_text.strip().replace("```", "").strip()
            
            return json.loads(result_text)
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse LLM response: {str(e)}")
            self.logger.debug(f"Response text: {result_text[:500]}")
            return {"error": "Failed to parse LLM response", "raw_response": result_text}

    def execute(self, url: str, tree: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        self.logger.info(f"Analyzing extraction plan for: {url}")
        
        try:
            if not tree:
                self.logger.info("No tree provided - will scrape page (use tree from step1_scrape to avoid re-scraping)")
                self.logger.info("Scraping page to get tree structure...")
                with FirecrawlScraper(headless=True) as scraper:
                    result = scraper.scrape(url, scroll=True, store_embeddings=False)
                    if not result.get("success"):
                        return {"success": False, "error": result.get("error")}
                    tree = result.get("data", [])
            else:
                self.logger.info(f"Using provided tree structure ({len(tree)} root nodes)")
            
            self.logger.info("Querying embedding database for context...")
            context_items = self._query_embedding_database(url, limit=20)
            
            if not context_items:
                self.logger.info("No context items found. Running step2_chunk_store to store HTML chunks...")
                from agent.steps import Step2ChunkStore
                step2 = Step2ChunkStore()
                step2_result = step2.execute(url)
                if step2_result.get("success"):
                    self.logger.info(f"Step2 completed: {step2_result.get('chunks_count', 0)} chunks stored")
                    context_items = self._query_embedding_database(url, limit=20)
                else:
                    self.logger.warning(f"Step2 failed: {step2_result.get('error')}")
            
            if context_items:
                self.logger.info(f"Retrieved {len(context_items)} context items from database")
                self.logger.info("=" * 60)
                self.logger.info("TOP 20 RESULTS FROM EMBEDDING DATABASE:")
                self.logger.info("=" * 60)
                for i, item in enumerate(context_items, 1):
                    content = item.get("content", "")
                    score = item.get("score", 0)
                    
                    self.logger.info(f"\n[{i}] Score: {score:.3f}")
                    self.logger.info(f"     Content (first 500 chars): {content[:500]}")
                    if len(content) > 500:
                        self.logger.info(f"     ... (total length: {len(content)} chars)")
                self.logger.info("=" * 60)
            
            self.logger.info("Analyzing DOM structure with LLM (using context from embeddings)...")
            analysis = self._analyze_with_llm(url, tree, context_items)
            
            if "error" in analysis:
                return {"success": False, "error": analysis.get("error")}
            
            self.logger.info("=" * 60, separator=True)
            self.logger.info("EXTRACTION PLAN", separator=False)
            self.logger.info("=" * 60, separator=False)
            
            self.logger.info(f"\nStatus: {analysis.get('status', 'unknown')}")
            self.logger.info(f"Site Type: {analysis.get('site_type', 'unknown')}")
            self.logger.info(f"Confidence: {analysis.get('confidence', 0):.2f}")
            self.logger.info(f"Sample Items Found: {analysis.get('sample_items_found', 0)}")
            
            navigation_required = analysis.get("navigation_required", [])
            if navigation_required:
                self.logger.info(f"\n📋 NAVIGATION ACTIONS ({len(navigation_required)}):")
                for i, action in enumerate(navigation_required, 1):
                    self.logger.info(f"\n  [{i}] {action.get('action', 'unknown').upper()}")
                    self.logger.info(f"      Selector: {action.get('selector', 'N/A')}")
                    self.logger.info(f"      Description: {action.get('description', 'N/A')}")
                    if action.get('target_url'):
                        self.logger.info(f"      Target URL: {action.get('target_url')}")
                    self.logger.info(f"      Wait: {action.get('wait_ms', 0)}ms")
            
            extraction_recipe = analysis.get("extraction_recipe", {})
            if extraction_recipe:
                self.logger.info(f"\n📊 EXTRACTION RECIPE:")
                container = extraction_recipe.get("container_selector", "N/A")
                self.logger.info(f"  Container: {container}")
                
                fields = extraction_recipe.get("fields", {})
                self.logger.info(f"\n  Fields to Extract:")
                for field_name, field_config in fields.items():
                    selector = field_config.get("selector", "N/A")
                    method = field_config.get("method", "text")
                    self.logger.info(f"    - {field_name.upper()}:")
                    self.logger.info(f"        Selector: {selector}")
                    self.logger.info(f"        Method: {method}")
                    if field_config.get("attribute"):
                        self.logger.info(f"        Attribute: {field_config.get('attribute')}")
                    if field_config.get("regex"):
                        self.logger.info(f"        Regex: {field_config.get('regex')}")
            
            reasoning = analysis.get("reasoning", "")
            if reasoning:
                self.logger.info(f"\n💭 REASONING:")
                self.logger.info(f"  {reasoning}")
            
            plan_json = {
                "url": url,
                "status": analysis.get("status", "unknown"),
                "site_type": analysis.get("site_type", "unknown"),
                "confidence": analysis.get("confidence", 0),
                "sample_items_found": analysis.get("sample_items_found", 0),
                "navigation_required": navigation_required,
                "extraction_recipe": extraction_recipe,
                "reasoning": reasoning,
                "context_items_used": len(context_items) if context_items else 0
            }
            
            self.logger.info("=" * 60, separator=True)
            self.logger.info("EXTRACTION PLAN (JSON)", separator=True)
            self.logger.info(json.dumps(plan_json, indent=2))
            self.logger.info("=" * 60, separator=True)
            
            from pathlib import Path
            output_dir = Path(__file__).parent.parent.parent / "output"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            from urllib.parse import urlparse
            domain = urlparse(url).netloc.replace("www.", "").replace(".", "_")
            plan_file = output_dir / f"{domain}_extraction_plan.json"
            
            with open(plan_file, 'w', encoding='utf-8') as f:
                json.dump(plan_json, f, indent=2, default=str)
            
            self.logger.info(f"Plan saved to: {plan_file}")
            
            result = {
                "success": True,
                "url": url,
                "plan": plan_json,
                "plan_json": json.dumps(plan_json, indent=2),
                "plan_file": str(plan_file),
                "navigation_count": len(navigation_required),
                "fields_count": len(extraction_recipe.get("fields", {})),
                "confidence": analysis.get("confidence", 0)
            }
            
            self.step_storage.save_step_output(url, "step4_analyze_extraction_plan", result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Analysis failed: {str(e)}")
            return {"success": False, "error": str(e)}

