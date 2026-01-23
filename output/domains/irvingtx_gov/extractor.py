#!/usr/bin/env python3
"""Extractor for https://irvingtx.gov/agendas"""
import sys
from pathlib import Path

# Import shared utilities - resolve to absolute path
SCRIPT_DIR = Path(__file__).resolve().parent
UTILS_DIR = SCRIPT_DIR.parent.parent  # output/
sys.path.insert(0, str(UTILS_DIR))
from extractor_utils import (
    log, parse_date, classify_document, create_date_filter, 
    save_results, JS_EXTRACT_MEETINGS, JS_FALLBACK_EXTRACT
)
from playwright.sync_api import sync_playwright

URL = "https://irvingtx.gov/agendas"
OUTPUT = SCRIPT_DIR / "output.json"
date_filter = create_date_filter("2024-01-01", "2026-12-31")


def extract():
    items, seen = [], set()
    log(f"Starting extraction from {URL}")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        page = browser.new_page()
        log("Browser launched, navigating...")
        
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)
            log(f"Page loaded: {page.title()}")
            
            # Scroll to load dynamic content
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(1000)
            log("Scrolling complete")
            
            # Get page info
            info = page.evaluate("""() => ({
                url: location.href,
                links: document.querySelectorAll('a[href]').length,
                tables: document.querySelectorAll('table').length,
                iframes: Array.from(document.querySelectorAll('iframe')).map(f=>f.src)
            })""")
            log(f"Page: {info.get('links',0)} links, {info.get('tables',0)} tables, iframes: {info.get('iframes',[])}")
            
            # Extract with standard JS
            data = page.evaluate(JS_EXTRACT_MEETINGS)
            log(f"Found {len(data)} raw items")
            
            # Fallback if empty
            if not data:
                log("Trying fallback extraction...")
                data = page.evaluate(JS_FALLBACK_EXTRACT)
                log(f"Fallback found {len(data)} items")
            
            # Process results
            for m in data:
                href = m.get("href", "")
                if not href or href in seen:
                    continue
                seen.add(href)
                
                ctx = m.get("ctx", "")
                date = parse_date(ctx) or parse_date(href)
                if not date_filter(date):
                    continue
                
                title = m.get("text", "") or ctx[:60]
                items.append({
                    "source_url": URL,
                    "meeting_date": date,
                    "meeting_title": title,
                    "meeting_type": classify_document(m.get("text", ""), href),
                    "document_url": href
                })
            
            log(f"After filtering: {len(items)} items")
            
        except Exception as e:
            log(f"ERROR: {e}")
            raise
        finally:
            browser.close()
    
    save_results(items, OUTPUT)


if __name__ == "__main__":
    extract()