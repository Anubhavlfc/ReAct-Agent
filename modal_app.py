"""
modal_app.py - Deploy ReAct Agent on Modal.com

This file creates a Modal app that serves:
1. A web API endpoint for the ReAct agent
2. A static HTML/JS chat interface

Modal.com is a serverless platform that lets you run Python code in the cloud.
It handles scaling, GPU allocation, and deployment automatically.

To deploy:
    modal deploy modal_app.py

To run locally for testing:
    modal serve modal_app.py
"""

import modal
import json
from pathlib import Path

# ==============================================================================
# MODAL APP CONFIGURATION
# ==============================================================================

# Create the Modal app
app = modal.App("react-agent")

# Define the container image with our dependencies
# This is the environment where our code will run
# We'll add our local Python files directly to the image
image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("requests>=2.28.0", "fastapi")
    .add_local_file(Path(__file__).parent / "agent.py", "/root/react-agent/agent.py")
    .add_local_file(Path(__file__).parent / "tools.py", "/root/react-agent/tools.py")
    .add_local_file(Path(__file__).parent / "openrouter.py", "/root/react-agent/openrouter.py")
    .add_local_file(Path(__file__).parent / "prompts.py", "/root/react-agent/prompts.py")
)


# ==============================================================================
# REACT AGENT FUNCTION
# ==============================================================================

@app.function(
    image=image,
    secrets=[modal.Secret.from_name("openrouter-secret")],  # API key stored in Modal
    timeout=120,  # 2 minute timeout for long queries
)
def run_agent(question: str) -> dict:
    """
    Run the ReAct agent with a user question.
    
    This function is deployed as a serverless function on Modal.
    It imports our agent code and runs it.
    
    Args:
        question: The user's question
        
    Returns:
        Dict with 'answer' and 'steps' keys
    """
    import sys
    sys.path.insert(0, "/root/react-agent")
    
    # Import our agent
    from agent import run_react_agent
    
    # Run the agent (non-verbose for cleaner output)
    answer = run_react_agent(question, verbose=False)
    
    return {
        "success": True,
        "answer": answer,
        "question": question
    }


# ==============================================================================
# WEB API ENDPOINT
# ==============================================================================

@app.function(
    image=image,
    secrets=[modal.Secret.from_name("openrouter-secret")],
    timeout=120,
)
@modal.web_endpoint(method="POST", docs=True)
def chat(request: dict) -> dict:
    """
    Web API endpoint for the chat interface.
    
    POST /chat
    Body: {"question": "your question here"}
    
    Returns:
        JSON response with the agent's answer
    """
    import sys
    sys.path.insert(0, "/root/react-agent")
    
    try:
        question = request.get("question", "")
        
        if not question:
            return {
                "success": False,
                "error": "No question provided",
                "answer": None
            }
        
        # Import and run agent
        from agent import run_react_agent
        answer = run_react_agent(question, verbose=False)
        
        return {
            "success": True,
            "answer": answer,
            "question": question
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "answer": None
        }


# ==============================================================================
# SERVE STATIC HTML UI
# ==============================================================================

