from typing import Dict, Any, Optional
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.scrapers.main_scraper import FirecrawlScraper
from agent.embeddings.embedder import Embedder
from agent.storage.qdrant_store import QdrantStore
from agent.storage.step_storage import StepStorage
from agent.logger import Logger


class Step1Scrape:
    def __init__(self):
        self.logger = Logger("Step1Scrape")
        self.embedder = Embedder()
        self.qdrant_store = QdrantStore()
        self.step_storage = StepStorage()

    def execute(self, url: str, scroll: bool = True, store_embeddings: bool = False) -> Dict[str, Any]:
        self.logger.info(f"Scraping URL: {url}")
        
        previous_output = self.step_storage.get_step_output(url, "step1_scrape")
        if previous_output and previous_output.get("output", {}).get("success"):
            self.logger.info("Found previous step1 output, returning cached result")
            return previous_output["output"]
        
        try:
            with FirecrawlScraper(headless=True, embedder=None, qdrant_store=None) as scraper:
                result = scraper.scrape(url, scroll=scroll, store_embeddings=False)
                
                if not result["success"]:
                    self.logger.error(f"Scraping failed: {result.get('error')}")
                    return result
                
                html = result.get("html", "")
                tree = result.get("data", result.get("tree", []))
                
                def count_nodes(node_list):
                    count = 0
                    for node in node_list:
                        count += 1
                        if node.get("children"):
                            count += count_nodes(node["children"])
                    return count
                
                total_nodes = count_nodes(tree) if tree else 0
                
                self.logger.info(f"Scraped: {len(html)} chars HTML, {total_nodes} tree nodes")
                
                output = {
                    "success": True,
                    "url": url,
                    "html": html,
                    "html_size": len(html),
                    "tree_nodes": total_nodes,
                    "data": tree
                }
                
                self.step_storage.save_step_output(url, "step1_scrape", output)
                
                return output
                
        except Exception as e:
            self.logger.error(f"Scraping exception: {str(e)}")
            return {"success": False, "error": str(e)}

