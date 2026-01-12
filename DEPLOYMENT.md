# 🚀 Modal Deployment Guide

This guide walks you through deploying your ReAct Agent to Modal.com with a beautiful chat UI.

## Prerequisites

1. A Modal.com account (free tier available)
2. Your OpenRouter API key
3. Python 3.8+

---

## Step 1: Install Modal CLI

```bash
pip3 install modal
```

---

## Step 2: Authenticate with Modal

```bash
modal token new
```

This will open your browser to authenticate. Follow the prompts.

---

## Step 3: Create a Secret for Your API Key

Your OpenRouter API key needs to be stored securely in Modal:

```bash
modal secret create openrouter-secret OPENROUTER_API_KEY=your-api-key-here
```

Replace `your-api-key-here` with your actual OpenRouter API key.

**Example:**
```bash
modal secret create openrouter-secret OPENROUTER_API_KEY=sk-or-v1-abc123...
```

---

## Step 4: Test Locally (Optional)

Before deploying, you can test the Modal app locally:

```bash
cd "/Users/anubhavadhikari/Desktop/ReAct Agent Project/react-agent"
modal serve modal_app.py
```

This starts a local server. You'll see URLs in the terminal for testing.

---

## Step 5: Deploy to Modal

```bash
cd "/Users/anubhavadhikari/Desktop/ReAct Agent Project/react-agent"
modal deploy modal_app.py
```

After deployment, you'll see output like:

```
✓ Created objects.
├── 🔨 Created mount /root/react-agent
├── 🔨 Created function chat
├── 🔨 Created function ui
├── 🔨 Created function health
└── 🔨 Created function run_agent

View Deployment: https://modal.com/apps/your-username/react-agent
```

---

## Step 6: Access Your Deployed App

After deployment, Modal provides URLs for your endpoints:

| Endpoint | URL | Description |
|----------|-----|-------------|
| **Chat UI** | `https://your-username--react-agent-ui.modal.run` | The web interface |
| **Chat API** | `https://your-username--react-agent-chat.modal.run` | POST endpoint for chat |
| **Health** | `https://your-username--react-agent-health.modal.run` | Health check |

### Open the UI

Visit the UI endpoint in your browser:
```
https://your-username--react-agent-ui.modal.run
```

---

## Updating the Frontend API URL

After deployment, you may need to update the API URL in the frontend.

1. Find your chat endpoint URL from the Modal dashboard
2. The frontend will automatically use the correct URL when served from Modal

For local development, the frontend defaults to the same origin.

---

## Troubleshooting

### "Secret not found" Error

Make sure you created the secret:
```bash
modal secret create openrouter-secret OPENROUTER_API_KEY=your-key
```

### "Module not found" Error

The local files should be mounted. Check that `modal_app.py` is in the same directory as your other Python files.

### Timeout Errors

The default timeout is 120 seconds. For complex queries, you can increase it in `modal_app.py`:
```python
@app.function(timeout=300)  # 5 minutes
```

### Viewing Logs

```bash
modal app logs react-agent
```

---

## Architecture on Modal

```
┌─────────────────────────────────────────────────────────────┐
│                     Modal.com Cloud                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐  │
│   │   /ui       │     │   /chat     │     │  /health    │  │
│   │  (GET)      │     │  (POST)     │     │  (GET)      │  │
│   │             │     │             │     │             │  │
│   │ Serves HTML │────▶│ Runs Agent  │     │ Status OK   │  │
│   └─────────────┘     └──────┬──────┘     └─────────────┘  │
│                              │                              │
│                              ▼                              │
│                     ┌─────────────────┐                     │
│                     │  ReAct Agent    │                     │
│                     │  (agent.py)     │                     │
│                     └────────┬────────┘                     │
│                              │                              │
│         ┌────────────────────┼────────────────────┐        │
│         ▼                    ▼                    ▼        │
│   ┌───────────┐       ┌───────────┐        ┌───────────┐  │
│   │ Weather   │       │  arXiv    │        │ Calculator │  │
│   │ Tool      │       │  Tool     │        │ Tool       │  │
│   └───────────┘       └───────────┘        └───────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │   OpenRouter    │
                    │   (LLM API)     │
                    └─────────────────┘
```

---

## Cost Considerations

Modal has a free tier with:
- $30/month in free credits
- Generous compute allowance

The ReAct agent uses:
- ~1-3 seconds per tool call
- ~5-15 seconds per complete interaction
- Minimal memory (< 1GB)

This should easily fit within the free tier for development and light usage.

---

## Customization

### Change the Model

Edit `openrouter.py`:
```python
DEFAULT_MODEL = "anthropic/claude-3.5-sonnet"  # Change this
```

### Add More Tools

Edit `tools.py` and add new functions with the `@register_tool` decorator.

### Customize the UI

Edit `frontend.html` to change colors, layout, or add features.

---

## Quick Reference

```bash
# Install Modal
pip3 install modal

# Authenticate
modal token new

# Create secret for API key
modal secret create openrouter-secret OPENROUTER_API_KEY=your-key

# Test locally
modal serve modal_app.py

# Deploy
modal deploy modal_app.py

# View logs
modal app logs react-agent

# Stop deployment
modal app stop react-agent
```

---

## Support

- Modal Docs: https://modal.com/docs
- OpenRouter Docs: https://openrouter.ai/docs
- ReAct Paper: https://arxiv.org/abs/2210.03629
