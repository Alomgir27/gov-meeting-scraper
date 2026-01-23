"""
Browser manager with stealth mode and resource blocking for fast, undetected scraping.

Features:
- Stealth injection (bypasses bot detection)
- Resource blocking (images/CSS/fonts - 3x faster loads)
- Screenshot mode (loads all resources for visual analysis)
- Fingerprint rotation (on detection, creates new context)
"""
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from .stealth import StealthManager, StealthConfig


class BrowserManager:
    def __init__(
        self, 
        stealth_config: Optional[StealthConfig] = None, 
        headless: bool = True,
        screenshot_mode: bool = False,
        user_data_dir: Optional[str] = None
    ):
        self.headless = headless
        self.screenshot_mode = screenshot_mode
        self.stealth = StealthManager(stealth_config or StealthConfig())
        self.user_data_dir = user_data_dir
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        
    async def __aenter__(self):
        await self.start()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
        
    async def start(self) -> None:
        if self._browser:
            return
            
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=self.stealth.get_browser_args()
        )
        
    async def _get_context(self) -> BrowserContext:
        if not self._context:
            if not self._browser:
                await self.start()
            
            viewport = self.stealth.get_viewport()
            user_agent = self.stealth.get_user_agent()
            
            context_options = {
                'viewport': viewport,
                'user_agent': user_agent,
                'locale': self.stealth.LOCALES[0],
                'timezone_id': self.stealth.TIMEZONES[0]
            }
            
            # Add storage state for persistent cache if user_data_dir specified
            if self.user_data_dir:
                from pathlib import Path
                Path(self.user_data_dir).mkdir(parents=True, exist_ok=True)
                storage_file = Path(self.user_data_dir) / 'storage_state.json'
                if storage_file.exists():
                    context_options['storage_state'] = str(storage_file)
            
            self._context = await self._browser.new_context(**context_options)
        
        return self._context
        
    async def new_page(self, allow_resources: bool = None) -> Page:
        """
        Create new page with stealth scripts and optional resource blocking.
        
        Args:
            allow_resources: Override resource loading. If None, uses screenshot_mode setting.
                           True = load all resources (CSS, images, fonts)
                           False = block resources for speed
        """
        context = await self._get_context()
        page = await context.new_page()
        
        should_allow = allow_resources if allow_resources is not None else self.screenshot_mode
        
        if not should_allow:
            BLOCKED_RESOURCES = ["image", "font", "stylesheet", "media"]
            await page.route("**/*", lambda route: route.abort() 
                if route.request.resource_type in BLOCKED_RESOURCES 
                else route.continue_())
        
        await self.stealth.apply_stealth_scripts(page)
        return page
        
    async def recreate_context(self) -> None:
        """Recreate context with new fingerprint for bot detection bypass."""
        if self._context:
            try:
                await self._context.close()
            except:
                pass
            self._context = None
        
        self.stealth.rotate_fingerprint()
    
    async def close(self) -> None:
        if self._context:
            try:
                await self._context.close()
            except:
                pass
            self._context = None
        
        if self._browser:
            await self._browser.close()
            self._browser = None
            
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
