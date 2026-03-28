# Browser Voice Agent

This is the end-to-end local demo for this repository:

- browser mic input over Pipecat WebRTC
- Deepgram Flux STT
- `OpenAICodexLLMService` using local Codex auth
- Deepgram TTS back to the browser

## Setup

1. Make sure `codex` is already signed in locally so `~/.codex/auth.json` exists.
2. Create a local env file:

```bash
cp examples/browser_voice_agent/.env.example .env
```

3. Install the example dependencies:

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[examples]"
```

4. Run the bot:

```bash
python examples/browser_voice_agent/bot.py --transport webrtc --host 127.0.0.1 --port 7860
```

5. Open:

```text
http://127.0.0.1:7860/client/
```

6. Click `Connect`, allow microphone access, and start talking.
