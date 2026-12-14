import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class LLMTimeoutError(TimeoutError):
    pass


class LLMResponseError(RuntimeError):
    pass


@dataclass
class LLMResponse:
    content: str | None = None
    tool_calls: list[dict[str, Any]] | None = None


class RewriteToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rewritten_text: str = Field(min_length=1, max_length=500)
    style: str = Field(pattern=r"^(pun|sarcasm|absurd)$")


class OpenAICompatibleLLM:
    def __init__(
        self,
        url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.url = url if url is not None else os.getenv("LLM_URL", "").strip()
        self.model = model if model is not None else os.getenv("LLM_MODEL", "").strip()
        timeout_value = (
            timeout_seconds
            if timeout_seconds is not None
            else os.getenv("LLM_TIMEOUT_SECONDS", "30")
        )
        self.timeout_seconds = float(timeout_value)

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: dict[str, Any] | str | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        if not self.url:
            raise LLMResponseError("LLM_URL is not configured")
        if not self.model:
            raise LLMResponseError("LLM_MODEL is not configured")

        payload: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools is not None:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        if response_format is not None:
            payload["response_format"] = response_format

        request = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise LLMTimeoutError("LLM request timed out") from exc
            raise LLMResponseError("LLM server is unreachable") from exc
        except TimeoutError as exc:
            raise LLMTimeoutError("LLM request timed out") from exc

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError("LLM returned no choices")
        message = choices[0].get("message", {})
        return LLMResponse(
            content=message.get("content"),
            tool_calls=message.get("tool_calls"),
        )
