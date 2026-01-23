"""
Government Meeting Scraper Agent - LangGraph-based autonomous agent.

This is the main agent that orchestrates the scraping workflow using
LangGraph for state management and tool orchestration.
"""
from typing import Dict, Any, Optional, List, Literal
from datetime import datetime
import json

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from .config import settings
from .core.state import AgentState, create_initial_state, update_stage, mark_complete
from .core.prompts import SystemPrompts
from .llm import get_llm
from .tools import ALL_TOOLS
from .schemas import ExtractionResult


class GovMeetingAgent:
    """
    Autonomous agent for extracting government meeting data.
    
    Uses LangGraph for workflow orchestration with a ReAct-style loop.
    The agent navigates pages, analyzes structure, extracts data, and
    validates results autonomously.
    """
    
    def __init__(
        self,
        model: str = None,
        max_iterations: int = None,
        verbose: bool = True,
    ):
        """
        Initialize the agent.
        
        Args:
            model: LLM model name (uses default from settings if not provided)
            max_iterations: Maximum agent iterations
            verbose: Enable verbose logging
        """
        self.llm = get_llm(model)
        self.max_iterations = max_iterations or settings.max_iterations
        self.verbose = verbose
        self.tools = ALL_TOOLS
        
        # Bind tools to LLM
        self.llm_with_tools = self.llm.bind_tools(self.tools)
        
        # Build the graph
        self.graph = self._build_graph()
        self.app = self.graph.compile()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine."""
        
        # Define the graph
        graph = StateGraph(AgentState)
        
        # Add nodes
        graph.add_node("agent", self._agent_node)
        graph.add_node("tools", self._tools_node)  # Use custom tools node for logging
        
        # Add edges
        graph.set_entry_point("agent")
        
        # Conditional edge: continue with tools or end
        graph.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "continue": "tools",
                "end": END,
            }
        )
        
        # Conditional edge after tools: check if terminated or continue
        graph.add_conditional_edges(
            "tools",
            self._check_termination,
            {
                "continue": "agent",
                "end": END,
            }
        )
        
        return graph
    
    def _check_termination(self, state: AgentState) -> Literal["continue", "end"]:
        """Check if tools signaled termination."""
        if state.get("is_complete"):
            return "end"
        return "continue"
    
    def _truncate_result(self, result: Any, max_chars: int = 15000) -> str:
        """Truncate tool results to prevent context overflow."""
        result_str = str(result)
        if len(result_str) > max_chars:
            return result_str[:max_chars] + f"\n\n[TRUNCATED - result was {len(result_str)} chars, showing first {max_chars}]"
        return result_str
    
    def _tools_node(self, state: AgentState) -> Dict[str, Any]:
        """Custom tools node with logging and truncation."""
        from langchain_core.messages import ToolMessage
        
        messages = state.get("messages", [])
        last_message = messages[-1] if messages else None
        
        if not last_message or not hasattr(last_message, "tool_calls"):
            return {"messages": []}
        
        tool_messages = []
        tool_map = {tool.name: tool for tool in self.tools}
        should_terminate = False
        
        for tool_call in last_message.tool_calls:
            tool_name = tool_call.get("name")
            tool_args = tool_call.get("args", {})
            tool_id = tool_call.get("id")
            
            if self.verbose:
                print(f"\n  ⚡ Executing: {tool_name}")
            
            try:
                tool = tool_map.get(tool_name)
                if tool:
                    result = tool.invoke(tool_args)
                else:
                    result = {"error": f"Tool {tool_name} not found"}
                
                # Check if finish_task returned terminate signal
                if isinstance(result, dict) and result.get("terminate") is True:
                    should_terminate = True
                
                # Truncate large results to prevent context overflow
                truncated_result = self._truncate_result(result)
                
                if self.verbose:
                    self._log_tool_result(tool_name, truncated_result)
                
                tool_messages.append(
                    ToolMessage(content=truncated_result, tool_call_id=tool_id)
                )
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                if self.verbose:
                    print(f"  ❌ {tool_name} failed: {e}")
                tool_messages.append(
                    ToolMessage(content=error_msg, tool_call_id=tool_id)
                )
        
        result = {"messages": tool_messages}
        if should_terminate:
            result["is_complete"] = True
            result["exit_reason"] = "finish_task_called"
        return result
    
    def _agent_node(self, state: AgentState) -> Dict[str, Any]:
        """
        Main agent reasoning node.
        
        Processes the current state and decides on next actions.
        """
        # Check iteration limit
        iteration = state.get("iteration_count", 0) + 1
        if iteration > self.max_iterations:
            return {
                **mark_complete(state, "max_iterations_reached"),
                "iteration_count": iteration,
            }
        
        # Build messages for LLM
        messages = self._build_messages(state)
        
        # Invoke LLM
        response = self.llm_with_tools.invoke(messages)
        
        if self.verbose:
            self._log_response(response, iteration)
        
        return {
            "messages": [response],
            "iteration_count": iteration,
        }
    
    def _should_continue(self, state: AgentState) -> Literal["continue", "end"]:
        """Determine if agent should continue or stop."""
        # Check if marked complete
        if state.get("is_complete"):
            return "end"
        
        # Check messages for termination signals
        messages = state.get("messages", [])
        if not messages:
            return "end"
        
        last_message = messages[-1]
        
        # Check if last message is a ToolMessage with terminate=True
        if hasattr(last_message, "content") and isinstance(last_message.content, str):
            content = last_message.content
            if '"terminate": true' in content.lower() or "'terminate': true" in content.lower():
                return "end"
            if '"terminate": True' in content or "'terminate': True" in content:
                return "end"
        
        # Check for tool calls in AI message
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "continue"
        
        # No tool calls and no termination = end
        return "end"
    
    def _build_messages(self, state: AgentState) -> List[Any]:
        """Build message list for LLM invocation."""
        messages = [SystemMessage(content=self._get_system_prompt(state))]
        
        # Add conversation history
        for msg in state.get("messages", []):
            messages.append(msg)
        
        # If no user message yet, add the task
        if not any(isinstance(m, HumanMessage) for m in messages):
            task_message = self._build_task_message(state)
            messages.append(HumanMessage(content=task_message))
        
        return messages
    
    def _get_system_prompt(self, state: AgentState) -> str:
        """Get system prompt with current context."""
        base_prompt = SystemPrompts.EXTRACTION_AGENT
        
        # Add state context
        context = f"""

