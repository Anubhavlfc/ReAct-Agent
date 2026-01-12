#!/usr/bin/env python3
"""
agent.py - Main ReAct loop implementation

This is the core of the ReAct agent. It implements the reasoning loop that:
1. Sends messages to the LLM
2. Parses the Thought/Action/Action Input response
3. Executes tools based on the Action
4. Appends observations back to the message history
5. Repeats until the LLM signals it's done (Action: final)

=====================================================================
                        THE REACT LOOP
=====================================================================

    ┌──────────────────────────────────────────────────────────────┐
    │                      User Question                           │
    └──────────────────────────┬───────────────────────────────────┘
                               │
                               ▼
    ┌──────────────────────────────────────────────────────────────┐
    │   Initialize messages = [system_prompt, user_question]       │
    └──────────────────────────┬───────────────────────────────────┘
                               │
              ┌────────────────▼─────────────────┐
              │                                   │
              ▼                                   │
    ┌─────────────────────┐                      │
    │   Call LLM with     │                      │
    │   messages list     │                      │
    └─────────┬───────────┘                      │
              │                                   │
              ▼                                   │
    ┌─────────────────────┐                      │
    │   Parse response:   │                      │
    │   - Thought         │                      │
    │   - Action          │                      │
    │   - Action Input    │                      │
    └─────────┬───────────┘                      │
              │                                   │
              ▼                                   │
    ┌─────────────────────┐      YES             │
    │  Action == "final"? ├──────────► STOP, return answer
    └─────────┬───────────┘                      │
              │ NO                               │
              ▼                                   │
    ┌─────────────────────┐                      │
    │   Execute tool      │                      │
    │   Get observation   │                      │
    └─────────┬───────────┘                      │
              │                                   │
              ▼                                   │
    ┌─────────────────────┐                      │
    │   Append to msgs:   │                      │
    │   - Assistant resp  │                      │
    │   - Observation     │──────────────────────┘
    └─────────────────────┘        (loop back)

=====================================================================
"""

import re
import sys
from typing import Tuple, Optional, List, Dict

# Import our modules
from openrouter import call_openrouter, format_message
from prompts import REACT_SYSTEM_PROMPT, format_observation, UNKNOWN_TOOL_ERROR, PARSE_ERROR_MESSAGE
from tools import call_tool, get_available_tools


# ==============================================================================
# CONFIGURATION
# ==============================================================================

# Maximum number of reasoning steps before we force stop
# This prevents infinite loops if the LLM never says "final"
MAX_ITERATIONS = 15

# Debug mode - set to True to see more details
DEBUG = True


# ==============================================================================
# RESPONSE PARSER
# ==============================================================================

