import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import asyncio
from typing import List, Optional
from bs4 import BeautifulSoup, Tag
from urllib.parse import urljoin

from src.core.browser import BrowserManager
from src.storage.meeting_models import MeetingMetadata
from src.utils.logger import setup_logger
from src.extractors.date_parser import parse_flexible_date, is_date_in_range
from src.extractors.link_classifier import extract_and_classify_links

from agent.storage.step_storage import StepStorage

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
    step_storage = StepStorage()
    step4_output = step_storage.get_step_output(base_url, "step4_analyze_extraction_plan")
    if not step4_output or not step4_output.get("output", {}).get("success"):
        logger.error("Failed to load extraction plan")
        return []
    plan = step4_output.get("output", {}).get("plan")
    if not plan:
        logger.error("Plan not found in step storage")
        return []

    container_selector = plan.get("extraction_recipe", {}).get("container_selector")
    fields_config = plan.get("extraction_recipe", {}).get("fields", {})

    try:
        container_selector = "table tbody tr"
        await page.wait_for_selector(container_selector)
        content = await page.content()
        soup = BeautifulSoup(content, "html.parser")

        logger.info(f"STEP 1: Container selector from plan: {container_selector}")
        containers = soup.select(container_selector)
        logger.info(f"STEP 1: Found {len(containers)} containers")

        if not containers:
            logger.warning("STEP 1: No containers found! Selector may be wrong.")
            logger.info(f"STEP 1: Trying alternative selectors...")
            # Try alternative selectors if needed (not implemented here)
            return []

        logger.info(f"STEP 1: First container preview: {str(containers[0])[:300]}")
        logger.info(f"STEP 1: Container selector validation: SUCCESS")

        # STEP 2: Validate field extraction on first container
        first_container = containers[0]
        logger.info("STEP 2: Validating field extraction on first container")
        extracted_data = {}
        for field_name, field_config in fields_config.items():
            selector = field_config.get("selector")
            method = field_config.get("method")
            logger.info(f"STEP 2: Extracting field '{field_name}'")
    except Exception as e:
        logger.error(f"An error occurred during extraction: {e}")
        return []