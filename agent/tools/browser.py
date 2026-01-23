"""
Browser Tools - Playwright-based browser automation.
"""
import asyncio
import threading
import json
from typing import Dict, Any, Optional, List, Literal
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool

from ..config import settings


class BrowserSession:
    """
    Singleton browser session manager.
    Ensures only one browser instance exists across all tool calls.
    """
    _instance = None
    _lock = threading.Lock()
    
    def __init__(self):
        self._page = None
        self._browser = None
        self._playwright = None
        self._current_url = ""
        self._domain_folder = ""
    
    @classmethod
    def get_instance(cls) -> "BrowserSession":
        """Get the singleton session instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance
    
    async def _ensure_browser(self):
        """Ensure browser is running."""
        if self._page and not self._page.is_closed():
            return self._page
        
        # Import playwright
        from playwright.async_api import async_playwright
        
        # Close existing if any
        if self._browser:
            try:
                await self._browser.close()
            except:
                pass
        if self._playwright:
            try:
                await self._playwright.stop()
            except:
                pass
        
        # Start fresh - ALWAYS headless
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)
        context = await self._browser.new_context()
        self._page = await context.new_page()
        
        return self._page
    
    async def navigate(self, url: str, wait_until: str = "domcontentloaded", timeout: int = None) -> Dict[str, Any]:
        """Navigate to a URL."""
        try:
            page = await self._ensure_browser()
            timeout = timeout or settings.browser_timeout
            
            await page.goto(url, wait_until=wait_until, timeout=timeout)
            await page.wait_for_timeout(2000)  # Brief wait for dynamic content
            
            self._current_url = page.url
            title = await page.title()
            
            return {
                "success": True,
                "url": page.url,
                "title": title,
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "url": url,
            }
    
    async def execute_action(
        self,
        action_type: str,
        selector: str = None,
        text: str = None,
        direction: str = None,
        amount: int = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Execute a browser action."""
        try:
            page = await self._ensure_browser()
            
            if action_type == "click":
                if not selector:
                    return {"success": False, "error": "Selector required for click"}
                await page.click(selector, timeout=kwargs.get("timeout", 5000))
                await page.wait_for_timeout(1000)
                return {"success": True, "action": "click", "selector": selector}
            
            elif action_type == "type":
                if not selector or not text:
                    return {"success": False, "error": "Selector and text required for type"}
                await page.fill(selector, text, timeout=kwargs.get("timeout", 5000))
                return {"success": True, "action": "type", "selector": selector}
            
            elif action_type == "scroll":
                direction = direction or "down"
                amount = amount or 500
                
                if direction == "down":
                    await page.evaluate(f"window.scrollBy(0, {amount})")
                elif direction == "up":
                    await page.evaluate(f"window.scrollBy(0, -{amount})")
                elif direction == "bottom":
                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                elif direction == "top":
                    await page.evaluate("window.scrollTo(0, 0)")
                
                await page.wait_for_timeout(500)
                return {"success": True, "action": "scroll", "direction": direction}
            
            elif action_type == "hover":
                if not selector:
                    return {"success": False, "error": "Selector required for hover"}
                await page.hover(selector, timeout=kwargs.get("timeout", 5000))
                return {"success": True, "action": "hover", "selector": selector}
            
            elif action_type == "press":
                key = kwargs.get("key", "Enter")
                if selector:
                    await page.press(selector, key, timeout=kwargs.get("timeout", 5000))
                else:
                    await page.keyboard.press(key)
                return {"success": True, "action": "press", "key": key}
            
            elif action_type == "wait":
                timeout = amount or 1000
                await page.wait_for_timeout(timeout)
                return {"success": True, "action": "wait", "duration": timeout}
            
            else:
                return {"success": False, "error": f"Unknown action type: {action_type}"}
                
        except Exception as e:
            return {"success": False, "error": str(e), "action": action_type}
    
    async def evaluate_js(self, script: str, save_to_file: str = None) -> Dict[str, Any]:
        """Execute JavaScript on the page."""
        try:
            page = await self._ensure_browser()
            result = await page.evaluate(script)
            
            # Optionally save result to file
            if save_to_file and result:
                output_path = Path(save_to_file)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(result, f, indent=2, ensure_ascii=False, default=str)
            
            return {
                "success": True,
                "result": result,
                "saved_to": save_to_file if save_to_file else None,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def screenshot(self, path: str = None, full_page: bool = False) -> Dict[str, Any]:
        """Take a screenshot of the page."""
        try:
            page = await self._ensure_browser()
            
            if not path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                path = f"output/screenshots/screenshot_{timestamp}.png"
            
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=path, full_page=full_page)
            
            return {"success": True, "path": path}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def close(self):
        """Close the browser session."""
        if self._page:
            try:
                await self._page.close()
            except:
                pass
            self._page = None
        
        if self._browser:
            try:
                await self._browser.close()
            except:
                pass
            self._browser = None
        
        if self._playwright:
            try:
                await self._playwright.stop()
            except:
                pass
            self._playwright = None
    
    @property
    def current_url(self) -> str:
        return self._current_url


