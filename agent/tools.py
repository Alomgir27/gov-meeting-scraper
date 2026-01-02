"""
File operation tools for LLM agent.
"""
import os
import json
import subprocess
import sys
import glob
import time
import ast
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional


class FileTools:
    """Collection of file operation tools."""
    
    @staticmethod
    def get_tool_definitions() -> List[Dict[str, Any]]:
        """Get all tool definitions for Gemini function calling."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "create_file",
                    "description": "Create a new file with the specified content",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file to create"},
                            "content": {"type": "string", "description": "Content to write to the file"}
                        },
                        "required": ["file_path", "content"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "edit_file",
                    "description": "Replace entire file content with new content",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file to edit"},
                            "content": {"type": "string", "description": "New content to replace entire file"}
                        },
                        "required": ["file_path", "content"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_file",
                    "description": "Delete a file at the specified path",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file to delete"}
                        },
                        "required": ["file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "run_python",
                    "description": "Execute a Python file and return the output. Automatically waits for completion.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the Python file to execute"},
                            "timeout": {"type": "integer", "description": "Timeout in seconds (default: 60)"}
                        },
                        "required": ["file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "exec_python_code",
                    "description": "Execute Python code directly (no file needed). Perfect for calling generated extractor functions with the HTML from browser_navigate. Pass HTML as a variable.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string", "description": "Python code to execute"},
                            "html_content": {"type": "string", "description": "HTML content from browser_navigate to inject as 'html_content' variable"},
                            "url": {"type": "string", "description": "URL to inject as 'url' variable"}
                        },
                        "required": ["code"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "check_compiler_error",
                    "description": "Check Python file for syntax errors and compilation issues without executing it",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the Python file to check"}
                        },
                        "required": ["file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "format_python_code",
                    "description": "Format Python code to fix indentation and style issues. Automatically called after edit operations, but can be called manually if needed.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the Python file to format"}
                        },
                        "required": ["file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "edit_segment",
                    "description": "Edit a specific segment in a file: replace by lines, delete lines, or replace by exact content matching (safest).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file"},
                            "action": {"type": "string", "enum": ["replace", "delete", "replace_content"], "description": "Action: replace lines, delete lines, or replace_content (exact string match)"},
                            "start_line": {"type": "integer", "description": "Start line number (1-indexed). Required for replace/delete actions."},
                            "end_line": {"type": "integer", "description": "End line number (1-indexed). Required for replace/delete actions."},
                            "new_content": {"type": "string", "description": "New content to replace with (required for replace and replace_content)"},
                            "old_content": {"type": "string", "description": "Old content to search for and replace (required for replace_content)"}
                        },
                        "required": ["file_path", "action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "search_in_files",
                    "description": "Search for a specific string or pattern inside files. Like grep.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "String to search for"},
                            "directory": {"type": "string", "description": "Directory to search (default: '.')"},
                            "file_pattern": {"type": "string", "description": "File name pattern (e.g., '*.py')"}
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "wait",
                    "description": "Wait for a specified duration. Use this when code execution takes time or when waiting is needed between operations.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "seconds": {"type": "integer", "description": "Number of seconds to wait (default: 2)"}
                        },
                        "required": ["seconds"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "search_files",
                    "description": "Search for files by name pattern. Use when file path is unknown.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "pattern": {"type": "string", "description": "File name pattern (e.g., '*sum*.py', 'test*.py')"},
                            "directory": {"type": "string", "description": "Directory to search (default: '.')"}
                        },
                        "required": ["pattern"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Read and return the contents of any file. Use this to understand code, configs, or data files before making decisions.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file to read"},
                            "start_line": {"type": "integer", "description": "Start line to read (default: 1)"},
                            "end_line": {"type": "integer", "description": "End line to read (default: all)"},
                            "max_lines": {"type": "integer", "description": "Maximum total lines to read"}
                        },
                        "required": ["file_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "copy_file",
                    "description": "Copy a file from source path to target path. Creates target directory if needed.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "source_path": {"type": "string", "description": "Source file path to copy from"},
                            "target_path": {"type": "string", "description": "Target file path to copy to"}
                        },
                        "required": ["source_path", "target_path"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "debug_page_structure",
                    "description": "Run exploratory Python code to understand page structure before creating extractor. Use BeautifulSoup to analyze HTML, find tables, check for dates, identify selectors. HTML is auto-injected.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "code": {"type": "string", "description": "Python code to explore structure (html variable is auto-injected). Example: 'from bs4 import BeautifulSoup; soup = BeautifulSoup(html, \"html.parser\"); tables = soup.find_all(\"table\"); print(f\"Tables: {len(tables)}\")"},
                            "description": {"type": "string", "description": "What you're trying to discover (e.g., 'Find table structure and column names')"}
                        },
                        "required": ["code", "description"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "cleanup_url_data",
                    "description": "Clean up all data for a processed URL: delete RAG entries and screenshots. Call after marking URL as done.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to cleanup data for"},
                            "screenshot_paths": {"type": "array", "items": {"type": "string"}, "description": "List of screenshot paths to delete (optional)"}
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "self_exit",
                    "description": "Stop the agent execution. Use when task is complete, impossible, or you need to exit. This is a self-termination tool.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "reason": {"type": "string", "description": "Reason for exiting"},
                            "status": {"type": "string", "enum": ["success", "failed", "stuck", "complete"], "description": "Exit status"}
                        },
                        "required": ["reason", "status"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "kill_stuck_process",
                    "description": "Kill a stuck or hanging process. Use when code execution is stuck and not responding.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "process_id": {"type": "integer", "description": "Process ID to kill (optional, will find stuck Python processes if not provided)"}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "analyze_screenshot",
                    "description": "Analyze a screenshot image using Gemini vision model. Useful for identifying selectors or understanding page layout when HTML is complex.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "image_path": {"type": "string", "description": "Path to the screenshot image"},
                            "prompt": {"type": "string", "description": "Analysis prompt (e.g., 'Find the CSS selector for the next page button')"}
                        },
                        "required": ["image_path", "prompt"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "step1_scrape",
                    "description": "Step 1: Scrape HTML and tree structure from a URL using main_scraper. Returns HTML content and tree structure for further processing.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to scrape"},
                            "scroll": {"type": "boolean", "description": "Whether to scroll the page to load dynamic content (default: true)"}
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "step2_chunk_store",
                    "description": "Step 2: Chunk data using universal structural+semantic chunking strategy, generate embeddings, and store in Qdrant. Uses tree data from step1 if available, otherwise parses HTML.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "Source URL of the scraped content"},
                            "html": {"type": "string", "description": "HTML content (optional if tree is provided)"},
                            "tree": {
                                "type": "array",
                                "description": "Tree structure from step1_scrape (optional, will parse HTML if not provided)",
                                "items": {"type": "object"}
                            }
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "step3_query",
                    "description": "Step 3: Query stored meeting data using RAG. Automatically focuses on meeting-related content (agenda, date, title, board, commission). Filters out noise like images and URLs. Returns meeting information, URLs, dates, and details.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string", "description": "Question about meetings (e.g., 'show me meeting dates', 'what meetings are scheduled'). Query is automatically enhanced with meeting keywords."},
                            "type_filter": {"type": "string", "description": "Optional filter by meeting type (e.g., 'Planning Board', 'City Council')"},
                            "limit": {"type": "integer", "description": "Maximum number of results to return (default: 20, filters to meeting-related content)"}
                        },
                        "required": ["question"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_qdrant_data",
                    "description": "Delete data from Qdrant vector database. Can delete by URL, by type, or delete all data. Use this to clear stored embeddings and tree nodes.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "Delete all data for a specific URL (optional)"},
                            "data_type": {"type": "string", "description": "Delete all data of a specific type like 'tree_node' or 'full_page' (optional)"},
                            "delete_all": {"type": "boolean", "description": "If true, delete all data from the collection (optional, default: false)"}
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_qdrant_info",
                    "description": "Get information about the Qdrant collection including point count and status.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "browser_navigate",
                    "description": "Navigate to a URL in a browser and get page information. Opens browser, navigates to URL, waits for page load, and returns page content, title, and screenshot path.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to navigate to"},
                            "wait_time": {"type": "integer", "description": "Seconds to wait after page load (default: 2)"},
                            "take_screenshot": {"type": "boolean", "description": "Take screenshot of the page (default: true)"},
                            "headless": {"type": "boolean", "description": "Run browser in headless mode (default: true)"}
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "browser_inspect_element",
                    "description": "Inspect an element on the current page using CSS selector. Returns element text, attributes, and HTML.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL of the page to inspect"},
                            "selector": {"type": "string", "description": "CSS selector to find element"},
                            "wait_time": {"type": "integer", "description": "Seconds to wait for element to appear (default: 5)"}
                        },
                        "required": ["url", "selector"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "browser_screenshot",
                    "description": "Take a screenshot of a page. Navigates to URL if needed, waits for page load, and saves screenshot.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to screenshot"},
                            "output_path": {"type": "string", "description": "Path to save screenshot (optional, defaults to screenshots/{domain}_{timestamp}.png)"},
                            "wait_time": {"type": "integer", "description": "Seconds to wait after page load (default: 2)"}
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "reset_goals",
                    "description": "Reset all goals for a URL. Use when starting fresh workflow.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "Target URL"}
                        },
                        "required": ["url"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "browser_interact",
                    "description": "Perform browser interactions (click, scroll, fill, select) on a page. Use to load hidden content, navigate tabs, or trigger dynamic loading.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to interact with"},
                            "actions": {
                                "type": "array",
                                "description": "List of actions to perform in sequence",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "type": {"type": "string", "enum": ["click", "scroll", "fill", "select", "wait"], "description": "Action type"},
                                        "selector": {"type": "string", "description": "CSS selector for target element"},
                                        "value": {"type": "string", "description": "Value for fill/select actions"},
                                        "wait_after": {"type": "integer", "description": "Milliseconds to wait after action (default: 1000)"}
                                    }
                                }
                            },
                            "take_screenshot": {"type": "boolean", "description": "Take screenshot after interactions (default: true)"},
                            "return_html": {"type": "boolean", "description": "Return HTML after interactions (default: true)"}
                        },
                        "required": ["url", "actions"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "mongodb_get_pending_url",
                    "description": "Query MongoDB for the next pending URL to scrape (status != 'done'). Returns url, start_date, end_date, and _id.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "mongodb_update_url_status",
                    "description": "Update the status of a URL in MongoDB (e.g., 'processing', 'done', 'failed').",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url_id": {"type": "string", "description": "MongoDB _id of the URL record"},
                            "status": {"type": "string", "description": "New status: pending|processing|done|failed"},
                            "error": {"type": "string", "description": "Error message if status is failed (optional)"}
                        },
                        "required": ["url_id", "status"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "mongodb_save_meetings",
                    "description": "Save extracted meeting data to MongoDB meetings collection.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url_id": {"type": "string", "description": "MongoDB _id of the source URL"},
                            "url": {"type": "string", "description": "Source URL"},
                            "meetings": {
                                "type": "array",
                                "description": "List of meeting objects",
                                "items": {"type": "object"}
                            }
                        },
                        "required": ["url_id", "url", "meetings"]
                    }
                }
            }
        ]
    
    @staticmethod
    def create_file(file_path: str, content: str, auto_clean: bool = True) -> Dict[str, Any]:
        """Create a new file with content. Automatically cleans problematic characters."""
        try:
            print(f"   📝 Creating file: {file_path}")
            
            # AUTO-CLEAN: Remove null bytes and other problematic characters
            if auto_clean and file_path.endswith('.py'):
                original_len = len(content)
                content = content.replace('\x00', '')  # Remove null bytes
                content = content.replace('\ufeff', '')  # Remove BOM
                if len(content) != original_len:
                    print(f"   🧹 Auto-cleaned {original_len - len(content)} problematic characters")
            dir_path = os.path.dirname(file_path)
            if dir_path:
                os.makedirs(dir_path, exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"   ✅ File created successfully ({len(content)} characters)")
            return {"success": True, "message": f"File created: {file_path}"}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def format_python_code(file_path: str) -> Dict[str, Any]:
        """Format Python code to fix indentation and style."""
        try:
            if not file_path.endswith(".py"):
                return {"success": False, "error": "File must be a Python file (.py)"}
            
            if not os.path.exists(file_path):
                return {"success": False, "error": f"File not found: {file_path}"}
            
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
            
            try:
                import autopep8
                formatted_code = autopep8.fix_code(code, options={'aggressive': 1})
            except ImportError:
                try:
                    import black
                    formatted_code = black.format_str(code, mode=black.FileMode())
                except ImportError:
                    formatted_code = FileTools._fix_indentation_simple(code)
            
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(formatted_code)
            
            return {"success": True, "message": "Code formatted successfully"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def _fix_indentation_simple(code: str) -> str:
        """Simple indentation fixer that preserves structure."""
        try:
            compile(code, '<string>', 'exec')
            return code
        except SyntaxError:
            pass
        
        lines = code.split('\n')
        fixed_lines = []
        indent_stack = [0]
        indent_size = 4
        
        for i, line in enumerate(lines):
            stripped = line.lstrip()
            
            if not stripped or stripped.startswith('#'):
                fixed_lines.append(stripped)
                continue
            
            current_indent = len(line) - len(stripped)
            base_indent = indent_stack[-1]
            
            if stripped.endswith(':'):
                fixed_lines.append(' ' * base_indent + stripped)
                indent_stack.append(base_indent + indent_size)
            elif stripped.startswith(('except', 'else:', 'elif', 'finally:', 'elif ')):
                indent_stack.pop()
                base_indent = indent_stack[-1]
                fixed_lines.append(' ' * base_indent + stripped)
                if stripped.endswith(':'):
                    indent_stack.append(base_indent + indent_size)
            elif stripped.startswith(('return ', 'pass', 'break', 'continue', 'raise ', 'yield ', 'import ', 'from ')):
                fixed_lines.append(' ' * base_indent + stripped)
            else:
                if current_indent < base_indent:
                    while indent_stack and current_indent < indent_stack[-1]:
                        indent_stack.pop()
                    base_indent = indent_stack[-1] if indent_stack else 0
                fixed_lines.append(' ' * base_indent + stripped)
        
        return '\n'.join(fixed_lines)
    
    @staticmethod
    def edit_file(file_path: str, content: str) -> Dict[str, Any]:
        """Replace entire file content and format code."""
        try:
            print(f"   ✏️  Editing file: {file_path}")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"   ✅ File edited successfully ({len(content)} characters)")
            
            if file_path.endswith(".py"):
                format_result = FileTools.format_python_code(file_path)
                if format_result.get("success"):
                    print(f"   ✅ Code formatted successfully")
                else:
                    print(f"   ⚠️  Formatting warning: {format_result.get('error', 'unknown')}")
            
            return {"success": True, "message": f"File edited: {file_path}"}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def delete_file(file_path: str) -> Dict[str, Any]:
        """Delete a file."""
        try:
            print(f"   🗑️  Deleting file: {file_path}")
            if os.path.exists(file_path):
                os.remove(file_path)
                print(f"   ✅ File deleted successfully")
                return {"success": True, "message": f"File deleted: {file_path}"}
            else:
                print(f"   ⚠️  File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def exec_python_code(code: str, html_content: str = None, url: str = None, start_date: str = None, end_date: str = None) -> Dict[str, Any]:
        """Execute Python code directly with optional HTML injection."""
        try:
            print(f"   🐍 Executing Python code...")
            print(f"   📝 Code length: {len(code)} characters")
            
            # Create namespace with ALL variables (always present, even if None/default)
            namespace = {
                '__name__': '__main__',
                '__builtins__': __builtins__,
                'html_content': html_content or '',
                'url': url or '',
                'start_date': start_date or '2020-01-01',
                'end_date': end_date or '2030-12-31'
            }
            
            # Log what was injected
            if html_content:
                print(f"   📄 Injected HTML: {len(html_content)} characters")
            if url:
                print(f"   🌐 Injected URL: {url}")
            if start_date:
                print(f"   📅 Injected start_date: {start_date}")
            if end_date:
                print(f"   📅 Injected end_date: {end_date}")
            
            # Capture stdout
            from io import StringIO
            import sys
            old_stdout = sys.stdout
            sys.stdout = StringIO()
            
            try:
                exec(code, namespace)
                output = sys.stdout.getvalue()
                sys.stdout = old_stdout
                
                print(f"   ✅ Execution successful")
                if output:
                    print(f"   📤 Output:\n{output}")
                
                return {
                    "success": True,
                    "output": output,
                    "namespace": {k: str(v)[:200] for k, v in namespace.items() if not k.startswith('__')}
                }
            except Exception as e:
                sys.stdout = old_stdout
                import traceback
                error_trace = traceback.format_exc()
                print(f"   ❌ Execution error: {str(e)}")
                print(f"   📤 Traceback:\n{error_trace}")
                return {
                    "success": False,
                    "error": str(e),
                    "traceback": error_trace
                }
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}

    @staticmethod
    def run_python(file_path: str, timeout: int = 60) -> Dict[str, Any]:
        """Execute a Python file and return output."""
        try:
            print(f"   🐍 Executing Python file: {file_path}")
            
            if not os.path.exists(file_path):
                print(f"   ❌ File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
            
            if not file_path.endswith(".py"):
                print(f"   ❌ Not a Python file: {file_path}")
                return {"success": False, "error": "File must be a Python file (.py)"}
            
            print(f"   ⏳ Running: python {file_path} (timeout: {timeout}s)")
            result = subprocess.run(
                [sys.executable, file_path],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            if result.returncode == 0:
                print(f"   ✅ Execution successful (return code: {result.returncode})")
                if result.stdout:
                    print(f"   📤 Output:\n{result.stdout}")
            else:
                print(f"   ❌ Execution failed (return code: {result.returncode})")
                if result.stderr:
                    print(f"   📤 Error output:\n{result.stderr}")
            
            output = {
                "success": result.returncode == 0,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode
            }
            
            if result.returncode != 0:
                output["error"] = f"Execution failed with return code {result.returncode}"
            
            return output
            
        except subprocess.TimeoutExpired:
            print(f"   ⏱️  Execution timed out after {timeout} seconds")
            return {"success": False, "error": f"Execution timed out after {timeout} seconds"}
        except Exception as e:
            print(f"   ❌ Execution error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def check_compiler_error(file_path: str) -> Dict[str, Any]:
        """Check Python file for syntax errors."""
        try:
            print(f"   🔍 Checking syntax: {file_path}")
            
            if not os.path.exists(file_path):
                print(f"   ❌ File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
            
            if not file_path.endswith(".py"):
                return {"success": False, "error": "File must be a Python file (.py)"}
            
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
            
            try:
                compile(code, file_path, "exec")
                print(f"   ✅ No syntax errors found")
                return {
                    "success": True,
                    "has_errors": False,
                    "message": "No syntax errors found"
                }
            except SyntaxError as e:
                error_info = {
                    "success": False,
                    "has_errors": True,
                    "error_type": "SyntaxError",
                    "message": str(e),
                    "line": e.lineno,
                    "offset": e.offset,
                    "text": e.text
                }
                print(f"   ❌ Syntax error at line {e.lineno}: {str(e)}")
                return error_info
            except Exception as e:
                print(f"   ❌ Compilation error: {str(e)}")
                return {
                    "success": False,
                    "has_errors": True,
                    "error_type": type(e).__name__,
                    "message": str(e)
                }
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def edit_segment(file_path: str, action: str, start_line: int = None, end_line: int = None, 
                     new_content: str = None, search_text: str = None, **kwargs) -> Dict[str, Any]:
        """Edit a segment in a file."""
        try:
            print(f"   🔧 Editing segment in: {file_path} (action: {action})")
            
            if not os.path.exists(file_path):
                print(f"   ❌ File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
            
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            total_lines = len(lines)
            
            if action == "replace":
                if start_line is None or end_line is None:
                    return {"success": False, "error": "start_line and end_line required for replace"}
                if new_content is None:
                    return {"success": False, "error": "new_content required for replace"}
                
                start_idx = max(0, min(start_line - 1, total_lines))
                end_idx = max(start_idx, min(end_line, total_lines))
                
                new_lines = new_content.split("\n")
                lines[start_idx:end_idx] = [line + "\n" if not line.endswith("\n") else line for line in new_lines]
                
                print(f"   ✅ Replaced lines {start_line}-{end_line}")
                
            elif action == "delete":
                if start_line is None or end_line is None:
                    return {"success": False, "error": "start_line and end_line required for delete"}
                
                start_idx = max(0, min(start_line - 1, total_lines))
                end_idx = max(start_idx, min(end_line, total_lines))
                
                del lines[start_idx:end_idx]
                print(f"   ✅ Deleted lines {start_line}-{end_line}")
                
            elif action == "replace_content":
                if new_content is None:
                    return {"success": False, "error": "new_content required for replace_content"}

                if not search_text and not kwargs.get("old_content"):
                    return {"success": False, "error": "old_content required for replace_content"}
                
                old_content = kwargs.get("old_content") or search_text
                full_text = "".join(lines)
                if old_content in full_text:
                    full_text = full_text.replace(old_content, new_content)
                    lines = [line + "\n" for line in full_text.split("\n")]
                    if lines and lines[-1] == "\n":
                        lines.pop()
                else:
                    return {"success": False, "error": "old_content not found in file"}
                
                print(f"   ✅ Content replaced successfully using string match")
                
            else:
                return {"success": False, "error": f"Unknown action: {action}"}
            
            with open(file_path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            
            if file_path.endswith(".py"):
                format_result = FileTools.format_python_code(file_path)
                if format_result.get("success"):
                    print(f"   ✅ Code formatted after edit")
                else:
                    print(f"   ⚠️  Formatting warning: {format_result.get('error', 'unknown')}")
            
            return {"success": True, "message": f"Segment edited successfully"}
            
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def plan_next_steps(task_description: str, current_status: str = None) -> Dict[str, Any]:
        """Plan next steps for a task using AI and save as JSON."""
        try:
            print(f"   📋 Planning next steps for: {task_description}")
            if current_status:
                print(f"   📊 Current status: {current_status}")
            
            from .llm_provider import get_gemini_client
            client = get_gemini_client()
            
            prompt = f"""Create a detailed action plan for this task in JSON format.

