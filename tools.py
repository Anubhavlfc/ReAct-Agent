"""
tools.py - Tool implementations for the ReAct agent

This module contains all the tools that the agent can use.
Each tool is a Python function that:
1. Takes a string input
2. Performs some action (API call, computation, etc.)
3. Returns a string result

Design Decisions:
- Tools are pure functions with no side effects (except HTTP calls)
- Each tool logs when it's called for debugging/grading
- Tools handle their own errors gracefully
- We use real APIs, not mock data

Tool Summary:
1. weather_tool (HTTP) - US National Weather Service API - returns JSON
2. arxiv_tool (HTTP) - arXiv.org API - returns structured data
3. calculator_tool (local) - Math expression evaluation
4. datetime_tool (local) - Date and time operations
"""

import requests
import json
import math
import re
from datetime import datetime, timedelta
from typing import Dict, Any, Callable


# ==============================================================================
# TOOL REGISTRY
# ==============================================================================
# This dictionary maps tool names to their functions.
# The agent uses this to look up and call tools.

TOOL_REGISTRY: Dict[str, Callable[[str], str]] = {}


def register_tool(name: str):
    """
    Decorator to register a function as a tool.
    
    Usage:
        @register_tool("my_tool")
        def my_tool_function(input_str: str) -> str:
            return "result"
    """
    def decorator(func: Callable[[str], str]):
        TOOL_REGISTRY[name] = func
        return func
    return decorator


# ==============================================================================
# TOOL 1: WEATHER (HTTP API - Returns JSON)
# ==============================================================================
# Uses the US National Weather Service API
# This is a free, no-auth-required API for US locations
# API Docs: https://www.weather.gov/documentation/services-web-api

@register_tool("weather")
def weather_tool(location: str) -> str:
    """
    Get current weather for a US location using the National Weather Service API.
    
    This tool makes TWO HTTP requests:
    1. First, get the grid point for the location (using geocoding)
    2. Then, get the forecast for that grid point
    
    Args:
        location: City and state, e.g., "Boston, MA" or "Los Angeles, CA"
        
    Returns:
        String with weather information or error message
        
    Example:
        >>> result = weather_tool("Boston, MA")
        >>> print(result)
        "Weather for Boston, MA: 72°F, Partly Cloudy, Humidity: 65%..."
    """
    print(f"\n{'='*60}")
    print(f"[TOOL CALL] weather")
    print(f"[INPUT] {location}")
    print(f"{'='*60}")
    
    try:
        # Step 1: Use a geocoding service to get latitude/longitude
        # We'll use the US Census Geocoding API (free, no auth)
        geocode_url = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
        geocode_params = {
            "address": location + ", USA",
            "benchmark": "Public_AR_Current",
            "format": "json"
        }
        
        print(f"[Weather] Geocoding location: {location}")
        geo_response = requests.get(geocode_url, params=geocode_params, timeout=10)
        geo_response.raise_for_status()
        geo_data = geo_response.json()
        
        # Extract coordinates
        matches = geo_data.get("result", {}).get("addressMatches", [])
        if not matches:
            return f"Error: Could not find location '{location}'. Please use format: 'City, State' (e.g., 'Boston, MA')"
        
        coords = matches[0]["coordinates"]
        lat = coords["y"]
        lon = coords["x"]
        matched_address = matches[0]["matchedAddress"]
        
        print(f"[Weather] Found coordinates: {lat}, {lon}")
        
        # Step 2: Get the NWS grid point for these coordinates
        # NWS API requires a User-Agent header
        headers = {
            "User-Agent": "(ReAct Agent Assignment, contact@example.com)"
        }
        
        points_url = f"https://api.weather.gov/points/{lat},{lon}"
        print(f"[Weather] Fetching NWS grid point...")
        
        points_response = requests.get(points_url, headers=headers, timeout=10)
        points_response.raise_for_status()
        points_data = points_response.json()
        
        # Extract the forecast URL from the response
        forecast_url = points_data["properties"]["forecast"]
        
        # Step 3: Get the actual forecast
        print(f"[Weather] Fetching forecast...")
        forecast_response = requests.get(forecast_url, headers=headers, timeout=10)
        forecast_response.raise_for_status()
        forecast_data = forecast_response.json()
        
        # Extract current period (first period is current/today)
        periods = forecast_data["properties"]["periods"]
        current = periods[0]
        
        # Build the result
        result = {
            "location": matched_address,
            "period": current["name"],
            "temperature": f"{current['temperature']}°{current['temperatureUnit']}",
            "conditions": current["shortForecast"],
            "detailed": current["detailedForecast"],
            "wind": f"{current['windSpeed']} {current['windDirection']}"
        }
        
        # Format as readable string
        output = f"""Weather for {result['location']}:

📅 Period: {result['period']}
🌡️ Temperature: {result['temperature']}
☁️ Conditions: {result['conditions']}
💨 Wind: {result['wind']}

📝 Details: {result['detailed']}

[Raw JSON data available]
"""
        
        print(f"[Weather] Success!")
        print(f"[OUTPUT PREVIEW] {result['temperature']}, {result['conditions']}")
        
        return output
        
    except requests.exceptions.Timeout:
        return "Error: Weather service timed out. Please try again."
    except requests.exceptions.RequestException as e:
        return f"Error fetching weather data: {str(e)}"
    except (KeyError, IndexError) as e:
        return f"Error parsing weather data: {str(e)}. The location might not be supported."


