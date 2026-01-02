"""
Common logger - uses agent.logger.Logger.
"""
from agent.logger import Logger


def setup_logger(name: str, log_level: str = "INFO", log_to_file: bool = True, logs_dir: str = "logs") -> Logger:
    """Setup logger (wrapper for compatibility)."""
    return Logger(name, log_to_file=log_to_file)

