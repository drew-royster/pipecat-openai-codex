from __future__ import annotations

import os
from typing import Optional

from openai import NOT_GIVEN
from pipecat.adapters.services.open_ai_adapter import OpenAILLMInvocationParams
from pipecat.services.openai.base_llm import BaseOpenAILLMService

from .auth import CodexAuthStore
from .responses_adapter import DEFAULT_CODEX_BASE_URL, CodexResponsesClient

DEFAULT_CODEX_MODEL = "gpt-5.4-mini"


class OpenAICodexLLMService(BaseOpenAILLMService):
    Settings = BaseOpenAILLMService.Settings

    def __init__(
        self,
        *,
        model: Optional[str] = None,
        system_instruction: Optional[str] = None,
        service_tier: Optional[str] = None,
        params: Optional[BaseOpenAILLMService.InputParams] = None,
        settings: Optional[Settings] = None,
        auth_file: str | None = None,
        base_url: str | None = None,
        **kwargs,
    ):
        default_settings = self.Settings(
            model=os.getenv("OPENAI_CODEX_MODEL", DEFAULT_CODEX_MODEL),
            system_instruction=system_instruction,
            frequency_penalty=NOT_GIVEN,
            presence_penalty=NOT_GIVEN,
            seed=NOT_GIVEN,
            temperature=NOT_GIVEN,
            top_p=NOT_GIVEN,
            top_k=None,
            max_tokens=NOT_GIVEN,
            max_completion_tokens=NOT_GIVEN,
            filter_incomplete_user_turns=False,
            user_turn_completion_config=None,
            extra={},
        )

        if model is not None:
            default_settings.model = model

        if params is not None and not settings:
            default_settings.frequency_penalty = params.frequency_penalty
            default_settings.presence_penalty = params.presence_penalty
            default_settings.seed = params.seed
            default_settings.temperature = params.temperature
            default_settings.top_p = params.top_p
            default_settings.max_tokens = params.max_tokens
            default_settings.max_completion_tokens = params.max_completion_tokens
            if isinstance(params.extra, dict):
                default_settings.extra = params.extra

        if settings is not None:
            default_settings.apply_update(settings)

        self._codex_auth_store = CodexAuthStore(auth_file=auth_file)
        self._codex_base_url = base_url or os.getenv("OPENAI_CODEX_BASE_URL", DEFAULT_CODEX_BASE_URL)

        super().__init__(
            api_key=None,
            base_url=self._codex_base_url,
            organization=None,
            project=None,
            service_tier=service_tier,
            settings=default_settings,
            **kwargs,
        )

    def create_client(
        self,
        api_key=None,
        base_url=None,
        organization=None,
        project=None,
        default_headers=None,
        **kwargs,
    ):
        return CodexResponsesClient(
            auth_store=self._codex_auth_store,
            base_url=base_url or self._codex_base_url,
        )

    def build_chat_completion_params(self, params_from_context: OpenAILLMInvocationParams) -> dict:
        params = super().build_chat_completion_params(params_from_context)

        max_output_tokens = params.pop("max_completion_tokens", NOT_GIVEN)
        legacy_max_tokens = params.pop("max_tokens", NOT_GIVEN)
        if max_output_tokens is NOT_GIVEN:
            max_output_tokens = legacy_max_tokens

        for key in ("frequency_penalty", "presence_penalty", "seed", "stream_options"):
            params.pop(key, None)

        if max_output_tokens is not NOT_GIVEN:
            params["max_output_tokens"] = max_output_tokens

        cleaned: dict[str, object] = {}
        for key in (
            "model",
            "messages",
            "stream",
            "temperature",
            "top_p",
            "max_output_tokens",
            "service_tier",
            "tools",
            "tool_choice",
        ):
            if key not in params:
                continue

            value = params[key]
            if value is NOT_GIVEN or value is None:
                continue
            if key == "tools" and not value:
                continue
            if key == "tool_choice" and value == "none":
                continue
            cleaned[key] = value

        return cleaned