Task: {task_description}
Current Status: {current_status or "Starting fresh"}

Generate a structured plan with:
1. Goal/Objective
2. Steps (numbered, with descriptions)
3. Tools/methods needed for each step
4. Expected outcomes
5. Dependencies between steps

Return ONLY valid JSON in this format:
{{
    "task": "task description",
    "current_status": "current status",
    "goal": "main objective",
    "steps": [
        {{
            "step_number": 1,
            "step_name": "step name",
            "description": "what to do",
            "tools_needed": ["tool1", "tool2"],
            "expected_outcome": "what should happen",
            "dependencies": []
        }}
    ],
    "estimated_completion": "time estimate",
    "created_at": "timestamp"
}}"""

            provider = os.environ.get("LLM_PROVIDER", "gemini")
            model = "gpt-4o" if provider.lower() == "openai" else "gemini-3-flash-preview"

            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a project planning expert. Generate detailed, actionable plans in JSON format."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            plan_text = response.choices[0].message.content.strip()
            
            if plan_text.startswith("```json"):
                plan_text = plan_text.replace("```json", "").replace("```", "").strip()
            elif plan_text.startswith("```"):
                plan_text = plan_text.replace("```", "").strip()
            
            plan = json.loads(plan_text)
            plan["created_at"] = datetime.now().isoformat()
            
            plan_file = os.path.join(os.getcwd(), "extraction_plan.json")
            with open(plan_file, "w", encoding="utf-8") as f:
                json.dump(plan, f, indent=2, ensure_ascii=False)
            
            from agent.logger import Logger
            logger = Logger("PlanNextSteps")
            
            logger.info("=" * 60, separator=True)
            logger.info("EXTRACTION PLAN (JSON)", separator=False)
            logger.info("=" * 60, separator=False)
            logger.info(f"Task: {plan.get('task', 'N/A')}")
            logger.info(f"Goal: {plan.get('goal', 'N/A')}")
            logger.info(f"Steps: {len(plan.get('steps', []))}")
            logger.info(f"Plan File: {plan_file}")
            logger.info("=" * 60, separator=False)
            
            for step in plan.get("steps", []):
                logger.info(f"\nStep {step.get('step_number', '?')}: {step.get('step_name', 'N/A')}")
                logger.info(f"  Description: {step.get('description', 'N/A')}")
                logger.info(f"  Tools: {', '.join(step.get('tools_needed', []))}")
                logger.info(f"  Expected: {step.get('expected_outcome', 'N/A')}")
            
            logger.info("\n" + "=" * 60, separator=False)
            logger.info("Full Plan JSON:", separator=False)
            logger.info(json.dumps(plan, indent=2))
            logger.info("=" * 60, separator=True)
            
            print(f"   ✅ Planning completed")
            print(f"   💾 Plan saved to: {plan_file}")
            print(f"   📊 Plan summary: {len(plan.get('steps', []))} steps defined")
            
            return {
                "success": True,
                "plan": plan,
                "plan_json": json.dumps(plan, indent=2),
                "plan_file": plan_file
            }
            
        except json.JSONDecodeError as e:
            raw_text = response.choices[0].message.content.strip() if 'response' in locals() else "No response"
            print(f"   ❌ Failed to parse AI response as JSON: {str(e)}")
            print(f"   📄 Raw response: {raw_text[:500]}")
            return {"success": False, "error": f"Failed to parse plan JSON: {str(e)}", "raw_response": raw_text}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def wait(seconds: int) -> Dict[str, Any]:
        """Wait for specified duration."""
        try:
            print(f"   ⏳ Waiting {seconds} second(s)...")
            time.sleep(seconds)
            print(f"   ✅ Wait completed")
            return {"success": True, "message": f"Waited {seconds} second(s)"}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def read_file(file_path: str, start_line: int = 1, end_line: int = None, max_lines: int = None) -> Dict[str, Any]:
        """Read file contents with support for line ranges."""
        try:
            print(f"   📖 Reading file: {file_path}")
            if not os.path.exists(file_path):
                print(f"   ❌ File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
            
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            total_lines = len(lines)
            
            # Ensure indices are integers
            start_line = int(start_line) if start_line is not None else 1
            start_idx = max(0, start_line - 1)
            
            if end_line is not None:
                end_idx = min(total_lines, int(end_line))
            elif max_lines is not None:
                end_idx = min(total_lines, start_idx + int(max_lines))
            else:
                end_idx = total_lines
            
            selected_lines = lines[start_idx:end_idx]
            content = "".join(selected_lines)
            
            print(f"   ✅ File read successfully ({len(content)} characters, lines {start_idx+1}-{end_idx})")
            return {
                "success": True,
                "content": content,
                "file_path": file_path,
                "total_lines": total_lines,
                "read_lines": len(selected_lines),
                "range": f"{start_idx+1}-{end_idx}"
            }
        except Exception as e:
            print(f"   ❌ Error reading file: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def copy_file(source_path: str, target_path: str) -> Dict[str, Any]:
        """Copy a file from source to target."""
        try:
            print(f"   📋 Copying file: {source_path} -> {target_path}")
            if not os.path.exists(source_path):
                print(f"   ❌ Source file not found: {source_path}")
                return {"success": False, "error": f"Source file not found: {source_path}"}
            
            dir_path = os.path.dirname(target_path)
            if dir_path:
                os.makedirs(dir_path, exist_ok=True)
            
            with open(source_path, "r", encoding="utf-8") as src:
                content = src.read()
            
            with open(target_path, "w", encoding="utf-8") as dst:
                dst.write(content)
            
            print(f"   ✅ File copied successfully ({len(content)} characters)")
            return {
                "success": True,
                "message": f"File copied: {target_path}",
                "source": source_path,
                "target": target_path,
                "size": len(content)
            }
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def self_exit(reason: str, status: str) -> Dict[str, Any]:
        """Self-terminate the agent."""
        print(f"   🛑 Self-exit requested: {reason} (status: {status})")
        return {
            "success": True,
            "action": "exit",
            "reason": reason,
            "status": status,
            "message": "Agent will exit after this response"
        }
    
    @staticmethod
    def kill_stuck_process(process_id: int = None) -> Dict[str, Any]:
        """Kill stuck processes."""
        try:
            import signal
            
            if process_id:
                print(f"   🔪 Killing process: {process_id}")
                try:
                    os.kill(process_id, signal.SIGTERM)
                    print(f"   ✅ Process {process_id} terminated")
                    return {"success": True, "message": f"Process {process_id} killed"}
                except ProcessLookupError:
                    return {"success": False, "error": f"Process {process_id} not found"}
                except PermissionError:
                    return {"success": False, "error": f"Permission denied to kill process {process_id}"}
            else:
                try:
                    import psutil
                    print(f"   🔍 Finding stuck Python processes...")
                    killed = []
                    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                        try:
                            if proc.info['name'] and 'python' in proc.info['name'].lower():
                                if proc.info['cmdline'] and any('stuck' in str(cmd).lower() for cmd in proc.info['cmdline']):
                                    proc.terminate()
                                    killed.append(proc.info['pid'])
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass
                    
                    if killed:
                        print(f"   ✅ Killed {len(killed)} stuck process(es)")
                        return {"success": True, "killed_pids": killed}
                    else:
                        print(f"   ⚠️  No stuck processes found")
                        return {"success": True, "message": "No stuck processes found"}
                except ImportError:
                    print(f"   ⚠️  psutil not available. Can only kill specific process_id.")
                    return {"success": False, "error": "psutil not installed. Provide process_id or install psutil"}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def step1_scrape(url: str, scroll: bool = True, store_embeddings: bool = False) -> Dict[str, Any]:
        """Step 1: Scrape HTML and tree from URL. Set store_embeddings=True to embed tree nodes (slower). Use step2_chunk_store for proper chunking."""
        try:
            print(f"   🌐 Step 1: Scraping URL: {url}")
            from agent.steps.step1_scrape import Step1Scrape
            
            step1 = Step1Scrape()
            result = step1.execute(url, scroll=scroll, store_embeddings=store_embeddings)
            
            if result["success"]:
                html_size = result.get("html_size", 0)
                tree_nodes = result.get("tree_nodes", 0)
                print(f"   ✅ Step 1 completed: {html_size} chars HTML, {tree_nodes} tree nodes")
            else:
                print(f"   ❌ Step 1 failed: {result.get('error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def step2_chunk_store(url: str, html: str = None, tree: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Step 2: Chunk and store data using universal chunking strategy."""
        try:
            print(f"   📦 Step 2: Chunking and storing data for: {url}")
            from agent.steps.step2_chunk_store import Step2ChunkStore
            
            step2 = Step2ChunkStore()
            result = step2.execute(url, html=html, tree=tree)
            
            if result["success"]:
                chunks_count = result.get("chunks_count", 0)
                print(f"   ✅ Step 2 completed: {chunks_count} semantic chunks stored in Qdrant")
            else:
                print(f"   ❌ Step 2 failed: {result.get('error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def step3_query(question: str, type_filter: str = None, limit: int = 20) -> Dict[str, Any]:
        """Step 3: Query stored data."""
        try:
            print(f"   🔍 Step 3: Querying: {question}")
            from agent.steps.step3_query import Step3Query
            
            step3 = Step3Query()
            result = step3.execute(question, type_filter=type_filter, limit=limit)
            
            if result["success"]:
                sources_count = result.get("sources_count", 0)
                print(f"   ✅ Step 3 completed: {sources_count} sources found")
            else:
                print(f"   ❌ Step 3 failed: {result.get('error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def delete_qdrant_data(url: str = None, data_type: str = None, delete_all: bool = False) -> Dict[str, Any]:
        """Delete data from Qdrant database."""
        try:
            from agent.storage.qdrant_store import QdrantStore
            
            store = QdrantStore()
            
            if delete_all:
                print(f"   🗑️  Deleting all data from Qdrant collection...")
                success = store.delete_all()
                if success:
                    print(f"   ✅ All data deleted successfully")
                    return {"success": True, "message": "All data deleted from collection"}
                else:
                    return {"success": False, "error": "Failed to delete all data"}
            
            elif url:
                print(f"   🗑️  Deleting data for URL: {url}")
                operation_id = store.delete_by_url(url)
                print(f"   ✅ Data deleted for URL: {url}")
                return {"success": True, "message": f"Data deleted for URL: {url}", "operation_id": operation_id}
            
            elif data_type:
                print(f"   🗑️  Deleting data of type: {data_type}")
                operation_id = store.delete_by_type(data_type)
                print(f"   ✅ Data deleted for type: {data_type}")
                return {"success": True, "message": f"Data deleted for type: {data_type}", "operation_id": operation_id}
            
            else:
                return {"success": False, "error": "Must specify url, data_type, or set delete_all=true"}
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def get_qdrant_info() -> Dict[str, Any]:
        """Get Qdrant collection information."""
        try:
            from agent.storage.qdrant_store import QdrantStore
            
            store = QdrantStore()
            info = store.get_collection_info()
            
            if "error" in info:
                print(f"   ❌ Error: {info['error']}")
                return {"success": False, "error": info["error"]}
            
            print(f"   📊 Qdrant Collection Info:")
            print(f"      Points: {info.get('points_count', 0)}")
            print(f"      Vectors: {info.get('vectors_count', 0)}")
            print(f"      Status: {info.get('status', 'unknown')}")
            
            return {"success": True, "info": info}
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # step4 & step5 removed - replaced by core extraction system
    
    @staticmethod
    def search_files(pattern: str, directory: str = ".") -> Dict[str, Any]:
        """Search for files matching pattern."""
        try:
            print(f"   🔍 Searching for files matching: {pattern}")
            search_path = os.path.join(directory, "**", pattern)
            matches = glob.glob(search_path, recursive=True)
            files = [f for f in matches if os.path.isfile(f)]
            
            if files:
                print(f"   ✅ Found {len(files)} file(s):")
                for f in files[:5]:
                    print(f"      - {f}")
                if len(files) > 5:
                    print(f"      ... and {len(files) - 5} more")
            else:
                print(f"   ⚠️  No files found matching pattern: {pattern}")
            
            return {
                "success": True,
                "files": files,
                "count": len(files),
                "pattern": pattern,
                "directory": directory
            }
        except Exception as e:
            print(f"   ❌ Search error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def search_in_files(query: str, directory: str = ".", file_pattern: str = "*") -> Dict[str, Any]:
        """Search for a string inside files (implementation of search_in_files)."""
        try:
            print(f"   🔍 Searching for '{query}' in {directory} (pattern: {file_pattern})")
            results = []
            import os
            import fnmatch
            
            # Use os.walk for broad search
            for root, dirs, files in os.walk(directory):
                if ".git" in root or "__pycache__" in root or ".venv" in root:
                    continue
                    
                for filename in fnmatch.filter(files, file_pattern):
                    file_path = os.path.join(root, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                            for i, line in enumerate(f, 1):
                                if query in line:
                                    results.append({
                                        "file": file_path,
                                        "line": i,
                                        "content": line.strip()
                                    })
                                    if len(results) >= 100:
                                        break
                    except:
                        continue
                if len(results) >= 100:
                    break
            
            print(f"   ✅ Found {len(results)} matches")
            return {
                "success": True,
                "query": query,
                "results": results[:50],  # Limit to 50 for result stability
                "total_found": len(results)
            }
        except Exception as e:
            print(f"   ❌ Search in files error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def browser_interact(url: str, actions: List[Dict[str, Any]], take_screenshot: bool = True, return_html: bool = True) -> Dict[str, Any]:
        """Perform browser interactions (click, scroll, fill) on a page."""
        try:
            print(f"   🎯 Interacting with: {url}")
            print(f"   📋 Actions: {len(actions)}")
            import asyncio
            from pathlib import Path
            from datetime import datetime
            from urllib.parse import urlparse
            from src.core.browser import BrowserManager
            from src.core.stealth import StealthConfig
            
            async def _interact():
                stealth_config = StealthConfig(use_proxy=False, randomize_viewport=True, user_agent_rotation=True)
                
                async with BrowserManager(stealth_config, headless=True, screenshot_mode=True) as browser:
                    page = await browser.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await asyncio.sleep(2)
                        
                        for idx, action in enumerate(actions):
                            action_type = action.get("type")
                            selector = action.get("selector")
                            value = action.get("value")
                            wait_after = action.get("wait_after", 1000)
                            
                            print(f"   ⚡ Action {idx+1}: {action_type} {selector or ''}")
                            
                            if action_type == "click" and selector:
                                await page.click(selector, timeout=5000)
                            elif action_type == "scroll":
                                if selector:
                                    await page.evaluate(f"document.querySelector('{selector}').scrollIntoView()")
                                else:
                                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                            elif action_type == "fill" and selector and value:
                                await page.fill(selector, value, timeout=5000)
                            elif action_type == "select" and selector and value:
                                await page.select_option(selector, value, timeout=5000)
                            elif action_type == "wait":
                                await asyncio.sleep(wait_after / 1000)
                            
                            await asyncio.sleep(wait_after / 1000)
                        
                        result = {"success": True, "url": page.url, "actions_executed": len(actions)}
                        
                        if return_html:
                            content = await page.content()
                            result["content"] = content
                            result["content_length"] = len(content)
                        
                        if take_screenshot:
                            screenshots_dir = Path(__file__).parent.parent / "screenshots"
                            screenshots_dir.mkdir(exist_ok=True)
                            domain = urlparse(url).netloc.replace(".", "_")
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            screenshot_path = screenshots_dir / f"{domain}_interact_{timestamp}.png"
                            await page.screenshot(path=str(screenshot_path), full_page=True)
                            result["screenshot_path"] = str(screenshot_path)
                            print(f"   📸 Screenshot saved: {screenshot_path}")
                        
                        return result
                    finally:
                        await page.close()
            
            result = asyncio.run(_interact())
            print(f"   ✅ Interactions completed")
            return result
            
        except Exception as e:
            print(f"   ❌ Browser interaction error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}

    @staticmethod
    def browser_navigate(url: str, wait_time: int = 2, take_screenshot: bool = True, headless: bool = True, use_rag_if_large: bool = True) -> Dict[str, Any]:
        """Navigate to URL in browser and get page information. Automatically uses RAG for large HTML."""
        try:
            print(f"   🌐 Navigating to: {url}")
            import asyncio
            from pathlib import Path
            from datetime import datetime
            from urllib.parse import urlparse
            from src.core.browser import BrowserManager
            from src.core.stealth import StealthConfig
            
            async def _navigate():
                stealth_config = StealthConfig(
                    use_proxy=False,
                    randomize_viewport=True,
                    user_agent_rotation=True
                )
                
                async with BrowserManager(stealth_config, headless=headless, screenshot_mode=True) as browser:
                    page = await browser.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await asyncio.sleep(wait_time)
                        
                        title = await page.title()
                        content = await page.content()
                        current_url = page.url
                        
                        screenshot_path = None
                        if take_screenshot:
                            screenshots_dir = Path(__file__).parent.parent / "screenshots"
                            screenshots_dir.mkdir(exist_ok=True)
                            
                            domain = urlparse(url).netloc.replace(".", "_")
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            screenshot_path = screenshots_dir / f"{domain}_{timestamp}.png"
                            
                            await page.screenshot(path=str(screenshot_path), full_page=True)
                            print(f"   📸 Screenshot saved: {screenshot_path}")
                        
                        # Use html_cleaner for better context
                        from src.utils.html_cleaner import get_meeting_focused_context
                        context = get_meeting_focused_context(content)
                        
                        result = {
                            "success": True,
                            "url": current_url,
                            "title": title,
                            "content": content,  # Full HTML for extraction
                            "html_snippet": context.get('snippet', content[:10000]),  # Cleaned snippet for analysis
                            "structure": context.get('structure', {}),
                            "suggested_containers": context.get('suggested_containers', []),
                            "content_length": len(content),
                            "screenshot_path": str(screenshot_path) if screenshot_path else None
                        }
                        
                        # AUTO-RAG: If HTML is large, automatically create RAG chunks
                        if use_rag_if_large and len(content) > 100000:
                            print(f"   📦 HTML is large ({len(content)} chars), auto-creating RAG chunks...")
                            try:
                                from agent.steps.step2_chunk_store import Step2ChunkStore
                                
                                # Skip step1 (browser scraping) - we already have HTML
                                # Go directly to chunking
                                step2 = Step2ChunkStore()
                                step2_result = step2.execute(current_url, html=content, tree=None)
                                
                                if step2_result.get("success"):
                                    result["rag_enabled"] = True
                                    result["rag_chunks"] = step2_result.get("num_chunks", 0)
                                    print(f"   ✅ RAG enabled: {result['rag_chunks']} chunks created")
                                else:
                                    print(f"   ⚠️  RAG chunking failed: {step2_result.get('error')}")
                                    print("   Continuing with full HTML context...")
                            except Exception as e:
                                print(f"   ⚠️  RAG creation failed: {str(e)}")
                                print("   Continuing with full HTML context...")
                                result["rag_enabled"] = False
                        
                        return result
                    finally:
                        await page.close()
            
            result = asyncio.run(_navigate())
            print(f"   ✅ Navigation successful: {result.get('title', 'N/A')}")
            return result
            
        except Exception as e:
            print(f"   ❌ Browser navigation error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    
    @staticmethod
    def browser_inspect_element(url: str, selector: str, wait_time: int = 5) -> Dict[str, Any]:
        """Inspect an element on a page using CSS selector."""
        try:
            print(f"   🔍 Inspecting element: {selector} on {url}")
            import asyncio
            from src.core.browser import BrowserManager
            from src.core.stealth import StealthConfig
            
            async def _inspect():
                stealth_config = StealthConfig(
                    use_proxy=False,
                    randomize_viewport=True,
                    user_agent_rotation=True
                )
                
                async with BrowserManager(stealth_config, headless=True) as browser:
                    page = await browser.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await asyncio.sleep(1)
                        await page.wait_for_selector(selector, timeout=wait_time * 1000)
                        
                        element_info = await page.evaluate(f"""
                            (() => {{
                                const el = document.querySelector('{selector}');
                                if (!el) return null;
                                return {{
                                    text: el.innerText || el.textContent || '',
                                    html: el.outerHTML.substring(0, 1000),
                                    tagName: el.tagName,
                                    id: el.id || '',
                                    className: el.className || '',
                                    attributes: Array.from(el.attributes).reduce((acc, attr) => {{
                                        acc[attr.name] = attr.value;
                                        return acc;
                                    }}, {{}})
                                }};
                            }})()
                        """)
                        
                        if not element_info:
                            return {"success": False, "error": f"Element not found with selector: {selector}"}
                        
                        return {
                            "success": True,
                            "selector": selector,
                            "element": element_info
                        }
                    finally:
                        await page.close()
            
            result = asyncio.run(_inspect())
            if result.get("success"):
                print(f"   ✅ Element found: {result.get('element', {}).get('tagName', 'N/A')}")
            else:
                print(f"   ❌ {result.get('error', 'Element not found')}")
            return result
            
        except Exception as e:
            print(f"   ❌ Browser inspect error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    
    @staticmethod
    def browser_screenshot(url: str, output_path: str = None, wait_time: int = 2) -> Dict[str, Any]:
        """Take a screenshot of a page."""
        try:
            print(f"   📸 Taking screenshot of: {url}")
            import asyncio
            from pathlib import Path
            from datetime import datetime
            from urllib.parse import urlparse
            from src.core.browser import BrowserManager
            from src.core.stealth import StealthConfig
            
            async def _screenshot():
                stealth_config = StealthConfig(
                    use_proxy=False,
                    randomize_viewport=True,
                    user_agent_rotation=True
                )
                
                async with BrowserManager(stealth_config, headless=True) as browser:
                    page = await browser.new_page(allow_resources=True)
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await asyncio.sleep(wait_time)
                        
                        final_path = output_path
                        if not final_path:
                            screenshots_dir = Path(__file__).parent.parent / "screenshots"
                            screenshots_dir.mkdir(exist_ok=True)
                            
                            domain = urlparse(url).netloc.replace(".", "_")
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            final_path = screenshots_dir / f"{domain}_{timestamp}.png"
                        else:
                            final_path = Path(final_path)
                            final_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        await page.screenshot(path=str(final_path), full_page=True)
                        
                        return {
                            "success": True,
                            "screenshot_path": str(final_path),
                            "url": url
                        }
                    finally:
                        await page.close()
            
            result = asyncio.run(_screenshot())
            print(f"   ✅ Screenshot saved: {result.get('screenshot_path')}")
            return result
            
        except Exception as e:
            print(f"   ❌ Screenshot error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    @staticmethod
    def analyze_screenshot(image_path: str, prompt: str) -> Dict[str, Any]:
        """Analyze a screenshot image using Gemini vision model."""
        try:
            print(f"   👁️ Analyzing screenshot: {image_path}")
            import google.generativeai as genai
            from PIL import Image
            import os
            
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                return {"success": False, "error": "GEMINI_API_KEY not found in environment"}
            
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel('gemini-2.0-flash-exp')
            
            if not os.path.exists(image_path):
                return {"success": False, "error": f"Image file not found: {image_path}"}
            
            img = Image.open(image_path)
            response = model.generate_content([prompt, img])
            
            return {
                "success": True,
                "analysis": response.text,
                "image_path": image_path
            }
        except Exception as e:
            print(f"   ❌ Screenshot analysis error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def analyze_domain(url: str, goal: str = "Extract meeting data", force_refresh: bool = False) -> Dict[str, Any]:
        """Goal-oriented domain analysis. Tries multiple approaches and stops when one succeeds."""
        try:
            print(f"   🎯 Analyzing domain: {url}")
            print(f"   📋 Goal: {goal}")
            from agent.steps.step1_domain_analysis import Step1DomainAnalysis
            
            analyzer = Step1DomainAnalysis()
            result = analyzer.execute(url, goal, force_refresh)
            
            if result.get("success"):
                print(f"   ✅ Analysis succeeded using: {result.get('approach_used')}")
                print(f"   📊 Confidence: {result.get('confidence', 0):.2f}")
                if result.get("container_selector"):
                    print(f"   🎯 Container: {result.get('container_selector')}")
            else:
                print(f"   ⚠️ Analysis could not identify locators")
            
            return result
        except Exception as e:
            print(f"   ❌ Domain analysis error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}

    @staticmethod
    def run_pipeline(
        url: str, 
        goal: str = "Extract meeting data",
        start_date: str = None,
        end_date: str = None,
        force_refresh: bool = False
    ) -> Dict[str, Any]:
        """Complete end-to-end extraction pipeline."""
        try:
            print(f"   🚀 Running extraction pipeline for: {url}")
            from agent.steps.extraction_pipeline import run_pipeline as execute_pipeline
            
            result = execute_pipeline(url, goal, start_date, end_date, force_refresh)
            
            if result.get("success"):
                print(f"   ✅ Pipeline completed: {result['summary']['meetings_extracted']} meetings")
                print(f"   📁 Output: {result['summary']['output_file']}")
            else:
                print(f"   ❌ Pipeline failed: {result.get('error', 'Unknown error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Pipeline error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}

    @staticmethod
    def extract_data(url: str, start_date: str = None, end_date: str = None) -> Dict[str, Any]:
        """Extract data using discovered locators from analyze_domain."""
        try:
            print(f"   📊 Extracting data from: {url}")
            from agent.steps.step2_extract_data import extract_data as execute_extraction
            
            result = execute_extraction(url, start_date, end_date)
            
            if result.get("success"):
                print(f"   ✅ Extracted {result.get('meetings_count', 0)} meetings")
                print(f"   💾 Saved to: {result.get('output_path', '')}")
            else:
                print(f"   ❌ Extraction failed: {result.get('error', 'Unknown error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Extraction error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}

    @staticmethod
    def collect_selectors(url: str, start_date: str, end_date: str, task_id: int = None) -> Dict[str, Any]:
        """Analyze a website and collect selectors using browser-first approach with Gemini."""
        try:
            print(f"   🔍 Analyzing selectors for: {url}")
            import asyncio
            import json
            from bs4 import BeautifulSoup
            from agent.llm_provider import get_gemini_client
            from src.core.browser import BrowserManager
            from src.core.stealth import StealthConfig
            from agent.database import AgentDatabase
            client = get_gemini_client()

            async def _collect():
                stealth_config = StealthConfig(use_proxy=False, randomize_viewport=True, user_agent_rotation=True)
                async with BrowserManager(stealth_config, headless=True, screenshot_mode=True) as browser:
                    page = await browser.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        await asyncio.sleep(2)
                        
                        html = await page.content()
                        soup = BeautifulSoup(html, "html.parser")
                        # Get a condensed version of the DOM for analysis
                        page_text = soup.get_text(separator="\n", strip=True)[:15000]
                        
                        selector_prompt = f"""Analyze this government meeting page to identify extraction selectors.
URL: {url}

Page Content Snippet:
{page_text}

**Your Goal:** Identify the most robust CSS selectors for extracting meeting data.
1. **Container Selector:** Which element wraps each individual meeting item? (e.g., `table tbody tr`, `.meeting-row`)
2. **Field Selectors:**
   - **date**: Select the element containing the date. Suggest a regex that handles common formats AND variations without commas (e.g., `\\w+ \\d{{1,2}},? \\d{{4}}`).
   - **title**: Select the title/type (e.g., 'Regular Meeting').
   - **url**: Select the document link (href).
3. **Category Detection:** What keywords identify 'agenda', 'minutes', 'video', 'packet'?

Respond with JSON:
{{
    "selectors": {{
        "container": "...",
        "date": {{ "selector": "...", "regex": "..." }},
        "title": "...",
        "url": "..."
    }},
    "site_type": "civicplus|granicus|custom",
    "navigation_needed": false,
    "confidence": 0.9,
    "mapping": {{
        "agenda": ["agenda", "Agenda"],
        "minutes": ["minutes", "Minutes"]
    }}
}}"""
                        
                        provider = os.environ.get("LLM_PROVIDER", "gemini")
                        model = "gpt-4o" if provider.lower() == "openai" else "gemini-3-flash-preview"

                        response = client.chat.completions.create(
                            model=model,
                            messages=[
                                {"role": "system", "content": "You are an expert web scraping analyst. Provide robust, tested CSS selectors."},
                                {"role": "user", "content": selector_prompt}
                            ],
                            response_format={"type": "json_object"},
                            temperature=0.1
                        )
                        
                        analysis = json.loads(response.choices[0].message.content)
                        return analysis
                    finally:
                        await page.close()

            result = asyncio.run(_collect())
            return {"success": True, "analysis": result, "url": url}
        except Exception as e:
            print(f"   ❌ Selector collection error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def scrape_meetings(url: str, start_date: str, end_date: str, task_id: int = None, selector_id: int = None) -> Dict[str, Any]:
        """Execute meeting extraction using the best available method."""
        try:
            print(f"   🌐 Scraping meetings from: {url}")
            from agent.steps.step5_execute_extraction import Step5ExecuteExtraction
            from agent.storage.step_storage import StepStorage
            
            # Check if we already have a plan from Step 4
            step_storage = StepStorage()
            step4_output = step_storage.get_step_output(url, "step4_analyze_extraction_plan")
            
            if step4_output and step4_output.get("output", {}).get("success"):
                plan = step4_output.get("output", {}).get("plan")
                print(f"   📋 Found existing extraction plan. Executing Step 5...")
                step5 = Step5ExecuteExtraction()
                return step5.execute(url, plan, start_date, end_date)
            
            return {
                "success": False, 
                "error": "No extraction plan found. Please run 'collect_selectors' or 'step4_analyze_extraction_plan' first.",
                "url": url
            }
        except Exception as e:
            print(f"   ❌ Scrape error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def execute_shell_command(command: str) -> Dict[str, Any]:
        """Execute a shell command and return output."""
        try:
            print(f"   💻 Executing command: {command}")
            process = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate()
            return {
                "success": True,
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": process.returncode
            }
        except Exception as e:
            print(f"   ❌ Command error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def cleanup_tools_files() -> Dict[str, Any]:
        """Delete files in specific directories created by tools."""
        try:
            print(f"   🧹 Cleaning up tool-generated files...")
            dirs_to_clean = ["agent/extractors", "agent/output", "screenshots"]
            deleted_files = []
            
            for d in dirs_to_clean:
                path = Path(d)
                if path.exists():
                    for f in path.iterdir():
                        if f.is_file() and f.name != "__init__.py":
                            f.unlink()
                            deleted_files.append(str(f))
            
            return {"success": True, "deleted_files": deleted_files}
        except Exception as e:
            print(f"   ❌ Cleanup error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def mark_goal_complete(url: str, goal_id: str, goal_name: str, result: Any = None, notes: str = None) -> Dict[str, Any]:
        """Mark a workflow goal as complete."""
        try:
            from agent.storage.goal_tracker import GoalTracker
            tracker = GoalTracker()
            result_data = tracker.mark_goal_complete(url, goal_id, goal_name, result, notes)
            print(f"   ✅ Goal '{goal_id}' marked complete: {goal_name}")
            return result_data
        except Exception as e:
            print(f"   ❌ Error marking goal complete: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def is_goal_complete(url: str, goal_id: str) -> Dict[str, Any]:
        """Check if a goal is already completed."""
        try:
            from agent.storage.goal_tracker import GoalTracker
            tracker = GoalTracker()
            is_complete = tracker.is_goal_complete(url, goal_id)
            print(f"   {'✅' if is_complete else '⏳'} Goal '{goal_id}' status: {'completed' if is_complete else 'pending'}")
            return {"success": True, "goal_id": goal_id, "is_complete": is_complete}
        except Exception as e:
            print(f"   ❌ Error checking goal status: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def get_goal_result(url: str, goal_id: str) -> Dict[str, Any]:
        """Get result data from a completed goal."""
        try:
            from agent.storage.goal_tracker import GoalTracker
            tracker = GoalTracker()
            result = tracker.get_goal_result(url, goal_id)
            if result:
                print(f"   ✅ Retrieved result for goal '{goal_id}'")
                return {"success": True, "goal_id": goal_id, "result": result}
            else:
                print(f"   ⏳ No result found for goal '{goal_id}' (not complete or no result saved)")
                return {"success": False, "error": "Goal not complete or no result saved", "goal_id": goal_id}
        except Exception as e:
            print(f"   ❌ Error getting goal result: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def get_progress_summary(url: str, workflow_goals: List[str]) -> Dict[str, Any]:
        """Get workflow progress summary."""
        try:
            from agent.storage.goal_tracker import GoalTracker
            tracker = GoalTracker()
            summary = tracker.get_progress_summary(url, workflow_goals)
            print(f"   📊 Progress: {summary['progress_percentage']}% ({summary['completed']}/{summary['total_goals']} goals)")
            if summary['next_goal']:
                print(f"   ⏭️  Next goal: {summary['next_goal']}")
            return {"success": True, **summary}
        except Exception as e:
            print(f"   ❌ Error getting progress: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def reset_goals(url: str) -> Dict[str, Any]:
        """Reset all goals for a URL."""
        try:
            from agent.storage.goal_tracker import GoalTracker
            tracker = GoalTracker()
            result = tracker.reset_goals(url)
            print(f"   🔄 Goals reset for URL: {url}")
            return result
        except Exception as e:
            print(f"   ❌ Error resetting goals: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def mongodb_get_pending_url() -> Dict[str, Any]:
        """Get next pending URL from MongoDB."""
        try:
            print(f"   🔍 Querying MongoDB for pending URL...")
            import os
            from pymongo import MongoClient
            
            mongodb_uri = os.getenv("MONGODB_URI")
            if not mongodb_uri:
                return {"success": False, "error": "MONGODB_URI not found in environment"}
            
            client = MongoClient(mongodb_uri)
            db = client['gov_meetings']
            urls_collection = db['scraper_urls']
            
            pending_url = urls_collection.find_one(
                {"status": {"$ne": "done"}},
                sort=[("_id", 1)]
            )
            
            if not pending_url:
                print(f"   ℹ️  No pending URLs found - Agent should exit")
                return {
                    "success": True,
                    "action": "exit",
                    "url": None,
                    "reason": "No pending URLs found",
                    "message": "No pending URLs found. All URLs have been processed."
                }
            
            # Also return start_date and end_date for filtering
            result = {
                "success": True,
                "start_date": pending_url.get("start_date", "2020-01-01"),
                "end_date": pending_url.get("end_date", "2030-12-31"),
                "url_id": str(pending_url["_id"]),
                "url": pending_url["url"],
                "start_date": pending_url.get("start_date"),
                "end_date": pending_url.get("end_date"),
                "status": pending_url.get("status", "pending")
            }
            print(f"   ✅ Found pending URL: {result['url']}")
            return result
        except Exception as e:
            print(f"   ❌ MongoDB query error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def mongodb_update_url_status(url_id: str, status: str, error: str = None) -> Dict[str, Any]:
        """Update URL status in MongoDB."""
        try:
            print(f"   💾 Updating URL status to: {status}")
            import os
            from pymongo import MongoClient
            from bson.objectid import ObjectId
            
            mongodb_uri = os.getenv("MONGODB_URI")
            if not mongodb_uri:
                return {"success": False, "error": "MONGODB_URI not found in environment"}
            
            client = MongoClient(mongodb_uri)
            db = client['gov_meetings']
            urls_collection = db['scraper_urls']
            
            update_data = {"status": status, "updated_at": datetime.now()}
            if error:
                update_data["error"] = error
            
            result = urls_collection.update_one(
                {"_id": ObjectId(url_id)},
                {"$set": update_data}
            )
            
            if result.modified_count > 0:
                print(f"   ✅ Status updated successfully")
                return {"success": True, "modified_count": result.modified_count}
            else:
                print(f"   ⚠️  No document updated (url_id may not exist)")
                return {"success": False, "error": "No document updated"}
        except Exception as e:
            print(f"   ❌ MongoDB update error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def mongodb_save_meetings(url_id: str, url: str, meetings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Save extracted meetings to MongoDB."""
        try:
            print(f"   💾 Saving {len(meetings)} meetings to MongoDB...")
            import os
            from pymongo import MongoClient
            from bson.objectid import ObjectId
            
            mongodb_uri = os.getenv("MONGODB_URI")
            if not mongodb_uri:
                return {"success": False, "error": "MONGODB_URI not found in environment"}
            
            client = MongoClient(mongodb_uri)
            db = client['gov_meetings']
            meetings_collection = db['meetings']
            
            for meeting in meetings:
                meeting["source_url_id"] = ObjectId(url_id)
                meeting["source_url"] = url
                meeting["scraped_at"] = datetime.now()
            
            if meetings:
                result = meetings_collection.insert_many(meetings)
                print(f"   ✅ Saved {len(result.inserted_ids)} meetings")
                return {
                    "success": True,
                    "inserted_count": len(result.inserted_ids),
                    "inserted_ids": [str(id) for id in result.inserted_ids]
                }
            else:
                print(f"   ℹ️  No meetings to save")
                return {"success": True, "inserted_count": 0, "message": "No meetings to save"}
        except Exception as e:
            print(f"   ❌ MongoDB save error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def debug_page_structure(code: str, description: str, html_content: str = None) -> Dict[str, Any]:
        """Run exploratory Python code to understand page structure."""
        try:
            print(f"   🔍 Debug: {description}")
            print(f"   📝 Code length: {len(code)} characters")
            
            # Create namespace with common imports and injected HTML
            namespace = {
                '__name__': '__main__',
                '__builtins__': __builtins__,
                'html': html_content or '',
                'html_content': html_content or '',  # Alias
            }
            
            # Pre-import common libraries
            exec("from bs4 import BeautifulSoup", namespace)
            exec("import re", namespace)
            exec("import json", namespace)
            
            if html_content:
                print(f"   📄 HTML injected: {len(html_content)} characters")
            
            # Capture stdout
            from io import StringIO
            import sys
            old_stdout = sys.stdout
            sys.stdout = StringIO()
            
            try:
                exec(code, namespace)
                output = sys.stdout.getvalue()
                sys.stdout = old_stdout
                
                print(f"   ✅ Debug execution successful")
                if output:
                    print(f"   📤 Debug output:\n{output}")
                
                return {
                    "success": True,
                    "output": output,
                    "description": description
                }
            except Exception as e:
                sys.stdout = old_stdout
                import traceback
                error_trace = traceback.format_exc()
                print(f"   ❌ Debug execution error: {str(e)}")
                print(f"   📤 Traceback:\n{error_trace}")
                return {
                    "success": False,
                    "error": str(e),
                    "traceback": error_trace,
                    "description": description
                }
        except Exception as e:
            print(f"   ❌ Debug setup error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    
    @staticmethod
    def cleanup_url_data(url: str, screenshot_paths: List[str] = None) -> Dict[str, Any]:
        """Clean up all data for a processed URL: RAG entries and screenshots."""
        try:
            print(f"   🧹 Cleaning up data for: {url}")
            results = {"success": True, "rag_deleted": 0, "screenshots_deleted": 0}
            
            # 1. Delete RAG entries
            try:
                from agent.storage.qdrant_store import QdrantStore
                qdrant = QdrantStore()
                rag_result = qdrant.delete_by_url(url)
                results["rag_deleted"] = rag_result
                print(f"   🗑️  Deleted RAG entries for URL")
            except Exception as e:
                print(f"   ⚠️  RAG cleanup failed: {str(e)}")
                results["rag_error"] = str(e)
            
            # 2. Delete screenshots for this domain
            try:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc.replace(".", "_")
                screenshots_dir = Path(__file__).parent.parent / "screenshots"
                
                if screenshots_dir.exists():
                    # Find all screenshots for this domain
                    pattern = f"{domain}_*.png"
                    screenshots = list(screenshots_dir.glob(pattern))
                    
                    for screenshot in screenshots:
                        screenshot.unlink()
                        results["screenshots_deleted"] += 1
                    
                    if results["screenshots_deleted"] > 0:
                        print(f"   🗑️  Deleted {results['screenshots_deleted']} screenshots")
            except Exception as e:
                print(f"   ⚠️  Screenshot cleanup failed: {str(e)}")
                results["screenshot_error"] = str(e)
            
            # 3. Delete specific screenshot paths if provided
            if screenshot_paths:
                for path in screenshot_paths:
                    try:
                        if os.path.exists(path):
                            os.remove(path)
                            results["screenshots_deleted"] += 1
                    except Exception as e:
                        print(f"   ⚠️  Failed to delete {path}: {str(e)}")
            
            print(f"   ✅ Cleanup complete")
            return results
            
        except Exception as e:
            print(f"   ❌ Cleanup error: {str(e)}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool by name."""
        print(f"\n🔧 Calling tool: {tool_name}")
        if arguments:
            args_str = json.dumps(arguments, indent=2)
            if len(args_str) > 200:
                args_str = args_str[:200] + "..."
            print(f"   Arguments: {args_str}")
        
        if tool_name == "create_file":
            return FileTools.create_file(arguments["file_path"], arguments["content"])
        elif tool_name == "edit_file":
            return FileTools.edit_file(arguments["file_path"], arguments["content"])
        elif tool_name == "delete_file":
            return FileTools.delete_file(arguments["file_path"])
        elif tool_name == "run_python":
            return FileTools.run_python(
                arguments["file_path"],
                arguments.get("timeout", 60)
            )
        elif tool_name == "exec_python_code":
            return FileTools.exec_python_code(
                arguments["code"],
                arguments.get("html_content"),
                arguments.get("url")
            )
        elif tool_name == "check_compiler_error":
            return FileTools.check_compiler_error(arguments["file_path"])
        elif tool_name == "format_python_code":
            return FileTools.format_python_code(arguments["file_path"])
        elif tool_name == "edit_segment":
            return FileTools.edit_segment(
                arguments["file_path"],
                arguments["action"],
                arguments.get("start_line"),
                arguments.get("end_line"),
                arguments.get("new_content"),
                arguments.get("old_content")
            )
        elif tool_name == "wait":
            return FileTools.wait(arguments["seconds"])
        elif tool_name == "search_files":
            return FileTools.search_files(
                arguments["pattern"],
                arguments.get("directory", ".")
            )
        elif tool_name == "read_file":
            return FileTools.read_file(
                arguments["file_path"],
                arguments.get("start_line", 1),
                arguments.get("end_line"),
                arguments.get("max_lines")
            )
        elif tool_name == "search_in_files":
            return FileTools.search_in_files(
                arguments["query"],
                arguments.get("directory", "."),
                arguments.get("file_pattern", "*")
            )
        elif tool_name == "copy_file":
            return FileTools.copy_file(
                arguments["source_path"],
                arguments["target_path"]
            )
        elif tool_name == "self_exit":
            return FileTools.self_exit(
                arguments["reason"],
                arguments["status"]
            )
        elif tool_name == "kill_stuck_process":
            return FileTools.kill_stuck_process(
                arguments.get("process_id")
            )
        elif tool_name == "step1_scrape":
            return FileTools.step1_scrape(
                arguments["url"],
                arguments.get("scroll", True)
            )
        elif tool_name == "step2_chunk_store":
            return FileTools.step2_chunk_store(
                arguments["url"],
                html=arguments.get("html")
            )
        elif tool_name == "step3_query":
            return FileTools.step3_query(
                arguments["question"],
                arguments.get("type_filter"),
                arguments.get("limit", 5)
            )
        elif tool_name == "delete_qdrant_data":
            return FileTools.delete_qdrant_data(
                arguments.get("url"),
                arguments.get("data_type"),
                arguments.get("delete_all", False)
            )
        elif tool_name == "get_qdrant_info":
            return FileTools.get_qdrant_info()
        elif tool_name == "analyze_screenshot":
            return FileTools.analyze_screenshot(
                arguments["image_path"],
                arguments["prompt"]
            )
        elif tool_name == "browser_interact":
            return FileTools.browser_interact(
                arguments["url"],
                arguments["actions"],
                arguments.get("take_screenshot", True),
                arguments.get("return_html", True)
            )
        elif tool_name == "browser_navigate":
            return FileTools.browser_navigate(
                arguments["url"],
                arguments.get("wait_time", 2),
                arguments.get("take_screenshot", True),
                arguments.get("headless", True)
            )
        elif tool_name == "browser_inspect_element":
            return FileTools.browser_inspect_element(
                arguments["url"],
                arguments["selector"],
                arguments.get("wait_time", 5)
            )
        elif tool_name == "browser_screenshot":
            return FileTools.browser_screenshot(
                arguments["url"],
                arguments.get("output_path"),
                arguments.get("wait_time", 2)
            )
        elif tool_name == "reset_goals":
            return FileTools.reset_goals(
                arguments["url"]
            )
        elif tool_name == "mongodb_get_pending_url":
            return FileTools.mongodb_get_pending_url()
        elif tool_name == "mongodb_update_url_status":
            return FileTools.mongodb_update_url_status(
                arguments["url_id"],
                arguments["status"],
                arguments.get("error")
            )
        elif tool_name == "mongodb_save_meetings":
            return FileTools.mongodb_save_meetings(
                arguments["url_id"],
                arguments["url"],
                arguments.get("meetings", [])
            )
        elif tool_name == "debug_page_structure":
            return FileTools.debug_page_structure(
                arguments["code"],
                arguments["description"],
                arguments.get("html_content")
            )
        elif tool_name == "cleanup_url_data":
            return FileTools.cleanup_url_data(
                arguments["url"],
                arguments.get("screenshot_paths")
            )
        else:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}

