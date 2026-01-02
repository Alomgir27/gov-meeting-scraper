"""
LLM Prompts for AI Discovery Pipeline - Focused on LinkInfo extraction.
"""

# ==========================================
# STEP 1: ANALYZE - Find meeting data sources
# ==========================================
ANALYZE_PROMPT = """You are analyzing a government website to find meeting/agenda data.

**Page Content (Markdown):**
{page_content}

**Your Goal:** Find where meeting documents (agendas, minutes, videos) are listed and how to extract:
- **url**: Link to the document (PDF, video, etc.)
- **title**: Meeting title (e.g., "City Council Meeting", "Planning Commission")
- **date**: Meeting date
- **category_type**: Document type (agenda, minutes, video, packet)

**Analysis Steps:**
1. Look for repeating patterns of meeting items (tables, lists, cards)
2. Identify if navigation is needed (year tabs, "View All" buttons, pagination)
3. Find CSS selectors for the container and fields

**IMPORTANT:** 
- Look for repetitive rows/cards containing dates (e.g., "Jan 15, 2024").
- Exclude navigation menus, generic lists (like "How Do I", "Departments"), and sidebar links.
- "no_data" is better than wrong data. If you don't see dates + meeting titles, say so.
- Common patterns: `.catAgendaRow`, `table tr`, `.meeting-item`, `.card`
- For dates: look for patterns like "January 15, 2024", "01/15/2024", "2024-01-15"

Respond with JSON only:
{{
    "has_meeting_data": true/false,
    "needs_navigation": true/false,
    "site_type": "civicplus|granicus|legistar|primegov|custom",
    "navigation_actions": [
        {{
            "action_type": "click|scroll|wait",
            "selector": "CSS selector",
            "description": "why this action is needed",
            "priority": 1-10
        }}
    ],
    "container_selector": "CSS selector for meeting item container",
    "data_fields": {{
        "url": {{"selector": "a", "method": "href"}},
        "title": {{"selector": ".title, h3", "method": "text"}},
        "date": {{"selector": ".date, time", "method": "text"}},
        "category_type": {{"selector": "span.type", "method": "text", "default": "meeting"}}
    }},
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}
"""

# ==========================================
# STEP 2: NAVIGATE - Decide what to click
# ==========================================
NAVIGATE_PROMPT = """You are navigating a government website to reveal meeting data.

**Current Page Content:**
{page_content}

**Actions Already Taken:**
{actions_taken}

**Your Goal:** Decide the NEXT navigation action to reveal more meeting data.

Priority Order:
1. Click "View All" or "Agenda Center" links (reveals all meetings)
2. Click year tabs for current/recent years (2024, 2025)
3. Click pagination to get more pages
4. Click "Load More" buttons
5. Expand collapsed sections

Respond with JSON only:
{{
    "action_needed": true/false,
    "next_action": {{
        "action_type": "click|scroll|wait|done",
        "selector": "CSS selector or null",
        "description": "what this does"
    }},
    "reasoning": "why this action"
}}

If no more navigation is needed, set action_type to "done".
"""

# ==========================================
# STEP 3: VERIFY - Confirm data extraction works
# ==========================================
VERIFY_PROMPT = """You are verifying that meeting data can be extracted from this page.

**Extracted Samples:**
{samples}

**Expected Fields:**
- url: Link to document (PDF, video page, etc.)
- title: Meeting name or description  
- date: Meeting date in any format
- category_type: agenda, minutes, video, packet, or other

**Verify:**
1. Do these samples contain valid meeting data?
2. Are the extracted fields correct?
3. What is the confidence level?

Respond with JSON only:
{{
    "is_valid": true/false,
    "fields_found": {{
        "url": true/false,
        "title": true/false,
        "date": true/false,
        "category_type": true/false
    }},
    "improvements": [
        {{"field": "date", "issue": "selector not finding date", "suggestion": "try .meeting-date instead"}}
    ],
    "confidence": 0.0-1.0,
    "reasoning": "explanation"
}}
"""

