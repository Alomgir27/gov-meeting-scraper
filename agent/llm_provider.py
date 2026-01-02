
import os
import json
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
import time

load_dotenv()

# Anthropic Classes
class AnthropicToolCall:
    def __init__(self, tool_id: str, name: str, arguments: str):
        self.id = tool_id
        self.type = "function"
        self.function = AnthropicFunction(name, arguments)

class AnthropicFunction:
    def __init__(self, name: str, arguments: str):
        self.name = name
        self.arguments = arguments

class AnthropicMessage:
    def __init__(self, content: Optional[str], tool_calls: Optional[List[AnthropicToolCall]] = None):
        self.content = content
        self.tool_calls = tool_calls
        self.role = "assistant"

class AnthropicChoice:
    def __init__(self, message: AnthropicMessage):
        self.message = message
        self.finish_reason = "stop"

class AnthropicResponse:
    def __init__(self, choices: List[AnthropicChoice], model: str, usage: Dict):
        self.choices = choices
        self.model = model
        self.usage = type('Usage', (), usage)()

class AnthropicClientWrapper:
    """Wrapper to make Anthropic API compatible with OpenAI interface."""
    
    def __init__(self, model_name: str = "claude-sonnet-4-20250514"):
        from anthropic import Anthropic
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not found in environment")
        self.client = Anthropic(api_key=api_key)
        self.model_name = model_name
        self.chat = self
        self.completions = self
    
    def create(self, model: Optional[str] = None, messages: List[Dict[str, Any]] = None, 
               tools: Optional[List[Dict[str, Any]]] = None, tool_choice: str = "auto", **kwargs) -> AnthropicResponse:
        target_model = model or self.model_name
        
        # Convert messages to Anthropic format
        anthropic_messages = []
        system_message = None
        
        for msg in messages:
            def get_attr(m, attr, default=None):
                if isinstance(m, dict):
                    return m.get(attr, default)
                return getattr(m, attr, default)
            
            role = get_attr(msg, "role")
            content = get_attr(msg, "content")
            tool_calls = get_attr(msg, "tool_calls")
            tc_id = get_attr(msg, "tool_call_id")
            
            if role == "system":
                system_message = content
            elif role == "user":
                anthropic_messages.append({"role": "user", "content": content})
            elif role == "assistant":
                if tool_calls:
                    # Assistant with tool calls
                    content_blocks = []
                    if content:
                        content_blocks.append({"type": "text", "text": content})
                    for tc in tool_calls:
                        tc_name = tc["function"]["name"] if isinstance(tc, dict) else tc.function.name
                        tc_args = tc["function"]["arguments"] if isinstance(tc, dict) else tc.function.arguments
                        tc_id_val = tc["id"] if isinstance(tc, dict) else tc.id
                        content_blocks.append({
                            "type": "tool_use",
                            "id": tc_id_val,
                            "name": tc_name,
                            "input": json.loads(tc_args) if isinstance(tc_args, str) else tc_args
                        })
                    anthropic_messages.append({"role": "assistant", "content": content_blocks})
                else:
                    anthropic_messages.append({"role": "assistant", "content": content or ""})
            elif role == "tool":
                # Tool result
                anthropic_messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": tc_id,
                        "content": content
                    }]
                })
        
        # Convert tools to Anthropic format
        anthropic_tools = []
        if tools:
            for tool in tools:
                if tool["type"] == "function":
                    func = tool["function"]
                    anthropic_tools.append({
                        "name": func["name"],
                        "description": func.get("description", ""),
                        "input_schema": func.get("parameters", {})
                    })
        
        # Call Anthropic API
        response = self.client.messages.create(
            model=target_model,
            max_tokens=4096,
            system=system_message or "",
            messages=anthropic_messages,
            tools=anthropic_tools if anthropic_tools else None
        )
        
        # Convert response to OpenAI format
        content = ""
        tool_calls = []
        
        for block in response.content:
            if block.type == "text":
                content += block.text
            elif block.type == "tool_use":
                tool_calls.append(AnthropicToolCall(
                    block.id,
                    block.name,
                    json.dumps(block.input) if isinstance(block.input, dict) else block.input
                ))
        
        message = AnthropicMessage(content or None, tool_calls if tool_calls else None)
        choice = AnthropicChoice(message)
        
        usage = {
            "prompt_tokens": response.usage.input_tokens,
            "completion_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.input_tokens + response.usage.output_tokens
        }
        
        return AnthropicResponse([choice], response.model, usage)


def get_anthropic_client(model_name: str = "claude-sonnet-4-20250514"):
    """Get Anthropic client configured for function calling."""
    return AnthropicClientWrapper(model_name)


def get_openai_client(model_name: str = "gpt-4o"):
    """Get OpenAI client."""
    from openai import OpenAI
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found in environment")
    return OpenAI(api_key=api_key)


