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
from typing import List, Dict, Any


class FileTools:
    """Collection of file operation tools."""
    
    @staticmethod
    def get_tool_definitions() -> List[Dict[str, Any]]:
        """Get all tool definitions for OpenAI function calling."""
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
                    "description": "Edit a specific segment in a file: replace, delete, or remove lines. Supports line ranges and content matching.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to the file"},
                            "action": {"type": "string", "enum": ["replace", "delete", "remove"], "description": "Action: replace content, delete lines, or remove matching content"},
                            "start_line": {"type": "integer", "description": "Start line number (1-indexed). Required for replace/delete actions."},
                            "end_line": {"type": "integer", "description": "End line number (1-indexed). Required for replace/delete actions."},
                            "new_content": {"type": "string", "description": "New content to replace with (required for replace action)"},
                            "search_text": {"type": "string", "description": "Text to search and remove (required for remove action)"}
                        },
                        "required": ["file_path", "action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "plan_next_steps",
                    "description": "Plan the next steps or actions needed to complete a task. Use this to break down complex tasks into smaller steps.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "task_description": {"type": "string", "description": "Description of the task or goal"},
                            "current_status": {"type": "string", "description": "Current status or what has been done so far"}
                        },
                        "required": ["task_description"]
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
                            "max_lines": {"type": "integer", "description": "Maximum lines to read (default: all)"}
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
                    "name": "collect_selectors",
                    "description": "First step: Analyze a website and collect all selectors, action types (click, select, fill, scroll, wait, navigate), and patterns. Save status to database.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to analyze"},
                            "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
                            "end_date": {"type": "string", "description": "End date in YYYY-MM-DD format"},
                            "task_id": {"type": "integer", "description": "Task ID from database (optional, will be auto-detected if not provided)"}
                        },
                        "required": ["url", "start_date", "end_date"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "scrape_meetings",
                    "description": "Second step: Collect meeting data (date, title, URLs for meetings, agendas, documents, videos, audio). Only use after collect_selectors is done. Applies navigation actions, waits, scrolls, clicks as needed.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to scrape"},
                            "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
                            "end_date": {"type": "string", "description": "End date in YYYY-MM-DD format"},
                            "task_id": {"type": "integer", "description": "Task ID from database (optional, will be auto-detected if not provided)"},
                            "selector_id": {"type": "integer", "description": "Selector ID from database (optional, will be auto-detected from task_id if not provided)"}
                        },
                        "required": ["url", "start_date", "end_date"]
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
                    "name": "step4_analyze_extraction_plan",
                    "description": "Step 4: Analyze scraped DOM structure and create extraction plan with selectors, action types, and field mappings for meeting data (URL, title, date, category). Shows detailed plan in logger.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to analyze for extraction plan"},
                            "tree": {
                                "type": "array",
                                "description": "Optional tree structure from step1_scrape (if not provided, will scrape)",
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
                    "name": "step5_execute_extraction",
                    "description": "Step 5: REQUIRED after step4_analyze_extraction_plan. Execute extraction using Step 4 plan. Copies template file, generates domain-specific extractor code, executes extraction with self-healing (auto-fixes errors), and saves results as JSON. Pass plan from step4 result (use plan.get('plan') or the full plan object).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "url": {"type": "string", "description": "URL to extract meetings from"},
                            "plan": {
                                "type": "object",
                                "description": "Extraction plan from step4_analyze_extraction_plan result. Must include extraction_recipe with container_selector and fields. Use the 'plan' field from step4 result."
                            },
                            "start_date": {"type": "string", "description": "Start date filter (YYYY-MM-DD, optional - defaults to 5 years ago)"},
                            "end_date": {"type": "string", "description": "End date filter (YYYY-MM-DD, optional - defaults to 1 year ahead)"}
                        },
                        "required": ["url", "plan"]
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
            }
        ]
    
    @staticmethod
    def create_file(file_path: str, content: str) -> Dict[str, Any]:
        """Create a new file with content."""
        try:
            print(f"   📝 Creating file: {file_path}")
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
                     new_content: str = None, search_text: str = None) -> Dict[str, Any]:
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
                
            elif action == "remove":
                if search_text is None:
                    return {"success": False, "error": "search_text required for remove"}
                
                original_count = len(lines)
                lines = [line for line in lines if search_text not in line]
                removed_count = original_count - len(lines)
                
                print(f"   ✅ Removed {removed_count} line(s) containing: {search_text}")
                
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
            
            from openai import OpenAI
            from datetime import datetime
            import json
            
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                return {"success": False, "error": "OPENAI_API_KEY not found"}
            
            client = OpenAI(api_key=api_key)
            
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

            response = client.chat.completions.create(
                model="gpt-4o",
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
    def read_file(file_path: str, max_lines: int = None) -> Dict[str, Any]:
        """Read file contents."""
        try:
            print(f"   📖 Reading file: {file_path}")
            if not os.path.exists(file_path):
                print(f"   ❌ File not found: {file_path}")
                return {"success": False, "error": f"File not found: {file_path}"}
            
            with open(file_path, "r", encoding="utf-8") as f:
                if max_lines:
                    lines = [f.readline() for _ in range(max_lines)]
                    content = "".join(lines)
                else:
                    content = f.read()
            
            print(f"   ✅ File read successfully ({len(content)} characters)")
            return {
                "success": True,
                "content": content,
                "file_path": file_path,
                "size": len(content)
            }
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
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
            from agent.steps import Step1Scrape
            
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
            from agent.steps import Step2ChunkStore
            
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
            from agent.steps import Step3Query
            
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
    
    @staticmethod
    def step4_analyze_extraction_plan(url: str, tree: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Step 4: Analyze and create extraction plan."""
        try:
            print(f"   📋 Step 4: Analyzing extraction plan for: {url}")
            from agent.steps import Step4AnalyzeExtractionPlan
            
            step4 = Step4AnalyzeExtractionPlan()
            result = step4.execute(url, tree=tree)
            
            if result["success"]:
                nav_count = result.get("navigation_count", 0)
                fields_count = result.get("fields_count", 0)
                confidence = result.get("confidence", 0)
                print(f"   ✅ Step 4 completed: {nav_count} navigation actions, {fields_count} fields, confidence: {confidence:.2f}")
            else:
                print(f"   ❌ Step 4 failed: {result.get('error')}")
            
            return result
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def step5_execute_extraction(url: str, plan: Dict[str, Any], start_date: str = "2020-01-01", end_date: str = "2025-12-31") -> Dict[str, Any]:
        """Step 5: Execute extraction using plan from Step 4."""
        try:
            print(f"   🚀 Step 5: Executing extraction for: {url}")
            from agent.steps import Step5ExecuteExtraction
            
            step5 = Step5ExecuteExtraction()
            result = step5.execute(url, plan, start_date, end_date)
            
            if result["success"]:
                results_count = result.get("results_count", 0)
                file_path = result.get("file_path", "")
                output_path = result.get("output_path", "")
                print(f"   ✅ Step 5 completed: {results_count} meetings extracted")
                print(f"   📁 Extractor file: {file_path}")
                print(f"   💾 Results saved: {output_path}")
            else:
                print(f"   ❌ Step 5 failed: {result.get('error')}")
                if result.get("traceback"):
                    print(f"   📋 Traceback: {result.get('traceback')[:500]}")
            
            return result
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    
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
    def browser_navigate(url: str, wait_time: int = 2, take_screenshot: bool = True, headless: bool = True) -> Dict[str, Any]:
        """Navigate to URL in browser and get page information."""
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
                
                async with BrowserManager(stealth_config, headless=headless) as browser:
                    page = await browser.new_page()
                    try:
                        await page.goto(url, wait_until="networkidle", timeout=30000)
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
                        
                        return {
                            "success": True,
                            "url": current_url,
                            "title": title,
                            "content_length": len(content),
                            "screenshot_path": str(screenshot_path) if screenshot_path else None
                        }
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
                        await page.goto(url, wait_until="networkidle", timeout=30000)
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
                        await page.goto(url, wait_until="networkidle", timeout=30000)
                        await asyncio.sleep(wait_time)
                        
                        if not output_path:
                            screenshots_dir = Path(__file__).parent.parent / "screenshots"
                            screenshots_dir.mkdir(exist_ok=True)
                            
                            domain = urlparse(url).netloc.replace(".", "_")
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            output_path = screenshots_dir / f"{domain}_{timestamp}.png"
                        else:
                            output_path = Path(output_path)
                            output_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        await page.screenshot(path=str(output_path), full_page=True)
                        
                        return {
                            "success": True,
                            "screenshot_path": str(output_path),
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
                arguments.get("search_text")
            )
        elif tool_name == "plan_next_steps":
            return FileTools.plan_next_steps(
                arguments["task_description"],
                arguments.get("current_status")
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
                arguments.get("max_lines")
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
        elif tool_name == "collect_selectors":
            return {"success": False, "error": "Use step4_analyze_extraction_plan instead of collect_selectors"}
        elif tool_name == "scrape_meetings":
            return {"success": False, "error": "scrape_meetings must be called through orchestrator"}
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
        elif tool_name == "step4_analyze_extraction_plan":
            return FileTools.step4_analyze_extraction_plan(
                arguments["url"],
                arguments.get("tree")
            )
        elif tool_name == "step5_execute_extraction":
            url = arguments.get("url")
            plan = arguments.get("plan")
            
            if not plan:
                print(f"   ⚠️  Plan not provided, attempting to load from saved file...")
                from pathlib import Path
                from urllib.parse import urlparse
                
                domain = urlparse(url).netloc.replace("www.", "").replace(".", "_") if url else ""
                plan_file = Path(__file__).parent.parent / "output" / f"{domain}_extraction_plan.json"
                
                if plan_file.exists():
                    try:
                        with open(plan_file, 'r', encoding='utf-8') as f:
                            plan = json.load(f)
                        print(f"   ✅ Loaded plan from: {plan_file}")
                    except Exception as e:
                        return {"success": False, "error": f"Plan required but not provided and could not load from file: {str(e)}"}
                else:
                    return {"success": False, "error": f"Plan required but not provided. Run step4_analyze_extraction_plan first to create the plan, or provide plan parameter."}
            
            return FileTools.step5_execute_extraction(
                url,
                plan,
                arguments.get("start_date"),
                arguments.get("end_date")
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
        else:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}

