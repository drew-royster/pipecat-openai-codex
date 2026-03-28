# Local Text Example

This is the smallest possible smoke test for this repository. It sends one prompt through
`OpenAICodexLLMService` using Pipecat's `run_inference()` path and prints the reply.

## Run

Make sure `codex` is already signed in locally so `~/.codex/auth.json` exists.

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e .
python examples/local_text/bot.py "Reply with OK."
```

Optional flags:

- `--model gpt-5.4-mini`
- `--auth-file /path/to/auth.json`
- `--system "You are concise."`
