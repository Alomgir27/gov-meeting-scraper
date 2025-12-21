"""Tests for AI-powered site discovery module."""
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

from src.auto_discover.analyzer import SiteAnalyzer
from src.auto_discover.generator import ExtractorGenerator
from src.auto_discover.tester import ExtractorTester
from src.auto_discover.llm_client import check_ollama_available
from src.core.browser import BrowserManager
from src.core.stealth import StealthConfig
from src.utils.logger import setup_logger

logger = setup_logger("test_auto_discover")

OUTPUT_DIR = Path("outputs")
CONFIG_DIR = Path("configs/sites")


@pytest.fixture
def output_dir():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


@pytest.fixture
def config_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    return CONFIG_DIR


@pytest.fixture
def browser_manager():
    stealth_config = StealthConfig(
        use_proxy=False,
        randomize_viewport=True,
        user_agent_rotation=True
    )
    return BrowserManager(stealth_config, screenshot_mode=True)


class TestAutoDiscover:
    """Test suite for auto discovery functionality."""
    
    @pytest.mark.asyncio
    async def test_plano_pz_discovery(self, browser_manager, output_dir, config_dir):
        """Test discovery and extraction for Plano Planning & Zoning site."""
        base_url = "https://www.plano.gov/1251/Planning-Zoning-Commission-Agendas"
        start_time = datetime.now()
        
        ollama_available = await check_ollama_available()
        if not ollama_available:
            pytest.skip("Ollama server not running")
        
        result = {
            "url": base_url,
            "timestamp": start_time.isoformat(),
            "success": False,
            "analysis": None,
            "extraction": None,
            "test_result": None,
            "duration_seconds": 0,
            "errors": []
        }
        
        try:
            await browser_manager.start()
            
            analyzer = SiteAnalyzer(browser_manager, str(config_dir))
            
            logger.info(f"Analyzing site: {base_url}")
            analysis = await analyzer.analyze_site(base_url)
            
            result["analysis"] = {
                "domain": analysis.domain,
                "site_type": analysis.site_type,
                "has_meeting_content": analysis.has_meeting_content,
                "navigation_steps": analysis.navigation_steps,
                "confidence": analysis.confidence,
                "screenshots": analysis.screenshots
            }
            
            assert analysis.domain == "www.plano.gov"
            logger.info(f"Site type: {analysis.site_type}, Confidence: {analysis.confidence}")
            
            generator = ExtractorGenerator(str(config_dir))
            extractor = generator.generate(analysis)
            
            result["extraction"] = {
                "config_path": extractor.config_path,
                "code_path": extractor.code_path,
                "config": extractor.config
            }
            
            assert Path(extractor.config_path).exists()
            logger.info(f"Generated config: {extractor.config_path}")
            
            tester = ExtractorTester(browser_manager)
            test_result = await tester.test_extractor(extractor, base_url)
            
            result["test_result"] = {
                "success": test_result.success,
                "meetings_found": test_result.meetings_found,
                "has_dates": test_result.has_dates,
                "has_titles": test_result.has_titles,
                "has_links": test_result.has_links,
                "confidence": test_result.confidence,
                "errors": test_result.errors
            }
            
            result["success"] = test_result.success
            
            await analyzer.close()
            
        except Exception as e:
            result["errors"].append(str(e))
            logger.error(f"Test failed: {e}")
            raise
            
        finally:
            await browser_manager.close()
            
            end_time = datetime.now()
            result["duration_seconds"] = (end_time - start_time).total_seconds()
            
            output_file = output_dir / "test_plano_pz_discovery.json"
            with open(output_file, "w") as f:
                json.dump(result, f, indent=2, default=str)
            
            logger.info(f"Results saved to: {output_file}")
            logger.info(f"Duration: {result['duration_seconds']:.2f}s")
        
        assert result["success"], f"Discovery test failed: {result['errors']}"
        assert result["test_result"]["meetings_found"] > 0
        
        logger.info(f"✓ Test passed! Found {result['test_result']['meetings_found']} meetings")


@pytest.mark.asyncio
async def test_plano_discovery_standalone():
    """Standalone test that can run without pytest fixtures."""
    base_url = "https://www.plano.gov/1251/Planning-Zoning-Commission-Agendas"
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    ollama_available = await check_ollama_available()
    if not ollama_available:
        print("Ollama server not running. Start with: ollama serve")
        return
    
    stealth_config = StealthConfig(use_proxy=False)
    browser_manager = BrowserManager(stealth_config, screenshot_mode=True)
    
    result = {
        "url": base_url,
        "timestamp": datetime.now().isoformat(),
        "success": False,
        "scraped_data": [],
        "duration_seconds": 0
    }
    
    start_time = datetime.now()
    
    try:
        await browser_manager.start()
        
        analyzer = SiteAnalyzer(browser_manager, str(CONFIG_DIR))
        analysis = await analyzer.analyze_site(base_url)
        
        generator = ExtractorGenerator(str(CONFIG_DIR))
        extractor = generator.generate(analysis)
        
        tester = ExtractorTester(browser_manager)
        test_result = await tester.test_extractor(extractor, base_url)
        
        result["success"] = test_result.success
        result["scraped_data"] = [{
            "meetings_found": test_result.meetings_found,
            "has_dates": test_result.has_dates,
            "has_titles": test_result.has_titles,
            "confidence": test_result.confidence
        }]
        
        await analyzer.close()
        
    finally:
        await browser_manager.close()
        
        result["duration_seconds"] = (datetime.now() - start_time).total_seconds()
        
        output_file = OUTPUT_DIR / "plano_discovery_result.json"
        with open(output_file, "w") as f:
            json.dump(result, f, indent=2)
        
        print(f"\n{'='*50}")
        print(f"Test Result: {'PASSED' if result['success'] else 'FAILED'}")
        print(f"Duration: {result['duration_seconds']:.2f}s")
        print(f"Output: {output_file}")
        print(f"{'='*50}\n")
    
    assert result["success"]
    assert result["duration_seconds"] > 0


if __name__ == "__main__":
    asyncio.run(test_plano_discovery_standalone())

