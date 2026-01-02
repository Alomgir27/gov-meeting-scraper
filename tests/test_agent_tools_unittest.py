import tempfile
import unittest
from pathlib import Path

from agent.tools import FileTools


class TestFileToolsEditSegment(unittest.TestCase):
    def test_replace_content_uses_old_content(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / "sample.txt"
            file_path.write_text("hello world", encoding="utf-8")

            result = FileTools.execute_tool(
                "edit_segment",
                {
                    "file_path": str(file_path),
                    "action": "replace_content",
                    "old_content": "world",
                    "new_content": "there",
                },
            )

            self.assertTrue(result.get("success"), msg=result)
            updated = file_path.read_text(encoding="utf-8")
            self.assertIn("hello there", updated)
            self.assertNotIn("world", updated)