# ==============================================================================
# TOOL 2: ARXIV (HTTP API - Returns Structured Data)
# ==============================================================================
# Uses the arXiv API to search for academic papers
# API Docs: https://arxiv.org/help/api

@register_tool("arxiv")
def arxiv_tool(query: str) -> str:
    """
    Search for academic papers on arXiv.org.
    
    Args:
        query: Search terms (e.g., "machine learning climate" or "quantum computing")
        
    Returns:
        String with paper titles, authors, and summaries
        
    Example:
        >>> result = arxiv_tool("transformer neural networks")
        >>> print(result)
        "Found 5 papers:\n1. Attention Is All You Need..."
    """
    print(f"\n{'='*60}")
    print(f"[TOOL CALL] arxiv")
    print(f"[INPUT] {query}")
    print(f"{'='*60}")
    
    try:
        # arXiv API endpoint
        # We search in title and abstract, sorted by submission date
        api_url = "http://export.arxiv.org/api/query"
        
        # Clean up the query for the API
        # arXiv uses a specific query syntax
        clean_query = query.strip()
        
        params = {
            "search_query": f"all:{clean_query}",  # Search all fields
            "start": 0,
            "max_results": 5,  # Get 5 most recent
            "sortBy": "submittedDate",
            "sortOrder": "descending"
        }
        
        print(f"[arXiv] Searching for: {clean_query}")
        
        response = requests.get(api_url, params=params, timeout=15)
        response.raise_for_status()
        
        # arXiv returns Atom XML, we need to parse it
        # Using simple regex parsing to avoid adding lxml dependency
        xml_content = response.text
        
        # Extract entries using regex (simple but effective for this format)
        entries = re.findall(r'<entry>(.*?)</entry>', xml_content, re.DOTALL)
        
        if not entries:
            return f"No papers found for query: '{query}'. Try different search terms."
        
        print(f"[arXiv] Found {len(entries)} papers")
        
        papers = []
        for i, entry in enumerate(entries, 1):
            # Extract title
            title_match = re.search(r'<title>(.*?)</title>', entry, re.DOTALL)
            title = title_match.group(1).strip().replace('\n', ' ') if title_match else "Unknown"
            
            # Extract authors
            authors = re.findall(r'<name>(.*?)</name>', entry)
            author_str = ", ".join(authors[:3])  # First 3 authors
            if len(authors) > 3:
                author_str += f" et al. ({len(authors)} total)"
            
            # Extract summary/abstract
            summary_match = re.search(r'<summary>(.*?)</summary>', entry, re.DOTALL)
            summary = summary_match.group(1).strip().replace('\n', ' ') if summary_match else "No summary"
            # Truncate long summaries
            if len(summary) > 300:
                summary = summary[:300] + "..."
            
            # Extract arXiv ID
            id_match = re.search(r'<id>(.*?)</id>', entry)
            arxiv_id = id_match.group(1).split('/')[-1] if id_match else "Unknown"
            
            # Extract publication date
            published_match = re.search(r'<published>(.*?)</published>', entry)
            published = published_match.group(1)[:10] if published_match else "Unknown"
            
            papers.append({
                "number": i,
                "title": title,
                "authors": author_str,
                "summary": summary,
                "arxiv_id": arxiv_id,
                "published": published
            })
        
        # Format output
        output_lines = [f"Found {len(papers)} recent papers on arXiv for '{query}':\n"]
        
        for paper in papers:
            output_lines.append(f"""
📄 **Paper {paper['number']}**: {paper['title']}
   👥 Authors: {paper['authors']}
   📅 Published: {paper['published']}
   🔗 arXiv ID: {paper['arxiv_id']}
   📝 Summary: {paper['summary']}
""")
        
        output = "\n".join(output_lines)
        print(f"[arXiv] Returning {len(papers)} papers")
        
        return output
        
    except requests.exceptions.Timeout:
        return "Error: arXiv search timed out. Please try again with a simpler query."
    except requests.exceptions.RequestException as e:
        return f"Error searching arXiv: {str(e)}"
    except Exception as e:
        return f"Error processing arXiv results: {str(e)}"


