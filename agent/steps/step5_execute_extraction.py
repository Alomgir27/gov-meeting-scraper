from typing import Dict, Any, List, Optional
from pathlib import Path
import sys
import json
import re
import asyncio
import importlib.util
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.logger import Logger
from agent.tools import FileTools
from agent.storage.step_storage import StepStorage
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.browser import BrowserManager
from src.core.stealth import StealthConfig
from src.storage.meeting_models import MeetingMetadata


class Step5ExecuteExtraction:
    def __init__(self):
        self.logger = Logger("Step5ExecuteExtraction")
        self.extractors_dir = Path(__file__).parent.parent / "extractors"
        self.output_dir = Path(__file__).parent.parent / "output"
        self.extractors_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.step_storage = StepStorage()

    def _get_domain_name(self, url: str, prefix_to_remove: str = "www.") -> str:
        parsed = urlparse(url)
        domain = parsed.netloc.replace(prefix_to_remove, "")
        domain = re.sub(r'[^a-z0-9]', '_', domain.lower())
        return domain

    def _create_extractor_file(self, domain: str) -> Path:
        target_file = self.extractors_dir / f"{domain}.py"
        self.logger.info(f"Creating extractor file: {target_file}")
        return target_file

    def _generate_code_with_ai(self, plan: Dict[str, Any], domain: str, url: str) -> str:
        """Use AI to generate extraction code from plan using reference extractor pattern."""
        from openai import OpenAI
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found")
        
        client = OpenAI(api_key=api_key)
        plan_json = json.dumps(plan, indent=2)
        netloc = urlparse(url).netloc
        
        reference_structure = '''"""
Site-specific meeting extractor.
Extracts date, meeting type, agenda, and minutes based on extraction plan.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import asyncio
from typing import List, Optional
from bs4 import BeautifulSoup, Tag

from src.core.browser import BrowserManager
from src.storage.meeting_models import MeetingMetadata
from src.utils.logger import setup_logger
from src.extractors.date_parser import parse_flexible_date, is_date_in_range
from src.extractors.link_classifier import extract_and_classify_links


logger = setup_logger("info")


async def extract_meetings(
    browser_manager: BrowserManager,
    base_url: str,
    start_date: str,
    end_date: str
) -> List[MeetingMetadata]:
    """
    Extract meetings from the site.
    
    Args:
        browser_manager: BrowserManager instance
        base_url: Base URL of the site
        start_date: Start date filter (YYYY-MM-DD)
        end_date: End date filter (YYYY-MM-DD)
    
    Returns:
        List of MeetingMetadata objects
    """
    # Implement based on extraction plan
    pass


def _extract_meeting_from_container(
    container: Tag,
    base_url: str,
    start_date: str,
    end_date: str
) -> Optional[MeetingMetadata]:
    """
    Extract meeting data from a container element.
    
    Args:
        container: BeautifulSoup container element
        base_url: Base URL for resolving relative links
        start_date: Start date filter
        end_date: End date filter
    
    Returns:
        MeetingMetadata or None
    """
    # Implement based on extraction plan
    pass


def should_use_domain_extractor(base_url: str) -> bool:
    """Check if this extractor should be used for the given URL."""
    # Implement domain check
    pass'''
        
        prompt = f"""Generate Python extraction code based on this extraction plan. Use the reference structure as a template for function signatures only.

**Extraction Plan:**
{plan_json}

**Reference Structure (Function Signatures Only - Implement Logic Based on Plan):**
```python
{reference_structure}
```

**Target Domain:** {domain}
**Target URL:** {url}
**Domain Netloc:** {netloc}

**CRITICAL INSTRUCTIONS:**

1. **KEEP IMPORTS EXACTLY THE SAME:**
   - Use the exact same imports as reference structure
   - Do NOT change any import statements

2. **FOLLOW FUNCTION SIGNATURES:**
   - Keep `extract_meetings` function signature exactly as shown
   - Keep `should_use_domain_extractor` function signature
   - Add helper functions as needed (e.g., `_extract_meeting_from_container`, `_extract_date`, etc.)
   - Keep error handling pattern with try/except
   - Keep logger setup

3. **IMPLEMENT LOGIC BASED ON PLAN (LOAD PLAN DYNAMICALLY AT RUNTIME):**

   **CRITICAL: Load the plan dynamically from step storage at runtime. Do NOT hardcode selectors.**

   **LOAD PLAN FROM STEP STORAGE:**
   - At the start of `extract_meetings` function, load the plan:
     ```python
     from agent.storage.step_storage import StepStorage
     step_storage = StepStorage()
     step4_output = step_storage.get_step_output(base_url, "step4_analyze_extraction_plan")
     if not step4_output or not step4_output.get("output", {{}}).get("success"):
         logger.error("Failed to load extraction plan")
         return []
     plan = step4_output.get("output", {{}}).get("plan")
     if not plan:
         logger.error("Plan not found in step storage")
         return []
     ```
   - Extract container_selector from plan: `container_selector = plan.get("extraction_recipe", {{}}).get("container_selector")`
   - Extract fields from plan: `fields_config = plan.get("extraction_recipe", {{}}).get("fields", {{}})`
   - Use these dynamically loaded values - do NOT hardcode
   
   **ROOT CONTAINER SELECTOR:**
   - Get container_selector from loaded plan: `plan["extraction_recipe"]["container_selector"]`
   - Use it EXACTLY as provided - do not modify or guess
   - Use `soup.select(container_selector)` for CSS selectors
   - Use `soup.find_all(tag)` only if selector is a simple tag name
   - This finds ALL meeting item containers
   - Print the selector for debugging: `logger.info(f"Using container selector: {{container_selector}}")`
   
   **FIELD EXTRACTION (READ FROM PLAN DYNAMICALLY):**
   - Get fields from loaded plan: `fields_config = plan["extraction_recipe"]["fields"]`
   - Iterate through fields_config dictionary dynamically:
     ```python
     for field_name, field_config in fields_config.items():
         selector = field_config.get("selector")
         method = field_config.get("method")
         # ... extract using selector and method
     ```
   - For each field, read selector, method, attribute, regex, mapping from field_config
   - Use selectors EXACTLY as provided in plan - do not modify
   - Handle all fields dynamically - do not hardcode field names
   
   **LINK HANDLING:**
   - If field is for URLs/links, use `container.select(selector)` to get ALL matching links
   - For each link found, categorize based on:
     - Link text content
     - URL pattern
     - Category mapping from plan if provided
   - Resolve relative URLs using `urljoin(base_url, href)`
   - Set appropriate MeetingMetadata fields (agenda_url, minutes_url, etc.)
   
   **NAVIGATION (CONDITIONAL):**
   - Check if `plan.navigation_required` exists and has items
   - If yes: implement navigation actions from plan (clicks, waits, pagination)
   - If no or empty: skip navigation, extract directly from URL
   - Wrap navigation in try/except - make it optional
   - If navigation fails, continue with direct extraction
   
   **JAVASCRIPT HANDLING:**
   - If plan indicates JavaScript rendering, add appropriate waits
   - Wait for container selector before extraction
   - Handle dynamic content loading

4. **Domain-Specific Changes:**
   - Use domain variable to generate function name: `should_use_{domain}_extractor`
   - Use netloc variable for domain check in should_use_domain_extractor
   - Update docstrings to reflect target domain dynamically

5. **INCREMENTAL DEBUGGING APPROACH (STEP BY STEP):**

   **STEP 1: VALIDATE CONTAINER SELECTOR (WITH DEBUG PRINTS):**
   - After loading plan and parsing HTML with BeautifulSoup, use the dynamically loaded container_selector
   - MUST print: `logger.info(f"STEP 1: Container selector from plan: {{container_selector}}")`
   - MUST print: `logger.info(f"STEP 1: Found {{len(containers)}} containers")`
   - If 0 containers found:
     - Print: `logger.warning("STEP 1: No containers found! Selector may be wrong.")`
     - Print: `logger.info(f"STEP 1: Trying alternative selectors...")`
     - Try breaking down the selector (e.g., if "#mainSectionTS table tbody tr" fails, try "#mainSectionTS table", then "table tbody tr")
     - Print results of alternative attempts
   - If containers found:
     - Print: `logger.info(f"STEP 1: First container preview: {{str(containers[0])[:300]}}")`
     - Print: `logger.info(f"STEP 1: Container selector validation: SUCCESS")`
   - Only proceed to STEP 2 if containers are found
   
   **STEP 2: VALIDATE FIELD EXTRACTION (WITH DEBUG PRINTS):**
   - Process ONLY the first container (containers[0]) for debugging
   - Iterate through dynamically loaded fields_config:
     - `for field_name, field_config in fields_config.items():`
     - Print: `logger.info(f"STEP 2: Extracting field '{{field_name}}'")`
     - Print: `logger.info(f"STEP 2:   Selector: {{field_config.get('selector')}}")`
     - Print: `logger.info(f"STEP 2:   Method: {{field_config.get('method')}}")`
     - Try to extract the field using selector and method from field_config
     - Print: `logger.info(f"STEP 2:   Element found: {{element is not None}}")`
     - If element found, print: `logger.info(f"STEP 2:   Raw value: {{raw_value}}")`
     - Print: `logger.info(f"STEP 2:   Processed value: {{processed_value}}")`
   - After extracting all fields from first container, print complete summary:
     - `logger.info(f"STEP 2: Sample extracted data structure:")`
     - Print all extracted field values dynamically
     - `logger.info(f"STEP 2:   Links found: {{len(links)}}")`
     - `logger.info(f"STEP 2:   Link URLs: {{link_urls}}")`
   - This helps understand the data structure before processing all containers
   - Print: `logger.info(f"STEP 2: Field extraction validation: SUCCESS")`
   
   **STEP 3: FULL EXTRACTION:**
   - Only after validation succeeds, process all containers
   - Extract data from each container
   - Build MeetingMetadata objects
   - Filter by date range
   - Return results

6. **EXTRACTION CODE STRUCTURE:**

   **In `extract_meetings` function:**
   - Import StepStorage: `from agent.storage.step_storage import StepStorage`
   - Load plan from step storage at the start of function
   - Extract container_selector from plan dynamically
   - Extract fields_config from plan dynamically
   - Create page, navigate to base_url
   - Wait for container selector (if JavaScript rendered)
   - Get page content and parse with BeautifulSoup
   - **STEP 1:** Use dynamically loaded container_selector, validate with debug prints
   - **STEP 2:** Use dynamically loaded fields_config, validate field extraction on first container with debug prints
   - **STEP 3:** Process all containers using dynamically loaded selectors
   - Iterate through containers, extract meeting from each
   - Filter by date range
   - Return list of MeetingMetadata objects
   - Handle errors gracefully, close page in finally
   
   **In `_extract_meeting_from_container` function:**
   - Accept fields_config as parameter (passed from extract_meetings)
   - Iterate through fields_config dictionary dynamically
   - For each field, read selector, method, attribute, regex, mapping from field_config
   - Add debug prints for each field extraction
   - Extract date field dynamically (if exists in fields_config), parse and validate date range
   - Extract title field dynamically (if exists in fields_config)
   - Extract all link fields dynamically (use select() for multiple links)
   - Categorize links based on plan mapping or link patterns
   - Build MeetingMetadata object with extracted data
   - Return None if required fields missing or date out of range

7. **ERROR HANDLING:**
   - Check for None before accessing element attributes/methods
   - Validate extracted data exists before using
   - Wrap all extraction logic in try/except blocks
   - Return None on errors, never raise exceptions
   - Log errors with logger
   - Use debug prints to understand structure at each step
   - Close pages in finally blocks
   - Resolve relative URLs using urljoin
   - Implement all referenced helper functions

8. **CODE QUALITY:**
   - Keep functions small and focused
   - Use utility functions: parse_flexible_date, is_date_in_range, extract_and_classify_links
   - Import urljoin for URL resolution
   - Write clean, executable code with no missing functions
   - Include debug logging at each step for troubleshooting

**CRITICAL PRINCIPLES:**
1. Load plan dynamically from StepStorage at runtime - do NOT hardcode selectors
2. Use container_selector from loaded plan EXACTLY as provided
3. Load ALL fields from plan.extraction_recipe.fields dynamically
4. Iterate through fields_config dictionary to extract all fields dynamically
5. Do NOT hardcode field names - handle all fields generically
6. Extract all matching links, then categorize them
7. Resolve URLs properly using urljoin
8. Filter results by date range
9. Use exact selectors from plan - do not modify or guess selectors
10. Code must work with any plan structure - be fully generic

Return ONLY the complete Python file content, no markdown code blocks, no explanations.
"""
        
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a Python code generator. Generate extraction code that loads the plan dynamically from StepStorage at runtime. Do NOT hardcode selectors. Code must: STEP 1) Load plan, validate container selector with debug prints, STEP 2) Validate field extraction on first container with debug prints, STEP 3) Process all containers. Iterate through fields_config dynamically - do not hardcode field names. Use selectors exactly as provided in the loaded plan."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            code = response.choices[0].message.content
            if code.strip().startswith("```python"):
                code = code.strip().replace("```python", "").replace("```", "").strip()
            elif code.strip().startswith("```"):
                code = code.strip().replace("```", "").strip()
            
            return code
        except Exception as gen_error:
            self.logger.error(f"Failed to generate code with AI: {str(gen_error)}")
            raise RuntimeError(f"Code generation failed: {str(gen_error)}") from gen_error

    def _create_file_with_ai(self, file_path: Path, plan: Dict[str, Any], domain: str, url: str):
        """Use AI to generate and create extraction file from reference extractor pattern."""
        generated_code = self._generate_code_with_ai(plan, domain, url)
        
        create_result = FileTools.create_file(str(file_path), generated_code)
        if not create_result.get("success"):
            raise RuntimeError(f"Failed to create file: {create_result.get('error')}")
        
        self.logger.info(f"Created {file_path} with extraction logic")

    def _check_syntax(self, file_path: Path) -> Dict[str, Any]:
        result = FileTools.check_compiler_error(str(file_path))
        return result

    def _analyze_error_with_ai(self, error: Exception, traceback_str: str, file_path: Path, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Use AI to analyze errors dynamically instead of hardcoded patterns."""
        self.logger.info("Using AI to analyze error...")
        
        result = FileTools.read_file(str(file_path))
        file_content = result.get("content", "") if result.get("success") else ""
        plan_json = json.dumps(plan, indent=2)
        
        from openai import OpenAI
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {"fixable": False, "error": "OPENAI_API_KEY not found"}
        
        client = OpenAI(api_key=api_key)
        
        analysis_prompt = f"""You are analyzing a Python error in an extraction file.

**Error:**
{type(error).__name__}: {str(error)}

**Traceback:**
{traceback_str}

**Extraction Plan:**
{plan_json}

**File Content:**
```python
{file_content[:3000]}
```

**Task:** Analyze the error and determine if it's fixable. Provide:
1. Error type and cause
2. Whether it's fixable
3. Specific fixes to apply

Respond with JSON:
{{
    "error_type": "SyntaxError|ImportError|AttributeError|etc",
    "fixable": true/false,
    "suggestion": "what to fix",
    "fixes": [
        {{
            "type": "edit_segment|edit_file",
            "description": "what to fix",
            "start_line": 50,
            "end_line": 60,
            "new_content": "fixed code"
        }}
    ],
    "fixed_content": "complete fixed file if using edit_file"
}}
"""
        
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are an expert Python error analyzer. Analyze errors and provide specific fixes."},
                    {"role": "user", "content": analysis_prompt}
                ],
                temperature=0.3
            )
            
            response_text = response.choices[0].message.content
            if response_text.strip().startswith("```json"):
                response_text = response_text.strip().replace("```json", "").replace("```", "").strip()
            elif response_text.strip().startswith("```"):
                response_text = response_text.strip().replace("```", "").strip()
            
            analysis = json.loads(response_text)
            return analysis
            
        except Exception as e:
            self.logger.error(f"AI error analysis failed: {str(e)}")
            return {"fixable": False, "error": str(e)}

    def _apply_ai_fixes(self, file_path: Path, error_analysis: Dict[str, Any]) -> bool:
        """Apply fixes suggested by AI using tools."""
        file_path_str = str(file_path)
        fixes = error_analysis.get("fixes", [])
        fixed_content = error_analysis.get("fixed_content")
        
        if fixed_content:
            edit_result = FileTools.edit_file(file_path_str, fixed_content)
            if edit_result.get("success"):
                self.logger.info("Applied AI-suggested full file fix")
                return True
        
        for fix in fixes:
            fix_type = fix.get("type", "")
            description = fix.get("description", "")
            
            if fix_type == "edit_segment":
                edit_result = FileTools.edit_segment(
                    file_path_str,
                    "replace",
                    fix.get("start_line"),
                    fix.get("end_line"),
                    fix.get("new_content")
                )
                if edit_result.get("success"):
                    self.logger.info(f"Applied AI fix: {description}")
                    return True
            elif fix_type == "edit_file":
                edit_result = FileTools.edit_file(file_path_str, fix.get("new_content", ""))
                if edit_result.get("success"):
                    self.logger.info(f"Applied AI fix: {description}")
                    return True
        
        return False

    def _get_step4_plan(self, url: str) -> Optional[Dict[str, Any]]:
        """Get step 4 extraction plan from storage."""
        step4_output = self.step_storage.get_step_output(url, "step4_analyze_extraction_plan")
        if step4_output and step4_output.get("output", {}).get("success"):
            return step4_output.get("output", {}).get("plan")
        return None

    def _analyze_and_fix_zero_results(self, file_path: Path, plan: Dict[str, Any], domain: str, url: str, execution_error: str = None) -> Dict[str, Any]:
        """Use AI with function calling to debug and fix extraction issues with multiple approaches."""
        self.logger.info("Starting comprehensive debugging with multiple approaches...")
        
        step4_plan = self._get_step4_plan(url)
        plan_json = json.dumps(plan, indent=2)
        step4_plan_json = json.dumps(step4_plan, indent=2) if step4_plan else "No step 4 plan found"
        
        from openai import OpenAI
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return {"fixed": False, "error": "OPENAI_API_KEY not found"}
        
        client = OpenAI(api_key=api_key)
        
        all_tools = FileTools.get_tool_definitions()
        relevant_tool_names = ["read_file", "edit_segment", "edit_file", "check_compiler_error", "search_files"]
        tools = [tool for tool in all_tools if tool.get("function", {}).get("name") in relevant_tool_names]
        
        prompt = f"""CRITICAL: Debug extraction file that returned 0 meetings. Start from the beginning and systematically debug.

**URL:** {url}
**Execution Error:** {execution_error or "No error, but 0 results"}
**File Path:** {file_path}

**Step 4 Extraction Plan (USE THIS AS PRIMARY CONTEXT):**
{step4_plan_json}

**Current Plan (Step 5):**
{plan_json}

**Available Tools:**
- read_file: Read file contents or specific line ranges (use offset/limit for large files)
- edit_segment: Replace code segments using line numbers
- edit_file: Replace entire file content
- check_compiler_error: Check for syntax errors
- search_files: Find files by pattern

**DEBUGGING STRATEGY - Try Multiple Approaches:**

**Approach 1: Read and Analyze Code**
1. Use read_file to read the ENTIRE extraction file first
2. Use check_compiler_error to verify syntax
3. Compare code with Step 4 plan - check if selectors match
4. Identify why data is not being retrieved

**Approach 2: Fix Selectors Based on Step 4 Plan**
- Check container_selector from Step 4 plan
- Check field selectors (date, title, links) from Step 4 plan
- Update selectors in code to match Step 4 plan exactly
- Use edit_segment to fix specific selector issues

**Approach 3: Fix Navigation Issues**
- If error mentions timeout/click issues, REMOVE navigation or make it optional
- Check if plan has `navigation_required` - if empty/missing, remove all navigation code
- If navigation exists but fails, wrap in try/except and continue with direct extraction
- The URL may already have all data - try extracting without navigation first
- Use wait_for_selector with timeout before clicking
- Skip navigation entirely if not in plan or if it causes issues

**Approach 4: Try Alternative Extraction Methods**
- If table extraction fails, try container-based extraction
- If specific selectors fail, try more generic selectors
- Add fallback logic for different page structures

**Approach 5: Fix Data Extraction Logic**
- Check date parsing logic matches Step 4 plan format
- Check link extraction matches Step 4 plan patterns
- Verify field extraction matches Step 4 plan structure

**CRITICAL RULES:**
1. ALWAYS read the file first using read_file before making changes
2. Compare EVERY selector in code with Step 4 plan selectors
3. If Step 4 plan has different selectors, update code to match
4. Try removing problematic navigation (clicks, waits) if causing timeouts
5. Add error handling around extraction logic
6. Use edit_segment for targeted fixes, edit_file only if major rewrite needed
7. After each fix, explain what was changed and why

**Start by reading the file completely, then systematically fix issues based on Step 4 plan.**"""
        
        try:
            messages = [
                {"role": "system", "content": "You are an expert debugger. Systematically debug extraction code by: 1) Reading the file completely, 2) Comparing with Step 4 plan, 3) Fixing selectors/navigation/logic, 4) Trying alternative approaches. Use tools to read, analyze, and fix. Be thorough and try multiple fixes."},
                {"role": "user", "content": prompt}
            ]
            
            max_iterations = 10
            iteration = 0
            fixes_applied = []
            
            while iteration < max_iterations:
                iteration += 1
                self.logger.info(f"Debug iteration {iteration}/{max_iterations}")
                
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    temperature=0.3
                )
                
                message = response.choices[0].message
                messages.append(message)
                
                if not message.tool_calls:
                    if message.content:
                        self.logger.info(f"AI response: {message.content[:200]}")
                    break
                
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    
                    self.logger.info(f"Using tool: {tool_name}")
                    result = FileTools.execute_tool(tool_name, tool_args)
                    
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
                    
                    if tool_name in ["edit_segment", "edit_file"] and result.get("success"):
                        fix_description = f"{tool_name}: {tool_args.get('description', 'fix applied')}"
                        fixes_applied.append(fix_description)
                        self.logger.info(f"✅ Applied fix: {fix_description}")
                        
                        if iteration >= 3:
                            return {"fixed": True, "fixes": fixes_applied, "iterations": iteration}
            
            final_message = messages[-1].content if messages[-1].content else ""
            return {
                "fixed": len(fixes_applied) > 0,
                "fixes": fixes_applied,
                "iterations": iteration,
                "message": final_message
            }
            
        except Exception as e:
            self.logger.error(f"AI analysis failed: {str(e)}")
            return {"fixed": False, "error": str(e), "fixes": fixes_applied if 'fixes_applied' in locals() else []}

    async def _execute_extraction(
        self,
        file_path: Path,
        url: str,
        start_date: str,
        end_date: str
    ) -> List[Dict[str, Any]]:
        spec = importlib.util.spec_from_file_location("site_extractor", file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from {file_path}")
        
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        stealth_config = StealthConfig(
            use_proxy=False,
            randomize_viewport=True,
            user_agent_rotation=True
        )
        
        async with BrowserManager(stealth_config, headless=True) as browser:
            if hasattr(module, 'extract_meetings'):
                meetings = await module.extract_meetings(browser, url, start_date, end_date)
                
                results = []
                for meeting in meetings:
                    results.append({
                        "title": meeting.title,
                        "date": meeting.date.isoformat() if meeting.date else None,
                        "meeting_url": meeting.meeting_url,
                        "agenda_url": meeting.agenda_url,
                        "minutes_url": meeting.minutes_url
                    })
                
                return results
        
        return []

    def _save_results(self, results: List[Dict[str, Any]], output_path: Path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(results, indent=2, default=str)
        result = FileTools.create_file(str(output_path), content)
        if not result.get("success"):
            raise RuntimeError(f"Failed to save results: {result.get('error')}")
        self.logger.info(f"Saved {len(results)} results to {output_path}")

    def execute(
        self,
        url: str,
        plan: Dict[str, Any],
        start_date: str = None,
        end_date: str = None,
        max_retries: int = None
    ) -> Dict[str, Any]:
        from datetime import datetime, timedelta
        
        previous_output = self.step_storage.get_step_output(url, "step5_execute_extraction")
        if previous_output and previous_output.get("output", {}).get("success") and previous_output.get("output", {}).get("results_count", 0) > 0:
            self.logger.info("Found previous step5 output with results, returning cached result")
            return previous_output["output"]
        
        workflow_history = self.step_storage.get_workflow_history(url)
        if workflow_history:
            self.logger.info(f"Found {len(workflow_history)} previous steps for {url}")
            for step in workflow_history:
                self.logger.info(f"  - {step.get('step_name')}: {step.get('summary', '')[:100]}")
        
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365*5)).strftime("%Y-%m-%d")
        if end_date is None:
            end_date = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d")
        if max_retries is None:
            max_retries = 3
        self.logger.info(f"Executing extraction for: {url}")
        
        domain = self._get_domain_name(url)
        self.logger.info(f"Domain: {domain}")
        
        target_file = self._create_extractor_file(domain)
        
        try:
            self._create_file_with_ai(target_file, plan, domain, url)
        except Exception as create_error:
            self.logger.error(f"Failed to create extractor file: {str(create_error)}")
            return {
                "success": False,
                "error": f"Failed to create extractor file: {str(create_error)}",
                "file_path": str(target_file)
            }
        
        retry_count = 0
        last_error = None
        last_traceback = ""
        fixes_applied = []
        
        while retry_count <= max_retries:
            try:
                if retry_count > 0:
                    self.logger.info(f"Retry attempt {retry_count}/{max_retries}")
                
                syntax_check = self._check_syntax(target_file)
                if syntax_check.get("has_errors"):
                    error_info = SyntaxError(syntax_check.get("message", "Syntax error"))
                    traceback_str = f"Syntax error at line {syntax_check.get('line', 'unknown')}: {syntax_check.get('message', '')}"
                    error_analysis = self._analyze_error_with_ai(error_info, traceback_str, target_file, plan)
                    
                    if error_analysis.get("fixable"):
                        self.logger.info(f"AI analyzing syntax error: {error_analysis.get('suggestion')}")
                        if self._apply_ai_fixes(target_file, error_analysis):
                            fixes_applied.append(f"retry_{retry_count}_syntax")
                            retry_count += 1
                            continue
                    else:
                        return {
                            "success": False,
                            "error": f"Syntax error: {syntax_check.get('message')}",
                            "line": syntax_check.get("line"),
                            "fixes_applied": fixes_applied
                        }
                
                self.logger.info("Executing extraction...")
                execution_error = None
                try:
                    results = asyncio.run(self._execute_extraction(target_file, url, start_date, end_date))
                except Exception as e:
                    execution_error = str(e)
                    self.logger.error(f"Extraction execution error: {execution_error}")
                    results = []
                
                output_path = self.output_dir / f"{domain}_extraction.json"
                self._save_results(results, output_path)
                
                if len(results) == 0 and retry_count < max_retries:
                    self.logger.info(f"No meetings extracted (0 results). Starting comprehensive debugging...")
                    analysis_result = self._analyze_and_fix_zero_results(target_file, plan, domain, url, execution_error)
                    
                    if analysis_result.get("fixed") or len(analysis_result.get("fixes", [])) > 0:
                        retry_count += 1
                        fixes_applied.extend(analysis_result.get("fixes", []))
                        self.logger.info(f"Applied {len(analysis_result.get('fixes', []))} fixes, retrying extraction...")
                        continue
                    else:
                        self.logger.info(f"Debugging completed but no fixes applied. Trying alternative approach...")
                        retry_count += 1
                        fixes_applied.append("debug_attempted")
                        continue
                
                result = {
                    "success": True,
                    "domain": domain,
                    "file_path": str(target_file),
                    "output_path": str(output_path),
                    "results_count": len(results),
                    "results": results,
                    "retries": retry_count,
                    "fixes_applied": fixes_applied
                }
                
                self.step_storage.save_step_output(url, "step5_execute_extraction", result)
                
                return result
                
            except Exception as e:
                import traceback
                last_traceback = traceback.format_exc()
                last_error = e
                
                self.logger.info(f"Execution error (attempt {retry_count + 1}): {str(e)}")
                
                if retry_count >= max_retries:
                    self.logger.error(f"Max retries reached. Final error: {str(e)}")
                    break
                
                error_analysis = self._analyze_error_with_ai(e, last_traceback, target_file, plan)
                
                if error_analysis.get("fixable"):
                    self.logger.info(f"AI analyzing error: {error_analysis.get('error_type')} - {error_analysis.get('suggestion')}")
                    
                    fixes = error_analysis.get("fixes", [])
                    fixed_content = error_analysis.get("fixed_content")
                    
                    if fixed_content:
                        edit_result = FileTools.edit_file(str(target_file), fixed_content)
                        if edit_result.get("success"):
                            fixes_applied.append(f"retry_{retry_count}_ai_fix")
                            retry_count += 1
                            continue
                    
                    for fix in fixes:
                        fix_type = fix.get("type", "")
                        if fix_type == "edit_segment":
                            edit_result = FileTools.edit_segment(
                                str(target_file),
                                "replace",
                                fix.get("start_line"),
                                fix.get("end_line"),
                                fix.get("new_content")
                            )
                            if edit_result.get("success"):
                                fixes_applied.append(f"retry_{retry_count}_{fix.get('description', 'ai_fix')}")
                                retry_count += 1
                                continue
                        elif fix_type == "edit_file":
                            edit_result = FileTools.edit_file(str(target_file), fix.get("new_content", ""))
                            if edit_result.get("success"):
                                fixes_applied.append(f"retry_{retry_count}_ai_fix")
                                retry_count += 1
                                continue
                    
                    if not fixes and not fixed_content:
                        self.logger.info("AI could not provide fixes")
                        break
                else:
                    self.logger.info(f"Error not fixable: {error_analysis.get('error_type')}")
                    break
        
        return {
            "success": False,
            "error": str(last_error) if last_error else "Unknown error",
            "traceback": last_traceback,
            "retries": retry_count,
            "fixes_applied": fixes_applied,
            "file_path": str(target_file)
        }

