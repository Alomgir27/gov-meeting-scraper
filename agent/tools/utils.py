"""
Utility Tools - Helper functions and workflow control.
"""
import time
import subprocess
import os
import signal
import threading
from typing import Dict, Any, Optional, List, Literal

from langchain_core.tools import tool

# Global registry for background processes
_RUNNING_PROCESSES: Dict[str, Dict[str, Any]] = {}


@tool
def wait(seconds: int = 1) -> Dict[str, Any]:
    """
    Wait for a specified duration. Useful for allowing dynamic content to load.
    
    Args:
        seconds: Number of seconds to wait
        
    Returns:
        Dict with success status
    """
    time.sleep(seconds)
    return {"success": True, "waited_seconds": seconds}


def _stream_output(process, process_id: str, log_file: str):
    """Background thread to capture output."""
    with open(log_file, 'w') as f:
        for line in iter(process.stdout.readline, ''):
            if not line:
                break
            f.write(line)
            f.flush()
            _RUNNING_PROCESSES[process_id]["output"] += line
            _RUNNING_PROCESSES[process_id]["lines"] += 1


@tool
def run_extractor_watched(extractor_path: str, timeout: int = 60) -> Dict[str, Any]:
    """
    Run extractor.py with real-time monitoring. Use this instead of shell_execute for extractors.
    
    This tool:
    1. Runs the extractor in a subprocess
    2. Captures output in real-time to a log file
    3. Returns immediately with a process_id for monitoring
    
    After calling this, use check_extractor_status to monitor progress.
    
    Args:
        extractor_path: Path to extractor.py (e.g., "output/domains/irvingtx_gov/extractor.py")
        timeout: Max seconds to run (default 60)
        
    Returns:
        Dict with process_id for monitoring
    """
    import uuid
    
    # Close browser session first
    try:
        from .browser import get_session_manager
        import asyncio
        session = get_session_manager()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(session.close())
        loop.close()
    except:
        pass
    
    process_id = str(uuid.uuid4())[:8]
    log_file = extractor_path.replace('.py', '.log')
    
    try:
        process = subprocess.Popen(
            ['python', extractor_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        
        _RUNNING_PROCESSES[process_id] = {
            "process": process,
            "path": extractor_path,
            "log_file": log_file,
            "output": "",
            "lines": 0,
            "start_time": time.time(),
            "timeout": timeout,
        }
        
        # Start output capture thread
        thread = threading.Thread(target=_stream_output, args=(process, process_id, log_file))
        thread.daemon = True
        thread.start()
        
        return {
            "success": True,
            "process_id": process_id,
            "log_file": log_file,
            "instruction": "Use check_extractor_status(process_id) to monitor progress. Use stop_extractor(process_id) to abort if needed."
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def check_extractor_status(process_id: str) -> Dict[str, Any]:
    """
    Check the status of a running extractor and get its latest output.
    
    Use this to monitor progress and decide whether to:
    - Wait more (if still running and making progress)
    - Stop it (if stuck or taking too long)
    - Read results (if completed)
    
    Args:
        process_id: The process ID returned by run_extractor_watched
        
    Returns:
        Dict with status, output lines, and recommendations
    """
    if process_id not in _RUNNING_PROCESSES:
        return {"success": False, "error": f"Process {process_id} not found"}
    
    info = _RUNNING_PROCESSES[process_id]
    process = info["process"]
    elapsed = time.time() - info["start_time"]
    
    # Check if process is still running
    poll_result = process.poll()
    
    if poll_result is None:
        # Still running
        status = "running"
        if elapsed > info["timeout"]:
            status = "timeout_risk"
            recommendation = "Process is taking too long. Consider using stop_extractor to abort."
        elif info["lines"] == 0 and elapsed > 10:
            recommendation = "No output yet after 10s. May be loading page or stuck."
        else:
            recommendation = "In progress. Wait and check again."
    else:
        # Completed
        status = "completed" if poll_result == 0 else "failed"
        recommendation = "Check output.json with file_read" if poll_result == 0 else "Analyze logs and fix extractor"
        # Clean up
        del _RUNNING_PROCESSES[process_id]
    
    # Get last N lines of output
    output_lines = info["output"].split('\n')
    recent_output = '\n'.join(output_lines[-20:]) if output_lines else ""
    
    return {
        "success": True,
        "process_id": process_id,
        "status": status,
        "returncode": poll_result,
        "elapsed_seconds": round(elapsed, 1),
        "output_lines": info["lines"],
        "recent_output": recent_output,
        "recommendation": recommendation,
    }


@tool
def stop_extractor(process_id: str, reason: str = "user_requested") -> Dict[str, Any]:
    """
    Stop a running extractor process.
    
    Use this when:
    - Extraction is taking too long
    - Logs show it's stuck or going in wrong direction
    - You want to try a different approach
    
    Args:
        process_id: The process ID to stop
        reason: Why stopping (for logging)
        
    Returns:
        Dict with final output
    """
    if process_id not in _RUNNING_PROCESSES:
        return {"success": False, "error": f"Process {process_id} not found or already completed"}
    
    info = _RUNNING_PROCESSES[process_id]
    process = info["process"]
    
    try:
        process.terminate()
        time.sleep(0.5)
        if process.poll() is None:
            process.kill()
        
        final_output = info["output"]
        del _RUNNING_PROCESSES[process_id]
        
        return {
            "success": True,
            "stopped": True,
            "reason": reason,
            "final_output": final_output[-2000:],
            "instruction": "Analyze what went wrong and create a new extractor with different approach."
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def shell_execute(command: str) -> Dict[str, Any]:
    """
    Execute a shell command string. Use for running Python scripts, etc.
    
    Args:
        command: Full command string to execute (e.g., "python output/domains/example_com/extractor.py")
        
    Returns:
        Dict with stdout, stderr, and return code.
        If returncode != 0, extraction FAILED - analyze the output and fix the extractor.
        
    Examples:
        - Run Python: command="python output/domains/example_com/extractor.py"
        - List files: command="ls -la output/"
    """
    # Close browser session before running commands that may use Playwright
    if 'python' in command.lower() and 'extractor' in command.lower():
        try:
            from .browser import get_session_manager
            import asyncio
            session = get_session_manager()
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(session.close())
            loop.close()
        except:
            pass
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        
        output = {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout[:10000],
            "stderr": result.stderr[:2000] if result.stderr else None,
        }
        
        # Add guidance for extraction failures
        if result.returncode != 0 and 'extractor' in command.lower():
            output["guidance"] = "Extraction FAILED. Analyze the [LOG] output above to understand what went wrong. Common issues: 1) Page structure doesn't match selectors, 2) Dates not found, 3) No PDF/meeting links. Use browser_evaluate to re-analyze the page structure."
        
        return output
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Command timed out after 120s"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def finish_task(
    status: Literal["complete", "failed", "stuck"],
    reason: str,
    domain_folder: str,
) -> Dict[str, Any]:
    """
    Signal task completion to the agent framework.
    
    IMPORTANT: Only call this when:
    - status="complete": extractor.py AND output.json exist with valid data
    - status="failed": You tried multiple approaches but couldn't extract data
    - status="stuck": You need human help to proceed
    
    Args:
        status: Final task status
        reason: Explanation of why the task ended
        domain_folder: Name of the domain folder (e.g., "thetownofcicero_com")
        
    Returns:
        Dict with completion details (triggers agent termination)
    """
    import os
    
    base_path = f"output/domains/{domain_folder}"
    extractor_path = f"{base_path}/extractor.py"
    output_path = f"{base_path}/output.json"
    
    # Validate files exist for complete status
    if status == "complete":
        extractor_exists = os.path.exists(extractor_path)
        output_exists = os.path.exists(output_path)
        
        if not extractor_exists:
            return {
                "action": "continue",
                "error": f"Cannot mark complete - extractor.py does not exist at {extractor_path}",
                "instruction": "You must create extractor.py first using file_write",
                "terminate": False,
            }
        
        if not output_exists:
            return {
                "action": "continue", 
                "error": f"Cannot mark complete - output.json does not exist at {output_path}",
                "instruction": "Run extractor.py using shell_execute to generate output.json",
                "terminate": False,
            }
        
        # Validate output.json has data
        try:
            import json
            with open(output_path, 'r') as f:
                data = json.load(f)
            
            if not isinstance(data, list) or len(data) == 0:
                return {
                    "action": "continue",
                    "error": "output.json is empty or not a valid array",
                    "instruction": "Check extractor.py logic and re-run",
                    "terminate": False,
                }
            
            return {
                "action": "finish",
                "status": "complete",
                "reason": reason,
                "extractor_path": extractor_path,
                "output_path": output_path,
                "items_extracted": len(data),
                "terminate": True,
            }
        except json.JSONDecodeError as e:
            return {
                "action": "continue",
                "error": f"output.json is not valid JSON: {e}",
                "terminate": False,
            }
    
    return {
        "action": "finish",
        "status": status,
        "reason": reason,
        "terminate": True,
    }


def validate_extraction_output(output_path: str) -> Dict[str, Any]:
    """
    Validate extracted data against the expected schema.
    
    Args:
        output_path: Path to the output.json file
        
    Returns:
        Dict with validation results
    """
    import json
    from pathlib import Path
    
    try:
        with open(output_path, "r") as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            return {"valid": False, "error": "Output must be a list of items"}
        
        if len(data) == 0:
            return {"valid": False, "error": "Output is empty"}
        
        issues = []
        valid_count = 0
        
        for i, item in enumerate(data):
            item_issues = []
            
            # Check required fields
            if not item.get("meeting_date"):
                item_issues.append("missing meeting_date")
            if not item.get("document_url") and not item.get("url"):
                item_issues.append("missing document_url")
            
            # Validate date format
            date = item.get("meeting_date", "")
            if date and not _is_valid_date(date):
                item_issues.append(f"invalid date format: {date}")
            
            # Validate URL
            url = item.get("document_url") or item.get("url", "")
            if url and not url.startswith(("http://", "https://")):
                item_issues.append(f"invalid URL: {url}")
            
            if item_issues:
                issues.append(f"Item {i}: {', '.join(item_issues)}")
            else:
                valid_count += 1
        
        return {
            "valid": valid_count > 0,
            "total_items": len(data),
            "valid_items": valid_count,
            "issues": issues[:20],  # Limit issue list
        }
        
    except json.JSONDecodeError as e:
        return {"valid": False, "error": f"Invalid JSON: {e}"}
    except Exception as e:
        return {"valid": False, "error": str(e)}


def _is_valid_date(date_str: str) -> bool:
    """Check if date string is in valid format."""
    import re
    
    # Accept YYYY-MM-DD, MM/DD/YYYY, or similar patterns
    patterns = [
        r"^\d{4}-\d{2}-\d{2}$",  # YYYY-MM-DD
        r"^\d{1,2}/\d{1,2}/\d{4}$",  # M/D/YYYY
        r"^\d{1,2}-\d{1,2}-\d{4}$",  # M-D-YYYY
    ]
    
    return any(re.match(p, date_str) for p in patterns)
