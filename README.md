# Pipecat OpenAI Codex

`pipecat-openai-codex` exists for one job: use local Codex auth in Pipecat.

It gives you an `OpenAICodexLLMService` that reads `~/.codex/auth.json` and plugs into the
same Pipecat spots where you would normally use an OpenAI-style LLM service.

## Install

```bash
pip install pipecat-openai-codex
```

For the browser voice example:

```bash
pip install "pipecat-openai-codex[examples]"
```

For local development:

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e .
```

## End-to-End Browser Demo

The main local demo is a browser voice agent using Pipecat WebRTC + Deepgram + Codex auth.

```bash
cp examples/browser_voice_agent/.env.example .env
python examples/browser_voice_agent/bot.py --transport webrtc --host 127.0.0.1 --port 7860
```

Then open `http://127.0.0.1:7860/client/`, click `Connect`, allow mic access, and talk.

See [examples/browser_voice_agent/README.md](/Users/drewroyster/Documents/pipecat-openai-codex/examples/browser_voice_agent/README.md).

## Quick Smoke Test

Make sure you are already signed into `codex` locally so `~/.codex/auth.json` exists, then run:

```bash
python examples/local_text/bot.py "Reply with OK."
```

See [examples/local_text/README.md](/Users/drewroyster/Documents/pipecat-openai-codex/examples/local_text/README.md).

## Basic Usage

```python
import asyncio

from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat_openai_codex import OpenAICodexLLMService

async def main():
    llm = OpenAICodexLLMService(system_instruction="You are a concise assistant.")
    text = await llm.run_inference(
        LLMContext(messages=[{"role": "user", "content": "Say hello in one sentence."}])
    )
    print(text)

asyncio.run(main())
```

If you already have a Pipecat pipeline that expects an OpenAI-style LLM service, swap in
`OpenAICodexLLMService`.

## Environment

Optional environment variables:

- `OPENAI_CODEX_MODEL=gpt-5.4-mini`
- `OPENAI_CODEX_AUTH_FILE=~/.codex/auth.json`
- `OPENAI_CODEX_BASE_URL=https://chatgpt.com/backend-api/codex`

## Current Scope

- text-only
- OpenAI Responses backend adapted to Pipecat chat-completions flows
- supports Pipecat's streaming path and `run_inference()`
- no tool calling
- no image input
- no audio input
- local-machine OAuth only

## Compatibility

- Pipecat: `>=0.0.107,<0.1`
- OpenAI SDK: `>=2.0.0,<3`

## Caveat

This is not the standard OpenAI Platform API path. It depends on local Codex auth storage and
backend behavior remaining compatible.

## License

MIT. See [LICENSE](/Users/drewroyster/Documents/pipecat-openai-codex/LICENSE).

## Community Publishing

See [COMMUNITY_SUBMISSION.md](/Users/drewroyster/Documents/pipecat-openai-codex/COMMUNITY_SUBMISSION.md) for the remaining Pipecat community-listing steps.
