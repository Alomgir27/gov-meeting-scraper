"""
Rate limiting, URL normalization, and validation utilities.

Utilities:
- RateLimiter: Token bucket rate limiting with acquire() async method
- normalize_url: Convert relative URLs to absolute with base URL
- is_valid_url: Validate URL has proper scheme and netloc
"""
import asyncio
from urllib.parse import urlparse, urljoin


class RateLimiter:
    def __init__(self, rate: int = 2):
        self.rate = rate
        self.last_call = 0
        
    async def acquire(self):
        now = asyncio.get_event_loop().time()
        time_since_last = now - self.last_call
        if time_since_last < (1.0 / self.rate):
            await asyncio.sleep((1.0 / self.rate) - time_since_last)
        self.last_call = asyncio.get_event_loop().time()


def normalize_url(url: str, base_url: str = None) -> str:
    if base_url and not url.startswith(('http://', 'https://')):
        url = urljoin(base_url, url)
    return url.strip()


def get_domain_folder_name(url: str) -> str:
    """Extract domain and replace characters with underscores."""
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    # Replace dots and other chars with underscores
    import re
    return re.sub(r'[^a-zA-Z0-9]', '_', domain)
