"""OpenAI-compatible chat completions provider.

One small HTTP client covers any service that speaks the
``POST {base_url}/chat/completions`` shape, including hosted gateways and a
local model server. It uses the standard library only: no SDK, no new runtime
dependency.

Cost is an estimate from configured prices per million tokens. Set the prices
to zero when the provider does not charge per token; the report then shows a
zero estimate instead of a wrong one.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from degeneric_api.intelligence.providers.base import (
    ProviderError,
    ProviderResponse,
    ReasoningRequest,
)

USER_AGENT = "degeneric-intelligence/0.4"


class OpenAICompatibleProvider:
    """A chat-completions provider configured from settings."""

    name = "openai_compatible"

    def __init__(
        self,
        *,
        api_key: str | None,
        model: str,
        base_url: str,
        timeout_seconds: int = 20,
        max_retries: int = 1,
        input_cost_per_million: float = 0.0,
        output_cost_per_million: float = 0.0,
    ) -> None:
        self._api_key = api_key or ""
        self.model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._input_cost = input_cost_per_million
        self._output_cost = output_cost_per_million

    @property
    def available(self) -> bool:
        return bool(self._api_key and self.model and self._base_url)

    def complete(self, request: ReasoningRequest) -> ProviderResponse:
        if not self.available:
            raise ProviderError("The provider is not configured.", retryable=False)
        body = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
                "temperature": request.temperature,
                "max_tokens": request.max_output_tokens,
                "response_format": {"type": "json_object"},
            }
        ).encode("utf-8")

        last_error: ProviderError | None = None
        started = time.monotonic()
        for attempt in range(1, self._max_retries + 2):
            try:
                payload = self._post(body)
                self._raise_for_error(payload)
                text = _content(payload)
                usage = payload.get("usage") or {}
                input_tokens = int(usage.get("prompt_tokens") or 0)
                output_tokens = int(usage.get("completion_tokens") or 0)
                return ProviderResponse(
                    text=text,
                    model=str(payload.get("model") or self.model),
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    latency_ms=int((time.monotonic() - started) * 1000),
                    attempts=attempt,
                    cost_usd=self._cost(input_tokens, output_tokens),
                )
            except ProviderError as error:
                last_error = error
                if not error.retryable or attempt > self._max_retries:
                    break
                time.sleep(min(0.4 * attempt, 1.0))
        raise last_error or ProviderError("The provider returned no output.")

    def _post(self, body: bytes) -> dict:
        request = urllib.request.Request(
            f"{self._base_url}/chat/completions",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read(1_000_000).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            retryable = error.code == 429 or error.code >= 500
            raise ProviderError(
                f"The provider returned HTTP {error.code}.", retryable=retryable
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ProviderError(f"The provider did not answer: {error}.", retryable=True) from error
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ProviderError("The provider returned unreadable JSON.") from error
        if not isinstance(payload, dict):
            raise ProviderError("The provider returned an unexpected payload.")
        return payload

    @staticmethod
    def _raise_for_error(payload: dict) -> None:
        if payload.get("error"):
            message = payload["error"]
            if isinstance(message, dict):
                message = message.get("message", "unknown error")
            raise ProviderError(f"The provider reported an error: {message}.")

    def _cost(self, input_tokens: int, output_tokens: int) -> float:
        cost = (
            input_tokens / 1_000_000 * self._input_cost
            + output_tokens / 1_000_000 * self._output_cost
        )
        return round(cost, 6)


def _content(payload: dict) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ProviderError("The provider returned no choices.")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, list):
        # Some providers return content parts instead of one string.
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    if not isinstance(content, str) or not content.strip():
        raise ProviderError("The provider returned an empty message.")
    return content.strip()
