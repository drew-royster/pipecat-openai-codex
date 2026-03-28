import unittest
from types import SimpleNamespace

from openai.types.responses.response import Response
from openai.types.responses.response_output_message import ResponseOutputMessage
from openai.types.responses.response_output_text import ResponseOutputText
from openai.types.responses.response_usage import ResponseUsage

from pipecat_openai_codex.responses_adapter import (
    CodexChatCompletionsAdapter,
    CodexResponsesAdapterError,
)


def make_response(*, text="hello", model="gpt-5.4-mini", incomplete_reason=None):
    return Response(
        id="resp_123",
        created_at=1.0,
        error=None,
        incomplete_details={"reason": incomplete_reason} if incomplete_reason else None,
        instructions=None,
        metadata=None,
        model=model,
        object="response",
        output=[
            ResponseOutputMessage(
                id="msg_123",
                role="assistant",
                type="message",
                status="completed",
                content=[
                    ResponseOutputText(
                        type="output_text",
                        text=text,
                        annotations=[],
                        logprobs=[],
                    )
                ],
            )
        ],
        parallel_tool_calls=False,
        temperature=None,
        tool_choice="none",
        tools=[],
        top_p=None,
        background=False,
        completed_at=2.0,
        conversation=None,
        max_output_tokens=None,
        max_tool_calls=None,
        previous_response_id=None,
        prompt=None,
        prompt_cache_key=None,
        prompt_cache_retention=None,
        reasoning=None,
        safety_identifier=None,
        service_tier=None,
        status="completed" if not incomplete_reason else "incomplete",
        text=None,
        truncation=None,
        usage=ResponseUsage(
            input_tokens=11,
            input_tokens_details={"cached_tokens": 3},
            output_tokens=5,
            output_tokens_details={"reasoning_tokens": 2},
            total_tokens=16,
        ),
        user=None,
    )


class FakeEventStream:
    def __init__(self, events, response=None):
        self._events = events
        self._response = response

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for event in self._events:
            yield event

    async def close(self):
        return None

    async def get_final_response(self):
        return self._response


class FakeStreamManager:
    def __init__(self, events, response=None):
        self._events = events
        self._response = response

    async def __aenter__(self):
        return FakeEventStream(self._events, response=self._response)

    async def __aexit__(self, exc_type, exc, exc_tb):
        return False


class FakeResponsesClient:
    def __init__(self, *, response=None, events=None):
        self.response = response
        self.events = events or []
        self.create_calls = []
        self.stream_calls = []

    async def create(self, **kwargs):
        self.create_calls.append(kwargs)
        return self.response

    def stream(self, **kwargs):
        self.stream_calls.append(kwargs)
        return FakeStreamManager(self.events, response=self.response)


class CodexResponsesAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_stream_request_maps_to_responses_api(self):
        fake_client = FakeResponsesClient(response=make_response(text="Hello there"))
        adapter = CodexChatCompletionsAdapter(fake_client)

        completion = await adapter.create(
            model="gpt-5.4-mini",
            stream=False,
            messages=[
                {"role": "system", "content": "System instruction"},
                {"role": "developer", "content": "Developer instruction"},
                {"role": "user", "content": "Hi"},
                {"role": "assistant", "content": "Hello there"},
            ],
            max_completion_tokens=42,
        )

        request = fake_client.stream_calls[0]
        self.assertEqual(request["instructions"], "System instruction\n\nDeveloper instruction")
        self.assertEqual(request["input"][0]["content"][0]["type"], "input_text")
        self.assertEqual(request["input"][1]["content"][0]["type"], "output_text")
        self.assertEqual(request["max_output_tokens"], 42)
        self.assertEqual(completion.choices[0].message.content, "Hello there")
        self.assertEqual(fake_client.create_calls, [])

    async def test_instructions_only_request_adds_empty_user_input(self):
        fake_client = FakeResponsesClient(response=make_response(text="Hello there"))
        adapter = CodexChatCompletionsAdapter(fake_client)

        await adapter.create(
            model="gpt-5.4-mini",
            stream=False,
            messages=[{"role": "developer", "content": "Say hello briefly"}],
        )

        request = fake_client.stream_calls[0]
        self.assertEqual(request["instructions"], "Say hello briefly")
        self.assertEqual(
            request["input"],
            [
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": ""}],
                }
            ],
        )

    async def test_stream_events_become_chat_completion_chunks(self):
        fake_client = FakeResponsesClient(
            events=[
                SimpleNamespace(type="response.output_text.delta", delta="Hel", item_id="item_1"),
                SimpleNamespace(type="response.output_text.delta", delta="lo", item_id="item_1"),
                SimpleNamespace(type="response.completed", response=make_response(text="Hello")),
            ]
        )
        adapter = CodexChatCompletionsAdapter(fake_client)

        stream = await adapter.create(
            model="gpt-5.4-mini",
            stream=True,
            messages=[{"role": "user", "content": "Say hello"}],
        )
        chunks = [chunk async for chunk in stream]

        self.assertEqual(chunks[0].choices[0].delta.content, "Hel")
        self.assertEqual(chunks[1].choices[0].delta.content, "lo")
        self.assertEqual(chunks[2].choices[0].finish_reason, "stop")

    async def test_rejects_tools(self):
        adapter = CodexChatCompletionsAdapter(FakeResponsesClient(response=make_response()))

        with self.assertRaises(CodexResponsesAdapterError):
            await adapter.create(
                model="gpt-5.4-mini",
                stream=False,
                messages=[{"role": "user", "content": "Hi"}],
                tools=[{"type": "function"}],
            )


if __name__ == "__main__":
    unittest.main()
