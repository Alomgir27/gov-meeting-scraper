---
description: Goal-Oriented Incremental Web Scraping Workflow
---

# Goal-Oriented Incremental Web Scraping Workflow

This workflow breaks down web scraping into clear, achievable goals. Each goal must be completed and marked ✅ before proceeding to the next.

## 🚀 QUICK START: Use `analyze_domain` First!

**NEW**: Use the `analyze_domain` tool as your FIRST step. It automatically:
- Tries multiple approaches (screenshot, HTML inspection, RAG)
- Stops when one succeeds
- Returns actionable locators with confidence scores

```
Tool: analyze_domain
Arguments:
  url: "https://example.gov/meetings"
  goal: "Extract meeting dates, titles, and document links"
  force_refresh: false  (optional, use true to re-analyze)
```

**Returns:**
- `container_selector`: CSS selector for meeting items container
- `field_selectors`: Selectors for date, title, url fields
- `navigation_needed`: Any clicks/scrolls required
- `sample_data`: Sample extracted data
- `confidence`: 0.0-1.0 score

---

## 🎯 PHASE 1: UNDERSTAND THE TARGET

### Goal 1.1: Domain Analysis (RECOMMENDED)
**Objective**: Use `analyze_domain` to automatically identify locators.

**Actions**:
1. Call `analyze_domain` with the target URL and extraction goal
2. Review the returned selectors and confidence score
3. If confidence > 0.8, proceed to Phase 2
4. If confidence < 0.8 or analysis failed, use manual approaches below

**Success Criteria**: 
- Selectors identified with confidence ≥ 0.8 ✅
- Sample data looks correct ✅

**Mark**: [ ] → [✅] Done

---

### Goal 1.2: Visual Analysis (FALLBACK)
**Objective**: Understand the page layout and identify where meeting data is located visually.

**Actions**:
1. Use `browser_navigate` or `browser_screenshot` to capture the page
2. Use `analyze_screenshot` with a prompt like: "Identify where meeting dates, titles, and document links are displayed on this page"
3. Document findings: Note sections, tables, cards, or lists that contain meeting data

**Success Criteria**: 
- Screenshot analyzed ✅
- Visual location of data identified ✅
- Interactive elements noted (dropdowns, pagination, etc.) ✅

**Mark**: [ ] → [✅] Done

---

### Goal 1.3: HTML Context Discovery (FALLBACK)
**Objective**: Get the exact HTML context containing meeting data WITHOUT loading entire page.

**Actions**:
1. Use `step1_scrape` with `scroll=true` to get tree structure
2. **FILTER CONTEXT**: Don't use whole HTML. Use `step3_query` with targeted questions:
   - "Show me table rows with meeting dates"
   - "Find elements containing agenda or minutes links"
   - "Locate date patterns in format MM-DD-YYYY or similar"
3. If RAG doesn't return good results, use `step2_chunk_store` first to build embeddings
4. Try MULTIPLE queries with different phrasings to get comprehensive context

**Optimal Tool Usage**:
- Use `step3_query` with `limit=10` first (small, focused)
- If insufficient, increase to `limit=20`
- Filter results by checking `is_meaningful` flag in responses

**Success Criteria**:
- Relevant HTML context retrieved ✅
- Context shows actual meeting data (dates, titles, links) ✅
- Context size is optimal (not entire page, just relevant sections) ✅

**Mark**: [ ] → [✅] Done

---

## 🗺️ PHASE 2: MAP THE DATA STRUCTURE

### Goal 2.1: Verify Container Selector
**Objective**: Confirm the container selector from `analyze_domain` works.

**Actions**:
1. From `analyze_domain` result, get the `container_selector`
2. Use `browser_inspect_element` to verify selector works
3. If it doesn't work, refine using the approach from Goal 1.3

**Success Criteria**:
- Container selector verified ✅
- Selector returns expected elements ✅

**Mark**: [ ] → [✅] Done

---

### Goal 2.2: Verify Field Selectors
**Objective**: Confirm all field selectors work correctly.

**Actions**:
1. For each field in `field_selectors` (date, title, url):
   - Use `browser_inspect_element` to verify
   - Check the attribute (text, href, etc.) returns expected value
2. If any selector fails, refine it

**Success Criteria**:
- All field selectors verified ✅
- Attributes correctly identified ✅

**Mark**: [ ] → [✅] Done

---

### Goal 2.3: Identify Navigation Needs
**Objective**: Determine if any actions are needed before extraction.

**Actions**:
1. Check `navigation_needed` from `analyze_domain` result
2. If empty, data is immediately visible
3. If populated, note:
   - Click actions (buttons, dropdowns)
   - Scroll actions (lazy loading)
   - Wait times needed

**Success Criteria**:
- Navigation requirements documented ✅
- All selectors for interactive elements noted ✅

