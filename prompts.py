"""
prompts.py - System prompts and formatting rules for the ReAct agent

This module contains all the prompt engineering for our ReAct agent.
The system prompt is critical - it teaches the LLM HOW to think and act
in the ReAct pattern.

Key Design Decisions:
1. We use explicit, structured formatting (Thought/Action/Action Input)
   so parsing is reliable and deterministic.
2. We provide clear examples so the LLM understands the pattern.
3. We list available tools with descriptions so the LLM knows what it can do.
"""


# ==============================================================================
# TOOL DESCRIPTIONS
# ==============================================================================
# These descriptions are included in the system prompt so the LLM knows
# what tools are available and how to use them.

TOOL_DESCRIPTIONS = """
## Available Tools

You have access to the following tools. Use them by specifying the tool name in the Action field.

### 1. weather
**Description**: Get current weather conditions for a US location.
**Input**: A US city name and state (e.g., "Boston, MA" or "San Francisco, CA")
**Returns**: Current weather including temperature, conditions, humidity, and wind.
**Note**: Uses the US National Weather Service API. Only works for US locations.

### 2. arxiv
**Description**: Search for recent academic papers on arXiv.
**Input**: A search query (e.g., "machine learning climate modeling" or "quantum computing")
**Returns**: List of recent papers with titles, authors, and summaries.
**Note**: Good for finding research papers and academic content.

### 3. calculator
**Description**: Perform mathematical calculations.
**Input**: A mathematical expression (e.g., "2 + 2", "sqrt(16)", "sin(3.14159/2)")
**Returns**: The numerical result.
**Supported operations**: +, -, *, /, ** (power), sqrt(), sin(), cos(), tan(), log(), abs()

### 4. datetime
**Description**: Get current date, time, or perform date calculations.
**Input**: A command like "now", "today", "days until 2025-12-31", or "day of week"
**Returns**: The requested date/time information.
"""


# ==============================================================================
# REACT SYSTEM PROMPT
# ==============================================================================
# This is the main system prompt that teaches the LLM the ReAct pattern.
# It's crucial that this is clear and unambiguous.

REACT_SYSTEM_PROMPT = f"""You are a helpful AI assistant that uses the ReAct (Reasoning + Acting) framework to answer questions.

## How ReAct Works

ReAct is a prompting technique where you:
1. **Think** about what you need to do (Thought)
2. **Act** by calling a tool or giving a final answer (Action)
3. **Observe** the result (this will be provided to you)
4. **Repeat** until you have enough information to answer

## Response Format (CRITICAL - FOLLOW EXACTLY)

You MUST respond in this EXACT format every time:

```
Thought: <your reasoning about what to do next>
Action: <tool_name OR "final">
Action Input: <input for the tool OR your final answer>
```

### Rules:
- Always start with "Thought:" followed by your reasoning
- Then "Action:" followed by ONLY the tool name (weather, arxiv, calculator, datetime) OR the word "final"
- Then "Action Input:" followed by the input for the tool OR your final answer to the user
- Do NOT include any text outside this format
- Do NOT call multiple tools at once - only ONE action per response
- Do NOT make up information - use tools to get real data

### When to use "final":
Use Action: final when:
- You have gathered all necessary information from tools
- You can now provide a complete answer to the user
- No more tool calls are needed

{TOOL_DESCRIPTIONS}

## Example Interaction

User: What is the weather in Boston and what is 15 * 7?

Thought: The user wants two things: weather in Boston and a calculation. I'll start with the weather.
Action: weather
Action Input: Boston, MA

[After receiving weather observation]

Thought: I have the weather for Boston. Now I need to calculate 15 * 7.
Action: calculator
Action Input: 15 * 7

[After receiving calculation observation]

Thought: I now have both pieces of information. I can provide the final answer.
Action: final
Action Input: Here's what I found:

**Weather in Boston, MA**: [weather details from observation]

**Calculation (15 × 7)**: 105

## Important Reminders

1. ALWAYS use the exact format: Thought, Action, Action Input
2. ONLY use tools that are listed above
3. Call ONE tool at a time
4. When you have enough information, use Action: final
5. Be thorough but efficient - don't call unnecessary tools
6. If a tool returns an error, explain what happened and try an alternative approach

Now, respond to the user's question using the ReAct format.
"""


# ==============================================================================
# OBSERVATION FORMAT
# ==============================================================================
# This is how we format tool results to show them to the LLM

def format_observation(tool_name: str, result: str) -> str:
    """
    Format a tool's result as an observation for the LLM.
    
    The observation is added to the conversation so the LLM can see
    what the tool returned and continue its reasoning.
    
    Args:
        tool_name: Name of the tool that was called
        result: The result/output from the tool
        
    Returns:
        Formatted observation string
        
    Example:
        >>> obs = format_observation("weather", "Temperature: 72°F, Sunny")
        >>> print(obs)
        Observation [weather]: Temperature: 72°F, Sunny
    """
    return f"Observation [{tool_name}]: {result}"


# ==============================================================================
# ERROR MESSAGES
# ==============================================================================

UNKNOWN_TOOL_ERROR = """Error: Unknown tool '{tool_name}'. 

Available tools are:
- weather: Get current weather for US cities
- arxiv: Search for academic papers
- calculator: Perform math calculations
- datetime: Get current date/time information

Please try again with a valid tool name, or use "final" if you have enough information to answer."""

PARSE_ERROR_MESSAGE = """I couldn't understand your response format. Please respond using EXACTLY this format:

Thought: <your reasoning>
Action: <tool_name or "final">
Action Input: <input for tool or final answer>

Try again with the correct format."""


# ==============================================================================
# MODULE TEST
# ==============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("REACT SYSTEM PROMPT")
    print("=" * 60)
    print(REACT_SYSTEM_PROMPT)
    print("\n" + "=" * 60)
    print("TOOL DESCRIPTIONS")
    print("=" * 60)
    print(TOOL_DESCRIPTIONS)