# Global session for reuse
_session: Optional[BrowserSession] = None

def get_session_manager() -> BrowserSession:
    """Get the browser session manager."""
    global _session
    if _session is None:
        _session = BrowserSession()
    return _session


def run_async(coro):
    """Run async coroutine - create new event loop if needed."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're in an async context, we can't use run
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result(timeout=120)
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        # No event loop, create one
        return asyncio.run(coro)


# === LangChain Tools ===

@tool
def browser_navigate(
    url: str,
    wait_until: str = "domcontentloaded",
    timeout: int = 60000,
) -> Dict[str, Any]:
    """
    Navigate to a URL in the browser.
    
    Args:
        url: The URL to navigate to
        wait_until: Wait strategy - "domcontentloaded", "load", or "networkidle"
        timeout: Navigation timeout in milliseconds
        
    Returns:
        Dict with success status, final URL, and page title
    """
    session = get_session_manager()
    
    # Set up domain folder
    from src.utils.helpers import get_domain_folder_name
    domain = get_domain_folder_name(url)
    session._domain_folder = domain
    
    # Create output directory
    output_dir = Path(f"output/domains/{domain}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    return run_async(session.navigate(url, wait_until, timeout))


@tool
def browser_action(
    action_type: Literal["click", "type", "scroll", "hover", "press", "wait"],
    selector: str = None,
    text: str = None,
    direction: str = None,
    amount: int = None,
    key: str = None,
    timeout: int = 5000,
) -> Dict[str, Any]:
    """
    Perform a browser action (click, type, scroll, hover, press key, wait).
    
    Args:
        action_type: The action to perform
        selector: CSS selector for element (required for click, type, hover)
        text: Text to type (required for type action)
        direction: Scroll direction - "up", "down", "top", "bottom"
        amount: Scroll amount in pixels or wait duration in ms
        key: Key to press (for press action)
        timeout: Action timeout in milliseconds
        
    Returns:
        Dict with success status and action details
    """
    session = get_session_manager()
    return run_async(
        session.execute_action(
            action_type=action_type,
            selector=selector,
            text=text,
            direction=direction,
            amount=amount,
            key=key,
            timeout=timeout,
        )
    )


@tool
def browser_evaluate(
    script: str,
    save_to_file: str = None,
) -> Dict[str, Any]:
    """
    Execute JavaScript on the current page. Most powerful tool for DOM inspection and data extraction.
    
    Args:
        script: JavaScript code to execute (should return a value)
        save_to_file: Optional path to save JSON result
        
    Returns:
        Dict with success status and execution result
        
    Examples:
        - Get page info: "return {title: document.title, url: location.href}"
        - Count elements: "return document.querySelectorAll('table tr').length"
        - Extract data: "return Array.from(document.querySelectorAll('.meeting')).map(e => ({title: e.textContent}))"
    """
    session = get_session_manager()
    return run_async(session.evaluate_js(script, save_to_file))


@tool
def browser_screenshot(
    path: str = None,
    full_page: bool = False,
) -> Dict[str, Any]:
    """
    Take a screenshot of the current page.
    
    Args:
        path: File path for screenshot (auto-generated if not provided)
        full_page: Whether to capture the full scrollable page
        
    Returns:
        Dict with success status and screenshot path
    """
    session = get_session_manager()
    return run_async(session.screenshot(path, full_page))
