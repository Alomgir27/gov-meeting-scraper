"""
Agent Configuration
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Agent Configuration
AUTO_READ_INPUT = os.getenv("AUTO_READ_INPUT", "true").lower() == "true"
INPUT_FILE_PATH = Path(__file__).parent / "input" / "input_tasks.json"

# Skip input file keywords
SKIP_INPUT_KEYWORDS = [
    "clear", "delete", "reset", "remove", "drop", "empty", "clean"
]

# Initial prompt template
INITIAL_PROMPT_TEMPLATE = "First, read the file {input_file} to get the URL and task details. Then proceed with the user's request: {user_prompt}"

