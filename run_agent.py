#!/usr/bin/env python3
"""
Agent Runner - Send prompts to the agent system
"""
import sys
from agent.file_agent import FileAgent

from agent.config import INPUT_FILE_PATH, AUTO_READ_INPUT, SKIP_INPUT_KEYWORDS, INITIAL_PROMPT_TEMPLATE


def main():
    agent = FileAgent()
    
    print("\nAgent System - Type 'exit' to quit, 'reset' to clear history")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        prompt = " ".join(sys.argv[1:])
        print(f"\nProcessing: {prompt}")
        
        skip_initial = any(keyword in prompt.lower() for keyword in SKIP_INPUT_KEYWORDS + ["--no-input"])
        
        if "--no-input" in prompt:
            prompt = prompt.replace("--no-input", "").strip()
            skip_initial = True
        
        if INPUT_FILE_PATH.exists() and AUTO_READ_INPUT and not skip_initial:
            initial_prompt = INITIAL_PROMPT_TEMPLATE.format(
                input_file=INPUT_FILE_PATH,
                user_prompt=prompt
            )
            print("📖 Reading input_tasks.json...")
            result = agent.execute(initial_prompt, high_priority=True)
        else:
            result = agent.execute(prompt, high_priority=True)
        
        print(f"\n{result}")
        print("\nContinuing in interactive mode...")
    else:
        if INPUT_FILE_PATH.exists() and AUTO_READ_INPUT:
            print(f"\n📖 Auto-reading {INPUT_FILE_PATH.name}...")
            initial_prompt = f"Read the file {INPUT_FILE_PATH} to get the URL and task details."
            result = agent.execute(initial_prompt, high_priority=False)
            print(f"\n{result}")
            print("\n✅ Ready! You can now enter commands.")
    
    while True:
        try:
            prompt = input("\n> ")
            
            if prompt.lower() == "exit":
                break
            if prompt.lower() == "reset":
                agent.reset()
                if INPUT_FILE_PATH.exists() and AUTO_READ_INPUT:
                    agent.execute(f"Read the file {INPUT_FILE_PATH}")
                print("Conversation history cleared.")
                continue
            if not prompt.strip():
                continue
            
            skip_initial = any(keyword in prompt.lower() for keyword in SKIP_INPUT_KEYWORDS + ["--no-input"])
            
            if "--no-input" in prompt:
                prompt = prompt.replace("--no-input", "").strip()
                skip_initial = True
            
            if INPUT_FILE_PATH.exists() and AUTO_READ_INPUT and not skip_initial:
                initial_prompt = INITIAL_PROMPT_TEMPLATE.format(
                    input_file=INPUT_FILE_PATH,
                    user_prompt=prompt
                )
                result = agent.execute(initial_prompt)
            else:
                result = agent.execute(prompt)
            
            print(f"\n{result}")
            
        except KeyboardInterrupt:
            print("\nExiting...")
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()

