"""
Scraper generation prompt template for autonomous agent.
"""

SCRAPER_GENERATION_PROMPT = """You are creating a meeting data scraper using the EXISTING CORE EXTRACTION SYSTEM.

## CONTEXT
- URL: {url}
- Date Range: {start_date} to {end_date}
- HTML snippet (cleaned, focused on tables/lists/meeting content):
{page_context}

## CORE SYSTEM (Already Available - USE IT!)
You have access to powerful extraction utilities:
- **MeetingMetadata**: Pydantic model with fields (date, title, meeting_url, agenda_url, minutes_url)
- **extract_date_universal**: Auto-extracts dates from any format
- **extract_title**: Auto-extracts meeting titles
- **extract_all_links**: Auto-classifies links (agenda/minutes/video)
- **validate_meeting_data**: Validates extracted data
- **deduplicate_meetings**: Removes duplicates

## PROGRESSIVE DISCOVERY (Do NOT skip steps)

### STEP 1: Find Main Container
Where is the meeting data located?
- Look for: `<table>`, `<div class="meetings">`, `<ul class="calendar">`, etc.
- Test mentally: Does this selector exist? Does it contain multiple items?
- **Output**: container_selector (e.g., `"table.meetings tbody"`, `"div.agenda-list"`)

### STEP 2: Find Item Selector
Within the container, what represents ONE meeting?
- Look for: `<tr>`, `<div class="meeting-item">`, `<li>`, etc.
- Test mentally: Does each item have date/title/links?
- **Output**: item_selector (e.g., `"tr"`, `"div.meeting-item"`)

### STEP 3: Generate Config
```json
{
  "container": "STEP1_RESULT",
  "item": "STEP2_RESULT"
}
```

### STEP 4: Generate Python Code (USE CORE UTILITIES!)
Write `extract_meetings()` function that:
1. Uses BeautifulSoup to parse HTML
2. Finds container and items using config
3. **Uses core utilities** for extraction (dates, titles, links)
4. Returns list of **MeetingMetadata** objects

**TEMPLATE (MUST USE THIS STRUCTURE):**
```python
import sys
sys.path.insert(0, 'src')

from bs4 import BeautifulSoup
from typing import List

# Import CORE extraction utilities (already exist!)
from src.storage.meeting_models import MeetingMetadata
from src.extractors.date_parser import is_date_in_range
from src.extractors.universal.date_extractor import extract_date_universal
from src.extractors.universal.text_extractor import extract_title
from src.extractors.link_enhancer import extract_all_links
from src.extractors.validators import validate_meeting_data
from src.utils.text_cleaner import clean_title

def extract_meetings(html: str, base_url: str, start_date: str, end_date: str, config: dict) -> List[MeetingMetadata]:
    \"\"\"Extract meetings using CORE utilities - PROGRESSIVE DISCOVERY.\"\"\"
    soup = BeautifulSoup(html, 'lxml')
    meetings = []
    
    # Step 1: Find container - try multiple strategies
    container = None
    
    # Strategy 1: Use config selector
    container = soup.select_one(config['container'])
    
    # Strategy 2: If not found, try finding tables with meeting keywords
    if not container:
        tables = soup.find_all('table')
        for table in tables:
            text = table.get_text().lower()
            if any(keyword in text for keyword in ['meeting', 'agenda', 'minutes', 'date']):
                container = table
                break
    
    if not container:
        return []
    
    # Step 2: Find items
    items = container.select(config['item'])
    
    # Step 3: Extract using CORE utilities
    for item in items:
        # Skip header rows
        if item.find('th'):
            continue
        
        # Use extract_date_universal (handles all date formats!)
        date = extract_date_universal(item, soup)
        if not date or not is_date_in_range(date, start_date, end_date):
            continue
        
        # Use extract_title (handles all title patterns!)
        title = extract_title(item, date)
        title = clean_title(title) or f"Meeting on {date}"
        
        # Use extract_all_links (auto-classifies agenda/minutes/video!)
        links = extract_all_links(item, base_url)
        
        # Use validate_meeting_data
        if validate_meeting_data(date, title, links):
            meetings.append(MeetingMetadata(
                date=date,
                title=title,
                meeting_url=links.get('video'),
                agenda_url=links.get('agenda'),
                minutes_url=links.get('minutes')
            ))
    
    return meetings
```

## OUTPUT FORMAT

**CONFIG (JSON):**
```json
{
  "container": "...",
  "item": "..."
}
```

**PYTHON CODE:** (Use the template above, just change container/item selectors)

Return ONLY JSON config and Python code. No explanations.
"""

SCRAPER_EXECUTION_PROMPT = """Execute the generated scraper:

1. Use browser_navigate to get full HTML
2. Load config from: {config_file}
3. Load functions from: {functions_file}
4. Call extract_meetings(html, base_url, start_date, end_date, config)
5. Return extracted meetings

URL: {url}
Date range: {start_date} to {end_date}
"""