def parse_react_response(response: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parse the LLM's response to extract Thought, Action, and Action Input.
    
    The expected format is:
        Thought: <reasoning>
        Action: <tool_name or "final">
        Action Input: <input>
    
    Args:
        response: The raw LLM response string
        
    Returns:
        Tuple of (thought, action, action_input)
        Any component may be None if not found
        
    Example:
        >>> response = "Thought: I need to check the weather.\\nAction: weather\\nAction Input: Boston, MA"
        >>> thought, action, action_input = parse_react_response(response)
        >>> print(action)
        "weather"
    """
    thought = None
    action = None
    action_input = None
    
    # Pattern to extract Thought (everything after "Thought:" until "Action:")
    thought_pattern = r'Thought:\s*(.*?)(?=\nAction:|\Z)'
    thought_match = re.search(thought_pattern, response, re.DOTALL | re.IGNORECASE)
    if thought_match:
        thought = thought_match.group(1).strip()
    
    # Pattern to extract Action (single word/phrase after "Action:")
    action_pattern = r'Action:\s*([^\n]+)'
    action_match = re.search(action_pattern, response, re.IGNORECASE)
    if action_match:
        action = action_match.group(1).strip().lower()
        # Remove any quotes or extra formatting
        action = action.strip('"\'')
    
    # Pattern to extract Action Input (everything after "Action Input:")
    action_input_pattern = r'Action Input:\s*(.*?)(?=\n(?:Thought:|Action:)|\Z)'
    action_input_match = re.search(action_input_pattern, response, re.DOTALL | re.IGNORECASE)
    if action_input_match:
        action_input = action_input_match.group(1).strip()
    
    return thought, action, action_input


def validate_parsed_response(thought: Optional[str], action: Optional[str], 
                             action_input: Optional[str]) -> Tuple[bool, str]:
    """
    Validate that the parsed response has all required components.
    
    Args:
        thought: The extracted thought
        action: The extracted action
        action_input: The extracted action input
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    missing = []
    
    if not thought:
        missing.append("Thought")
    if not action:
        missing.append("Action")
    if not action_input:
        missing.append("Action Input")
    
    if missing:
        return False, f"Missing required components: {', '.join(missing)}"
    
    return True, ""


# ==============================================================================
# MAIN REACT LOOP
# ==============================================================================

def run_react_agent(user_question: str, verbose: bool = True) -> str:
    """
    Run the ReAct agent loop for a given user question.
    
    This is the main entry point for the agent. It:
    1. Initializes the message history with system prompt and user question
    2. Loops: call LLM → parse → execute tool → append observation
    3. Stops when LLM returns Action: final
    
    Args:
        user_question: The user's question or task
        verbose: If True, print intermediate steps
        
    Returns:
        The final answer from the agent
        
    =====================================================================
                    THIS IS WHERE REACT HAPPENS
    =====================================================================
    """
    
    # ==========================================================================
    # STEP 1: Initialize the message history
    # ==========================================================================
    # The messages list grows with each interaction. This is how the LLM
    # "remembers" what tools it has called and what results it received.
    
    messages: List[Dict[str, str]] = []
    
    # Add the system prompt - this teaches the LLM how to behave
    messages.append(format_message("system", REACT_SYSTEM_PROMPT))
    
    # Add the user's question
    messages.append(format_message("user", user_question))
    
    if verbose:
        print("\n" + "=" * 70)
        print("🤖 REACT AGENT STARTED")
        print("=" * 70)
        print(f"📝 User Question: {user_question}")
        print(f"🔧 Available Tools: {', '.join(get_available_tools())}")
        print("=" * 70 + "\n")
    
    # ==========================================================================
    # STEP 2: The ReAct Loop
    # ==========================================================================
    # We loop until:
    # - The LLM returns Action: final (task complete)
    # - We hit MAX_ITERATIONS (safety limit)
    
    iteration = 0
    final_answer = None
    
    while iteration < MAX_ITERATIONS:
        iteration += 1
        
        if verbose:
            print(f"\n{'─' * 70}")
            print(f"🔄 ITERATION {iteration}/{MAX_ITERATIONS}")
            print(f"{'─' * 70}")
        
        # ======================================================================
        # STEP 2a: Call the LLM
        # ======================================================================
        # We send the entire message history to the LLM. This includes:
        # - The system prompt (ReAct instructions)
        # - The user question
        # - All previous assistant responses and observations
        
        try:
            llm_response = call_openrouter(messages)
        except Exception as e:
            print(f"❌ Error calling LLM: {e}")
            return f"Error: Failed to get response from LLM - {e}"
        
        if verbose:
            print(f"\n📤 LLM Response:\n{llm_response}\n")
        
        # ======================================================================
        # STEP 2b: Parse the response
        # ======================================================================
        # Extract Thought, Action, and Action Input from the LLM's response
        
        thought, action, action_input = parse_react_response(llm_response)
        
        # Validate the response
        is_valid, error_msg = validate_parsed_response(thought, action, action_input)
        
        if not is_valid:
            if verbose:
                print(f"⚠️ Parse error: {error_msg}")
            
            # Append the malformed response and ask LLM to try again
            messages.append(format_message("assistant", llm_response))
            messages.append(format_message("user", PARSE_ERROR_MESSAGE))
            continue
        
        if verbose:
            print(f"💭 Thought: {thought}")
            print(f"🎯 Action: {action}")
            print(f"📥 Action Input: {action_input}")
        
        # Add the assistant's response to the history
        messages.append(format_message("assistant", llm_response))
        
        # ======================================================================
        # STEP 2c: Check if we're done
        # ======================================================================
        # If the action is "final", the LLM is signaling it has the answer
        
        if action == "final":
            if verbose:
                print("\n✅ Agent signaled FINAL - task complete!")
            final_answer = action_input
            break
        
        # ======================================================================
        # STEP 2d: Execute the tool
        # ======================================================================
        # Call the appropriate tool and get the result
        
        available_tools = get_available_tools()
        
        if action not in available_tools:
            # Unknown tool - tell the LLM
            observation = UNKNOWN_TOOL_ERROR.format(tool_name=action)
            if verbose:
                print(f"❌ Unknown tool: {action}")
        else:
            # Call the tool
            if verbose:
                print(f"\n🔧 Calling tool: {action}({action_input})")
            
            observation = call_tool(action, action_input)
            
            if verbose:
                # Truncate long observations for display
                obs_preview = observation[:500] + "..." if len(observation) > 500 else observation
                print(f"📊 Observation:\n{obs_preview}")
        
        # ======================================================================
        # STEP 2e: Append observation to message history
        # ======================================================================
        # We add the tool's output as a "user" message so the LLM can see it
        # and continue reasoning
        
        formatted_observation = format_observation(action, observation)
        messages.append(format_message("user", formatted_observation))
    
    # ==========================================================================
    # STEP 3: Handle completion
    # ==========================================================================
    
    if final_answer is None:
        # We hit the iteration limit without getting a final answer
        final_answer = (
            f"I wasn't able to complete the task within {MAX_ITERATIONS} steps. "
            f"Here's what I gathered:\n\n"
            f"Last thought: {thought}\n"
            f"Please try rephrasing your question."
        )
    
    if verbose:
        print("\n" + "=" * 70)
        print("🏁 REACT AGENT FINISHED")
        print("=" * 70)
        print(f"\n📣 Final Answer:\n{final_answer}")
        print("\n" + "=" * 70)
    
    return final_answer


# ==============================================================================
# CLI INTERFACE
# ==============================================================================

def run_cli():
    """
    Run the interactive command-line interface for the ReAct agent.
    
    This provides a simple way to interact with the agent from the terminal.
    """
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║   🤖 ReAct Agent - Reasoning + Acting                                ║
║                                                                       ║
║   A from-scratch implementation of the ReAct framework               ║
║   for LLM-based reasoning and tool use.                              ║
║                                                                       ║
╠══════════════════════════════════════════════════════════════════════╣
║                                                                       ║
║   Available Tools:                                                    ║
║   • weather  - Get current US weather (National Weather Service)    ║
║   • arxiv    - Search for academic papers                            ║
║   • calculator - Evaluate math expressions                           ║
║   • datetime - Get date/time information                             ║
║                                                                       ║
║   Commands:                                                           ║
║   • Type your question and press Enter                               ║
║   • Type 'quit' or 'exit' to stop                                    ║
║   • Type 'help' for more information                                 ║
║                                                                       ║
╚══════════════════════════════════════════════════════════════════════╝
""")
    
    while True:
        try:
            # Get user input
            print("\n" + "─" * 70)
            user_input = input("📝 You: ").strip()
            
            # Check for exit commands
            if user_input.lower() in ["quit", "exit", "q", "bye"]:
                print("\n👋 Goodbye! Thanks for using ReAct Agent.")
                break
            
            # Check for help command
            if user_input.lower() in ["help", "?"]:
                print("""
Help - ReAct Agent
──────────────────

This agent uses the ReAct (Reasoning + Acting) framework to answer your
questions by combining natural language reasoning with tool use.

Example Questions:
• "What's the weather in Boston and what is 25 * 47?"
• "Find recent papers about transformers on arXiv"
• "What day of the week was 2024-01-01?"
• "What is sqrt(144) + the number of days until 2025-12-31?"

The agent will:
1. Think about what it needs to do
2. Call tools to gather information
3. Reason about the results
4. Provide a final answer

Tips:
• Be specific about US cities for weather (e.g., "Boston, MA")
• For arXiv, use keywords like "machine learning climate"
• Math supports: +, -, *, /, **, sqrt, sin, cos, log, pi, e
""")
                continue
            
            # Skip empty input
            if not user_input:
                print("Please enter a question or command.")
                continue
            
            # Run the agent
            answer = run_react_agent(user_input, verbose=True)
            
            print("\n" + "═" * 70)
            print("📣 FINAL ANSWER:")
            print("═" * 70)
            print(answer)
            print("═" * 70)
            
        except KeyboardInterrupt:
            print("\n\n👋 Interrupted. Goodbye!")
            break
        except EOFError:
            print("\n\n👋 Goodbye!")
            break


# ==============================================================================
# MAIN ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    # Check for command line arguments
    if len(sys.argv) > 1:
        # If arguments provided, run as a single query
        question = " ".join(sys.argv[1:])
        print(f"\nRunning single query: {question}\n")
        answer = run_react_agent(question, verbose=True)
        print(f"\nFinal Answer: {answer}")
    else:
        # No arguments - run interactive CLI
        run_cli()