# Embed the HTML directly to ensure it's available in the container
EMBEDDED_HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ReAct Agent - AI Assistant</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        :root {
            --primary-color: #6366f1;
            --primary-hover: #4f46e5;
            --bg-dark: #0f172a;
            --bg-card: #1e293b;
            --bg-input: #334155;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --border-color: #475569;
            --success-color: #22c55e;
            --user-bubble: #6366f1;
            --agent-bubble: #1e293b;
        }
        body {
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background: var(--bg-dark);
            color: var(--text-primary);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
        }
        .header {
            background: var(--bg-card);
            border-bottom: 1px solid var(--border-color);
            padding: 1rem 2rem;
            display: flex;
            align-items: center;
            gap: 1rem;
        }
        .logo { font-size: 2rem; }
        .header-content h1 { font-size: 1.5rem; font-weight: 600; }
        .header-content p { color: var(--text-secondary); font-size: 0.875rem; }
        .status-badge {
            margin-left: auto;
            display: flex;
            align-items: center;
            gap: 0.5rem;
            padding: 0.5rem 1rem;
            background: rgba(34, 197, 94, 0.1);
            border: 1px solid var(--success-color);
            border-radius: 9999px;
            font-size: 0.75rem;
            color: var(--success-color);
        }
        .status-dot {
            width: 8px;
            height: 8px;
            background: var(--success-color);
            border-radius: 50%;
            animation: pulse 2s infinite;
        }
        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
        .tools-bar {
            background: var(--bg-card);
            border-bottom: 1px solid var(--border-color);
            padding: 0.75rem 2rem;
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
        }
        .tool-chip {
            display: flex;
            align-items: center;
            gap: 0.375rem;
            padding: 0.375rem 0.75rem;
            background: var(--bg-input);
            border: 1px solid var(--border-color);
            border-radius: 9999px;
            font-size: 0.75rem;
            color: var(--text-secondary);
        }
        .chat-container {
            flex: 1;
            overflow-y: auto;
            padding: 2rem;
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
            max-width: 900px;
            margin: 0 auto;
            width: 100%;
        }
        .message {
            display: flex;
            gap: 1rem;
            animation: fadeIn 0.3s ease-out;
        }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
        .message.user { flex-direction: row-reverse; }
        .avatar {
            width: 40px;
            height: 40px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
            flex-shrink: 0;
        }
        .message.user .avatar { background: var(--primary-color); }
        .message.agent .avatar { background: var(--bg-input); border: 1px solid var(--border-color); }
        .message-content {
            max-width: 70%;
            padding: 1rem 1.25rem;
            border-radius: 16px;
            line-height: 1.6;
        }
        .message.user .message-content { background: var(--user-bubble); border-bottom-right-radius: 4px; }
        .message.agent .message-content { background: var(--agent-bubble); border: 1px solid var(--border-color); border-bottom-left-radius: 4px; }
        .thinking { display: flex; align-items: center; gap: 0.5rem; color: var(--text-secondary); padding: 0.5rem 0; }
        .thinking-dots { display: flex; gap: 4px; }
        .thinking-dots span {
            width: 8px;
            height: 8px;
            background: var(--primary-color);
            border-radius: 50%;
            animation: bounce 1.4s infinite ease-in-out both;
        }
        .thinking-dots span:nth-child(1) { animation-delay: -0.32s; }
        .thinking-dots span:nth-child(2) { animation-delay: -0.16s; }
        @keyframes bounce { 0%, 80%, 100% { transform: scale(0); } 40% { transform: scale(1); } }
        .input-area {
            background: var(--bg-card);
            border-top: 1px solid var(--border-color);
            padding: 1.5rem 2rem;
        }
        .input-wrapper {
            max-width: 900px;
            margin: 0 auto;
            display: flex;
            gap: 1rem;
            align-items: flex-end;
        }
        .input-container { flex: 1; }
        textarea {
            width: 100%;
            padding: 1rem 1.25rem;
            background: var(--bg-input);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            color: var(--text-primary);
            font-size: 1rem;
            font-family: inherit;
            resize: none;
            min-height: 56px;
            max-height: 200px;
        }
        textarea:focus { outline: none; border-color: var(--primary-color); box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2); }
        textarea::placeholder { color: var(--text-secondary); }
        .send-button {
            padding: 1rem 1.5rem;
            background: var(--primary-color);
            border: none;
            border-radius: 16px;
            color: white;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }
        .send-button:hover { background: var(--primary-hover); }
        .send-button:disabled { background: var(--bg-input); cursor: not-allowed; }
        .welcome { text-align: center; padding: 3rem 2rem; }
        .welcome h2 { font-size: 1.75rem; margin-bottom: 1rem; }
        .welcome p { color: var(--text-secondary); max-width: 500px; margin: 0 auto 2rem; line-height: 1.6; }
        .example-questions { display: flex; flex-wrap: wrap; gap: 0.75rem; justify-content: center; }
        .example-btn {
            padding: 0.75rem 1.25rem;
            background: var(--bg-input);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            color: var(--text-primary);
            font-size: 0.875rem;
            cursor: pointer;
        }
        .example-btn:hover { border-color: var(--primary-color); background: rgba(99, 102, 241, 0.1); }
        .error-message {
            background: rgba(239, 68, 68, 0.1);
            border: 1px solid #ef4444;
            color: #ef4444;
            padding: 1rem;
            border-radius: 12px;
            margin: 1rem 0;
        }
    </style>
