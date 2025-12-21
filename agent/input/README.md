# Agent Input Folder

Place your input files here for the autonomous orchestrator to process.

## Input File Format

Create JSON files (e.g., `input_tasks.json`) with the following structure:

```json
[
  {
    "url": "https://example.com/meetings",
    "start_date": "2025-01-01",
    "end_date": "2025-12-31",
    "goal": "Extract all meeting minutes with dates and document links"
  }
]
```

## Fields

- **url** (required): The website URL to scrape
- **start_date** (required): Start date in YYYY-MM-DD format
- **end_date** (required): End date in YYYY-MM-DD format
- **goal** (optional): Description of what to extract

## Usage

1. Add your URLs and date ranges to `input_tasks.json` or create new JSON files
2. Run the orchestrator:
   ```bash
   python -m agent.orchestrator
   ```
3. The agent will automatically:
   - Read all JSON files in this folder
   - Scrape each URL
   - Extract meeting data within the date range
   - Save results to `agent/output/`

## Example

See `input_tasks.json` for a complete example with the Elmwood Park Board Meeting Minutes URL.