**Mark**: [ ] → [✅] Done

---

## 🎯 PHASE 3: CREATE EXTRACTION PLAN

### Goal 3.1: Build Extraction Plan
**Objective**: Convert analysis results into an extraction plan.

**Actions**:
1. Use `step4_analyze_extraction_plan` with the URL
2. Or manually create a plan using `analyze_domain` results
3. Plan should include:
   - Container selector
   - Field selectors with extraction rules
   - Navigation actions if needed
   - Date parsing format

**Success Criteria**:
- Extraction plan created ✅
- All fields mapped ✅

**Mark**: [ ] → [✅] Done

---

### Goal 3.2: Test Single Item Extraction
**Objective**: Extract ONE item as proof of concept.

**Actions**:
1. Use `step5_execute_extraction` with the plan
2. Verify extracted data:
   - Date parsed correctly?
   - Title accurate?
   - URLs valid (absolute, not relative)?
3. Adjust plan if needed

**Success Criteria**:
- Single item extracted ✅
- All fields correct ✅

**Mark**: [ ] → [✅] Done

---

## 🚀 PHASE 4: FULL EXTRACTION

### Goal 4.1: Execute Full Extraction
**Objective**: Extract all meeting items with date filtering.

**Actions**:
1. Run `scrape_meetings` with:
   - `url`: Target URL
   - `start_date`: Filter start (YYYY-MM-DD)
   - `end_date`: Filter end (YYYY-MM-DD)
2. Monitor progress
3. Use `wait` tool between large requests if needed

**Success Criteria**:
- All items in date range extracted ✅
- No errors ✅
- Output saved ✅

**Mark**: [ ] → [✅] Done

---

### Goal 4.2: Verify Output Quality
**Objective**: Ensure extracted data meets quality standards.

**Actions**:
1. Use `read_file` to check output JSON
2. Verify:
   - Record count matches expected
   - Dates are valid ISO format
   - URLs are absolute
   - No duplicates
3. If issues, refine and re-extract

**Success Criteria**:
- Data quality verified ✅
- Ready for use ✅

**Mark**: [ ] → [✅] Done

---

## 🛠️ TOOL QUICK REFERENCE

### Primary Tools (Use First)
| Tool | Purpose |
|------|---------|
| `analyze_domain` | 🎯 Auto-detect locators (TRY THIS FIRST!) |
| `collect_selectors` | Alternative selector analysis with dates |
| `scrape_meetings` | Execute full extraction |

### Supporting Tools
| Tool | Purpose |
|------|---------|
| `step1_scrape` | Get HTML and tree structure |
| `step2_chunk_store` | Build embeddings for RAG |
| `step3_query` | Query stored content |
| `step4_analyze_extraction_plan` | Create extraction plan |
| `step5_execute_extraction` | Execute with plan |

### Browser Tools
| Tool | Purpose |
|------|---------|
| `browser_navigate` | Load page and screenshot |
| `browser_inspect_element` | Test CSS selectors |
| `browser_screenshot` | Capture page |
| `analyze_screenshot` | Vision analysis |

### Goal Tracking
| Tool | Purpose |
|------|---------|
| `mark_goal_complete` | Mark goal done |
| `is_goal_complete` | Check goal status |
| `get_progress_summary` | Overall progress |
| `reset_goals` | Start fresh |

---

## 📊 PROGRESS TRACKING

```
[ ] Goal 1.1: Domain Analysis (analyze_domain)
[ ] Goal 2.1: Verify Container Selector
[ ] Goal 2.2: Verify Field Selectors
[ ] Goal 2.3: Identify Navigation Needs
[ ] Goal 3.1: Build Extraction Plan
[ ] Goal 3.2: Test Single Item Extraction
[ ] Goal 4.1: Execute Full Extraction
[ ] Goal 4.2: Verify Output Quality
```

---

## 🎓 EXAMPLE: Quick Extraction

```
1. analyze_domain(url="https://elmwoodpark.org/290/Board-Meeting-Minutes", 
                  goal="Extract meeting dates, types, and document links")
   
   → Returns: container="table", date="td[data-label='Date']", confidence=0.95

2. browser_inspect_element(url, selector="td[data-label='Date']")
   
   → Verified: "January 6, 2025" extracted correctly

3. step5_execute_extraction(url, plan from analyze_domain)
   
   → Extracted 42 meetings successfully

4. read_file("output/elmwoodpark_meetings.json")
   
   → Quality verified, ready for use!
```

---

## 🚨 KEY REMINDERS

1. **Start with `analyze_domain`** - it handles 80% of cases automatically
2. **Verify before extracting** - test selectors with `browser_inspect_element`
3. **Set clear goals** - work incrementally, mark each done
4. **Handle quotas** - if API rate limited, use `wait` tool (60+ seconds)
5. **Never get stuck** - use fallback approaches if one fails
