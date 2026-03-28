import os
import ssl

import certifi
from dotenv import load_dotenv
from loguru import logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.deepgram.flux.stt import DeepgramFluxSTTService
from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.turns.user_turn_strategies import ExternalUserTurnStrategies

from pipecat_openai_codex import OpenAICodexLLMService

print("Starting Pipecat Codex example server...")

load_dotenv(override=True)

_ca_bundle = certifi.where()
os.environ["SSL_CERT_FILE"] = _ca_bundle
os.environ["REQUESTS_CA_BUNDLE"] = _ca_bundle
os.environ["CURL_CA_BUNDLE"] = _ca_bundle

_orig_create_default_context = ssl.create_default_context


def _certifi_default_context(*args, **kwargs):
    kwargs.setdefault("cafile", _ca_bundle)
    return _orig_create_default_context(*args, **kwargs)


ssl.create_default_context = _certifi_default_context
ssl._create_default_https_context = _certifi_default_context

DEVICE_SAMPLE_RATE = 16000


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    logger.info("Starting Pipecat pipeline")

    llm = OpenAICodexLLMService(
        model=os.getenv("OPENAI_CODEX_MODEL", "gpt-5.4-mini"),
        system_instruction=os.getenv(
            "BOT_SYSTEM_PROMPT",
            (
                "You are a concise voice assistant running in a browser test client. "
                "Respond naturally, keep answers short by default, and do not use markdown."
            ),
        ),
    )

    stt = DeepgramFluxSTTService(api_key=require_env("DEEPGRAM_API_KEY"))
    tts = DeepgramTTSService(
        api_key=require_env("DEEPGRAM_API_KEY"),
        sample_rate=DEVICE_SAMPLE_RATE,
        settings=DeepgramTTSService.Settings(
            voice=os.getenv("DEEPGRAM_TTS_VOICE", "aura-2-helena-en"),
        ),
    )

    context = LLMContext()
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            user_turn_strategies=ExternalUserTurnStrategies(),
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Client connected")
        context.add_message(
            {
                "role": "developer",
                "content": "Say hello briefly, confirm audio is working, and ask how you can help.",
            }
        )
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Client disconnected")
        await task.cancel()

    runner = PipelineRunner(handle_sigint=runner_args.handle_sigint)
    await runner.run(task)


async def bot(runner_args: RunnerArguments):
    transport = await create_transport(
        runner_args,
        {
            "webrtc": lambda: TransportParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                audio_in_sample_rate=DEVICE_SAMPLE_RATE,
                audio_out_sample_rate=DEVICE_SAMPLE_RATE,
                audio_in_channels=1,
                audio_out_channels=1,
            ),
        },
    )
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
