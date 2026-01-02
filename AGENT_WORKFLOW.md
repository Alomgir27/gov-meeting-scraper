# AGENT WORKFLOW MEMO

## Goal
Autonomously scrape government meeting data from URLs stored in MongoDB.

## Workflow (Intelligent Context Gathering)

```mermaid
graph TD
    A[mongodb_get_pending_url] --> B{URL found?}
    B -->|No| Z[Exit]
    B -->|Yes| C[mongodb_update_url_status: processing]
    C --> D[browser_navigate: initial context]
    D --> E[Analyze: Need interactions?]
    E -->|Yes| F[browser_interact: scroll/click/load]
    E -->|No| G{Context sufficient?}
    F --> G
    G -->|No| H[step1_scrape + RAG: deep context]
    G -->|Yes| I[Generate config.json + extractor.py]
    H --> I
    I --> J[Import & call extract_meetings]
    J --> K{Meetings found?}
    K -->|Yes| L[mongodb_save_meetings]
    K -->|No| M[Log warning]
    L --> N[mongodb_update_url_status: done]
    M --> N
    N --> A
    D -.Error.-> O[mongodb_update_url_status: failed]
    F -.Error.-> O
    I -.Error.-> O
    J -.Error.-> O
```

## Steps (Code-centric)

1.  **Get Pending URL**: `mongodb_get_pending_url()`
    -   *If no URL, exit.*

2.  **Mark Processing**: `mongodb_update_url_status(url_id, "processing")`

3.  **Initial Context**: `browser_navigate(url, ...)`
    -   Get HTML + screenshot
    -   Store HTML in memory

4.  **Smart Interaction Decision**:
    -   Analyze screenshot + HTML structure
    -   Check for: year selectors, tabs, pagination, "Load More" buttons, hidden content
    -   Example interactions:
        - Click year dropdown → select recent year
        - Scroll to trigger lazy loading
        - Click "Meetings" tab
        - Fill date range filters

5.  **Execute Interactions** (if needed): `browser_interact(url, actions=[...])`
    -   Actions: `[{type: "click", selector: "#year-2024"}, {type: "scroll"}, ...]`
    -   Get updated HTML + screenshot
    -   Update HTML in memory

6.  **Context Sufficiency Check**:
    -   If meetings/links visible → proceed
    -   If still unclear → use RAG system

7.  **RAG Fallback** (optional): `step1_scrape(url)` → chunk → embed → query
    -   Only if interactions insufficient

8.  **Progressive Scraper Generation (Uses CORE Utilities)**:
    -   **8.1**: Find main container (where data lives)
    -   **8.2**: Find item selector (each meeting)
    -   **8.3**: Create config.json with just container + item
    -   **8.4**: Generate extractor.py using **EXISTING CORE**:
        - Import `MeetingMetadata` model
        - Import `extract_date_universal` (handles all date formats)
        - Import `extract_title` (handles all title patterns)
        - Import `extract_all_links` (auto-classifies agenda/minutes/video)
        - Import validators and cleaners
    -   Save to `agent/scrapers/configs/` and `agent/scrapers/extractors/`

9.  **Self-Healing Extraction** (max 3 attempts):
    -   **9.1**: Use `exec_python_code(code="...", html_content=html_from_step3, url=url)`
        - Code imports extractor function and calls it
        - DON'T use `run_python` on extractor files!
    -   **9.2**: Validate: `len(meetings) > 0`?
    -   **9.3**: If validation fails:
        - Analyze error (empty container? no items? no fields?)
        - Try different selector approach
        - Update config → regenerate extractor → retry
    -   **9.4**: Autonomous decision on which approach:
        - CSS selectors vs traversal vs regex vs text search
    -   **9.5**: If 3 attempts fail → accept 0 results

10. **Save**: `mongodb_save_meetings(url_id, url, meetings)`

11. **Cleanup**: `delete_file()` - Remove screenshots, test files

12. **Mark Done**: `mongodb_update_url_status(url_id, "done")`

12. **Error Handling**: Any failure → `mongodb_update_url_status(url_id, "failed", error)`

## Key Rules (AUTONOMOUS)
-   **Progressive**: Find container → items → fields (step-by-step)
-   **Self-Healing**: If extraction fails, try different approach (max 3 attempts)
-   **Intelligence**: Analyze before acting (like anti-bot detection)
-   **Efficiency**: Reuse HTML, no redundant calls
-   **Autonomy**: Make all decisions without confirmation
-   **Validation**: Check results after each extraction
-   **Cleanup**: Delete screenshots and test files before marking done
-   **Fallback**: RAG only when interactions insufficient
-   **Persistence**: Always update MongoDB status

## Critical Don'ts
-   ❌ **DON'T** use `run_python` on extractor files (they need parameters!)
-   ❌ **DON'T** call old RAG tools (step4, step5) - you have HTML already
-   ✅ **DO** use `exec_python_code` with `html_content` parameter
-   ✅ **DO** delete temp files before marking done

## To Run
`python agent/workflows/autonomous_scraper.py`
