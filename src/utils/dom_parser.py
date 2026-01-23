"""
Standard DOM Parser using BeautifulSoup.
Removes scripts/styles and converts DOM to simple JSON-serializable structure.
"""

import json
import asyncio
from bs4 import BeautifulSoup, NavigableString, Comment
from typing import Dict, Any, List, Optional
from pathlib import Path

# ============================================================================
# SIMPLE PARSER
# ============================================================================

# ============================================================================
# RULE BASED PARSER
# ============================================================================

class SimpleDOMParser:
    """
    Parses DOM based on content relevance.
    Keeps: Links, Inputs, Tables, Lists, Cards, Modals.
    Skips: Everything else (layout wrappers without relevant content).
    Wraps text nodes to ensure uniform Dict structure.
    """
    
    # Always keep these
    INTERACTIVE_TAGS = {'a', 'button', 'input', 'select', 'textarea', 'form', 'label'}
    STRUCTURE_TAGS = {'table', 'thead', 'tbody', 'tr', 'td', 'th', 'ul', 'ol', 'li', 'dl', 'dt', 'dd'}
    HEADING_TAGS = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p'} # Keep p for context? Use sparingly.
    
    # Keep divs/sections if they match these class patterns
    KEY_CLASSES = ['card', 'item', 'row', 'modal', 'calendar', 'agenda', 'meeting', 'list', 'grid', 'container', 'wrapper']
    
    # Explicitly Skip These (Noise)
    SKIP_IDS = {'google_translate_element', 'google-translate-container', 'accessibility-toolbar'}
    SKIP_CLASSES = {'goog-te-combo', 'skiptranslate', 'ae-exclude', 'ae-blurb-noaudio'}

    def parse_html(self, html: str, url: str = None) -> Dict[str, Any]:
        soup = BeautifulSoup(html, 'lxml')
        
        # 1. Remove noise
        for tag in soup(['script', 'style', 'noscript', 'meta', 'link', 'br', 'hr']):
            tag.decompose()
            
        # 2. Build Tree
        dom = self._walk(soup.body or soup)
        
        return {
            'metadata': {'url': url, 'title': soup.title.string if soup.title else ''},
            'dom': dom
        }

    def _walk(self, element) -> Optional[Dict]:
        # Text Node
        if isinstance(element, NavigableString):
            if isinstance(element, Comment):
                return None
            text = str(element)
            # Generic Text Cleaning (remove invisible chars)
            text = text.replace('\xa0', ' ').replace('\u200b', '')
            text = ' '.join(text.split())
            if text:
                return {'tag': 'text', 'text': text}
            return None
            
        # Element Node
        tag_name = element.name
        if not tag_name:
            return None
            
        # Filter Hidden Inputs
        if tag_name == 'input' and element.get('type') == 'hidden':
            return None
            
        # Collect Attributes (Functional only: href, action, input-related)
        attrs = {}
        target_attrs = ['href', 'src', 'action', 'method', 'value', 'name', 'type', 'placeholder', 'title', 'alt']
        for k, v in element.attrs.items():
            if k in target_attrs:
                val = v if isinstance(v, str) else ' '.join(v)
                if val.strip(): # Only keep non-empty attrs
                     attrs[k] = val
        
        # CHECK SKIPS (We still need to check class/id for Filtering NOISE, even if we don't output them)
        # But wait, User said "class will not work". 
        # But skipping 'google-translate' via class is still valid logic for ME (Parser), just don't show it to LLM.
        
        raw_id = element.get('id', '').lower()
        raw_classes = element.get('class', [])
        if isinstance(raw_classes, list): raw_classes = ' '.join(raw_classes)
        raw_classes = raw_classes.lower()
        
        if raw_id in self.SKIP_IDS: return None
        if any(skip in raw_classes for skip in self.SKIP_CLASSES): return None
        
        # Recursion
        children = []
        for child in element.children:
            res = self._walk(child)
            if res:
                children.append(res)
        
        # DECISION: Content Based Tree Shaking
        
        has_value = any(a in attrs for a in ['href', 'src', 'value', 'action'])
        is_semantic = tag_name in self.INTERACTIVE_TAGS or tag_name in self.STRUCTURE_TAGS or tag_name in ['iframe', 'svg']
        has_children = len(children) > 0
        
        if has_value or has_children or is_semantic:
            # Flatten Wrappers: If tag is div/span/section, has NO attrs, and 1 child -> RETURN CHILD
            if tag_name in ['div', 'span', 'section'] and not attrs and len(children) == 1:
                return children[0]
                
            node = {'tag': tag_name}
            if attrs: node['attrs'] = attrs
            if children: 
                node['children'] = children
                # Aggregate text
                texts = []
                for c in children:
                    if c.get('text'): texts.append(c['text'])
                if texts: node['text'] = ' '.join(texts)
                
            return node
            
        return None

# ============================================================================
# PUBLIC API COMPATIBILITY
# ============================================================================

def parse_url(url: str, save_to_file: str = None, use_stealth: bool = True, timeout: float = 30.0) -> Dict[str, Any]:
    # Reuse httpx/playwright if needed, but for now just error or use simple fetch
    # Assuming this is called by Step1 which passes HTML usually.
    # But CLI usage might call this.
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url)
            html = page.content()
            browser.close()
    except:
        import httpx
        html = httpx.get(url).text

    return parse_html(html, url, save_to_file)

async def parse_url_async(url: str, save_to_file: str = None, timeout: float = 30.0) -> Dict[str, Any]:
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url)
        html = await page.content()
        await browser.close()
    
    return parse_html(html, url, save_to_file)

def parse_html(html: str, url: str = None, save_to_file: str = None) -> Dict[str, Any]:
    parser = SimpleDOMParser()
    result = parser.parse_html(html, url)
    
    if save_to_file:
        Path(save_to_file).parent.mkdir(parents=True, exist_ok=True)
        with open(save_to_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            
    return result


# ============================================================================
# CLI
# ============================================================================

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python dom_parser.py <url> [output_file.json]")
        print("\nExamples:")
        print("  python dom_parser.py https://example.com")
        print("  python dom_parser.py https://example.com output.json")
        sys.exit(1)
    
    target_url = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    print(f"🔍 Fetching with stealth mode: {target_url}")
    parsed = parse_url(target_url, save_to_file=output_file)
    
    if output_file:
        print(f"✅ Saved to: {output_file}")
    else:
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
