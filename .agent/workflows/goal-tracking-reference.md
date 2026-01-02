---
description: Goal-Oriented Scraping Quick Reference
---

# 🎯 Goal-Oriented Scraping - Quick Reference

## 🚀 FASTEST PATH: Use `analyze_domain`

```python
# One tool does 80% of the work!
result = analyze_domain(
    url="https://example.gov/meetings",
    goal="Extract meeting dates, types, and document links"
)

# Returns:
# - container_selector: "table" 
# - field_selectors: {date, title, url}
# - confidence: 0.95
# - sample_data: [...]
```

---

## Workflow Goal IDs

```python
WORKFLOW_GOALS = [
    "1.1",  # Domain Analysis (analyze_domain)
    "2.1",  # Verify Container Selector
    "2.2",  # Verify Field Selectors
    "2.3",  # Identify Navigation Needs
    "3.1",  # Build Extraction Plan
    "3.2",  # Test Single Item
    "4.1",  # Execute Full Extraction
    "4.2",  # Verify Output Quality
]
```

## Goal Implementation Details

### Goal 1.1: Domain Analysis (NEW - USE THIS!)
**Tools**: `analyze_domain`
**Result structure**:
```python
{
    "success": True,
    "approach_used": "html_inspection",  # or screenshot_analysis, rag_query
    "container_selector": "table",
    "field_selectors": {
        "date": {"selector": "td[data-label='Date']", "regex": "...", "format": "..."},
        "title": {"selector": "td[data-label='Type']", "attribute": "text"},
        "url": {"selector": "a", "attribute": "href"}
    },
    "navigation_needed": [],
    "sample_data": [...],
    "confidence": 0.95,
    "category_mappings": {...}
}
```

### Goal 2.1: Verify Container Selector
**Tools**: `browser_inspect_element`
**Result to cache**:
```python
{
    "container_selector": "table.meetings tbody tr",
    "verified": True,
    "item_count": 45
}
```

### Goal 2.2: Verify Field Selectors
**Tools**: `browser_inspect_element`
**Result to cache**:
```python
{
    "field_mapping": {
        "date": "td[data-label='Date']",
        "title": "td[data-label='Type']",
        "url": "td a"
    },
    "all_verified": True
}
```

### Goal 2.3: Identify Navigation Needs
**Tools**: Review `analyze_domain` results
**Result to cache**:
```python
{
    "navigation_required": [
        {"action": "click", "selector": "button.load-more", "wait_ms": 2000}
    ],
    "dynamic_loading": False
}
```

### Goal 3.1: Build Extraction Plan
**Tools**: `step4_analyze_extraction_plan` or use `analyze_domain` result
**Result to cache**:
```python
{
    "plan": {...},
    "source": "analyze_domain"
}
```

### Goal 3.2: Test Single Item Extraction
**Tools**: `step5_execute_extraction`
**Result to cache**:
```python
{
    "sample_extraction": {...},
    "validation_passed": True
}
```

### Goal 4.1: Execute Full Extraction
**Tools**: `scrape_meetings`
**Result to cache**:
```python
{
    "extraction_file": "/path/to/output.json",
    "items_extracted": 123
}
```

### Goal 4.2: Verify Output Quality
**Tools**: `read_file`, manual check
**Result to cache**:
```python
{
    "quality_check": "passed",
    "total_items": 123,
    "issues": []
}
```

---

## Goal Tracking Tools

```python
# Check if goal is done
is_goal_complete(url, "1.1")

# Mark goal done with result
mark_goal_complete(url, "1.1", "Domain Analysis", result={...}, notes="...")

# Get cached result from completed goal
get_goal_result(url, "1.1")

# Get overall progress
get_progress_summary(url, WORKFLOW_GOALS)

# Start fresh
reset_goals(url)
```

---

## Tool Categories

### 🎯 Primary (Use First)
| Tool | When to Use |
|------|-------------|
| `analyze_domain` | **ALWAYS START HERE** - auto-detects locators |
| `scrape_meetings` | Execute extraction after analysis |

### 🔍 Verification
| Tool | When to Use |
|------|-------------|
| `browser_inspect_element` | Test CSS selectors |
| `browser_navigate` | Load page and screenshot |

### 🔧 Advanced
| Tool | When to Use |
|------|-------------|
| `step1_scrape` | Get raw HTML/tree |
| `step2_chunk_store` | Build embeddings |
| `step3_query` | RAG search |
| `step4_analyze_extraction_plan` | Create detailed plan |
| `step5_execute_extraction` | Execute with plan |

---

## Quick Example

```python
# 1. Analyze domain (does most of the work)
result = analyze_domain(
    url="https://elmwoodpark.org/290/Board-Meeting-Minutes",
    goal="Extract meeting minutes"
)

# 2. Check confidence
if result["confidence"] >= 0.8:
    print(f"✅ Found: {result['container_selector']}")
    
# 3. Verify one selector
verify = browser_inspect_element(
    url="https://elmwoodpark.org/290/Board-Meeting-Minutes",
    selector=result["field_selectors"]["date"]["selector"]
)

# 4. Run extraction
extraction = scrape_meetings(
    url="https://elmwoodpark.org/290/Board-Meeting-Minutes",
    start_date="2024-01-01",
    end_date="2025-12-31"
)
```

---

## Error Handling

```python
# API quota exceeded
if "429" in error:
    wait(60)  # Wait and retry
    
# Selector not found
if not verify["success"]:
    # Try analyze_domain with force_refresh=True
    analyze_domain(url, goal, force_refresh=True)
    
# Extraction failed
if not extraction["success"]:
    # Check plan, refine selectors
    step4_analyze_extraction_plan(url)
```

---

## Best Practices

1. **Start with `analyze_domain`** - It handles most cases
2. **Check confidence scores** - If < 0.8, verify manually
3. **Test before bulk extraction** - Use Goal 3.2
4. **Cache expensive operations** - Use goal tracking
5. **Handle rate limits** - Wait 60+ seconds on 429 errors
