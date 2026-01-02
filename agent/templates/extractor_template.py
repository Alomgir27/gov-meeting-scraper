"""
GENERIC EXTRACTOR TEMPLATE WITH CORE ENGINE
This is the master template. AI just copies this file.
Uses FULL CORE SYSTEM: browser, stealth, pagination, URL resolution, etc.
"""
import sys
import asyncio
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.engine import ScraperEngine
from src.storage.models import ScraperConfig


def extract_meetings(html, url, start_date, end_date, config):
    """
    Extract meetings using FULL CORE ENGINE.
    
    Core Features Used:
    - Browser automation with stealth mode (anti-bot)
    - URL resolution for documents and videos
    - Pagination auto-detection and traversal
    - Calendar/year navigation
    - JS-heavy site handling
    - Universal extraction (works on ANY site)
    - Smart retry logic
    
    AI just needs to ensure URL is correct.
    Core engine handles everything automatically.
    """
    
    async def scrape_with_core():
        """Use ScraperEngine with all core features."""
        # Extract domain from URL for config
        from urllib.parse import urlparse
        domain = urlparse(url).netloc.replace('www.', '').split('.')[0]
        
        # ✅ Core engine config (uses all core features)
        scraper_config = ScraperConfig(
            domain=domain,
            rate_limit=1,
            timeout=30
        )
        
        # ✅ Run with FULL CORE ENGINE
        async with ScraperEngine(scraper_config, use_universal_only=True) as engine:
            results = await engine.scrape_meetings([url], start_date, end_date)
            
            if results and len(results) > 0:
                meetings = results[0].medias
                
                # Convert to dict format
                return [
                    {
                        'date': m.date,
                        'title': m.title or '',
                        'agenda_url': getattr(m, 'agenda_url', None),
                        'minutes_url': getattr(m, 'minutes_url', None),
                        'meeting_url': getattr(m, 'meeting_url', None)
                    }
                    for m in meetings
                ]
            
            return []
    
    # Run async core engine
    return asyncio.run(scrape_with_core())

