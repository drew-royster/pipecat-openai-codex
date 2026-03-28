# Pipecat OpenAI Codex

`pipecat-openai-codex` is a community integration that lets Pipecat use a local Codex/ChatGPT OAuth session from `~/.codex/auth.json` instead of an `OPENAI_API_KEY`.

This package is for the custom backend path:

- model default: `gpt-5.4-mini`
- base URL default: `https://chatgpt.com/backend-api/codex`
- API mode: OpenAI Responses
- Pipecat compatibility: adapted back into `chat.completions.create(...)`

## Status

- validated locally against Pipecat `0.0.107`
- text-only v1
- no tool calling
- no image input
- local-machine OAuth only

This is not the standard documented OpenAI Platform API path. It depends on Codex auth storage and backend behavior remaining compatible.

## Package Contents

- `pipecat_openai_codex.auth`: Codex OAuth auth-file loading and token refresh
- `pipecat_openai_codex.responses_adapter`: Responses-to-chat compatibility layer
- `pipecat_openai_codex.llm`: `OpenAICodexLLMService` for Pipecat

## Install

```bash
pip install pipecat-openai-codex
```

For the example server:

```bash
pip install "pipecat-openai-codex[examples]"
```

## Environment

- `OPENAI_CODEX_MODEL`
- `OPENAI_CODEX_AUTH_FILE`
- `OPENAI_CODEX_BASE_URL`

Defaults:

- `OPENAI_CODEX_MODEL=gpt-5.4-mini`
- `OPENAI_CODEX_AUTH_FILE=~/.codex/auth.json`
- `OPENAI_CODEX_BASE_URL=https://chatgpt.com/backend-api/codex`

## Basic Usage

```python
from pipecat_openai_codex import OpenAICodexLLMService

llm = OpenAICodexLLMService(
    model="gpt-5.4-mini",
    system_instruction="You are a concise assistant.",
)
```

## Example

See [examples/browser_echo_server/README.md](/Users/drewroyster/Documents/pipecat-openai-codex/examples/browser_echo_server/README.md) for a minimal Pipecat browser/WebRTC server that uses this package.

## Compatibility

- Pipecat: `>=0.0.107,<0.1`
- OpenAI SDK: `>=2.0.0,<3`

## License

MIT. See [LICENSE](/Users/drewroyster/Documents/pipecat-openai-codex/LICENSE).

## Community Publishing

See [COMMUNITY_SUBMISSION.md](/Users/drewroyster/Documents/pipecat-openai-codex/COMMUNITY_SUBMISSION.md) for the remaining Pipecat community-listing steps.
