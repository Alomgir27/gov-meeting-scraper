"""
Autonomous Orchestrator Agent - Firecrawl-like system with full decision-making autonomy.
Reads files, analyzes context, decides which tools to use, and self-heals when approaches fail.
"""
import os
import json
import time
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv
from .tools import FileTools
from .database import AgentDatabase

import sys
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
from src.core.browser import BrowserManager
from src.extractors.universal.orchestrator import extract_universal_meetings
from bs4 import BeautifulSoup
from .prompts import UNIFIED_ANALYSIS_PROMPT, ANALYZE_PROMPT, NAVIGATE_PROMPT, VERIFY_PROMPT

load_dotenv()


class AutonomousOrchestrator:
    """Fully autonomous agent that reads files, makes decisions, and executes tasks."""
    
    def __init__(self, model: str = "gpt-4o"):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
        
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.tools = FileTools.get_tool_definitions()
        self.messages = []
        self.execution_history = []
        self.failed_approaches = []
        self.should_exit = False
        self.browser_manager = None
        self.input_dir = Path(__file__).parent / "input"
        self.output_dir = Path(__file__).parent / "output"
        self.knowledge_dir = Path(__file__).parent / "knowledge"
        self.output_dir.mkdir(exist_ok=True)
        self.knowledge_dir.mkdir(exist_ok=True)
        self.db = AgentDatabase()
        
        self.system_prompt = self._build_system_prompt()
    
    def _build_system_prompt(self) -> str:
        """Build system prompt from prompts module."""
        return """You are an autonomous agent orchestrator with full decision-making authority.

**Your Capabilities:**
- Read any file to understand context (especially input files with URLs and date ranges)
- Analyze tasks and decide which tools to use
- Scrape websites and extract meeting data using prompts from prompts.py
- Try multiple approaches if one fails
- Self-terminate when task is complete or impossible
- Kill stuck processes
- Make all decisions autonomously

**Decision-Making Rules:**
1. ALWAYS read input files first (agent/input/*.json) to understand URLs and date ranges
2. **STEP-BY-STEP PROCESS (MANDATORY):**
   - STEP 1: Use collect_selectors to analyze page and collect:
     * All CSS selectors (container, fields, navigation)
     * Action types needed (click, select, fill, scroll, wait, navigate, paginate)
     * Navigation requirements
     * Save status to database
   - STEP 2: Only after selectors are collected, use scrape_meetings to:
     * Apply different approaches if needed
     * Wait, scroll, click as required
     * Collect maximum data (meetings, agendas, documents, videos, audio)
     * Save status to database
3. Work step by step - NEVER skip steps
4. Check database status before proceeding to next step
5. If an approach fails, try a different approach automatically
6. **CRITICAL: Use self_exit when task is complete**
7. If task is impossible, use self_exit with status "failed"
8. **Take your time - no rushing, proper waiting between actions**

**Available Tools:**
- File operations: create_file, edit_file, delete_file, read_file, search_files
- Code operations: run_python, check_compiler_error, edit_segment
- Web analysis: collect_selectors (FIRST - analyze and save selectors)
- Web scraping: scrape_meetings (SECOND - extract data using selectors)
- Control: self_exit, kill_stuck_process, wait, plan_next_steps

**Input File Format:**
Input files in agent/input/ should contain:
[
  {
    "url": "https://example.com/meetings",
    "start_date": "2025-01-01",
    "end_date": "2025-12-31",
    "goal": "Extract meeting data"
  }
]

**Self-Healing:**
- If selector fails, try alternative selectors
- If extraction fails, try different extraction methods
- If navigation fails, try alternative navigation paths
- Document failed approaches to avoid repeating them

Make autonomous decisions. You have full control."""
    
    def _add_message(self, role: str, content: str, tool_call_id: str = None):
        """Add message to conversation."""
        msg = {"role": role, "content": content}
        if tool_call_id:
            msg["tool_call_id"] = tool_call_id
        self.messages.append(msg)
    
    def _analyze_and_decide(self, user_instruction: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Use LLM to analyze situation and decide next actions."""
        context_str = ""
        if context:
            context_str = f"\n\n**Current Context:**\n{json.dumps(context, indent=2)}"
        
        execution_history_str = json.dumps(self.execution_history[-5:], indent=2) if self.execution_history else "None"
        failed_approaches_str = json.dumps(self.failed_approaches[-3:], indent=2) if self.failed_approaches else "None"
        
        prompt = f"""User Instruction: {user_instruction}
{context_str}

**Execution History (last 5 actions):**
{execution_history_str}

**Failed Approaches:**
{failed_approaches_str}

**Your Task:**
1. Analyze what needs to be done
2. Decide which tools to use and in what order
3. If previous approach failed, try a different approach
4. Make autonomous decisions

Use the available tools to complete the task."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    *self.messages[-10:],
                    {"role": "user", "content": prompt}
                ],
                tools=self.tools,
                tool_choice="auto",
                temperature=0.3
            )
            
            message = response.choices[0].message
            return {"message": message, "analysis": None}
        except Exception as e:
            return {"error": str(e)}
    
    async def _collect_selectors(self, url: str, start_date: str, end_date: str, task_id: int = None) -> Dict[str, Any]:
        """Step 1: Collect selectors and action types (click, select, fill, scroll, wait, navigate)."""
        try:
            print(f"   🔍 STEP 1: Collecting selectors and action types from: {url}")
            
            if task_id:
                self.db.update_task_status(task_id, "collecting_selectors")
            
            if not self.browser_manager:
                self.browser_manager = BrowserManager(headless=True)
                await self.browser_manager.start()
            
            page = await self.browser_manager.new_page()
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(2000)
                
                html = await page.content()
                soup = BeautifulSoup(html, "html.parser")
                page_text = soup.get_text(separator="\n", strip=True)[:15000]
                
                selector_prompt = f"""Analyze this government meeting page HTML and identify REAL selectors that ACTUALLY EXIST in the page.

URL: {url}
Page HTML Content (first 15000 chars):
{page_text}

CRITICAL RULES:
1. ONLY return selectors that you can VERIFY exist in the page content above
2. If you don't see a navigation element (year tabs, pagination, etc.) in the content, DO NOT include it
3. If you don't see a specific selector pattern, return null or empty array
4. Base your selectors on actual HTML structure visible in the content

What to extract:
1. CSS selectors that ACTUALLY EXIST in the HTML:
   - Container selector (where meeting items are listed - must be visible in content)
   - Date selector (must match date patterns in content)
   - Title selector (must match title patterns in content)
   - URL selectors (agenda_url, minutes_url, document_url, video_url, audio_url - only if links exist)

2. Pre-actions (date filters, year selectors) - ONLY if you see them in the content:
   - click: Buttons/links that exist
   - select: Dropdowns that exist
   - fill: Form inputs that exist

3. Navigation actions - ONLY if you see navigation elements in content:
   - click: Pagination, "View All" buttons that actually exist
   - scroll: If content needs scrolling
   - wait: If loading indicators exist

Respond with JSON:
{{
    "selectors": {{
        "container": "CSS selector that exists in HTML or null",
        "date": "CSS selector that exists or null",
        "title": "CSS selector that exists or null",
        "meeting_url": "CSS selector or null",
        "agenda_url": "CSS selector or null",
        "minutes_url": "CSS selector or null",
        "document_url": "CSS selector or null",
        "video_url": "CSS selector or null",
        "audio_url": "CSS selector or null"
    }},
    "pre_actions": [
        {{
            "action_type": "click|select|fill",
            "selector": "CSS selector that EXISTS in content",
            "value": "value to select/fill if needed",
            "description": "what this does",
            "priority": 1-10
        }}
    ],
    "action_types": ["click", "scroll", "wait"],
    "navigation_actions": [
        {{
            "action_type": "click|scroll|wait",
            "selector": "CSS selector that EXISTS in content",
            "description": "what this does",
            "priority": 1-10
        }}
    ],
    "site_type": "civicplus|granicus|legistar|primegov|custom",
    "confidence": 0.0-1.0
}}"""
                
                analysis_response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are an expert web scraping analyst. Always respond with valid JSON."},
                        {"role": "user", "content": selector_prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1
                )
                
                analysis = json.loads(analysis_response.choices[0].message.content)
                selectors = analysis.get("selectors", {})
                action_types = analysis.get("action_types", [])
                pre_actions = analysis.get("pre_actions", [])
                navigation_actions = analysis.get("navigation_actions", [])
                
                print(f"   📊 Found {len(selectors)} selectors, {len(pre_actions)} pre-actions, {len(action_types)} action types")
                if pre_actions:
                    print(f"   🎯 Pre-actions: {len(pre_actions)} (date filters, year selection)")
                
                from urllib.parse import urlparse
                domain = urlparse(url).netloc.replace("www.", "")
                
                if task_id:
                    selector_id = self.db.save_selectors(task_id, domain, selectors, action_types, navigation_actions, pre_actions)
                    self.db.update_task_status(task_id, "selectors_collected")
                    print(f"   💾 Selectors saved to database (selector_id: {selector_id})")
                
                selector_file = self.knowledge_dir / f"{domain}_selectors.json"
                selector_data = {
                    "url": url,
                    "domain": domain,
                    "start_date": start_date,
                    "end_date": end_date,
                    "collected_at": datetime.now().isoformat(),
                    "selectors": selectors,
                    "pre_actions": pre_actions,
                    "action_types": action_types,
                    "navigation_actions": navigation_actions,
                    "site_type": analysis.get("site_type", "unknown"),
                    "confidence": analysis.get("confidence", 0)
                }
                
                with open(selector_file, "w") as f:
                    json.dump(selector_data, f, indent=2)
                
                scraper_file = self._generate_domain_scraper(domain, selectors, pre_actions, action_types, navigation_actions)
                print(f"   📝 Generated domain scraper: {scraper_file}")
                
                print(f"   ✅ STEP 1 COMPLETE: Selectors and actions collected")
                
                return {
                    "success": True,
                    "url": url,
                    "domain": domain,
                    "selector_file": str(selector_file),
                    "selectors": selectors,
                    "pre_actions": pre_actions,
                    "action_types": action_types,
                    "navigation_actions": navigation_actions,
                    "message": f"Selectors and actions collected for {domain}"
                }
            finally:
                await page.close()
        except Exception as e:
            print(f"   ❌ Error collecting selectors: {str(e)}")
            if task_id:
                self.db.update_task_status(task_id, "selector_collection_failed")
            return {"success": False, "error": str(e), "url": url}
    
    def _generate_domain_scraper(self, domain: str, selectors: dict, pre_actions: list, action_types: list, navigation_actions: list) -> str:
        """Generate domain-specific scraper with all extraction logic dynamically."""
        template_file = Path(__file__).parent / "scraper_template.py"
        scraper_dir = Path(__file__).parent / "scrapers"
        scraper_dir.mkdir(exist_ok=True)
        
        if not template_file.exists():
            return None
        
        with open(template_file, "r") as f:
            template = f.read()
        
        extraction_code = self._generate_extraction_code(selectors, pre_actions, action_types, navigation_actions)
        
        template = template.replace(
            "    async def extract_meetings(self, url: str, start_date: str, end_date: str) -> list:\n        \"\"\"Extract meetings - implementation generated dynamically.\"\"\"\n        pass",
            extraction_code
        )
        
        scraper_file = scraper_dir / f"{domain}_scraper.py"
        
        with open(scraper_file, "w") as f:
            f.write(template)
        
        return str(scraper_file)
    
    def _generate_extraction_code(self, selectors: dict, pre_actions: list, action_types: list, navigation_actions: list) -> str:
        """Generate complete extraction code based on collected selectors."""
        container_sel = selectors.get("container", "")
        
        code = """    async def extract_meetings(self, url: str, start_date: str, end_date: str) -> list:
        \"\"\"Extract meetings using Crawl4AI with noise removal.\"\"\"
        async with AsyncWebCrawler(verbose=False) as crawler:
"""
        
        if pre_actions:
            code += """
            result = await crawler.arun(
                url=url,
                word_count_threshold=10,
                bypass_cache=True
            )
            
            if not result.success:
                return []
            
            await self._execute_pre_actions(crawler, url, start_date, end_date)
            
            result = await crawler.arun(
                url=url,
                word_count_threshold=10,
                bypass_cache=True
            )
            
            if not result.success:
                return []
"""
        else:
            code += """
            result = await crawler.arun(
                url=url,
                word_count_threshold=10,
                bypass_cache=True
            )
            
            if not result.success:
                return []
"""
        
        code += """
            cleaned_html = self._remove_noise(result.html)
            soup = BeautifulSoup(cleaned_html, "html.parser")
            
            meetings = self._extract_from_soup(soup, url, start_date, end_date)
"""
        
        has_nav = navigation_actions and any(a.get("action_type") in ["click", "scroll", "wait"] for a in navigation_actions)
        if has_nav:
            code += """
            if self.navigation_actions:
                additional_meetings = await self._handle_navigation(crawler, url, start_date, end_date)
                meetings.extend(additional_meetings)
"""
        
        code += """
            return meetings
    
    def _remove_noise(self, html: str) -> str:
        \"\"\"Remove noise elements from HTML.\"\"\"
        soup = BeautifulSoup(html, "html.parser")
        
        noise_selectors = [
            "script", "style", "nav", "header", "footer",
            ".advertisement", ".ad", ".sidebar", ".menu",
            ".cookie-banner", ".popup", ".modal"
        ]
        
        for selector in noise_selectors:
            for element in soup.select(selector):
                element.decompose()
        
        return str(soup)
    
    def _extract_from_soup(self, soup: BeautifulSoup, base_url: str, start_date: str, end_date: str) -> list:
        \"\"\"Extract meetings using collected selectors.\"\"\"
        meetings = []
"""
        
        if container_sel:
            code += f"""
        containers = soup.select("{container_sel}")
        
        for container in containers:
            meeting = {{"""
            
            for field_name, selector in selectors.items():
                if field_name == "container":
                    continue
                
                if field_name in ["date", "title"]:
                    code += f"""
                "{field_name}": self._extract_field(container, "{selector}") if "{selector}" else None,"""
                else:
                    code += f"""
                "{field_name}": self._extract_url(container, "{selector}", base_url) if "{selector}" else None,"""
            
            code += """
            }
            
            if meeting.get("date") and self._is_in_date_range(meeting["date"], start_date, end_date):
                meetings.append(meeting)
"""
        else:
            code += """
        return meetings
"""
        
        code += """
        return meetings
    
    async def _execute_pre_actions(self, crawler, base_url: str, start_date: str, end_date: str):
        \"\"\"Execute pre-actions like date filters before extraction.\"\"\"
        for pre_action in sorted(self.pre_actions, key=lambda x: x.get("priority", 0), reverse=True):
            action_type = pre_action.get("action_type")
            selector = pre_action.get("selector")
            value = pre_action.get("value")
            
            try:
                if action_type == "click" and selector:
                    await crawler.arun(
                        url=base_url,
                        js_code=f'''
                        document.querySelector('{selector}')?.click();
                        await new Promise(r => setTimeout(r, 2000));
                        ''',
                        word_count_threshold=10
                    )
                elif action_type == "select" and selector and value:
                    await crawler.arun(
                        url=base_url,
                        js_code=f'''
                        const el = document.querySelector('{selector}');
                        if (el) {{
                            el.value = '{value}';
                            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            await new Promise(r => setTimeout(r, 2000));
                        }}
                        ''',
                        word_count_threshold=10
                    )
                elif action_type == "fill" and selector and value:
                    await crawler.arun(
                        url=base_url,
                        js_code=f'''
                        const el = document.querySelector('{selector}');
                        if (el) {{
                            el.value = '{value}';
                            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            await new Promise(r => setTimeout(r, 2000));
                        }}
                        ''',
                        word_count_threshold=10
                    )
            except:
                pass
    
    def _extract_field(self, container, selector: str) -> str:
        \"\"\"Extract text field using selector.\"\"\"
        if not selector:
            return None
        
        element = container.select_one(selector)
        if element:
            return element.get_text(strip=True)
        return None
    
    def _extract_url(self, container, selector: str, base_url: str) -> str:
        \"\"\"Extract URL using selector.\"\"\"
        if not selector:
            return None
        
        element = container.select_one(selector)
        if element:
            href = element.get("href")
            if href:
                return urljoin(base_url, href)
        return None
    
    def _is_in_date_range(self, date_str: str, start_date: str, end_date: str) -> bool:
        \"\"\"Check if date is in range.\"\"\"
        try:
            date = parser.parse(date_str)
            start = parser.parse(start_date)
            end = parser.parse(end_date)
            return start <= date <= end
        except:
            return True
"""
        
        if has_nav:
            code += """
    async def _handle_navigation(self, crawler, base_url: str, start_date: str, end_date: str) -> list:
        \"\"\"Handle navigation actions.\"\"\"
        all_meetings = []
        
        for nav_action in sorted(self.navigation_actions, key=lambda x: x.get("priority", 0), reverse=True):
            action_type = nav_action.get("action_type")
            selector = nav_action.get("selector")
            description = nav_action.get("description", "")
            
"""
            
            if "click" in action_types:
                code += """            if action_type == "click" and selector:
                try:
                    result = await crawler.arun(
                        url=base_url,
                        js_code=f'''
                        document.querySelector('{selector}')?.click();
                        await new Promise(r => setTimeout(r, 2000));
                        ''',
                        word_count_threshold=10
                    )
                    
                    if result.success:
                        cleaned_html = self._remove_noise(result.html)
                        soup = BeautifulSoup(cleaned_html, "html.parser")
                        meetings = self._extract_from_soup(soup, base_url, start_date, end_date)
                        all_meetings.extend(meetings)
                except:
                    pass
            
"""
            
            if "scroll" in action_types:
                code += """            elif action_type == "scroll" and selector:
                try:
                    result = await crawler.arun(
                        url=base_url,
                        js_code=f'''
                        const el = document.querySelector('{selector}');
                        if (el) {{
                            el.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                            await new Promise(r => setTimeout(r, 2000));
                        }}
                        ''',
                        word_count_threshold=10
                    )
                    
                    if result.success:
                        cleaned_html = self._remove_noise(result.html)
                        soup = BeautifulSoup(cleaned_html, "html.parser")
                        meetings = self._extract_from_soup(soup, base_url, start_date, end_date)
                        all_meetings.extend(meetings)
                except:
                    pass
            
"""
            
            if "wait" in action_types:
                code += """            elif action_type == "wait":
                try:
                    await asyncio.sleep(3)
                    result = await crawler.arun(
                        url=base_url,
                        word_count_threshold=10
                    )
                    
                    if result.success:
                        cleaned_html = self._remove_noise(result.html)
                        soup = BeautifulSoup(cleaned_html, "html.parser")
                        meetings = self._extract_from_soup(soup, base_url, start_date, end_date)
                        all_meetings.extend(meetings)
                except:
                    pass
            
"""
            
            code += """
        return all_meetings
"""
        
        return code
    
    async def _scrape_meetings(self, url: str, start_date: str, end_date: str, task_id: int = None, selector_id: int = None) -> Dict[str, Any]:
        """Step 2: Collect meeting data using generated domain scraper."""
        try:
            print(f"   🌐 STEP 2: Collecting meeting data from: {url}")
            print(f"   📅 Date range: {start_date} to {end_date}")
            
            if task_id:
                self.db.update_task_status(task_id, "collecting_data")
            
            from urllib.parse import urlparse
            domain = urlparse(url).netloc.replace("www.", "")
            
            if not selector_id and task_id:
                selector_info = self.db.get_selectors(task_id)
                if selector_info:
                    selector_id = selector_info.get("id")
            
            scraper_file = Path(__file__).parent / "scrapers" / f"{domain}_scraper.py"
            
            if not scraper_file.exists():
                return {"success": False, "error": f"Scraper file not found: {scraper_file}. Run collect_selectors first."}
            
            import subprocess
            import sys
            
            print(f"   🚀 Running domain scraper: {scraper_file.name}")
            
            result = subprocess.run(
                [sys.executable, str(scraper_file), domain, url, start_date, end_date],
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                print(f"   ⚠️  Scraper stderr: {result.stderr[:500]}")
                return {"success": False, "error": f"Scraper failed: {result.stderr[:200]}"}
            
            try:
                output = json.loads(result.stdout)
                meetings = output.get("meetings", [])
                
                print(f"   ✅ Extracted {len(meetings)} meetings")
                
                if task_id and selector_id:
                    collection_id = self.db.save_meetings(task_id, selector_id, meetings)
                    self.db.update_task_status(task_id, "data_collected")
                    print(f"   💾 Data saved to database (collection_id: {collection_id})")
                
                return {
                    "success": True,
                    "url": url,
                    "meetings_count": len(meetings),
                    "meetings": meetings
                }
            except json.JSONDecodeError as e:
                print(f"   ⚠️  Scraper output: {result.stdout[:500]}")
                return {"success": False, "error": f"Failed to parse scraper output: {str(e)}"}
                
        except subprocess.TimeoutExpired:
            print(f"   ⏱️  Scraper timed out")
            if task_id:
                self.db.update_task_status(task_id, "data_collection_failed")
            return {"success": False, "error": "Scraper execution timed out"}
        except Exception as e:
            print(f"   ❌ Scraping error: {str(e)}")
            if task_id:
                self.db.update_task_status(task_id, "data_collection_failed")
            return {"success": False, "error": str(e), "url": url}
    
    def _execute_tool_call(self, tool_name: str, arguments: Dict[str, Any], tool_call_id: str = None) -> Dict[str, Any]:
        """Execute a tool and handle special cases."""
        if tool_name == "collect_selectors":
            url = arguments.get("url")
            start_date = arguments.get("start_date")
            end_date = arguments.get("end_date")
            task_id = arguments.get("task_id")
            
            if not all([url, start_date, end_date]):
                return {"success": False, "error": "Missing url, start_date, or end_date"}
            
            if not task_id:
                pending_tasks = self.db.get_pending_tasks()
                for task in pending_tasks:
                    if task.get("url") == url:
                        task_id = task["id"]
                        break
            
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            result = loop.run_until_complete(self._collect_selectors(url, start_date, end_date, task_id))
            if result.get("success") and task_id:
                selector_info = self.db.get_selectors(task_id)
                if selector_info:
                    result["selector_id"] = selector_info["id"]
        elif tool_name == "scrape_meetings":
            url = arguments.get("url")
            start_date = arguments.get("start_date")
            end_date = arguments.get("end_date")
            task_id = arguments.get("task_id")
            selector_id = arguments.get("selector_id")
            
            if not all([url, start_date, end_date]):
                return {"success": False, "error": "Missing url, start_date, or end_date"}
            
            if not task_id:
                pending_tasks = self.db.get_pending_tasks()
                for task in pending_tasks:
                    if task.get("url") == url:
                        task_id = task["id"]
                        break
            
            if not selector_id and task_id:
                selector_info = self.db.get_selectors(task_id)
                if selector_info:
                    selector_id = selector_info.get("id")
            
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            result = loop.run_until_complete(self._scrape_meetings(url, start_date, end_date, task_id, selector_id))
            
            if result.get("success") and task_id:
                output_file = self.output_dir / f"meetings_{task_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(output_file, "w") as f:
                    json.dump({
                        "task_id": task_id,
                        "url": url,
                        "total_meetings": len(result.get("meetings", [])),
                        "extracted_at": datetime.now().isoformat(),
                        "meetings": result.get("meetings", [])
                    }, f, indent=2)
                print(f"   💾 Saved {len(result.get('meetings', []))} meetings to {output_file}")
                self.db.update_task_status(task_id, "completed")
        else:
            result = FileTools.execute_tool(tool_name, arguments)
        
        self.execution_history.append({
            "tool": tool_name,
            "arguments": arguments,
            "result": result,
            "timestamp": datetime.now().isoformat()
        })
        
        if tool_name == "self_exit":
            self.should_exit = True
            status = arguments.get("status", "unknown")
            reason = arguments.get("reason", "No reason provided")
            print(f"\n🛑 Agent self-terminating: {reason} (status: {status})")
        
        return result
    
    def _check_progress(self, result: Dict[str, Any], tool_name: str):
        """Check and display what was accomplished."""
        if tool_name == "collect_selectors":
            domain = result.get("domain", "unknown")
            selector_file = result.get("selector_file", "")
            print(f"   📋 Progress: Selectors collected for {domain}")
            if selector_file:
                print(f"      💾 Saved to: {selector_file}")
        elif tool_name == "scrape_meetings":
            count = result.get("meetings_count", 0)
            print(f"   📋 Progress: Extracted {count} meetings")
        elif tool_name == "create_file":
            file_path = result.get("message", "").split(": ")[-1] if result.get("message") else "unknown"
            print(f"   📋 Progress: File created - {file_path}")
        elif tool_name == "read_file":
            size = result.get("size", 0)
            print(f"   📋 Progress: Read {size} characters from file")
        elif tool_name == "run_python":
            return_code = result.get("return_code", -1)
            print(f"   📋 Progress: Code executed (return code: {return_code})")
        
        total_actions = len([h for h in self.execution_history if h.get("result", {}).get("success")])
        print(f"   📊 Total successful actions so far: {total_actions}")
    
    def _try_alternative_approach(self, failed_approach: Dict[str, Any], user_instruction: str):
        """Try alternative approach when one fails."""
        self.failed_approaches.append(failed_approach)
        
        print(f"\n🔄 Previous approach failed. Trying alternative...")
        print(f"   Failed: {failed_approach.get('tool')} - {failed_approach.get('error', 'Unknown error')}")
        
        alternatives = failed_approach.get("alternatives", [])
        if alternatives:
            print(f"   💡 Alternative approaches available: {len(alternatives)}")
    
    def _load_input_tasks(self) -> List[Dict[str, Any]]:
        """Load tasks from input files."""
        tasks = []
        if not self.input_dir.exists():
            return tasks
        
        for input_file in self.input_dir.glob("*.json"):
            try:
                with open(input_file, "r") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        tasks.extend(data)
                    elif isinstance(data, dict):
                        tasks.append(data)
                print(f"   📂 Loaded {len(data) if isinstance(data, list) else 1} task(s) from {input_file.name}")
            except Exception as e:
                print(f"   ⚠️  Error reading {input_file}: {e}")
        
        return tasks
    
    def execute(self, instruction: str = None) -> Dict[str, Any]:
        """Main execution loop - fully autonomous with database tracking."""
        print(f"\n🚀 Autonomous Orchestrator Starting")
        
        input_tasks = self._load_input_tasks()
        
        task_ids = []
        for task in input_tasks:
            task_id = self.db.create_task(
                url=task.get("url", ""),
                start_date=task.get("start_date", ""),
                end_date=task.get("end_date", "")
            )
            task_ids.append(task_id)
            print(f"   📝 Created task {task_id}: {task.get('url', '')}")
        
        if task_ids:
            print(f"📂 Processing {len(task_ids)} task(s) from database")
            if not instruction:
                instruction = f"Process {len(task_ids)} task(s) step-by-step: first collect selectors, then extract data"
        
        if instruction:
            print(f"📋 Task: {instruction}")
        else:
            instruction = "Process all pending tasks from database"
            print(f"📋 Task: {instruction}")
        
        print("=" * 60)
        
        self._add_message("user", instruction)
        if task_ids:
            pending_tasks = [self.db.get_task(tid) for tid in task_ids]
            self._add_message("user", f"Tasks to process: {json.dumps(pending_tasks, indent=2)}")
        
        self.should_exit = False
        
        iteration = 0
        last_successful_action = None
        
        while not self.should_exit:
            iteration += 1
            print(f"\n🔄 Iteration {iteration} (agent will self-exit when task is complete)")
            
            if iteration > 1:
                context = {
                    "iteration": iteration,
                    "last_action": last_successful_action,
                    "failed_count": len(self.failed_approaches)
                }
            else:
                context = None
            
            decision = self._analyze_and_decide(instruction, context)
            
            if "error" in decision:
                print(f"   ❌ Decision error: {decision['error']}")
                break
            
            message = decision["message"]
            msg_dict = {
                "role": message.role,
                "content": message.content or ""
            }
            if message.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    }
                    for tc in message.tool_calls
                ]
            self.messages.append(msg_dict)
            
            if message.tool_calls:
                print(f"   📞 LLM requested {len(message.tool_calls)} tool(s)")
                
                all_success = True
                for idx, tool_call in enumerate(message.tool_calls):
                    tool_name = tool_call.function.name
                    arguments = json.loads(tool_call.function.arguments)
                    
                    if idx > 0:
                        print(f"   ⏳ Waiting 1s before next tool call...")
                        time.sleep(1)
                    
                    result = self._execute_tool_call(tool_name, arguments, tool_call.id)
                    
                    if result.get("success"):
                        print(f"   ✅ {tool_name} succeeded")
                        self._check_progress(result, tool_name)
                        last_successful_action = {"tool": tool_name, "result": result}
                    else:
                        print(f"   ❌ {tool_name} failed: {result.get('error', 'Unknown')}")
                        all_success = False
                        
                        failed_approach = {
                            "tool": tool_name,
                            "arguments": arguments,
                            "error": result.get("error"),
                            "iteration": iteration
                        }
                        self._try_alternative_approach(failed_approach, instruction)
                    
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
                    
                    time.sleep(1)
                    
                    if self.should_exit:
                        break
                
                if not all_success and iteration > 3:
                    print(f"   ⚠️  Multiple failures detected. LLM will try alternative approach...")
            else:
                response_text = message.content or ""
                print(f"   💬 LLM Response: {response_text[:200]}...")
                
                if "complete" in response_text.lower() or "done" in response_text.lower():
                    print(f"   ✅ Task appears complete")
                    break
            
            time.sleep(0.5)
        
        final_status = "success" if self.should_exit else "incomplete"
        
        try:
            asyncio.run(self.close())
        except:
            pass
        
        all_meetings = []
        for hist in self.execution_history:
            if hist.get("tool") == "scrape_meetings":
                result = hist.get("result", {})
                if result.get("success") and result.get("meetings"):
                    all_meetings.extend(result["meetings"])
        
        if all_meetings:
            output_file = self.output_dir / f"meetings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w") as f:
                json.dump({
                    "total_meetings": len(all_meetings),
                    "extracted_at": datetime.now().isoformat(),
                    "meetings": all_meetings
                }, f, indent=2)
            print(f"\n💾 Saved {len(all_meetings)} meetings to {output_file}")
        
        return {
            "status": final_status,
            "iterations": iteration,
            "execution_history": self.execution_history,
            "failed_approaches": self.failed_approaches,
            "meetings_extracted": len(all_meetings)
        }
    
    async def close(self):
        """Close browser and cleanup."""
        if self.browser_manager:
            await self.browser_manager.close()
    
    def reset(self):
        """Reset agent state."""
        self.messages = []
        self.execution_history = []
        self.failed_approaches = []
        self.should_exit = False


def main():
    """CLI for autonomous orchestrator."""
    import sys
    
    instruction = None
    if len(sys.argv) >= 2:
        instruction = " ".join(sys.argv[1:])
    
    orchestrator = AutonomousOrchestrator()
    try:
        result = orchestrator.execute(instruction)
        print(f"\n{'='*60}")
        print(f"📊 Final Status: {result['status']}")
        print(f"🔄 Iterations: {result['iterations']}")
        print(f"✅ Successful Actions: {len([h for h in result['execution_history'] if h.get('result', {}).get('success')])}")
        print(f"❌ Failed Approaches: {len(result['failed_approaches'])}")
        if result.get('meetings_extracted', 0) > 0:
            print(f"📋 Meetings Extracted: {result['meetings_extracted']}")
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        asyncio.run(orchestrator.close())
    except Exception as e:
        print(f"\n❌ Error: {e}")
        asyncio.run(orchestrator.close())


if __name__ == "__main__":
    main()

