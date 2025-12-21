import sys
from datetime import datetime
from typing import Optional
from enum import Enum


class LogLevel(Enum):
    INFO = "INFO"
    DEBUG = "DEBUG"
    ERROR = "ERROR"


class Logger:
    def __init__(self, name: str = "TaskOrchestrator"):
        self.name = name
        self.log_file = None

    def _format_message(self, level: LogLevel, message: str, step: Optional[str] = None) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        step_part = f"[{step}] " if step else ""
        return f"[{timestamp}] [{level.value}] {step_part}{message}"

    def _log(self, level: LogLevel, message: str, step: Optional[str] = None, show_separator: bool = False):
        formatted = self._format_message(level, message, step)
        
        if show_separator:
            separator = "=" * 60
            print(f"\n{separator}")
        
        print(formatted)
        
        if show_separator:
            print(separator)

    def info(self, message: str, step: Optional[str] = None, separator: bool = False):
        self._log(LogLevel.INFO, message, step, separator)

    def debug(self, message: str, step: Optional[str] = None):
        self._log(LogLevel.DEBUG, message, step)

    def error(self, message: str, step: Optional[str] = None, separator: bool = False):
        self._log(LogLevel.ERROR, message, step, separator)

    def step_start(self, step_num: int, total_steps: int, step_name: str, description: str):
        print(f"\n{'#'*60}")
        print(f"# STEP {step_num}/{total_steps}: {step_name.upper()}")
        print(f"# {description}")
        print(f"{'#'*60}")

    def step_result(self, step_name: str, success: bool, details: Optional[dict] = None):
        status = "✅ SUCCESS" if success else "❌ FAILED"
        self.info(f"{step_name}: {status}", separator=True)
        
        if details:
            for key, value in details.items():
                if isinstance(value, (dict, list)):
                    import json
                    self.debug(f"  {key}: {json.dumps(value, indent=2)[:200]}")
                else:
                    self.debug(f"  {key}: {str(value)[:200]}")

    def query(self, prompt: str, response: str = None):
        self.info("LLM Query", separator=True)
        self.debug(f"Prompt: {prompt[:300]}...")
        if response:
            self.debug(f"Response: {response[:300]}...")

    def extraction_result(self, count: int, extractor_type: str, sample: Optional[str] = None):
        self.info(f"Extraction Result: {count} meetings found ({extractor_type})", separator=True)
        if sample and count > 0:
            self.debug(f"Sample: {sample[:100]}")

