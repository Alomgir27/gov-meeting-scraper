"""
File Agent System - LLM-powered file operations using OpenAI function calling.
"""
import os
import json
from typing import List, Dict, Any
from dotenv import load_dotenv
from .llm_provider import get_gemini_client
from .tools import FileTools
import time
load_dotenv()


class FileAgent:
    """Agent that uses LLM with function calling to perform file operations."""
    
    def __init__(self, model: str = None):
        provider = os.getenv("LLM_PROVIDER", "anthropic")
        if model is None:
            if provider.lower() == "openai":
                model = "gpt-4o"
            elif provider.lower() == "anthropic":
                model = "claude-sonnet-4-20250514"
            else:
                model = "gemini-3-flash-preview"
        
        # Import provider functions
        from .llm_provider import get_anthropic_client, get_openai_client
        
        if provider.lower() == "anthropic":
            self.client = get_anthropic_client(model_name=model)
        elif provider.lower() == "openai":
            self.client = get_openai_client(model_name=model)
        else:
            from .llm_provider import get_gemini_client
            self.client = get_gemini_client(model_name=model)
        self.model = model
        self.tools = FileTools.get_tool_definitions()
        self.full_html_cache = {}  # Store full HTML to avoid truncation
        self.messages = [{
            "role": "system",
            "content": """You are an autonomous agent designed for precision government meeting data extraction.

### CRITICAL: BE EFFICIENT - NO REDUNDANT TOOL CALLS
**Before calling a tool, check if you already have the data:**
- If browser_navigate returned HTML content → you have the HTML, don't call step1_scrape
- If you have selectors from one analysis → don't re-analyze the same page
- Choose ONE tool per data type, not multiple tools that return the same thing

### TOOL SELECTION GUIDE
- **browser_navigate**: Returns HTML + screenshot (use for basic extraction)
- **step1_scrape**: Returns HTML + tree structure (use if you need embeddings/RAG)
- **collect_selectors**: Analyzes page structure using LLM (use if you need intelligent selector discovery)
- **step5_execute_extraction**: Executes pre-generated extraction code

**NEVER call multiple tools that return the same data.**

### MANDATORY REPORTING FORMAT
For every sub-task:
1. **Set Goal**: State the objective
2. **Action**: Describe the tool and why (mention if using cached data)
3. **Analysis/Outcome**: Analyze the result
4. **Tick Done**: Mark complete: [x] (Goal Name) - DONE

### CORE WORKFLOW
1. **Analyze**: Use browser_navigate (gets HTML + screenshot)
2. **Map**: Identify selectors from HTML
3. **Extract**: Generate extraction code, execute it
4. **Verify**: Confirm data matches source

**IMPORTANT**: 
- Work incrementally, verify small steps
- If a tool returns data, USE IT, don't fetch it again
- Use `plan_next_steps` to keep roadmap visible"""
        }]
    
    def execute(self, instruction: str, high_priority: bool = False) -> str:
        """Execute instruction and return result.
        
        Args:
            instruction: The user's instruction/prompt
            high_priority: If True, marks the prompt as high priority (for command-line args)
        """
        print(f"\n💭 Processing instruction: {instruction}")
        
        iteration = 0
        user_message_added = False
        
        while True:
            iteration += 1
            if iteration > 1:
                print(f"\n🔄 Iteration {iteration}: LLM processing...")
            else:
                print(f"🤖 LLM analyzing request...")
            
            messages_to_send = []
            messages_to_send.append(self.messages[0])
            
            if not user_message_added:
                if high_priority:
                    messages_to_send.append({
                        "role": "user",
                        "content": f"**HIGH PRIORITY - CURRENT USER REQUEST:**\n{instruction}\n\n**IMPORTANT:** This is the primary task. Focus on completing this request above all else. Do not deviate from this goal."
                    })
                else:
                    messages_to_send.append({
                        "role": "user",
                        "content": instruction
                    })
                user_message_added = True
            
            messages_to_send.extend(self.messages[1:])
            
            if iteration > 1:
                if high_priority:
                    messages_to_send.append({
                        "role": "user",
                        "content": f"**REMINDER - CONTINUE WORKING ON:** {instruction}\n\nKeep progressing toward completing this original request."
                    })
                else:
                    messages_to_send.append({
                        "role": "user",
                        "content": f"Continue working on: {instruction}"
                    })
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages_to_send,
                tools=self.tools,
                tool_choice="auto"
            )
            
            message = response.choices[0].message
            if iteration == 1:
                self.messages.append({"role": "user", "content": instruction})
            self.messages.append(message)
            
            if not message.tool_calls:
                print(f"✅ LLM completed processing")
                return message.content or "No response"
                      
            
            print(f"📞 LLM requested {len(message.tool_calls)} tool call(s)")
            
            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                try:
                    arguments = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError as e:
                    print(f"   ⚠️  JSON decode error in tool arguments: {str(e)}")
                    print(f"   🔧 Attempting to fix JSON...")
                    try:
                        args_str = tool_call.function.arguments
                        if "tree" in args_str and len(args_str) > 50000:
                            print(f"   ⚠️  Tree data too large in arguments, removing it")
                            import re
                            args_str = re.sub(r'"tree"\s*:\s*\[.*?\](?=\s*[,}])', '"tree": []', args_str, flags=re.DOTALL)
                        arguments = json.loads(args_str)
                    except Exception as e2:
                        print(f"   ❌ Could not fix JSON: {str(e2)}")
                        print(f"   📝 Arguments length: {len(tool_call.function.arguments)}")
                        self.messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps({
                                "success": False,
                                "error": f"Invalid JSON in tool arguments: {str(e)}. Tree data is too large to pass directly. Use step1 result's 'data' field reference instead."
                            })
                        })
                        continue
                
                if tool_name == "step4_analyze_extraction_plan" and "tree" in arguments:
                    tree_data = arguments.get("tree")
                    if isinstance(tree_data, list) and len(tree_data) > 0:
                        tree_str = json.dumps(tree_data)
                        if len(tree_str) > 50000:
                            print(f"   ⚠️  Tree data too large ({len(tree_str)} chars), using reference instead")
                            arguments["tree"] = None
                            arguments["tree_reference"] = "Use tree from step1 result data field"
                
                # Auto-inject full HTML for debug_page_structure and exec_python_code BEFORE execution
                if tool_name in ["debug_page_structure", "exec_python_code"]:
                    # Always inject cached HTML if we have it (prioritize cached over truncated)
                    if hasattr(self, 'current_url_data') and self.current_url_data.get('url'):
                        cached_url = self.current_url_data['url']
                        if cached_url in self.full_html_cache:
                            arguments["html_content"] = self.full_html_cache[cached_url]
                            print(f"   🔄 Injecting full cached HTML ({len(arguments['html_content'])} chars)")
                        else:
                            print(f"   ⚠️  Warning: No cached HTML found for {cached_url[:50]}")
                    elif "html_content" in arguments and len(arguments.get("html_content", "")) < 100000:
                        print(f"   ⚠️  Warning: HTML may be truncated ({len(arguments.get('html_content', ''))} chars)")
                    
                    # Always inject URL from current URL data
                    if "url" not in arguments and hasattr(self, 'current_url_data'):
                        arguments["url"] = self.current_url_data.get("url", "")
                        print(f"   🌐 Injecting URL: {arguments['url'][:60]}")
                    
                    # Auto-inject start_date and end_date if not provided
                    if "start_date" not in arguments and hasattr(self, 'current_url_data'):
                        arguments["start_date"] = self.current_url_data.get("start_date", "2020-01-01")
                        arguments["end_date"] = self.current_url_data.get("end_date", "2030-12-31")
                        print(f"   📅 Injecting date range: {arguments['start_date']} to {arguments['end_date']}")
                
                result = FileTools.execute_tool(tool_name, arguments)
                
                # Check for exit action
                if result.get("action") == "exit":
                    print(f"   🛑 Exit action detected: {result.get('reason')}")
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })
                    return f"Agent exited: {result.get('reason')}"
                
                # Store full HTML from browser_navigate AFTER execution
                if tool_name == "browser_navigate" and result.get("success") and "content" in result:
                    url = arguments.get("url", "")
                    self.full_html_cache[url] = result["content"]
                    print(f"   💾 Cached full HTML ({len(result['content'])} chars) for: {url[:50]}...")
                
                # Store URL data (including date range) for later use
                if tool_name == "mongodb_get_pending_url" and result.get("success") and result.get("url"):
                    self.current_url_data = {
                        "url": result.get("url"),
                        "url_id": result.get("url_id"),
                        "start_date": result.get("start_date", "2020-01-01"),
                        "end_date": result.get("end_date", "2030-12-31")
                    }
                    print(f"   💾 Stored URL data with date range: {self.current_url_data['start_date']} to {self.current_url_data['end_date']}")
                
                if result.get("success"):
                    print(f"   ✅ Tool '{tool_name}' completed successfully")
                else:
                    print(f"   ❌ Tool '{tool_name}' failed: {result.get('error', 'Unknown error')}")
                
                result_for_history = self._truncate_for_history(result, tool_name)
                
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result_for_history)
                })
    
    def _truncate_for_history(self, result: Dict[str, Any], tool_name: str) -> Dict[str, Any]:
        """Truncate large content in tool results for conversation history."""
        if not isinstance(result, dict):
            return result
        
        truncated = result.copy()
        max_size = 2000
        
        if tool_name == "step1_scrape":
            if "html_file" in truncated:
                truncated["html_file"] = str(truncated["html_file"])
            if "html_size" in truncated:
                truncated["html_size_info"] = f"HTML size: {truncated['html_size']} chars (stored in file)"
                del truncated["html_size"]
            if "data" in truncated:
                tree_data = truncated["data"]
                if isinstance(tree_data, list):
                    tree_str = json.dumps(tree_data)
                    if len(tree_str) > 10000:
                        truncated["data"] = f"[Tree structure: {len(tree_data)} nodes - too large, use result.get('data') in next step]"
                        truncated["tree_available"] = True
                        truncated["tree_nodes"] = len(tree_data)
                        truncated["next_step_hint"] = "Tree data is too large to pass directly. In step4, the system will use the tree from step1 result automatically."
                    else:
                        truncated["tree_available"] = True
                        truncated["tree_nodes"] = len(tree_data) if isinstance(tree_data, list) else 0
                        truncated["next_step_hint"] = "Tree data available in 'data' field"
        
        if tool_name == "step2_chunk_store":
            if "html_size" in truncated:
                truncated["html_size_info"] = f"HTML size: {truncated['html_size']} chars"
            if "text_size" in truncated:
                truncated["text_size_info"] = f"Text size: {truncated['text_size']} chars"
        
        if tool_name == "step3_query":
            if "answer" in truncated and isinstance(truncated["answer"], str):
                if len(truncated["answer"]) > max_size:
                    truncated["answer"] = truncated["answer"][:max_size] + f"\n... [truncated {len(result.get('answer', '')) - max_size} chars]"
            if "sources" in truncated and isinstance(truncated["sources"], list):
                if len(truncated["sources"]) > 10:
                    truncated["sources"] = truncated["sources"][:10]
                    truncated["sources_truncated"] = True
        
        if tool_name == "step4_analyze_extraction_plan":
            if "plan" in truncated and isinstance(truncated["plan"], dict):
                plan_obj = truncated["plan"]
                fields = plan_obj.get("extraction_recipe", {}).get("fields", {})
                truncated["plan_available"] = True
                truncated["plan_summary"] = {
                    "status": plan_obj.get("status"),
                    "confidence": plan_obj.get("confidence"),
                    "fields_count": len(fields) if isinstance(fields, dict) else 0,
                    "container_selector": plan_obj.get("extraction_recipe", {}).get("container_selector", "")[:100]
                }
                truncated["next_step"] = "Call step5_execute_extraction with url and this plan object"
        
        if tool_name == "step5_execute_extraction":
            if "results" in truncated and isinstance(truncated["results"], list):
                if len(truncated["results"]) > 20:
                    truncated["results"] = truncated["results"][:20]
                    truncated["results_truncated"] = True
                    truncated["total_results"] = len(result.get("results", []))
        
        if "content" in truncated and isinstance(truncated["content"], str):
            if len(truncated["content"]) > max_size:
                truncated["content_truncated_for_history"] = True
                truncated["content_length"] = len(result.get('content', ''))
                truncated["content"] = truncated["content"][:max_size] + f"\n... [truncated {len(result.get('content', '')) - max_size} chars]\n\n⚠️ IMPORTANT: Don't use this truncated HTML! When calling exec_python_code, you must pass the FULL HTML from the 'content' field of THIS tool result, not from conversation history."
        
        if "html" in truncated and isinstance(truncated["html"], str):
            html_len = len(truncated["html"])
            if html_len > max_size:
                truncated["html"] = f"[HTML content: {html_len} chars - stored in file, not included in history]"
                truncated["html_length"] = html_len
        
        if "tree" in truncated and isinstance(truncated["tree"], list):
            tree_str = json.dumps(truncated["tree"])
            if len(tree_str) > max_size:
                truncated["tree"] = f"[Tree structure: {len(truncated['tree'])} nodes - too large for history]"
                truncated["tree_nodes_count"] = len(result.get("tree", []))
        
        return truncated
    
    def reset(self):
        """Reset conversation history."""
        self.messages = [{
            "role": "system",
            "content": """You are an autonomous agent with access to file operations and advanced web scraping tools.

**Your Goal:** Successfully extract meeting data from government websites using a Browser-First approach.

**MANDATORY WORKFLOW:**
1. **GET CONTEXT & PLAN**: 
   - ALWAYS start by using `browser_navigate` or `collect_selectors` to see the site structure with CSS and media loaded.
   - **REQUIRED**: Before any major action, state your **GOAL** and a **STEP-BY-STEP PLAN**.
   - Use `plan_next_steps` to formalize your strategy.
2. **BROWSER-FIRST ANALYSIS**: 
   - Use `collect_selectors` to identify the site's structure, containers, and navigation requirements.
   - This tool uses a full browser with CSS loaded to provide the best context.
3. **STEP-BY-STEP EXECUTION**:
   - STEP 1 (Analysis): Use `collect_selectors`. State your goal and plan first.
   - STEP 2 (Scraping): Use `scrape_meetings` (or `step5_execute_extraction` if using generated code).
4. **FALLBACK STRATEGY**: 
   - If browser-based methods fail (bot detection, JS issues), pivot to `step1_scrape` for raw HTML analysis or manual selector discovery.
5. **DETERMINISM**: Work step by step. Check for input files in `agent/input/input_tasks.json` first.

Always follow the loop: Analyze (Goal/Plan) -> Context (Browser) -> Extract -> Verify."""
        }]


def main():
    """Interactive CLI for file agent."""
    agent = FileAgent()
    
    print("File Agent System - Type 'exit' to quit, 'reset' to clear history")
    print("=" * 60)
    
    while True:
        try:
            instruction = input("\n> ")
            
            if instruction.lower() == "exit":
                break
            if instruction.lower() == "reset":
                agent.reset()
                print("Conversation history cleared.")
                continue
            
            result = agent.execute(instruction)
            print(f"\n{result}")
            
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()

