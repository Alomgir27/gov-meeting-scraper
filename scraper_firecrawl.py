from playwright.sync_api import sync_playwright
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup, Comment, Tag
import json
import re


IGNORED_TAGS = {
    "script", "style", "nav", "footer", "header",
    "noscript", "svg", "canvas"
}

GENERIC_TEXT = {
    "click here", "read more", "view details",
    "watch now", "download", "learn more"
}


class Scraper:
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.playwright = None
        self.browser = None

    # -----------------------------
    # Context Manager
    # -----------------------------
    def __enter__(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled"]
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    # -----------------------------
    # Scrolling (container-aware)
    # -----------------------------
    def _scroll_to_bottom(self, page, pause=1200, max_rounds=40):
        scroll_container = page.evaluate_handle("""
            () => {
                const els = Array.from(document.querySelectorAll('*'));
                return els.find(el =>
                    el.scrollHeight > el.clientHeight &&
                    getComputedStyle(el).overflowY !== 'hidden'
                ) || document.scrollingElement;
            }
        """)

        def count_items():
            return page.evaluate("() => document.body.querySelectorAll('*').length")

        last_count = count_items()
        stable = 0

        for i in range(max_rounds):
            page.evaluate("(el) => el.scrollTop = el.scrollHeight", scroll_container)
            page.wait_for_timeout(pause)

            new_count = count_items()
            print(f"[scroll] round={i+1} items={new_count}")

            if new_count == last_count:
                stable += 1
                if stable >= 2:
                    print("Scroll complete")
                    break
            else:
                stable = 0
                last_count = new_count

        page.wait_for_timeout(2000)

    # -----------------------------
    # Noise Filters
    # -----------------------------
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

    # -----------------------------
    # HTML → Clean Tree
    # -----------------------------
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

        # Keep only stable attributes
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

    # -----------------------------
    # Main Scrape
    # -----------------------------
    def scrape(self, url: str, scroll: bool = True) -> Dict[str, Any]:
        try:
            context = self.browser.new_context()
            page = context.new_page()

            page.goto(url, timeout=60000)
            page.wait_for_load_state("domcontentloaded")

            if scroll:
                self._scroll_to_bottom(page)

            html = page.content()

            page.close()
            context.close()

            tree = self._parse_html_to_tree(html)

            return {"success": True, "data": tree}

        except Exception as e:
            return {"success": False, "error": str(e)}


# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    with Scraper(headless=False) as scraper:
        result = scraper.scrape(
            "https://elmwoodpark.org/290/Board-Meeting-Minutes",
            scroll=True
        )

        if result["success"]:
            with open("output.json", "w", encoding="utf-8") as f:
                json.dump(result["data"], f, indent=2, ensure_ascii=False)
            print("Saved output.json")
        else:
            print("Error:", result["error"])
