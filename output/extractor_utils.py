#!/usr/bin/env python3
"""
Shared utilities for government meeting extractors.
Import these in your extractor.py to avoid code duplication.

Usage in extractor.py:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from extractor_utils import *
"""
import re
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable

# Month name mappings
MONTHS = {
    'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5, 'june': 6,
    'july': 7, 'august': 8, 'september': 9, 'october': 10, 'november': 11, 'december': 12,
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6, 'jul': 7,
    'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
}


def log(msg: str) -> None:
    """Print timestamped log message."""
    print(f"[LOG] {msg}", flush=True)


def parse_date(text: str) -> Optional[str]:
    """
    Parse various date formats and return YYYY-MM-DD string.
    
    Handles:
    - Month DD, YYYY (January 15, 2024)
    - Mon DD, YYYY (Jan 15, 2024) 
    - Mon-DD-YYYY in URLs (Jan-15-2024)
    - MM/DD/YYYY or MM-DD-YYYY
    - MM-DD-YY_filename patterns
    - YYYY-MM-DD (ISO format)
    
    Returns None if no valid date found.
    """
    if not text:
        return None
    text = str(text).lower().strip()
    
    # Month name patterns: "January 15, 2024" or "Jan 15, 2024"
    m = re.search(
        r'(january|february|march|april|may|june|july|august|september|october|november|december|'
        r'jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.?\s*(\d{1,2}),?\s+(\d{4})', 
        text
    )
    if m:
        month = MONTHS.get(m.group(1).replace('.', ''), 0)
        day, year = int(m.group(2)), int(m.group(3))
        if month and 1 <= day <= 31 and 1990 <= year <= 2100:
            return f"{year}-{month:02d}-{day:02d}"
    
    # URL pattern: "Jan-15-2024" or "jan-15-council"
    m = re.search(r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)-(\d{1,2})[-_](\d{4})?', text)
    if m:
        month = MONTHS.get(m.group(1), 0)
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else datetime.now().year
        if month and 1 <= day <= 31:
            return f"{year}-{month:02d}-{day:02d}"
    
    # Numeric: MM/DD/YYYY or MM-DD-YYYY
    m = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', text)
    if m:
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= a <= 12 and 1 <= b <= 31 and 1990 <= year <= 2100:
            return f"{year}-{a:02d}-{b:02d}"
    
    # Filename pattern: MM-DD-YY_something
    m = re.search(r'(\d{1,2})-(\d{1,2})-(\d{2})_', text)
    if m:
        a, b, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        year = 2000 + yy if yy < 50 else 1900 + yy
        if 1 <= a <= 12 and 1 <= b <= 31:
            return f"{year}-{a:02d}-{b:02d}"
    
    # ISO: YYYY-MM-DD
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1990 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year}-{month:02d}-{day:02d}"
    
    return None


def classify_document(text: str, url: str) -> str:
    """
    Classify document type based on text and URL.
    
    Returns one of:
    - VIDEO: Meeting recordings
    - AGENDA: Agenda documents
    - AGENDA_PACKET: Full agenda with attachments
    - MINUTES: Meeting minutes
    - MINUTES_PACKET: Full minutes with attachments
    - SUPPORTING_DOCUMENT: Other meeting attachments
    """
    combined = ((text or '') + ' ' + (url or '')).upper()
    
    # Video detection
    if any(x in combined for x in ['YOUTUBE', 'VIMEO', 'GRANICUS', 'VIDEO', '.MP4', 'WATCH', 'STREAM', 'RECORDING']):
        return 'VIDEO'
    
    # Packets (check before single docs)
    if 'PACKET' in combined:
        if 'MINUTE' in combined:
            return 'MINUTES_PACKET'
        return 'AGENDA_PACKET'
    
    # Single documents
    if 'MINUTE' in combined:
        return 'MINUTES'
    if 'AGENDA' in combined:
        return 'AGENDA'
    
    return 'SUPPORTING_DOCUMENT'


def create_date_filter(start_date: str = None, end_date: str = None) -> Callable[[str], bool]:
    """Create a date filter function."""
    def is_in_range(date_str: str) -> bool:
        if not date_str:
            return True
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
            if start_date and date < datetime.strptime(start_date, "%Y-%m-%d"):
                return False
            if end_date and date > datetime.strptime(end_date, "%Y-%m-%d"):
                return False
            return True
        except:
            return True
    return is_in_range


def save_results(items: list, output_file: Path, exit_on_empty: bool = True) -> None:
    """Save extraction results and print summary."""
    items.sort(key=lambda x: x.get('meeting_date') or '0', reverse=True)
    output_file.write_text(json.dumps(items, indent=2))
    
    print(f"Extracted {len(items)} meeting items")
    if items:
        types = {}
        for i in items:
            t = i.get('meeting_type', 'UNKNOWN')
            types[t] = types.get(t, 0) + 1
        print("By type:", types)
    else:
        print("WARNING: No items extracted.")
        if exit_on_empty:
            sys.exit(1)


# JavaScript for extracting meeting patterns from DOM
JS_EXTRACT_MEETINGS = r'''() => {
    const results = [];
    const selectors = ['tr', '[class*=meeting]', '[class*=agenda]', 'li', '.card', '[class*=item]', '[class*=event]'];
    
    selectors.forEach(sel => {
        document.querySelectorAll(sel).forEach(row => {
            const text = row.innerText || '';
            const hasDate = /\d{1,2}[\/-]\d{1,2}[\/-]\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{1,2},?\s*\d{4}/i.test(text);
            if (!hasDate) return;
            
            row.querySelectorAll('a[href]').forEach(a => {
                const href = a.href || '';
                const linkText = a.innerText?.trim() || '';
                if (/\.pdf|agenda|minute|packet|video|youtube|granicus|vimeo|legistar|meeting/i.test(href + ' ' + linkText)) {
                    if (href.startsWith('http')) {
                        results.push({ctx: text.substring(0, 200), text: linkText.substring(0, 100), href: href});
                    }
                }
            });
        });
    });
    return results;
}'''

JS_FALLBACK_EXTRACT = r'''() => {
    const results = [];
    document.querySelectorAll('a[href]').forEach(a => {
        const href = a.href || '';
        const txt = a.innerText?.trim() || '';
        if (/\.pdf|agenda|minute|meeting|video/i.test(href + ' ' + txt) && href.startsWith('http')) {
            const ctx = a.closest('tr,li,div,section')?.innerText?.substring(0, 200) || txt;
            results.push({ctx: ctx, text: txt.substring(0, 100), href: href});
        }
    });
    return results;
}'''
