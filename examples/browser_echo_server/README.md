# Browser Echo Server

This example runs a local Pipecat WebRTC server that uses `OpenAICodexLLMService`.

## Setup

1. Create an env file:

```bash
cp .env.example .env
```

2. Make sure you are already signed into Codex locally so `~/.codex/auth.json` exists.

3. Install the package with example dependencies:

```bash
pip install "pipecat-openai-codex[examples]"
```

4. Run the server:

```bash
uv run bot.py --transport webrtc --host 127.0.0.1 --port 7860
```

5. Open:

```text
http://127.0.0.1:7860/client/
```

Then click `Connect`.
