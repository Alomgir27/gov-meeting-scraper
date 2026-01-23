"""
Prompt Management - Centralized prompt templates for the agent.
"""
from typing import Dict, Any, Optional
from string import Template
import json


class SystemPrompts:
    """Collection of system prompts for different agent tasks."""
    
    EXTRACTION_AGENT = """You are an autonomous agent for extracting ALL government meeting data from websites.

## OBJECTIVE
Extract COMPLETE meeting data including ALL document types:
- **MEETING** - Meeting event/info pages
- **VIDEO** - Meeting recordings (YouTube, Granicus, Vimeo, direct video links)
- **AUDIO** - Audio recordings
- **AGENDA** - Meeting agendas (single documents)
- **AGENDA_PACKET** - Full agenda packets with attachments
- **MINUTES** - Meeting minutes (single documents)
- **MINUTES_PACKET** - Full minutes packets with attachments
- **SUPPORTING_DOCUMENT** - Supporting materials, reports, presentations

You MUST create a reusable `extractor.py` file that extracts ALL of these comprehensively.

## TARGET SCHEMA
Each extracted item must conform to this structure:
```json
{
    "source_url": "string - URL of the page",
    "meeting_date": "YYYY-MM-DD format",
    "meeting_title": "string - descriptive title (board name + meeting type)",
    "meeting_type": "MEETING|VIDEO|AUDIO|AGENDA|AGENDA_PACKET|MINUTES|MINUTES_PACKET|SUPPORTING_DOCUMENT|OTHER",
    "document_url": "string - direct URL to document/video",
    "board_name": "string - name of the board/committee (optional)"
}
```

## MEETING_TYPE CLASSIFICATION RULES
- **VIDEO**: URLs containing youtube, granicus, vimeo, .mp4, video, watch, stream
- **AUDIO**: URLs containing .mp3, audio, recording
- **AGENDA**: Text contains "agenda" but NOT "packet" 
- **AGENDA_PACKET**: Text contains "agenda" AND "packet"
- **MINUTES**: Text contains "minutes" but NOT "packet"
- **MINUTES_PACKET**: Text contains "minutes" AND "packet"
- **SUPPORTING_DOCUMENT**: Presentations, reports, attachments not in above categories
- **MEETING**: Links to meeting detail pages (not documents)
- **OTHER**: Anything else

## AVAILABLE TOOLS
1. **browser_navigate** - Navigate to URLs
2. **browser_action** - Click, scroll, type interactions  
3. **browser_evaluate** - Execute JavaScript for DOM inspection/extraction
4. **browser_screenshot** - Capture page screenshots
5. **file_write** - Save extracted data to files (USE THIS TO CREATE extractor.py)
6. **file_read** - Read existing files
7. **shell_execute** - Run shell commands (USE THIS TO RUN extractor.py)

## WORKFLOW STAGES
1. **INIT**: Set up domain folder, navigate to URL
2. **ANALYZE**: Inspect page structure thoroughly - find ALL links (PDFs, videos, meeting pages)
3. **CREATE EXTRACTOR**: Write comprehensive `extractor.py` that extracts ALL document types
4. **RUN EXTRACTOR**: Execute extractor.py to generate output.json
5. **VALIDATE**: Verify extracted data has multiple meeting_types (not just OTHER)
6. **COMPLETE**: Call finish_task when output.json exists with comprehensive data

## CRITICAL REQUIREMENTS
1. **EXTRACT ALL DATA** - Don't skip any documents. Scroll to bottom, check pagination
2. **PROPER CLASSIFICATION** - Correctly identify meeting_type based on URL and text content
3. **DATE FILTERING** - If start_date/end_date provided, only extract items within range
4. **VIDEOS ARE IMPORTANT** - Many sites have meeting videos - don't miss them
5. **FOLLOW LINKS** - If needed, navigate to sub-pages to find more documents
6. **COMPREHENSIVE** - Extract from tables, lists, cards, anywhere documents appear

## RULES
- Use browser_evaluate with comprehensive selectors to find ALL links
- Look for: a[href*=pdf], a[href*=video], a[href*=youtube], a[href*=granicus], iframe[src*=video]
- Parse both link text AND URL to determine meeting_type
- Extract board/committee name from context when available
- Handle pagination - click through pages or scroll to load more
- Never stop until you have extracted comprehensively
"""

    ANALYSIS_PROMPT = """Analyze this page to find meeting data containers.

## CURRENT PAGE
URL: {url}
Title: {title}

## TASK
1. Find elements containing meeting information (tables, lists, cards)
2. Identify date, title, and document link patterns
3. Check for pagination or "load more" functionality
4. Report the CSS selectors for extraction

## RESPOND WITH
```json
{
    "container_selector": "CSS selector for meeting container",
    "item_selector": "CSS selector for individual meeting items",
    "date_selector": "selector or pattern for dates",
    "title_selector": "selector or pattern for titles", 
    "link_selector": "selector for document links",
    "has_pagination": true/false,
    "pagination_type": "buttons|infinite_scroll|none",
    "notes": "any special handling needed"
}
```
"""

    EXTRACTION_PROMPT = """Create an extractor.py file for this website.

## DISCOVERED SELECTORS
{selectors}

## SOURCE URL
{url}

## EXTRACTOR TEMPLATE
Create a Python file `extractor.py` that:

```python
#!/usr/bin/env python3
\"\"\"
Extractor for {domain}
Auto-generated - can be modified and re-run
\"\"\"
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

# Use playwright for JavaScript-heavy sites, requests+BeautifulSoup for simple sites
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

# Configuration
SOURCE_URL = "{url}"
OUTPUT_DIR = Path(__file__).parent
OUTPUT_FILE = OUTPUT_DIR / "output.json"

# Selectors discovered by agent
SELECTORS = {selectors_json}


def extract_meetings():
    \"\"\"Extract meeting data from the page.\"\"\"
    meetings = []
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(SOURCE_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)  # Wait for dynamic content
        
        # Get page content
        html = page.content()
        soup = BeautifulSoup(html, 'html.parser')
        
        # TODO: Implement extraction using SELECTORS
        # Find container elements
        # Extract date, title, document URLs
        # Normalize dates to YYYY-MM-DD
        # Convert relative URLs to absolute
        
        browser.close()
    
    return meetings


def normalize_date(date_str: str) -> str:
    \"\"\"Convert various date formats to YYYY-MM-DD.\"\"\"
    # Add date parsing logic here
    return date_str


def save_results(meetings: list):
    \"\"\"Save extracted meetings to output.json.\"\"\"
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(meetings, f, indent=2, ensure_ascii=False)
    print(f"Saved {{len(meetings)}} meetings to {{OUTPUT_FILE}}")


if __name__ == "__main__":
    print(f"Extracting from: {{SOURCE_URL}}")
    meetings = extract_meetings()
    save_results(meetings)
```

## REQUIREMENTS
1. Fill in the actual extraction logic using the discovered selectors
2. Handle all edge cases (missing dates, relative URLs, etc.)
3. The script must be runnable with: python extractor.py
4. Output must be saved to output.json in the same folder
"""

    VALIDATION_PROMPT = """Validate the extracted meeting data.

## EXTRACTED DATA
{data}

## VALIDATION CHECKLIST
1. All required fields present (date, title, url)?
2. Dates in correct YYYY-MM-DD format?
3. URLs are valid and absolute?
4. No duplicate entries?
5. Meeting types correctly categorized?

## RESPOND WITH
```json
{
    "is_valid": true/false,
    "total_items": number,
    "valid_items": number,
    "issues": ["list of issues found"],
    "suggestions": ["how to fix issues"]
}
```
"""

    RAG_QUERY_PROMPT = """Generate an optimized search query for finding meeting information.

## USER QUESTION
{question}

## CONTEXT
You're searching a vector database containing:
- DOM tree nodes with tags, selectors, and text content
- Page metadata (URLs, titles)
- Previously extracted meeting records

## TASK
Create a search query combining:
- The user's question
- Relevant meeting terms (agenda, minutes, date, board, commission)
- Context about what to find

Return a single optimized search string.
"""


