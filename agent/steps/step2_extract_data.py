"""
Step 2: Execute Extraction - Use discovered locators to extract data

This step takes the analysis result from Step 1 and extracts actual data.
It's designed to be called BY THE AGENT, not manually.
"""

from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlparse
import json
import sys
import re
import asyncio

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agent.logger import Logger
from agent.storage.step_storage import StepStorage


class Step2ExtractData:
    """
    Extract data using locators from Step 1 Domain Analysis.
    
    This step:
    1. Loads the analysis result (selectors, patterns)
    2. Navigates to the page
    3. Applies any required navigation actions
    4. Extracts all matching data
    5. Saves results to JSON
    """
    
    def __init__(self):
        self.logger = Logger("Step2ExtractData")
        self.step_storage = StepStorage()
        
    def execute(
        self,
        url: str,
        start_date: str = None,
        end_date: str = None,
        analysis_result: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Execute data extraction using discovered locators.
        
        Args:
            url: Target URL to extract from
            start_date: Filter start date (YYYY-MM-DD)
            end_date: Filter end date (YYYY-MM-DD)  
            analysis_result: Optional - pass analysis directly, else load from cache
            
        Returns:
            Extraction result with meetings data
        """
        self.logger.info(f"🚀 Starting extraction for: {url}")
        
        # Load analysis if not provided
        if not analysis_result:
            cached = self.step_storage.get_step_output(url, "step1_domain_analysis")
            if cached and cached.get("output", {}).get("success"):
                analysis_result = cached["output"]
                self.logger.info("📦 Loaded cached analysis result")
            else:
                return {
                    "success": False,
                    "error": "No analysis found. Run analyze_domain first."
                }
        
        if not analysis_result.get("success"):
            return {
                "success": False,
                "error": "Analysis was not successful. Cannot extract."
            }
        
        # Extract data
        try:
            meetings = self._extract_with_locators(url, analysis_result)
            
            # Filter by date if provided
            if start_date or end_date:
                meetings = self._filter_by_date(meetings, start_date, end_date)
            
            # Save results
            output_path = self._save_results(url, meetings)
            
            result = {
                "success": True,
                "url": url,
                "meetings_count": len(meetings),
                "meetings": meetings,
                "output_path": str(output_path),
                "extracted_at": datetime.now().isoformat()
            }
            
            self.step_storage.save_step_output(url, "step2_extract_data", result)
            
            self.logger.info(f"✅ Extracted {len(meetings)} meetings")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ Extraction failed: {str(e)}")
            import traceback
            return {
                "success": False,
                "error": str(e),
                "traceback": traceback.format_exc()
            }
    
    def _extract_with_locators(
        self, 
        url: str, 
        analysis: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract data using the discovered locators."""
        from bs4 import BeautifulSoup
        from src.core.browser import BrowserManager
        from src.core.stealth import StealthConfig
        
        container_selector = analysis.get("container_selector", "")
        field_selectors = analysis.get("field_selectors", {})
        navigation_needed = analysis.get("navigation_needed", [])
        
        async def _fetch_and_extract():
            stealth = StealthConfig(
                use_proxy=False,
                randomize_viewport=True,
                user_agent_rotation=True
            )
            
            async with BrowserManager(stealth, headless=True) as browser:
                page = await browser.new_page()
                try:
                    await page.goto(url, wait_until="networkidle", timeout=60000)
                    await asyncio.sleep(2)
                    
                    # Execute navigation actions if needed
                    for nav in navigation_needed:
                        action = nav.get("action", "")
                        selector = nav.get("selector", "")
                        wait_after = nav.get("wait_after", 1000)
                        
                        if action == "click" and selector:
                            try:
                                await page.click(selector)
                                await asyncio.sleep(wait_after / 1000)
                            except:
                                pass
                        elif action == "scroll":
                            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                            await asyncio.sleep(wait_after / 1000)
                    
                    html = await page.content()
                    return html
                    
                finally:
                    await page.close()
        
        html = asyncio.run(_fetch_and_extract())
        soup = BeautifulSoup(html, "html.parser")
        
        meetings = []
        
        # Try table-based extraction first
        if container_selector in ["table", "tbody", "tr"] or "table" in container_selector.lower():
            meetings = self._extract_from_tables(soup, url, field_selectors)
        
        # Try list-based extraction
        if not meetings and (container_selector in ["ul", "ol", "li"] or "list" in container_selector.lower()):
            meetings = self._extract_from_lists(soup, url, field_selectors)
        
        # Fall back to generic selector extraction
        if not meetings:
            meetings = self._extract_generic(soup, url, container_selector, field_selectors)
        
        return meetings
    
    def _extract_from_tables(
        self, 
        soup: "BeautifulSoup", 
        base_url: str,
        field_selectors: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract meeting data from tables."""
        meetings = []
        
        date_sel = field_selectors.get("date", {})
        title_sel = field_selectors.get("title", {})
        url_sel = field_selectors.get("url", {})
        
        for table in soup.find_all("table"):
            rows = table.find_all("tr")
            
            for row in rows:
                meeting = {}
                
                # Extract date
                if date_sel:
                    selector = date_sel.get("selector", "")
                    if "data-label" in selector:
                        label = re.search(r"data-label=['\"]([^'\"]+)['\"]", selector)
                        if label:
                            cell = row.find("td", {"data-label": label.group(1)})
                            if cell:
                                meeting["date"] = cell.get_text(strip=True)
                    else:
                        # Try nth-child
                        cells = row.find_all("td")
                        if cells:
                            meeting["date"] = cells[0].get_text(strip=True)
                
                # Extract title
                if title_sel:
                    selector = title_sel.get("selector", "")
                    if "data-label" in selector:
                        label = re.search(r"data-label=['\"]([^'\"]+)['\"]", selector)
                        if label:
                            cell = row.find("td", {"data-label": label.group(1)})
                            if cell:
                                meeting["title"] = cell.get_text(strip=True)
                    else:
                        cells = row.find_all("td")
                        if len(cells) > 1:
                            meeting["title"] = cells[1].get_text(strip=True)
                
                # Extract URL
                if url_sel:
                    selector = url_sel.get("selector", "")
                    if "data-label" in selector:
                        label_match = re.search(r"data-label=['\"]([^'\"]+)['\"]", selector)
                        if label_match:
                            cell = row.find("td", {"data-label": label_match.group(1)})
                            if cell:
                                link = cell.find("a")
                                if link and link.get("href"):
                                    meeting["url"] = urljoin(base_url, link.get("href"))
                    else:
                        link = row.find("a", href=True)
                        if link:
                            meeting["url"] = urljoin(base_url, link.get("href"))
                
                if meeting.get("date") or meeting.get("title"):
                    meeting["category"] = self._detect_category(meeting)
                    meetings.append(meeting)
        
        return meetings
    
    def _extract_from_lists(
        self, 
        soup: "BeautifulSoup", 
        base_url: str,
        field_selectors: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract meeting data from lists."""
        meetings = []
        
        date_regex = field_selectors.get("date", {}).get("regex", r"\w+ \d{1,2},? \d{4}")
        
        for list_el in soup.find_all(["ul", "ol"]):
            for item in list_el.find_all("li"):
                text = item.get_text(strip=True)
                link = item.find("a", href=True)
                
                # Try to extract date from text
                date_match = re.search(date_regex, text)
                
                if date_match or link:
                    meeting = {
                        "date": date_match.group(0) if date_match else "",
                        "title": text[:100],
                        "url": urljoin(base_url, link.get("href")) if link else None
                    }
                    meeting["category"] = self._detect_category(meeting)
                    meetings.append(meeting)
        
        return meetings
    
    def _extract_generic(
        self, 
        soup: "BeautifulSoup", 
        base_url: str,
        container_selector: str,
        field_selectors: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generic extraction using CSS selectors."""
        meetings = []
        
        try:
            containers = soup.select(container_selector) if container_selector else []
            
            for container in containers:
                meeting = {}
                
                for field_name, field_info in field_selectors.items():
                    if isinstance(field_info, dict):
                        selector = field_info.get("selector", "")
                        attribute = field_info.get("attribute", "text")
                        
                        if selector:
                            element = container.select_one(selector)
                            if element:
                                if attribute == "href":
                                    value = element.get("href", "")
                                    meeting[field_name] = urljoin(base_url, value) if value else None
                                elif attribute == "text":
                                    meeting[field_name] = element.get_text(strip=True)
                                else:
                                    meeting[field_name] = element.get(attribute, element.get_text(strip=True))
                
                if meeting:
                    meeting["category"] = self._detect_category(meeting)
                    meetings.append(meeting)
                    
        except Exception as e:
            self.logger.warning(f"Generic extraction error: {e}")
        
        return meetings
    
    def _detect_category(self, meeting: Dict[str, Any]) -> str:
        """Detect category based on content."""
        text = f"{meeting.get('title', '')} {meeting.get('url', '')}".lower()
        
        if "agenda" in text:
            return "AGENDA"
        elif "minute" in text:
            return "MINUTES"
        elif "video" in text or "watch" in text:
            return "VIDEO"
        elif "packet" in text:
            return "PACKET"
        else:
            return "DOCUMENT"
    
    def _filter_by_date(
        self, 
        meetings: List[Dict[str, Any]], 
        start_date: str = None,
        end_date: str = None
    ) -> List[Dict[str, Any]]:
        """Filter meetings by date range."""
        from dateutil import parser
        
        if not start_date and not end_date:
            return meetings
        
        filtered = []
        start = parser.parse(start_date) if start_date else None
        end = parser.parse(end_date) if end_date else None
        
        for meeting in meetings:
            date_str = meeting.get("date", "")
            if not date_str:
                filtered.append(meeting)  # Keep items without dates
                continue
            
            try:
                meeting_date = parser.parse(date_str)
                
                if start and meeting_date < start:
                    continue
                if end and meeting_date > end:
                    continue
                    
                # Add ISO date
                meeting["date_iso"] = meeting_date.strftime("%Y-%m-%d")
                filtered.append(meeting)
                
            except:
                filtered.append(meeting)  # Keep unparseable dates
        
        return filtered
    
    def _save_results(self, url: str, meetings: List[Dict[str, Any]]) -> Path:
        """Save extraction results to JSON file."""
        output_dir = Path(__file__).parent.parent / "output"
        output_dir.mkdir(exist_ok=True)
        
        domain = urlparse(url).netloc.replace("www.", "").replace(".", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = output_dir / f"{domain}_meetings_{timestamp}.json"
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump({
                "url": url,
                "extracted_at": datetime.now().isoformat(),
                "count": len(meetings),
                "meetings": meetings
            }, f, indent=2, ensure_ascii=False)
        
        return output_path


# Convenience function
def extract_data(
    url: str, 
    start_date: str = None, 
    end_date: str = None,
    analysis_result: Dict[str, Any] = None
) -> Dict[str, Any]:
    """Extract data from URL using discovered locators."""
    extractor = Step2ExtractData()
    return extractor.execute(url, start_date, end_date, analysis_result)
