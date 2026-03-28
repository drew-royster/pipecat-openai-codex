from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import httpx
from openai import NOT_GIVEN, AsyncOpenAI, DefaultAsyncHttpxClient
from openai.types.chat.chat_completion import ChatCompletion
from openai.types.chat.chat_completion import Choice as ChatCompletionChoice
from openai.types.chat.chat_completion_chunk import (
    ChatCompletionChunk,
    ChoiceDelta,
)
from openai.types.chat.chat_completion_chunk import Choice as ChatCompletionChunkChoice
from openai.types.chat.chat_completion_message import ChatCompletionMessage
from openai.types.completion_usage import (
    CompletionTokensDetails,
    CompletionUsage,
    PromptTokensDetails,
)

from .auth import CodexAuthStore

DEFAULT_CODEX_BASE_URL = "https://chatgpt.com/backend-api/codex"


class CodexResponsesAdapterError(RuntimeError):
    pass


class CodexResponsesClient:
    def __init__(
        self,
        *,
        auth_store: CodexAuthStore,
        base_url: str = DEFAULT_CODEX_BASE_URL,
        http_client: Any = None,
    ):
        self._client = AsyncOpenAI(
            api_key=auth_store.get_access_token,
            base_url=base_url,
            http_client=http_client
            or DefaultAsyncHttpxClient(
                limits=httpx.Limits(
                    max_keepalive_connections=100,
                    max_connections=1000,
                    keepalive_expiry=None,
                )
            ),
        )
        self.responses = self._client.responses
        self.chat = SimpleNamespace(completions=CodexChatCompletionsAdapter(self.responses))

    async def close(self) -> None:
        await self._client.close()

    async def aclose(self) -> None:
        await self._client.close()


class CodexChatCompletionsAdapter:
    def __init__(self, responses_client: Any):
        self._responses_client = responses_client

    async def create(self, **kwargs: Any) -> Any:
        request = self._build_response_request(kwargs)
        stream = request.pop("stream", False)
        stream_manager = self._responses_client.stream(**request)

        if stream:
            return CodexChatCompletionStream(
                stream_manager=stream_manager,
                request_model=request["model"],
            )

        async with stream_manager as response_stream:
            response = await response_stream.get_final_response()
        return _response_to_chat_completion(response)

    def _build_response_request(self, chat_params: dict[str, Any]) -> dict[str, Any]:
        _reject_tools(chat_params)

        messages = list(chat_params.get("messages") or [])
        instructions_parts: list[str] = []
        input_items: list[dict[str, Any]] = []

        while messages and messages[0].get("role") in {"system", "developer"}:
            instructions_parts.append(_message_to_text(messages.pop(0)))

        for message in messages:
            input_items.append(_message_to_input_item(message))

        request = {
            "model": chat_params["model"],
            "stream": bool(chat_params.get("stream", False)),
            "store": False,
        }

        instructions = "\n\n".join(part for part in instructions_parts if part)
        if instructions:
            request["instructions"] = instructions

        if input_items:
            request["input"] = input_items
        elif instructions:
            request["input"] = [
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": ""}],
                }
            ]

        max_output_tokens = _pick_first_given(
            chat_params.get("max_output_tokens", NOT_GIVEN),
            chat_params.get("max_completion_tokens", NOT_GIVEN),
            chat_params.get("max_tokens", NOT_GIVEN),
        )
        if max_output_tokens is not NOT_GIVEN:
            request["max_output_tokens"] = max_output_tokens

        for key in ("service_tier", "temperature", "top_p", "user"):
            value = chat_params.get(key, NOT_GIVEN)
            if value is NOT_GIVEN or value is None:
                continue
            request[key] = value

        return request


class CodexChatCompletionStream:
    def __init__(self, *, stream_manager: Any, request_model: str):
        self._stream_manager = stream_manager
        self._request_model = request_model
        self._active_stream: Any = None
        self._started = False

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        if self._started:
            raise RuntimeError("Codex chat completion streams can only be consumed once.")

        self._started = True
        async with self._stream_manager as stream:
            self._active_stream = stream
            try:
                async for event in stream:
                    chunk = _stream_event_to_chunk(event, request_model=self._request_model)
                    if chunk is not None:
                        yield chunk
            finally:
                self._active_stream = None

    async def close(self) -> None:
        if self._active_stream is not None:
            await self._active_stream.close()
            self._active_stream = None

    async def aclose(self) -> None:
        await self.close()


def _pick_first_given(*values: Any) -> Any:
    for value in values:
        if value is not NOT_GIVEN and value is not None:
            return value
    return NOT_GIVEN


def _reject_tools(chat_params: dict[str, Any]) -> None:
    tools = chat_params.get("tools", NOT_GIVEN)
    if tools not in (NOT_GIVEN, None, []):
        raise CodexResponsesAdapterError("Tool calling is not supported by this Codex adapter.")

    tool_choice = chat_params.get("tool_choice", NOT_GIVEN)
    if tool_choice not in (NOT_GIVEN, None, "none"):
        raise CodexResponsesAdapterError("Tool calling is not supported by this Codex adapter.")