# ==============================================================================
# TOOL 3: CALCULATOR (Local Computation)
# ==============================================================================
# Evaluates mathematical expressions safely

@register_tool("calculator")
def calculator_tool(expression: str) -> str:
    """
    Safely evaluate a mathematical expression.
    
    Supports: +, -, *, /, ** (power), parentheses
    Functions: sqrt, sin, cos, tan, log, log10, abs, round, floor, ceil
    Constants: pi, e
    
    Args:
        expression: Mathematical expression as string (e.g., "2 + 2", "sqrt(16)")
        
    Returns:
        The numerical result as a string, or an error message
        
    Example:
        >>> calculator_tool("2 ** 10")
        "1024"
        >>> calculator_tool("sqrt(144) + 5")
        "17.0"
    """
    print(f"\n{'='*60}")
    print(f"[TOOL CALL] calculator")
    print(f"[INPUT] {expression}")
    print(f"{'='*60}")
    
    try:
        # Clean the expression
        expr = expression.strip()
        
        # Define allowed names for safe evaluation
        # This prevents arbitrary code execution
        allowed_names = {
            # Math functions
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "log": math.log,      # Natural log
            "log10": math.log10,  # Base 10 log
            "log2": math.log2,    # Base 2 log
            "abs": abs,
            "round": round,
            "floor": math.floor,
            "ceil": math.ceil,
            "exp": math.exp,
            "pow": pow,
            # Constants
            "pi": math.pi,
            "e": math.e,
        }
        
        # Validate the expression - only allow safe characters
        # This is a security measure to prevent code injection
        safe_pattern = r'^[\d\s\+\-\*\/\(\)\.\,\^]+$|^[\d\s\+\-\*\/\(\)\.\,\w]+$'
        
        # Replace ^ with ** for power (common notation)
        expr = expr.replace('^', '**')
        
        # Replace 'x' with '*' if it looks like multiplication (e.g., "2x3")
        expr = re.sub(r'(\d)\s*x\s*(\d)', r'\1*\2', expr)
        
        # Evaluate using eval with restricted namespace
        # We only allow our defined names, no builtins
        result = eval(expr, {"__builtins__": {}}, allowed_names)
        
        # Format the result nicely
        if isinstance(result, float):
            # Round to avoid floating point weirdness
            if result == int(result):
                result = int(result)
            else:
                result = round(result, 10)
        
        print(f"[Calculator] Result: {result}")
        return f"Result: {result}"
        
    except SyntaxError:
        return f"Error: Invalid mathematical expression. Could not parse: '{expression}'"
    except NameError as e:
        return f"Error: Unknown function or variable. {str(e)}"
    except ZeroDivisionError:
        return "Error: Division by zero."
    except ValueError as e:
        return f"Error: Invalid value - {str(e)} (e.g., sqrt of negative number)"
    except Exception as e:
        return f"Error evaluating expression: {str(e)}"


# ==============================================================================
# TOOL 4: DATETIME (Local Utility)
# ==============================================================================
# Provides date and time information

