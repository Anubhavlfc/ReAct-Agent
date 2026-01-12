"""
openrouter.py - Raw HTTP interface to OpenRouter API

This module handles direct HTTP communication with OpenRouter's API.
We intentionally avoid using any SDK or wrapper libraries to demonstrate
understanding of the underlying API mechanics.

Design Decision: Using plain `requests` library instead of OpenAI SDK
because the assignment requires us to understand the raw API interaction,
not hide it behind abstraction layers.
"""

import requests
import json
import os
from typing import List, Dict, Any


# ==============================================================================
# CONFIGURATION
# ==============================================================================

# OpenRouter API endpoint - this is where all LLM requests go
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Default model - using a capable model that follows instructions well
# You can change this to other models available on OpenRouter
DEFAULT_MODEL = "anthropic/claude-3.5-sonnet"


def get_api_key() -> str:
    """
    Retrieve the OpenRouter API key from environment variables.
    
    We use environment variables for security - never hardcode API keys!
    
    Returns:
        str: The API key
        
    Raises:
        ValueError: If the API key is not set
    """
    api_key = os.environ.get("OPENROUTER_API_KEY")
    
    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY environment variable is not set.\n"
            "Please set it using:\n"
            "  export OPENROUTER_API_KEY='your-api-key-here'\n"
            "You can get an API key at: https://openrouter.ai/keys"
        )
    
    return api_key


def call_openrouter(
    messages: List[Dict[str, str]],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int = 1024
) -> str:
    """
    Make a raw HTTP POST request to OpenRouter's chat completions endpoint.
    
    This function demonstrates the core API interaction without any SDK magic.
    It constructs the request manually, sends it, and parses the response.
    
    Args:
        messages: List of message dicts with 'role' and 'content' keys.
                  Roles can be: 'system', 'user', 'assistant'
        model: The model identifier (default: claude-3.5-sonnet)
        temperature: Controls randomness (0.0 = deterministic, 1.0 = creative)
        max_tokens: Maximum tokens in the response
        
    Returns:
        str: The assistant's response text
        
    Raises:
        requests.RequestException: If the HTTP request fails
        ValueError: If the response format is unexpected
        
    Example:
        >>> messages = [
        ...     {"role": "system", "content": "You are helpful."},
        ...     {"role": "user", "content": "Hello!"}
        ... ]
        >>> response = call_openrouter(messages)
        >>> print(response)
        "Hello! How can I help you today?"
    """
    
    # Get API key from environment
    api_key = get_api_key()
    
    # ===========================================================================
    # STEP 1: Construct the HTTP headers
    # ===========================================================================
    # OpenRouter requires:
    # - Authorization: Bearer token for authentication
    # - Content-Type: We're sending JSON
    # - HTTP-Referer: Optional but recommended for tracking
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/react-agent-assignment",  # Your app URL
        "X-Title": "ReAct Agent Assignment"  # Your app name
    }
    
    # ===========================================================================
    # STEP 2: Construct the request body
    # ===========================================================================
    # The payload follows OpenAI's chat completion format
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens
    }
    
    # ===========================================================================
    # STEP 3: Make the HTTP POST request
    # ===========================================================================
    # We use requests.post() which is a synchronous HTTP call
    # In production, you might use async/await for better performance
    
    print(f"\n{'='*60}")
    print(f"[OpenRouter] Sending request to {model}...")
    print(f"[OpenRouter] Message count: {len(messages)}")
    print(f"{'='*60}\n")
    
    try:
        response = requests.post(
            OPENROUTER_API_URL,
            headers=headers,
            json=payload,  # requests will serialize this to JSON
            timeout=60  # 60 second timeout for long responses
        )
        
        # Raise an exception for HTTP errors (4xx, 5xx)
        response.raise_for_status()
        
    except requests.exceptions.Timeout:
        raise requests.RequestException(
            "Request timed out. The model might be overloaded."
        )
    except requests.exceptions.ConnectionError:
        raise requests.RequestException(
            "Could not connect to OpenRouter. Check your internet connection."
        )
    
    # ===========================================================================
    # STEP 4: Parse the JSON response
    # ===========================================================================
    # The response structure looks like:
    # {
    #     "id": "gen-...",
    #     "choices": [
    #         {
    #             "message": {
    #                 "role": "assistant",
    #                 "content": "The response text..."
    #             }
    #         }
    #     ],
    #     "usage": {"prompt_tokens": 10, "completion_tokens": 20}
    # }
    
    try:
        response_json = response.json()
    except json.JSONDecodeError:
        raise ValueError(f"Invalid JSON response: {response.text[:500]}")
    
    # Check for API errors in the response body
    if "error" in response_json:
        error_msg = response_json["error"].get("message", "Unknown error")
        raise ValueError(f"OpenRouter API error: {error_msg}")
    
    # Extract the assistant's message
    if "choices" not in response_json or len(response_json["choices"]) == 0:
        raise ValueError(f"Unexpected response format: {response_json}")
    
    assistant_message = response_json["choices"][0]["message"]["content"]
    
    # Log token usage for debugging/cost tracking
    if "usage" in response_json:
        usage = response_json["usage"]
        print(f"[OpenRouter] Tokens used - Prompt: {usage.get('prompt_tokens', '?')}, "
              f"Completion: {usage.get('completion_tokens', '?')}")
    
    return assistant_message


def format_message(role: str, content: str) -> Dict[str, str]:
    """
    Helper function to create a properly formatted message dict.
    
    Args:
        role: One of 'system', 'user', or 'assistant'
        content: The message content
        
    Returns:
        Dict with 'role' and 'content' keys
        
    Example:
        >>> msg = format_message("user", "What is 2+2?")
        >>> print(msg)
        {'role': 'user', 'content': 'What is 2+2?'}
    """
    if role not in ("system", "user", "assistant"):
        raise ValueError(f"Invalid role: {role}. Must be system, user, or assistant.")
    
    return {"role": role, "content": content}


# ==============================================================================
# MODULE TEST
# ==============================================================================
# This runs if you execute this file directly: python openrouter.py

if __name__ == "__main__":
    print("Testing OpenRouter connection...")
    
    test_messages = [
        format_message("system", "You are a helpful assistant. Be brief."),
        format_message("user", "Say 'Hello, ReAct!' and nothing else.")
    ]
    
    try:
        response = call_openrouter(test_messages, max_tokens=50)
        print(f"\nResponse: {response}")
        print("\n✓ OpenRouter connection successful!")
    except Exception as e:
        print(f"\n✗ Error: {e}")
