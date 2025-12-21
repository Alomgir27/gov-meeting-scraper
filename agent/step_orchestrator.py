import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from agent.steps import Step1Scrape, Step2ChunkStore, Step3Query
from agent.logger import Logger


class StepOrchestrator:
    def __init__(self):
        self.logger = Logger("StepOrchestrator")
        self.step1 = Step1Scrape()
        self.step2 = Step2ChunkStore()
        self.step3 = Step3Query()

    def load_tasks(self) -> List[Dict[str, Any]]:
        input_file = Path(__file__).parent / "input" / "input_tasks.json"
        with open(input_file) as f:
            return json.load(f)

    def run_step1(self, url: str) -> Dict[str, Any]:
        self.logger.info("=" * 60, separator=True)
        self.logger.info("STEP 1: Scraping HTML and Tree", separator=True)
        self.logger.info("=" * 60, separator=True)
        
        result = self.step1.execute(url)
        
        if result["success"]:
            self.logger.info(f"✓ Step 1 completed: {len(result.get('html', ''))} chars HTML")
        else:
            self.logger.error(f"✗ Step 1 failed: {result.get('error')}")
        
        return result

    def run_step2(self, url: str, html: str) -> Dict[str, Any]:
        self.logger.info("=" * 60, separator=True)
        self.logger.info("STEP 2: Chunking and Storing", separator=True)
        self.logger.info("=" * 60, separator=True)
        
        result = self.step2.execute(url, html)
        
        if result["success"]:
            self.logger.info(f"✓ Step 2 completed: {result.get('meetings_count', 0)} meetings stored")
        else:
            self.logger.error(f"✗ Step 2 failed: {result.get('error')}")
        
        return result

    def run_step3(self, question: str, type_filter: Optional[str] = None) -> Dict[str, Any]:
        self.logger.info("=" * 60, separator=True)
        self.logger.info("STEP 3: Querying", separator=True)
        self.logger.info("=" * 60, separator=True)
        
        result = self.step3.execute(question, type_filter=type_filter)
        
        if result["success"]:
            self.logger.info(f"✓ Step 3 completed: {result.get('sources_count', 0)} sources found")
            self.logger.info(f"Answer: {result.get('answer', '')[:200]}...")
        else:
            self.logger.error(f"✗ Step 3 failed: {result.get('error')}")
        
        return result

    def run_all_steps(self, url: str, question: Optional[str] = None) -> Dict[str, Any]:
        self.logger.info(f"Starting workflow for: {url}", separator=True)
        
        step1_result = self.run_step1(url)
        if not step1_result["success"]:
            return {"success": False, "step": "step1", "error": step1_result.get("error")}
        
        step2_result = self.run_step2(url, step1_result["html"])
        if not step2_result["success"]:
            return {"success": False, "step": "step2", "error": step2_result.get("error")}
        
        if question:
            step3_result = self.run_step3(question)
            if not step3_result["success"]:
                return {"success": False, "step": "step3", "error": step3_result.get("error")}
            
            return {
                "success": True,
                "step1": step1_result,
                "step2": step2_result,
                "step3": step3_result
            }
        
        return {
            "success": True,
            "step1": step1_result,
            "step2": step2_result
        }

    def run(self):
        tasks = self.load_tasks()
        self.logger.info(f"Loaded {len(tasks)} tasks", separator=True)
        
        for task in tasks:
            url = task.get("url")
            question = task.get("question")
            
            result = self.run_all_steps(url, question)
            
            if result["success"]:
                self.logger.info("✓ All steps completed successfully", separator=True)
            else:
                self.logger.error(f"✗ Failed at {result.get('step')}: {result.get('error')}", separator=True)


if __name__ == "__main__":
    orchestrator = StepOrchestrator()
    orchestrator.run()