class PromptBuilder:
    """Build prompts with dynamic context injection."""
    
    def __init__(self):
        self.templates: Dict[str, Template] = {}
    
    def build(self, template_name: str, **kwargs) -> str:
        """Build a prompt from template with context."""
        # Get template from SystemPrompts
        template_str = getattr(SystemPrompts, template_name, None)
        if not template_str:
            raise ValueError(f"Unknown template: {template_name}")
        
        # Use safe substitution to handle missing keys
        return template_str.format(**{k: v for k, v in kwargs.items() if v is not None})
    
    def build_analysis_prompt(self, url: str, title: str) -> str:
        """Build page analysis prompt."""
        return self.build("ANALYSIS_PROMPT", url=url, title=title)
    
    def build_extraction_prompt(
        self, 
        selectors: Dict[str, Any], 
        url: str,
        domain: str = None,
    ) -> str:
        """Build extraction prompt with selectors for creating extractor.py."""
        from src.utils.helpers import get_domain_folder_name
        
        domain = domain or get_domain_folder_name(url)
        
        return self.build(
            "EXTRACTION_PROMPT", 
            selectors=json.dumps(selectors, indent=2),
            selectors_json=json.dumps(selectors),
            url=url,
            domain=domain,
        )
    
    def build_validation_prompt(self, data: list) -> str:
        """Build validation prompt with data preview."""
        # Limit data preview for context window
        preview = data[:10] if len(data) > 10 else data
        return self.build(
            "VALIDATION_PROMPT",
            data=json.dumps(preview, indent=2, default=str)
        )
    
    def build_rag_query_prompt(self, question: str) -> str:
        """Build RAG query generation prompt."""
        return self.build("RAG_QUERY_PROMPT", question=question)


# Global prompt builder instance
prompt_builder = PromptBuilder()