</head>
<body>
    <header class="header">
        <div class="logo">🤖</div>
        <div class="header-content">
            <h1>ReAct Agent</h1>
            <p>Reasoning + Acting AI Assistant</p>
        </div>
        <div class="status-badge">
            <div class="status-dot"></div>
            <span>Online</span>
        </div>
    </header>
    <div class="tools-bar">
        <div class="tool-chip"><span>🌤️</span><span>Weather</span></div>
        <div class="tool-chip"><span>📚</span><span>arXiv Papers</span></div>
        <div class="tool-chip"><span>🧮</span><span>Calculator</span></div>
        <div class="tool-chip"><span>📅</span><span>Date/Time</span></div>
    </div>
    <div class="chat-container" id="chatContainer">
        <div class="welcome" id="welcome">
            <h2>👋 Welcome to ReAct Agent</h2>
            <p>I use the ReAct framework to reason step-by-step and use tools to answer your questions.</p>
            <div class="example-questions">
                <button class="example-btn" onclick="askExample(this)">What is the weather in New York?</button>
                <button class="example-btn" onclick="askExample(this)">Find papers on machine learning</button>
                <button class="example-btn" onclick="askExample(this)">What is 127 * 89?</button>
                <button class="example-btn" onclick="askExample(this)">How many days until 2026-12-31?</button>
            </div>
        </div>
    </div>
    <div class="input-area">
        <div class="input-wrapper">
            <div class="input-container">
                <textarea id="userInput" placeholder="Ask me anything..." rows="1" onkeydown="handleKeyDown(event)"></textarea>
            </div>
            <button class="send-button" id="sendButton" onclick="sendMessage()">
                <span>Send</span>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M22 2L11 13M22 2L15 22L11 13M22 2L2 9L11 13"/>
                </svg>
            </button>
        </div>
    </div>
    <script>
        const API_URL = 'https://anubhavlfc--react-agent-chat.modal.run';
        let isLoading = false;
        const chatContainer = document.getElementById('chatContainer');
        const userInput = document.getElementById('userInput');
        const sendButton = document.getElementById('sendButton');
        const welcome = document.getElementById('welcome');

        function handleKeyDown(event) {
            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                sendMessage();
            }
        }
        function askExample(button) {
            userInput.value = button.textContent.trim();
            sendMessage();
        }
        function addMessage(content, isUser = false) {
            if (welcome) welcome.style.display = 'none';
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message ' + (isUser ? 'user' : 'agent');
            const avatar = document.createElement('div');
            avatar.className = 'avatar';
            avatar.textContent = isUser ? '👤' : '🤖';
            const messageContent = document.createElement('div');
            messageContent.className = 'message-content';
            messageContent.innerHTML = content.replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>').replace(/\\n/g, '<br>');
            messageDiv.appendChild(avatar);
            messageDiv.appendChild(messageContent);
            chatContainer.appendChild(messageDiv);
            chatContainer.scrollTop = chatContainer.scrollHeight;
            return messageDiv;
        }
        function addThinking() {
            const thinkingDiv = document.createElement('div');
            thinkingDiv.className = 'message agent';
            thinkingDiv.id = 'thinking';
            thinkingDiv.innerHTML = '<div class="avatar">🤖</div><div class="message-content"><div class="thinking"><div class="thinking-dots"><span></span><span></span><span></span></div><span>Thinking...</span></div></div>';
            chatContainer.appendChild(thinkingDiv);
            chatContainer.scrollTop = chatContainer.scrollHeight;
        }
        function removeThinking() {
            const thinking = document.getElementById('thinking');
            if (thinking) thinking.remove();
        }
        function addError(message) {
            const errorDiv = document.createElement('div');
            errorDiv.className = 'error-message';
            errorDiv.textContent = message;
            chatContainer.appendChild(errorDiv);
        }
        async function sendMessage() {
            const question = userInput.value.trim();
            if (!question || isLoading) return;
            userInput.value = '';
            addMessage(question, true);
            isLoading = true;
            sendButton.disabled = true;
            addThinking();
            try {
                const response = await fetch(API_URL, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ question }),
                });
                const data = await response.json();
                removeThinking();
                if (data.success && data.answer) {
                    addMessage(data.answer, false);
                } else {
                    addError(data.error || 'Failed to get response');
                }
            } catch (error) {
                removeThinking();
                addError('Connection error: ' + error.message);
            } finally {
                isLoading = false;
                sendButton.disabled = false;
                userInput.focus();
            }
        }
        userInput.focus();
    </script>
</body>
</html>'''

@app.function(image=image)
@modal.web_endpoint(method="GET")
def ui():
    """Serve the chat UI HTML page."""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=EMBEDDED_HTML, status_code=200)


# ==============================================================================
# HEALTH CHECK
# ==============================================================================

@app.function(image=image)
@modal.web_endpoint(method="GET")
def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": "react-agent"}


# ==============================================================================
# LOCAL TESTING
# ==============================================================================

@app.local_entrypoint()
def main():
    """
    Local entry point for testing.
    
    Run with: modal run modal_app.py
    """
    print("Testing ReAct Agent on Modal...")
    
    result = run_agent.remote("What is 25 * 47?")
    print(f"\nQuestion: {result['question']}")
    print(f"Answer: {result['answer']}")
    
    print("\n✓ Test successful!")
    print("\nTo deploy, run: modal deploy modal_app.py")