# ==========================================
# UNIFIED ANALYSIS - Single comprehensive analysis
# ==========================================
UNIFIED_ANALYSIS_PROMPT = """Analyze this government website to create a complete extraction recipe for meeting data.

**Page URL:** {url}

**Page Content (Clean Markdown):**
{page_content}

**Target Data (LinkInfo):**
- url: Document link (PDF, video, etc.)
- title: Meeting title
- date: Meeting date
- category_type: agenda, minutes, video, packet

**CRITICAL - Data Detection Priority (READ CAREFULLY):**
1. **FIRST CHECK:** Is all meeting data already visible in a TABLE on the page?
   - Look for `<table>`, `<tbody>`, `<tr>`, `<td>` elements in the page content
   - Check if table rows contain MULTIPLE rows with dates, titles, and links
   - **IF YOU SEE A TABLE WITH MULTIPLE ROWS OF DATA, status MUST be "ready" (NO navigation needed)**
   - **ONLY use "needs_navigation" if the table shows FEW items (like 5) and there's a "View All" button that clearly expands it**
   
2. **ONLY IF DATA NOT VISIBLE OR TABLE IS INCOMPLETE:** Then check for navigation:
   - "View All" / "View All Agendas" buttons (ONLY if table shows limited items)
   - Pagination controls (ONLY if table is paginated)
   - Year/Month tabs
   - "Load More" buttons
   - Collapsed sections

**Your Task:**
1. **FIRST:** Count how many table rows (`<tr>`) are visible in the page content
2. **IF 10+ rows visible:** Status = "ready", NO navigation needed
3. **IF < 5 rows AND "View All" button exists:** Status = "needs_navigation", add click action
4. **IF table is paginated:** Status = "needs_navigation", add pagination action
5. Find CSS selectors for table rows/containers (e.g., `table tbody tr`, `table tr`)
6. Find CSS selectors for navigation elements (ONLY if navigation is actually needed)
7. Determine CSS selectors for each field (url, title, date, category_type)

**Common Patterns:**
- **Tables (NO navigation needed if all data visible):**
  - `table tbody tr` - table rows with meeting data
  - `table tr td` - table cells containing dates, titles, links
  - `tbody tr` - table rows in tbody
  - **If table shows 10+ rows with dates/titles, use status "ready" with container_selector like `table tbody tr` or `table tr`**
  - **Example:** If page_content shows multiple `<tr>` elements with dates like "January 15, 2024", "February 20, 2024", etc., status = "ready"
  
- **CivicPlus:** `.widgetViewAll`, `.catAgendaRow`, year tabs, pagination with `[aria-label='Next Page']`
- **Granicus:** `table.meeting-list`, `tr`, pagination links
- **Legistar:** `.rgMasterTable`, `table`  
- **Custom:** `ul li`, `.card`, `.meeting-item`

**CRITICAL DECISION RULE:**
1. **Count visible table rows in page_content** - look for `<tr>` tags or table row patterns
2. **If 10+ rows found:** Status = "ready", navigation_required = []
3. **If < 5 rows AND "View All" button visible:** Status = "needs_navigation", add click action
4. **If table exists but pagination controls visible:** Status = "needs_navigation", add pagination action
5. **If NO table found:** Status = "needs_navigation" or "no_data" depending on what's visible

**IMPORTANT:** When you see `table tbody tr` in the container_selector, this usually means the data is already in a table. Check the page_content to see if there are multiple rows. If yes, status should be "ready".

Respond with this exact JSON structure:
{{
    "status": "ready|needs_navigation|no_data",
    "site_type": "civicplus|granicus|legistar|primegov|custom",
    "confidence": 0.0-1.0,
    
    "navigation_required": [
        {{
            "action": "click|navigate|paginate",
            "selector": "CSS selector for click (e.g., .widgetViewAll, [aria-label='Next Page'])",
            "target_url": "full URL to navigate to if this is a link",
            "description": "What this action does (e.g., 'Click View All to show all agendas', 'Handle pagination')",
            "wait_ms": 2000,
            "is_pagination": false
        }}
    ],
    
    "extraction_recipe": {{
        "container_selector": ".catAgendaRow",
        "fields": {{
            "url": {{
                "selector": "a[href*='.pdf'], a[href*='View']",
                "method": "href",
                "attribute": "href"
            }},
            "title": {{
                "selector": ".catAgendaRow, h3, .title",
                "method": "text"
            }},
            "date": {{
                "selector": "time, .date, td:first-child",
                "method": "text",
                "regex": "\\\\d{{1,2}}/\\\\d{{1,2}}/\\\\d{{4}}|\\\\w+ \\\\d{{1,2}},? \\\\d{{4}}"
            }},
            "category_type": {{
                "selector": "a",
                "method": "text_contains",
                "mapping": {{
                    "agenda": ["agenda", "Agenda"],
                    "minutes": ["minutes", "Minutes"],
                    "video": ["video", "Video", "watch"],
                    "packet": ["packet", "Packet"]
                }}
            }}
        }}
    }},
    
    "sample_items_found": 5,
    "reasoning": "Found CivicPlus agenda center. MUST click 'View All' button first, then handle pagination to get all ~267 items."
}}
"""