def _message_to_input_item(message: dict[str, Any]) -> dict[str, Any]:
    role = message.get("role")
    if role == "tool":
        raise CodexResponsesAdapterError("Tool messages are not supported by this Codex adapter.")
    if role not in {"user", "assistant", "system", "developer"}:
        raise CodexResponsesAdapterError(f"Unsupported chat message role: {role!r}")

    if message.get("tool_calls") or message.get("tool_call_id") or message.get("function_call"):
        raise CodexResponsesAdapterError("Tool calls are not supported by this Codex adapter.")

    text = _message_to_text(message)
    content_type = "output_text" if role == "assistant" else "input_text"
    item = {
        "type": "message",
        "role": role,
        "content": [{"type": content_type, "text": text}],
    }
    if role == "assistant":
        item["phase"] = "final_answer"
    return item


def _message_to_text(message: dict[str, Any]) -> str:
    content = message.get("content", "")
    if isinstance(content, str):
        return content
    if content is None:
        return ""
    if not isinstance(content, list):
        raise CodexResponsesAdapterError("Only text chat messages are supported by this Codex adapter.")

    parts: list[str] = []
    for part in content:
        if not isinstance(part, dict):
            raise CodexResponsesAdapterError(
                "Only text chat messages are supported by this Codex adapter."
            )

        part_type = part.get("type")
        if part_type in {"text", "input_text", "output_text"}:
            text = part.get("text")
            if not isinstance(text, str):
                raise CodexResponsesAdapterError("Text chat content must include a string `text`.")
            parts.append(text)
            continue

        if part_type == "refusal":
            refusal = part.get("refusal")
            if not isinstance(refusal, str):
                raise CodexResponsesAdapterError("Refusal content must include a string `refusal`.")
            parts.append(refusal)
            continue

        if part_type in {"image_url", "input_audio", "file"}:
            raise CodexResponsesAdapterError(
                "Only text chat messages are supported by this Codex adapter."
            )

        raise CodexResponsesAdapterError(
            f"Unsupported chat content part for this Codex adapter: {part_type!r}"
        )

    return "".join(parts)


def _stream_event_to_chunk(event: Any, *, request_model: str) -> ChatCompletionChunk | None:
    event_type = getattr(event, "type", None)

    if event_type == "response.output_text.delta":
        return _make_chat_chunk(
            chunk_id=getattr(event, "item_id", "codex-response"),
            created_at=0,
            model=request_model,
            content=getattr(event, "delta", ""),
        )

    if event_type in {"response.completed", "response.incomplete"}:
        response = getattr(event, "response", None)
        if response is None:
            raise CodexResponsesAdapterError("Codex Responses stream ended without a response payload.")
        return _make_chat_chunk(
            chunk_id=response.id,
            created_at=int(response.created_at),
            model=response.model,
            content="",
            finish_reason=_response_finish_reason(response),
            usage=_response_to_completion_usage(response),
        )

    if event_type == "response.failed":
        response = getattr(event, "response", None)
        error = getattr(response, "error", None) if response is not None else None
        message = getattr(error, "message", None) or "Codex Responses request failed."
        raise CodexResponsesAdapterError(message)

    if event_type and ("function_call" in event_type or "tool_call" in event_type):
        raise CodexResponsesAdapterError("Tool calling is not supported by this Codex adapter.")

    return None


def _make_chat_chunk(
    *,
    chunk_id: str,
    created_at: int,
    model: str,
    content: str,
    finish_reason: str | None = None,
    usage: CompletionUsage | None = None,
) -> ChatCompletionChunk:
    return ChatCompletionChunk(
        id=chunk_id,
        created=created_at,
        model=model,
        object="chat.completion.chunk",
        choices=[
            ChatCompletionChunkChoice(
                index=0,
                delta=ChoiceDelta(content=content, role="assistant"),
                finish_reason=finish_reason,
                logprobs=None,
            )
        ],
        usage=usage,
    )


def _response_to_chat_completion(response: Any) -> ChatCompletion:
    if getattr(response, "error", None) is not None:
        message = getattr(response.error, "message", None) or "Codex Responses request failed."
        raise CodexResponsesAdapterError(message)

    return ChatCompletion(
        id=response.id,
        created=int(response.created_at),
        model=response.model,
        object="chat.completion",
        choices=[
            ChatCompletionChoice(
                index=0,
                finish_reason=_response_finish_reason(response),
                logprobs=None,
                message=ChatCompletionMessage(role="assistant", content=response.output_text or ""),
            )
        ],
        usage=_response_to_completion_usage(response),
    )


def _response_finish_reason(response: Any) -> str:
    incomplete_details = getattr(response, "incomplete_details", None)
    reason = getattr(incomplete_details, "reason", None)
    if reason == "max_output_tokens":
        return "length"
    if reason == "content_filter":
        return "content_filter"
    return "stop"


def _response_to_completion_usage(response: Any) -> CompletionUsage | None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None

    input_details = getattr(usage, "input_tokens_details", None)
    output_details = getattr(usage, "output_tokens_details", None)

    cached_tokens = _get_detail_value(input_details, "cached_tokens")
    reasoning_tokens = _get_detail_value(output_details, "reasoning_tokens")

    return CompletionUsage(
        prompt_tokens=getattr(usage, "input_tokens", 0),
        completion_tokens=getattr(usage, "output_tokens", 0),
        total_tokens=getattr(usage, "total_tokens", 0),
        prompt_tokens_details=PromptTokensDetails(cached_tokens=cached_tokens),
        completion_tokens_details=CompletionTokensDetails(reasoning_tokens=reasoning_tokens),
    )


def _get_detail_value(details: Any, key: str) -> int | None:
    if details is None:
        return None
    if isinstance(details, dict):
        value = details.get(key)
    else:
        value = getattr(details, key, None)
    return value if isinstance(value, int) else None
