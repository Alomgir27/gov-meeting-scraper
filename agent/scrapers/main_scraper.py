from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup, Comment, Tag
import json
import re
from pathlib import Path
import uuid
from qdrant_client.models import PointStruct
import asyncio
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.browser import BrowserManager
from src.core.stealth import StealthConfig


IGNORED_TAGS = {
    "script", "style", "nav", "footer", "header",
    "noscript", "svg", "canvas"
}

GENERIC_TEXT = {
    "click here", "read more", "view details",
    "watch now", "download", "learn more"
}

NAVIGATION_SELECTORS = {
    "nav", "navigation", "menu", "header", "footer",
    "bubble-element", "bubble-r-container"
}


class FirecrawlScraper:
    def __init__(self, headless: bool = True, embedder=None, qdrant_store=None):
        self.headless = headless
        self.embedder = embedder
        self.qdrant_store = qdrant_store
        stealth_config = StealthConfig(
            use_proxy=False,
            randomize_viewport=True,
            user_agent_rotation=True
        )
        self.browser_manager = BrowserManager(stealth_config, headless=headless)
        self._loop = None
        self._loop_running = False

    def __enter__(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self.browser_manager.start())
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._loop:
            self._loop.run_until_complete(self.browser_manager.close())
            self._loop.close()

    async def _scroll_to_bottom(self, page, pause=1200, max_rounds=40):
        scroll_container = await page.evaluate_handle("""
            () => {
                const els = Array.from(document.querySelectorAll('*'));
                return els.find(el =>
                    el.scrollHeight > el.clientHeight &&
                    getComputedStyle(el).overflowY !== 'hidden'
                ) || document.scrollingElement;
            }
        """)

        async def count_items():
            return await page.evaluate("() => document.body.querySelectorAll('*').length")

        last_count = await count_items()
        stable = 0

        for i in range(max_rounds):
            await page.evaluate("(el) => el.scrollTop = el.scrollHeight", scroll_container)
            await page.wait_for_timeout(pause)

            new_count = await count_items()
            print(f"[scroll] round={i+1} items={new_count}")

            if new_count == last_count:
                stable += 1
                if stable >= 2:
                    print("Scroll complete")
                    break
            else:
                stable = 0
                last_count = new_count

        await page.wait_for_timeout(2000)

    def _is_hidden(self, element: Tag) -> bool:
        style = element.get("style", "")
        if "display:none" in style or "visibility:hidden" in style:
            return True
        if element.get("aria-hidden") == "true":
            return True
        return False

    def _is_noise_text(self, text: str) -> bool:
        t = text.lower().strip()
        return len(t) < 3 or t in GENERIC_TEXT

    def _generate_selector(self, element: Tag) -> str:
        if element.get("id"):
            return f"#{element['id']}"

        classes = element.get("class")
        if classes:
            return f"{element.name}." + ".".join(classes)

        return element.name

    def _extract_clean_value(self, element: Tag) -> Optional[str]:
        if element.name == "a" and element.get("href"):
            return element["href"]

        if element.name in ("input", "textarea"):
            return (element.get("value") or element.get("placeholder") or "").strip() or None

        if element.name == "img":
            return element.get("alt") or element.get("src")

        text = element.get_text(strip=True)
        if text and not self._is_noise_text(text):
            return text[:300]

        return None

    def _extract_text_from_tree(self, node: Dict[str, Any]) -> str:
        parts = []
        if node.get("value"):
            parts.append(node["value"])
        if node.get("children"):
            for child in node["children"]:
                child_text = self._extract_text_from_tree(child)
                if child_text:
                    parts.append(child_text)
        return " ".join(parts).strip()

    def _is_navigation_element(self, selector: str, tag: str) -> bool:
        selector_lower = selector.lower()
        for nav_term in NAVIGATION_SELECTORS:
            if nav_term in selector_lower:
                return True
        return tag in ("nav", "header", "footer")

    def _is_meaningful_content(self, value: str, tag: str) -> bool:
        value_lower = value.lower().strip()
        if len(value_lower) < 15:
            return False
        
        meaningful_indicators = [
            "meeting", "agenda", "date", "time", "location",
            "board", "commission", "hearing", "session",
            "202", "january", "february", "march", "april",
            "may", "june", "july", "august", "september",
            "october", "november", "december"
        ]
        
        return any(indicator in value_lower for indicator in meaningful_indicators)

    def _store_tree_nodes(self, tree: List[Dict[str, Any]], url: str):
        if not self.embedder or not self.qdrant_store:
            return

        try:
            node_data = []
            seen_values = set()
            
            def collect_nodes(node: Dict[str, Any], parent_tag: str = "", parent_selector: str = ""):
                value = node.get("value", "")
                tag = node.get("tag", "")
                selector = node.get("selector", "")
                
                if not value:
                    if node.get("children"):
                        for child in node["children"]:
                            collect_nodes(child, tag, selector)
                    return

                text = value.strip()
                if len(text) < 10:
                    if node.get("children"):
                        for child in node["children"]:
                            collect_nodes(child, tag, selector)
                    return

                if self._is_navigation_element(selector, tag):
                    if node.get("children"):
                        for child in node["children"]:
                            collect_nodes(child, tag, selector)
                    return

                value_normalized = text.lower()[:150]
                if value_normalized in seen_values:
                    if node.get("children"):
                        for child in node["children"]:
                            collect_nodes(child, tag, selector)
                    return
                
                seen_values.add(value_normalized)

                full_selector = f"{parent_selector} > {selector}" if parent_selector else selector
                context_text = f"{tag} {text}" if tag else text
                
                node_data.append({
                    "value": value,
                    "tag": tag,
                    "selector": selector,
                    "full_selector": full_selector,
                    "parent_tag": parent_tag,
                    "text": text[:500],
                    "context": context_text[:500],
                    "is_meaningful": self._is_meaningful_content(value, tag)
                })

                if node.get("children"):
                    for child in node["children"]:
                        collect_nodes(child, tag, selector)

            for node in tree:
                collect_nodes(node)

            if not node_data:
                print("No nodes with values to store")
                return

            meaningful_count = sum(1 for item in node_data if item.get("is_meaningful"))
            print(f"Processing {len(node_data)} nodes for embedding ({meaningful_count} meaningful)...")
            
            node_data.sort(key=lambda x: (not x.get("is_meaningful", False), x.get("value", "")))
            
            texts = [item.get("context", item["text"]) for item in node_data]
            embeddings = self.embedder.embed_batch(texts)
            
            print(f"Creating {len(embeddings)} embeddings...")
            
            points = []
            for i, (item, embedding) in enumerate(zip(node_data, embeddings)):
                point_id = str(uuid.uuid4())
                payload = {
                    "url": url,
                    "value": item["value"],
                    "tag": item["tag"],
                    "selector": item["selector"],
                    "full_selector": item.get("full_selector", item["selector"]),
                    "parent_tag": item.get("parent_tag", ""),
                    "text": item["text"],
                    "context": item.get("context", item["text"]),
                    "type": "tree_node",
                    "is_meaningful": item.get("is_meaningful", False)
                }
                points.append(
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload=payload
                    )
                )
                
                if (i + 1) % 100 == 0:
                    print(f"Prepared {i + 1}/{len(node_data)} points...")

            print(f"Storing {len(points)} points in Qdrant...")
            self.qdrant_store.client.upsert(
                collection_name=self.qdrant_store.collection_name,
                points=points
            )
            print(f"Successfully stored {len(points)} tree nodes")

        except Exception as e:
            print(f"Warning: Failed to store tree nodes: {str(e)}")
            import traceback
            traceback.print_exc()

    def _html_to_tree(self, element: Tag) -> Optional[Dict[str, Any]]:
        if not isinstance(element, Tag):
            return None

        if element.name in IGNORED_TAGS:
            return None

        if self._is_hidden(element):
            return None

        value = self._extract_clean_value(element)
        children = []

        for child in element.children:
            if isinstance(child, Tag):
                node = self._html_to_tree(child)
                if node:
                    children.append(node)

        if not value and not children:
            return None

        node = {
            "tag": element.name,
            "selector": self._generate_selector(element)
        }

        if element.get("class"):
            node["class"] = " ".join(element["class"])

        if value:
            node["value"] = value

        if children:
            node["children"] = children

        return node

    def _parse_html_to_tree(self, html: str) -> List[Dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")

        for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
            c.extract()

        root = soup.body or soup.html
        tree = []

        if root:
            node = self._html_to_tree(root)
            if node:
                tree.append(node)

        return tree

    def scrape(self, url: str, scroll: bool = True, store_embeddings: bool = True) -> Dict[str, Any]:
        try:
            return self._loop.run_until_complete(self._scrape_async(url, scroll, store_embeddings))
        except Exception as e:
            print(f"Browser scraping failed: {e}. Switching to HTTP fallback.")
            return self._scrape_fallback(url)

    def _scrape_fallback(self, url: str) -> Dict[str, Any]:
        """Fallback using standard urllib if browser/playwright fails."""
        print(f"Executing HTTP fallback for: {url}")
        import urllib.request
        import ssl
        
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=30) as response:
                html = response.read().decode('utf-8', errors='ignore')
            
            tree = self._parse_html_to_tree(html)
            
            # Note: Embeddings not processed in fallback to keep it simple/fast
            
            return {"success": True, "data": tree, "html": html, "url": url, "method": "fallback"}
        except Exception as e:
            return {"success": False, "error": f"Fallback extraction failed: {str(e)}"}

    async def _scrape_async(self, url: str, scroll: bool = True, store_embeddings: bool = True) -> Dict[str, Any]:
        try:
            page = await self.browser_manager.new_page()
            
            await page.goto(url, wait_until='domcontentloaded', timeout=60000)
            try:
                await page.wait_for_load_state("networkidle", timeout=10000)
            except:
                pass

            if scroll:
                await self._scroll_to_bottom(page)
                await page.wait_for_timeout(2000)

            html = await page.content()
            await page.close()

            tree = self._parse_html_to_tree(html)

            if store_embeddings and self.embedder and self.qdrant_store:
                self._store_tree_nodes(tree, url)

            return {"success": True, "data": tree, "html": html, "url": url, "method": "browser"}

        except Exception as e:
            raise e

