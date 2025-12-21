"""
File Agent System - LLM-powered file operations using OpenAI function calling.
"""
import os
import json
from typing import List, Dict, Any
from openai import OpenAI
from dotenv import load_dotenv
from .tools import FileTools
import time
load_dotenv()


class FileAgent:
    """Agent that uses LLM with function calling to perform file operations."""
    
    def __init__(self, model: str = "gpt-4o"):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
        
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.tools = FileTools.get_tool_definitions()
        self.messages = [{
            "role": "system",
            "content": """You are a helpful assistant with access to file operations and web scraping tools.

**File Operations:**
- Use search_files to find files when path is unknown
- Use check_compiler_error before running Python files
- Use wait when code execution takes time
- Use plan_next_steps to break down complex tasks

**Web Scraping Workflow (Step-by-Step):**
1. **step1_scrape**: Scrape HTML and tree structure from a URL
   - Use this first to collect raw data from a website
   - Automatically stores HTML and tree nodes in Qdrant database
   - Returns tree data structure
   
2. **step2_chunk_store**: Embed and store HTML in Qdrant (optional, step1 already stores data)
   - Use this if you need to store additional HTML content
   - Creates embedding of HTML text, stores in vector database
   
3. **step3_query**: Query stored data using RAG
   - Use this after step1_scrape to search and get answers
   - Returns AI-generated answers based on stored HTML content
   - Use questions like "show me the top data" or "what information is stored"

4. **step4_analyze_extraction_plan**: Analyze DOM structure and create extraction plan
   - Analyzes scraped tree structure to identify selectors for meeting data
   - Creates plan with navigation actions, field selectors (URL, title, date, category)
   - Shows detailed plan in logger with all selectors and action types
   - Returns extraction plan JSON with container_selector and fields configuration
   - SAVES plan as JSON file to output/{domain}_extraction_plan.json
   - CRITICAL: Pass tree from step1_scrape result (use result.get('data')) to avoid re-scraping
   - Use this to understand how to extract structured meeting data

5. **step5_execute_extraction**: Execute extraction using Step 4 plan
   - REQUIRED after step4_analyze_extraction_plan completes successfully
   - Copies template file, generates domain-specific extractor code
   - Executes extraction with self-healing (auto-fixes errors and retries)
   - Saves extracted meetings as JSON file
   - Returns extracted meeting data with results count

**Workflow Example:**
- User: "collect the dom store and show me the top few data after embedding"
  1. Call step1_scrape(url from input_tasks.json) - stores HTML and tree nodes in Qdrant
  2. Call step3_query(question="show me the top data from the stored content") - retrieves and shows data

- User: "analyze and create extraction plan for meeting data"
  1. Call step1_scrape(url) - get tree structure, returns result with 'data' field (tree data is large, don't pass it directly)
  2. Call step4_analyze_extraction_plan(url) - step4 will automatically use tree from step1 if available, or re-scrape if needed
  3. Call step5_execute_extraction(url, plan=step4_result.get('plan')) - executes extraction and saves results

**IMPORTANT: All data is stored in Qdrant database, no local files are created.**
**IMPORTANT: After step1 completes, ALWAYS call step3_query to show/retrieve the stored data.**
**IMPORTANT: Step 4 saves plan JSON to output/{domain}_extraction_plan.json automatically.**
**IMPORTANT: Tree data from step1 is too large to pass directly. Step4 will automatically use it from context or re-scrape if needed.**
**IMPORTANT: After step4 completes, ALWAYS call step5_execute_extraction to execute the extraction plan.**
**IMPORTANT: Step 5 requires the plan from step4 - pass plan.get('plan') or the full plan result.**

Always follow the step-by-step workflow: scrape → chunk/store → query → analyze → execute(if issuue debug and execute again)"""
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
                
                result = FileTools.execute_tool(tool_name, arguments)
                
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
                truncated["content"] = truncated["content"][:max_size] + f"\n... [truncated {len(result.get('content', '')) - max_size} chars]"
        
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
            "content": """You are a helpful assistant with access to file operations and web scraping tools.

**IMPORTANT: Always read input_tasks.json first**
- When user asks to scrape or collect data, FIRST read agent/input/input_tasks.json
- This file contains the URL and task details
- Use read_file tool to read it: read_file("agent/input/input_tasks.json")

**File Operations:**
- Use read_file to read any file (especially input_tasks.json)
- Use search_files to find files when path is unknown
- Use check_compiler_error before running Python files
- Use wait when code execution takes time
- Use plan_next_steps to break down complex tasks

**Web Scraping Workflow (Step-by-Step):**
1. **step1_scrape**: Scrape HTML and tree structure from a URL
   - Use this first to collect raw data from a website
   - Returns HTML content and tree structure
   
2. **step2_chunk_store**: Extract meetings, chunk data, generate embeddings, store in Qdrant
   - Use this after step1_scrape with the HTML content
   - Extracts meetings, creates embeddings, stores in vector database
   
3. **step3_query**: Query stored meeting data using RAG
   - Use this after step2_chunk_store to search and get answers
   - Returns AI-generated answers based on stored data

4. **step4_analyze_extraction_plan**: Analyze DOM and create extraction plan
   - Analyzes tree structure to create extraction plan with selectors
   - Returns plan JSON with container_selector and fields

5. **step5_execute_extraction**: Execute extraction using Step 4 plan
   - REQUIRED after step4 completes
   - Generates extractor code, executes with self-healing, saves results

**Workflow Example:**
- User: "collect the dom store and show me the top few data"
  1. Read input_tasks.json to get URL
  2. Call step1_scrape(url from input_tasks.json)
  3. Call step2_chunk_store(url, html from step1)
  4. Call step3_query to show top meetings

- User: "analyze and execute extraction"
  1. Call step1_scrape(url) - get tree
  2. Call step4_analyze_extraction_plan(url, tree) - create plan
  3. Call step5_execute_extraction(url, plan from step4) - execute and save results

Always follow the step-by-step workflow: read input → scrape → chunk/store → query → analyze → execute"""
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