def get_gemini_client(model_name: str = "gemini-3-flash-preview"):
    """Get Gemini client (legacy support)."""
    import google.generativeai as genai
    
    # Gemini classes (keeping existing implementation)
    class GeminiToolCall:
        def __init__(self, tool_id: str, name: str, arguments: str):
            self.id = tool_id
            self.type = "function"
            self.function = type('Function', (), {'name': name, 'arguments': arguments})()
    
    class GeminiMessage:
        def __init__(self, content: Optional[str], tool_calls: Optional[List] = None):
            self.content = content
            self.tool_calls = tool_calls
            self.role = "assistant"
    
    class GeminiChoice:
        def __init__(self, message):
            self.message = message
            self.finish_reason = "stop"
    
    class GeminiResponse:
        def __init__(self, choices: List):
            self.choices = choices
    
    class GeminiClientWrapper:
        def __init__(self, model_name: str):
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found in environment")
            genai.configure(api_key=api_key)
            self.model_name = model_name
            self.chat = self
            self.completions = self
        
        def create(self, model: Optional[str] = None, messages: List[Dict[str, Any]] = None, 
                   tools: Optional[List[Dict[str, Any]]] = None, tool_choice: str = "auto", **kwargs):
            # Existing Gemini implementation...
            target_model = model or self.model_name
            system_instruction = None
            gemini_history = []
            
            for msg in messages:
                def get_attr(m, attr, default=None):
                    if isinstance(m, dict):
                        return m.get(attr, default)
                    return getattr(m, attr, default)
                
                role = get_attr(msg, "role")
                content = get_attr(msg, "content")
                tool_calls = get_attr(msg, "tool_calls")
                tc_id = get_attr(msg, "tool_call_id")
                
                if role == "system":
                    system_instruction = content
                elif role == "user":
                    gemini_history.append({"role": "user", "parts": [content]})
                elif role == "assistant":
                    parts = []
                    if content:
                        parts.append(content)
                    if tool_calls:
                        for tc in tool_calls:
                            tc_name = tc["function"]["name"] if isinstance(tc, dict) else tc.function.name
                            tc_args = tc["function"]["arguments"] if isinstance(tc, dict) else tc.function.arguments
                            parts.append({
                                "function_call": {
                                    "name": tc_name,
                                    "args": json.loads(tc_args)
                                }
                            })
                    gemini_history.append({"role": "model", "parts": parts})
                elif role == "tool":
                    func_name = "unknown_function"
                    for m in reversed(messages[:messages.index(msg)]):
                        m_role = get_attr(m, "role")
                        m_tool_calls = get_attr(m, "tool_calls")
                        if m_role == "assistant" and m_tool_calls:
                            for tc in m_tool_calls:
                                curr_tc_id = get_attr(tc, "id")
                                if curr_tc_id == tc_id:
                                    func_name = tc["function"]["name"] if isinstance(tc, dict) else tc.function.name
                                    break
                            if func_name != "unknown_function":
                                break
                    
                    gemini_history.append({
                        "role": "function",
                        "parts": [{
                            "function_response": {
                                "name": func_name,
                                "response": {"result": content}
                            }
                        }]
                    })
            
            gemini_tools = []
            if tools:
                decls = []
                for t in tools:
                    f = t["function"]
                    decls.append(genai.types.FunctionDeclaration(
                        name=f["name"],
                        description=f["description"],
                        parameters=f["parameters"]
                    ))
                gemini_tools = [genai.types.Tool(function_declarations=decls)]
            
            model_obj = genai.GenerativeModel(
                model_name=target_model,
                system_instruction=system_instruction,
                tools=gemini_tools
            )
            
            chat_session = model_obj.start_chat(history=gemini_history[:-1] if gemini_history and gemini_history[-1]["role"] == "user" else gemini_history)
            last_msg = gemini_history[-1]["parts"][0] if gemini_history and gemini_history[-1]["role"] == "user" else "Please continue"
            
            response = chat_session.send_message(last_msg)
            
            tool_calls = []
            content = None
            
            for part in response.parts:
                if part.text:
                    content = (content or "") + part.text
                if part.function_call:
                    args_dict = {k: v for k, v in part.function_call.args.items()}
                    tc_id = f"call_{int(time.time())}_{len(tool_calls)}"
                    tool_calls.append(GeminiToolCall(tc_id, part.function_call.name, json.dumps(args_dict)))
            
            msg = GeminiMessage(content, tool_calls if tool_calls else None)
            return GeminiResponse([GeminiChoice(msg)])
    
    return GeminiClientWrapper(model_name)


def get_llm_client():
    """Get the appropriate LLM client based on LLM_PROVIDER environment variable."""
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    
    if provider == "anthropic":
        return get_anthropic_client()
    elif provider == "openai":
        return get_openai_client()
    elif provider == "gemini":
        return get_gemini_client()
    else:
        # Default to anthropic
        return get_anthropic_client()