## CURRENT STATE
- URL: {state.get('task_url', 'Not set')}
- Domain: {state.get('domain_folder', 'Not set')}
- Stage: {state.get('current_stage', 'init')}
- Iteration: {state.get('iteration_count', 0)}/{self.max_iterations}
- Items Extracted: {len(state.get('extracted_data', []))}
"""
        
        if state.get("last_error"):
            context += f"\n- Last Error: {state.get('last_error')}"
        
        return base_prompt + context
    
    def _build_task_message(self, state: AgentState) -> str:
        """Build the initial task message."""
        url = state.get("task_url", "")
        domain = state.get("domain_folder", "")
        start_date = state.get("start_date")
        end_date = state.get("end_date")
        
        date_info = ""
        if start_date or end_date:
            date_info = f"\n**Date Range:** {start_date or 'no limit'} to {end_date or 'no limit'}"
        
        start_str = f'"{start_date}"' if start_date else "None"
        end_str = f'"{end_date}"' if end_date else "None"
        
        # Template uses pre-built extractor_utils.py for clean code
        return f'''Extract government meeting data from: {url}{date_info}

## MISSION
Extract STRUCTURED meeting data with: DATE, meeting name, documents (agenda, minutes, video).

## WORKFLOW

### Step 1: Navigate & Analyze
```
browser_navigate(url="{url}")
```
Then analyze page structure:
```
browser_evaluate(script="(() => {{ const r={{links:[],iframes:[],structure:{{}}}}; document.querySelectorAll('a[href]').forEach((a,i)=>{{if(i<50)r.links.push({{text:(a.innerText||'').trim().substring(0,60),href:a.href.substring(0,100)}})}});document.querySelectorAll('iframe').forEach(f=>r.iframes.push(f.src));r.structure.tables=document.querySelectorAll('table').length;r.structure.title=document.title;return JSON.stringify(r,null,2); }})()")
```

### Step 2: Create extractor.py using shared utilities
Create `output/domains/{domain}/extractor.py`:

```python
#!/usr/bin/env python3
"""Extractor for {url}"""
import sys
from pathlib import Path

# Import shared utilities - resolve to absolute path
SCRIPT_DIR = Path(__file__).resolve().parent
UTILS_DIR = SCRIPT_DIR.parent.parent  # output/
sys.path.insert(0, str(UTILS_DIR))
from extractor_utils import (
    log, parse_date, classify_document, create_date_filter, 
    save_results, JS_EXTRACT_MEETINGS, JS_FALLBACK_EXTRACT
)
from playwright.sync_api import sync_playwright

URL = "{url}"
OUTPUT = SCRIPT_DIR / "output.json"
date_filter = create_date_filter({start_str}, {end_str})


def extract():
    items, seen = [], set()
    log(f"Starting extraction from {{URL}}")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        page = browser.new_page()
        log("Browser launched, navigating...")
        
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)
            log(f"Page loaded: {{page.title()}}")
            
            # Scroll to load dynamic content
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(1000)
            log("Scrolling complete")
            
            # Get page info
            info = page.evaluate("""() => ({{
                url: location.href,
                links: document.querySelectorAll('a[href]').length,
                tables: document.querySelectorAll('table').length,
                iframes: Array.from(document.querySelectorAll('iframe')).map(f=>f.src)
            }})""")
            log(f"Page: {{info.get('links',0)}} links, {{info.get('tables',0)}} tables, iframes: {{info.get('iframes',[])}}")
            
            # Extract with standard JS
            data = page.evaluate(JS_EXTRACT_MEETINGS)
            log(f"Found {{len(data)}} raw items")
            
            # Fallback if empty
            if not data:
                log("Trying fallback extraction...")
                data = page.evaluate(JS_FALLBACK_EXTRACT)
                log(f"Fallback found {{len(data)}} items")
            
            # Process results
            for m in data:
                href = m.get("href", "")
                if not href or href in seen:
                    continue
                seen.add(href)
                
                ctx = m.get("ctx", "")
                date = parse_date(ctx) or parse_date(href)
                if not date_filter(date):
                    continue
                
                title = m.get("text", "") or ctx[:60]
                items.append({{
                    "source_url": URL,
                    "meeting_date": date,
                    "meeting_title": title,
                    "meeting_type": classify_document(m.get("text", ""), href),
                    "document_url": href
                }})
            
            log(f"After filtering: {{len(items)}} items")
            
        except Exception as e:
            log(f"ERROR: {{e}}")
            raise
        finally:
            browser.close()
    
    save_results(items, OUTPUT)


if __name__ == "__main__":
    extract()
```

### Step 3: Run Extractor
```
shell_execute(command="python output/domains/{domain}/extractor.py")
```

### Step 4: Validate & Fix if Needed
```
file_read(file_path="output/domains/{domain}/output.json")
```

**IF EXTRACTION FAILS or returns 0 items:**
1. Read the [LOG] output carefully
2. Check for iframes that might contain the actual content
3. Update the extractor with custom JavaScript selectors
4. You CAN edit the extractor.py to fix issues - use file_write to update

### Step 5: Complete
```
finish_task(status="complete", reason="Extracted N items", domain_folder="{domain}")
```

## SELF-FIX CAPABILITY
You have full ability to read, update, and re-run the extractor if:
- It returns 0 items
- It crashes or times out
- Dates are not being parsed correctly

Read the logs, identify the problem, fix the code, and re-run.

## RULES
- Domain folder: {domain}
- Uses shared `extractor_utils.py` for common functions
- Browser args: `--no-sandbox`, `--disable-dev-shm-usage`
- Wait: `domcontentloaded` (not `networkidle` to avoid timeout)

Start with browser_navigate.'''
    
    def _log_response(self, response, iteration: int):
        """Log agent response for debugging."""
        print(f"\n{'='*60}")
        print(f"🤖 Agent Iteration {iteration}")
        print(f"{'='*60}")
        
        if hasattr(response, "tool_calls") and response.tool_calls:
            print(f"Tool Calls: {len(response.tool_calls)}")
            for tc in response.tool_calls:
                tool_name = tc.get('name', 'unknown')
                tool_args = tc.get('args', {})
                print(f"\n  📤 {tool_name}")
                # Show args (truncated for readability)
                for key, value in tool_args.items():
                    val_str = str(value)
                    if len(val_str) > 100:
                        val_str = val_str[:100] + "..."
                    print(f"     └─ {key}: {val_str}")
        elif hasattr(response, "content") and response.content:
            content = response.content[:300]
            print(f"Response: {content}...")
    
    def _log_tool_result(self, tool_name: str, result: any):
        """Log tool execution result."""
        result_str = str(result)
        if len(result_str) > 500:
            result_str = result_str[:500] + "..."
        print(f"\n  📥 {tool_name} result:")
        print(f"     {result_str}")
    
    def run(self, url: str, thread_id: str = None, start_date: str = None, end_date: str = None) -> ExtractionResult:
        """
        Run the agent to extract data from a URL.
        
        Args:
            url: Target URL to scrape
            thread_id: Optional thread ID for conversation persistence
            start_date: Optional start date filter (YYYY-MM-DD)
            end_date: Optional end date filter (YYYY-MM-DD)
            
        Returns:
            ExtractionResult with extracted data
        """
        import os
        import json
        from src.utils.helpers import get_domain_folder_name
        
        # Create initial state with date filters
        state = create_initial_state(url, start_date=start_date, end_date=end_date)
        domain_folder = state["domain_folder"]
        
        if self.verbose:
            print(f"\n🚀 Starting extraction for: {url}")
            print(f"   Domain folder: {domain_folder}")
            if start_date or end_date:
                print(f"   Date range: {start_date or 'no limit'} to {end_date or 'no limit'}")
        
        # Run the graph
        config = {"configurable": {"thread_id": thread_id or state["session_id"]}}
        
        try:
            final_state = self.app.invoke(state, config)
            
            # Check for output files to determine success
            output_path = f"output/domains/{domain_folder}/output.json"
            extractor_path = f"output/domains/{domain_folder}/extractor.py"
            
            items = []
            success = False
            
            if os.path.exists(output_path):
                try:
                    with open(output_path, 'r') as f:
                        items = json.load(f)
                    success = isinstance(items, list) and len(items) > 0
                except Exception as e:
                    pass
            
            # Build result
            return ExtractionResult(
                success=success,
                items=items,
                errors=final_state.get("errors", []),
                source_url=url,
                domain_folder=domain_folder,
                total_found=len(items),
                total_extracted=len(items),
            )
            
        except Exception as e:
            if self.verbose:
                print(f"❌ Agent error: {e}")
            
            return ExtractionResult(
                success=False,
                items=[],
                errors=[str(e)],
                source_url=url,
                domain_folder=state["domain_folder"],
            )
    
    def run_interactive(self):
        """Run the agent in interactive CLI mode."""
        print("\n" + "="*60)
        print("🤖 Government Meeting Scraper Agent")
        print("="*60)
        print("Commands: 'exit' to quit, 'reset' to clear state")
        print("Enter a URL to start extraction\n")
        
        while True:
            try:
                user_input = input("> ").strip()
                
                if user_input.lower() == "exit":
                    print("Goodbye!")
                    break
                
                if user_input.lower() == "reset":
                    print("State cleared.")
                    continue
                
                if user_input.startswith("http"):
                    result = self.run(user_input)
                    print(f"\n📊 Result: {result.total_extracted} items extracted")
                    if result.errors:
                        print(f"⚠️  Errors: {result.errors[:3]}")
                else:
                    print("Please enter a valid URL starting with http:// or https://")
                    
            except KeyboardInterrupt:
                print("\nInterrupted. Type 'exit' to quit.")
            except Exception as e:
                print(f"Error: {e}")


def create_agent(
    model: str = None,
    max_iterations: int = None,
    verbose: bool = True,
) -> GovMeetingAgent:
    """
    Create a new agent instance.
    
    Args:
        model: LLM model name
        max_iterations: Maximum iterations
        verbose: Enable verbose output
        
    Returns:
        Configured GovMeetingAgent instance
    """
    return GovMeetingAgent(
        model=model,
        max_iterations=max_iterations,
        verbose=verbose,
    )


# === CLI Entry Point ===

def main():
    """CLI entry point for the agent."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Government Meeting Scraper Agent")
    parser.add_argument("url", nargs="?", help="URL to scrape")
    parser.add_argument("--model", "-m", help="LLM model to use")
    parser.add_argument("--max-iterations", "-i", type=int, default=50)
    parser.add_argument("--quiet", "-q", action="store_true", help="Disable verbose output")
    parser.add_argument("--interactive", action="store_true", help="Run in interactive mode")
    parser.add_argument("--start-date", "-s", help="Start date filter (YYYY-MM-DD)")
    parser.add_argument("--end-date", "-e", help="End date filter (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    agent = create_agent(
        model=args.model,
        max_iterations=args.max_iterations,
        verbose=not args.quiet,
    )
    
    if args.interactive or not args.url:
        agent.run_interactive()
    else:
        result = agent.run(
            args.url,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        print(f"\n{'='*60}")
        print(f"Extraction Complete")
        print(f"{'='*60}")
        print(f"Success: {result.success}")
        print(f"Items: {result.total_extracted}")
        if result.errors:
            print(f"Errors: {result.errors}")


if __name__ == "__main__":
    main()