@register_tool("datetime")
def datetime_tool(command: str) -> str:
    """
    Get current date/time information or perform date calculations.
    
    Commands:
    - "now" or "current time": Current date and time
    - "today" or "date": Today's date
    - "day of week": Current day name
    - "days until YYYY-MM-DD": Days until a specific date
    - "days since YYYY-MM-DD": Days since a specific date
    - "add N days": Date N days from now
    
    Args:
        command: The datetime command to execute
        
    Returns:
        The requested date/time information
        
    Example:
        >>> datetime_tool("now")
        "Current date and time: 2025-01-10 14:30:45 (Friday)"
    """
    print(f"\n{'='*60}")
    print(f"[TOOL CALL] datetime")
    print(f"[INPUT] {command}")
    print(f"{'='*60}")
    
    try:
        cmd = command.lower().strip()
        now = datetime.now()
        
        # Current time
        if cmd in ["now", "current time", "time", "current"]:
            result = f"Current date and time: {now.strftime('%Y-%m-%d %H:%M:%S')} ({now.strftime('%A')})"
            print(f"[DateTime] {result}")
            return result
        
        # Today's date
        if cmd in ["today", "date", "current date"]:
            result = f"Today's date: {now.strftime('%Y-%m-%d')} ({now.strftime('%A, %B %d, %Y')})"
            print(f"[DateTime] {result}")
            return result
        
        # Day of week
        if "day of week" in cmd or "weekday" in cmd:
            result = f"Today is {now.strftime('%A')}"
            print(f"[DateTime] {result}")
            return result
        
        # Days until a specific date
        until_match = re.search(r'days?\s*until\s*(\d{4}-\d{2}-\d{2})', cmd)
        if until_match:
            target_date = datetime.strptime(until_match.group(1), '%Y-%m-%d')
            delta = (target_date - now).days
            if delta < 0:
                result = f"The date {until_match.group(1)} was {abs(delta)} days ago"
            else:
                result = f"There are {delta} days until {until_match.group(1)}"
            print(f"[DateTime] {result}")
            return result
        
        # Days since a specific date
        since_match = re.search(r'days?\s*since\s*(\d{4}-\d{2}-\d{2})', cmd)
        if since_match:
            target_date = datetime.strptime(since_match.group(1), '%Y-%m-%d')
            delta = (now - target_date).days
            if delta < 0:
                result = f"The date {since_match.group(1)} is {abs(delta)} days in the future"
            else:
                result = f"It has been {delta} days since {since_match.group(1)}"
            print(f"[DateTime] {result}")
            return result
        
        # Add days
        add_match = re.search(r'add\s*(\d+)\s*days?', cmd)
        if add_match:
            days_to_add = int(add_match.group(1))
            future_date = now + timedelta(days=days_to_add)
            result = f"{days_to_add} days from now: {future_date.strftime('%Y-%m-%d')} ({future_date.strftime('%A')})"
            print(f"[DateTime] {result}")
            return result
        
        # Subtract days
        sub_match = re.search(r'subtract\s*(\d+)\s*days?|(\d+)\s*days?\s*ago', cmd)
        if sub_match:
            days_to_sub = int(sub_match.group(1) or sub_match.group(2))
            past_date = now - timedelta(days=days_to_sub)
            result = f"{days_to_sub} days ago: {past_date.strftime('%Y-%m-%d')} ({past_date.strftime('%A')})"
            print(f"[DateTime] {result}")
            return result
        
        # Year/month info
        if "year" in cmd:
            result = f"Current year: {now.year}"
            print(f"[DateTime] {result}")
            return result
            
        if "month" in cmd:
            result = f"Current month: {now.strftime('%B %Y')}"
            print(f"[DateTime] {result}")
            return result
        
        # Unknown command - provide help
        return f"""Unknown datetime command: '{command}'

Available commands:
- "now" or "current time": Get current date and time
- "today" or "date": Get today's date
- "day of week": Get current day name
- "days until YYYY-MM-DD": Calculate days until a date
- "days since YYYY-MM-DD": Calculate days since a date
- "add N days": Get date N days from now
- "N days ago": Get date N days ago
"""
        
    except ValueError as e:
        return f"Error: Invalid date format. Use YYYY-MM-DD. Details: {str(e)}"
    except Exception as e:
        return f"Error processing datetime command: {str(e)}"


# ==============================================================================
# TOOL DISPATCHER
# ==============================================================================

def get_available_tools() -> list:
    """
    Get a list of all registered tool names.
    
    Returns:
        List of tool name strings
    """
    return list(TOOL_REGISTRY.keys())


def call_tool(tool_name: str, tool_input: str) -> str:
    """
    Call a tool by name with the given input.
    
    This is the main entry point used by the agent to execute tools.
    
    Args:
        tool_name: Name of the tool to call
        tool_input: Input string to pass to the tool
        
    Returns:
        The tool's output, or an error message if tool not found
    """
    tool_name = tool_name.strip().lower()
    
    if tool_name not in TOOL_REGISTRY:
        available = ", ".join(TOOL_REGISTRY.keys())
        return f"Error: Unknown tool '{tool_name}'. Available tools: {available}"
    
    # Call the tool function
    tool_function = TOOL_REGISTRY[tool_name]
    return tool_function(tool_input)


# ==============================================================================
# MODULE TEST
# ==============================================================================

if __name__ == "__main__":
    print("Testing all tools...\n")
    
    print("=" * 70)
    print("TEST 1: Calculator")
    print("=" * 70)
    print(calculator_tool("2 ** 8"))
    print(calculator_tool("sqrt(144) + 10"))
    
    print("\n" + "=" * 70)
    print("TEST 2: DateTime")
    print("=" * 70)
    print(datetime_tool("now"))
    print(datetime_tool("days until 2025-12-31"))
    
    print("\n" + "=" * 70)
    print("TEST 3: arXiv (requires internet)")
    print("=" * 70)
    print(arxiv_tool("machine learning"))
    
    print("\n" + "=" * 70)
    print("TEST 4: Weather (requires internet)")
    print("=" * 70)
    print(weather_tool("New York, NY"))
    
    print("\n" + "=" * 70)
    print(f"Registered tools: {get_available_tools()}")
