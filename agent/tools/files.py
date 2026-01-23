"""
File Tools - File system operations for the agent.
"""
import os
import json
import glob
from typing import Dict, Any, Optional, List
from pathlib import Path

from langchain_core.tools import tool


@tool
def file_read(
    path: str,
    start_line: int = 1,
    end_line: int = None,
    max_lines: int = 500,
) -> Dict[str, Any]:
    """
    Read contents of a file.
    
    Args:
        path: Absolute or relative path to the file
        start_line: Starting line number (1-indexed)
        end_line: Ending line number (inclusive)
        max_lines: Maximum lines to read (default 500)
        
    Returns:
        Dict with file contents, line count, and metadata
    """
    try:
        if not os.path.exists(path):
            return {"success": False, "error": f"File not found: {path}"}
        
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        total_lines = len(lines)
        start_idx = max(0, start_line - 1)
        
        if end_line is not None:
            end_idx = min(total_lines, end_line)
        else:
            end_idx = min(total_lines, start_idx + max_lines)
        
        content = "".join(lines[start_idx:end_idx])
        
        return {
            "success": True,
            "content": content,
            "path": path,
            "total_lines": total_lines,
            "lines_read": f"{start_idx + 1}-{end_idx}",
            "has_more": end_idx < total_lines,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def file_write(
    path: str,
    content: str,
    mode: str = "write",
) -> Dict[str, Any]:
    """
    Write content to a file.
    
    Args:
        path: Path to the file
        content: Content to write
        mode: "write" (overwrite) or "append"
        
    Returns:
        Dict with success status and file info
    """
    try:
        # Create directory if needed
        dir_path = os.path.dirname(path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        
        file_mode = "w" if mode == "write" else "a"
        
        with open(path, file_mode, encoding="utf-8") as f:
            f.write(content)
        
        return {
            "success": True,
            "path": path,
            "size": len(content),
            "mode": mode,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def file_delete(path: str) -> Dict[str, Any]:
    """
    Delete a file.
    
    Args:
        path: Path to the file to delete
        
    Returns:
        Dict with success status
    """
    try:
        if not os.path.exists(path):
            return {"success": False, "error": f"File not found: {path}"}
        
        os.remove(path)
        return {"success": True, "path": path, "deleted": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def file_search(
    pattern: str,
    directory: str = ".",
    recursive: bool = True,
) -> Dict[str, Any]:
    """
    Search for files matching a glob pattern.
    
    Args:
        pattern: Glob pattern (e.g., "*.json", "**/*.py")
        directory: Directory to search in
        recursive: Whether to search recursively
        
    Returns:
        Dict with list of matching files
    """
    try:
        if recursive and "**" not in pattern:
            full_pattern = os.path.join(directory, "**", pattern)
        else:
            full_pattern = os.path.join(directory, pattern)
        
        matches = glob.glob(full_pattern, recursive=recursive)
        
        return {
            "success": True,
            "pattern": pattern,
            "directory": directory,
            "matches": matches[:100],  # Limit results
            "total_matches": len(matches),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def save_extraction_output(
    data: List[Dict[str, Any]],
    domain_folder: str,
    filename: str = "output.json",
) -> Dict[str, Any]:
    """
    Save extraction results to the domain output folder.
    
    Args:
        data: List of extracted items
        domain_folder: Domain folder name
        filename: Output filename
        
    Returns:
        Dict with success status and file path
    """
    try:
        output_dir = Path(f"output/domains/{domain_folder}")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_path = output_dir / filename
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        
        return {
            "success": True,
            "path": str(output_path),
            "items_saved": len(data),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def load_extraction_output(
    domain_folder: str,
    filename: str = "output.json",
) -> Dict[str, Any]:
    """
    Load extraction results from a domain output folder.
    
    Args:
        domain_folder: Domain folder name
        filename: Output filename
        
    Returns:
        Dict with loaded data or error
    """
    try:
        output_path = Path(f"output/domains/{domain_folder}") / filename
        
        if not output_path.exists():
            return {"success": False, "error": f"File not found: {output_path}"}
        
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return {
            "success": True,
            "path": str(output_path),
            "data": data,
            "items_count": len(data) if isinstance(data, list) else 1,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
