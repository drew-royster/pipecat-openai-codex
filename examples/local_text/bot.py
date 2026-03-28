import argparse
import asyncio
import sys

from loguru import logger

logger.remove()
logger.add(sys.stderr, level="WARNING")

from pipecat.processors.aggregators.llm_context import LLMContext

from pipecat_openai_codex import CodexAuthError, OpenAICodexLLMService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a single Pipecat prompt using local Codex auth."
    )
    parser.add_argument("prompt", nargs="+", help="Prompt to send to the model.")
    parser.add_argument("--auth-file", default=None, help="Override OPENAI_CODEX_AUTH_FILE.")
    parser.add_argument("--model", default=None, help="Override OPENAI_CODEX_MODEL.")
    parser.add_argument(
        "--system",
        default="You are concise. Reply in plain text.",
        help="Optional system instruction.",
    )
    return parser.parse_args()


async def run_prompt(args: argparse.Namespace) -> str:
    llm = OpenAICodexLLMService(
        auth_file=args.auth_file,
        model=args.model,
        system_instruction=args.system,
    )
    context = LLMContext(messages=[{"role": "user", "content": " ".join(args.prompt)}])
    return await llm.run_inference(context) or ""


def main() -> None:
    args = parse_args()
    try:
        print(asyncio.run(run_prompt(args)))
    except CodexAuthError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
