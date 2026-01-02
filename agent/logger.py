import logging
from pathlib import Path
from datetime import datetime
from typing import Optional


class Logger:
    def __init__(self, name: str = "Agent", log_to_file: bool = False):
        self.name = name
        self.logger = logging.getLogger(name)
        
        if not self.logger.handlers:
            self.logger.setLevel(logging.DEBUG)
            
            formatter = logging.Formatter('[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
            
            console = logging.StreamHandler()
            console.setLevel(logging.INFO)
            console.setFormatter(formatter)
            self.logger.addHandler(console)
            
            if log_to_file:
                log_dir = Path(__file__).parent.parent / "logs"
                log_dir.mkdir(exist_ok=True)
                file_handler = logging.FileHandler(log_dir / f"{name}.log")
                file_handler.setLevel(logging.DEBUG)
                file_handler.setFormatter(formatter)
                self.logger.addHandler(file_handler)
    
    def info(self, message: str, step: Optional[str] = None, separator: bool = False):
        msg = f"[{step}] {message}" if step else message
        if separator:
            print("\n" + "="*60)
        self.logger.info(msg)
        if separator:
            print("="*60)
    
    def debug(self, message: str, step: Optional[str] = None):
        msg = f"[{step}] {message}" if step else message
        self.logger.debug(msg)
    
    def warning(self, message: str, step: Optional[str] = None, separator: bool = False):
        msg = f"[{step}] {message}" if step else message
        if separator:
            print("\n" + "="*60)
        self.logger.warning(msg)
        if separator:
            print("="*60)
    
    def error(self, message: str, step: Optional[str] = None, separator: bool = False):
        msg = f"[{step}] {message}" if step else message
        if separator:
            print("\n" + "="*60)
        self.logger.error(msg)
        if separator:
            print("="*60)
