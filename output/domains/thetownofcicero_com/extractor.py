#!/usr/bin/env python3
"""Extractor for thetownofcicero_com - Auto-generated"""
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

SOURCE_URL = "https://thetownofcicero.com/government/board-meetings/"
OUTPUT_FILE = Path(__file__).parent / "output.json"

def parse_date(text):
    """Try multiple date formats."""
    formats = ["%m-%d-%Y", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y", "%Y-%m-%d"]
    for fmt in formats:
        try:
            return datetime.strptime(text.strip(), fmt).strftime("%Y-%m-%d")
        except: pass
    # Extract from filename like ToC_Agenda_1-13-2026.pdf
    match = re.search(r'(\d{1,2})-(\d{1,2})-(\d{4})', text)
    if match:
        m, d, y = match.groups()
        return f"{y}-{m.zfill(2)}-{d.zfill(2)}"
    return None

def extract():
    meetings = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(SOURCE_URL, wait_until="networkidle", timeout=30000)
        
        # Find all PDF links for agendas and minutes
        links = page.evaluate("""() => {
            return Array.from(document.querySelectorAll('a[href*=".pdf"]'))
                .map(a => ({text: a.innerText.trim(), href: a.href}));
        }""")
        
        for link in links:
            text = link.get('text', '').upper()
            href = link.get('href', '')
            
            # Determine meeting type
            if 'AGENDA' in text or 'AGENDA' in href.upper():
                meeting_type = 'AGENDA'
            elif 'MINUTE' in text or 'MINUTE' in href.upper():
                meeting_type = 'MINUTES'
            else:
                meeting_type = 'OTHER'
            
            # Extract date from URL or text
            date = parse_date(href) or parse_date(text)
            
            if date:
                meetings.append({
                    "source_url": SOURCE_URL,
                    "meeting_date": date,
                    "meeting_title": text or "Meeting Document",
                    "meeting_type": meeting_type,
                    "document_url": href
                })
        
        browser.close()
    
    # Save output
    OUTPUT_FILE.write_text(json.dumps(meetings, indent=2))
    print(f"Extracted {len(meetings)} items to {OUTPUT_FILE}")
    return meetings

if __name__ == "__main__":
    extract()