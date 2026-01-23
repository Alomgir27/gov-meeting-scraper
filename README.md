# Gov Meeting Scraper

LangGraph-based autonomous agent for extracting government meeting data (agendas, minutes, videos) from websites.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Run agent on a URL
python -m agent https://example.gov/meetings

# Or interactive mode
python -m agent --interactive
```

## Architecture

```
agent/
├── agent.py          # Main LangGraph agent
├── config.py         # Settings (env vars)
├── core/             # State & prompts
├── llm/              # Multi-provider LLM (Anthropic, OpenAI, Azure, Gemini)
├── schemas/          # Pydantic models
├── storage/          # MongoDB & Qdrant vector store
└── tools/            # Browser, file, database tools
```

## Workflow

```mermaid
graph TD
    Start([URL Input]) --> Navigate[1. Navigate to Page]
    
    subgraph Analysis
    Navigate --> Inspect[2. DOM Inspection]
    Inspect -->|browser_evaluate| Selectors[Find CSS Selectors]
    Selectors --> Verify{Selectors Valid?}
    Verify -->|No| RAG[RAG Search]
    RAG --> Selectors
    end
    
    subgraph Extraction
    Verify -->|Yes| CreatePy[3. Create extractor.py]
    CreatePy --> RunPy[4. Run extractor.py]
    RunPy --> CheckJSON{output.json Valid?}
    CheckJSON -->|No| FixPy[Fix & Retry]
    FixPy --> CreatePy
    end
    
    CheckJSON -->|Yes| Complete[5. Finish Task]
    Complete --> End([Done])
    
    style Start fill:#90EE90
    style End fill:#90EE90
    style CreatePy fill:#95E1D3
    style CheckJSON fill:#FFF3B0
```

## Output

For each domain, the agent creates:
```
output/domains/{domain}/
├── extractor.py    # Reusable extraction script
└── output.json     # Extracted meeting data
```

## Environment Variables

```bash
# LLM Provider (anthropic, openai, azure, gemini)
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-...

# Optional: MongoDB & Qdrant
MONGODB_URI=mongodb://localhost:27017
QDRANT_URL=localhost
```

## Output Schema

```json
{
  "source_url": "https://example.gov/meetings",
  "meeting_date": "2024-01-15",
  "meeting_title": "City Council Meeting",
  "meeting_type": "AGENDA",
  "document_url": "https://example.gov/agenda.pdf"
}
```
