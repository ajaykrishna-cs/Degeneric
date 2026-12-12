"""Provider-independent reasoning interface.

A provider receives one prompt and returns text plus its usage. It never sees
the analysis types, so a different provider can replace it without touching
the reasoning layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class ProviderError(RuntimeError):
    """A provider call failed. The caller falls back to the rules."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class ReasoningRequest:
    """One structured reasoning request."""

    system: str
    user: str
    max_output_tokens: int = 1200
    temperature: float = 0.2


@dataclass(frozen=True)
class ProviderResponse:
    """The provider text and the usage it reports."""

    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    attempts: int = 1
    cost_usd: float = 0.0


@runtime_checkable
class ReasoningProvider(Protocol):
    """What every reasoning provider must offer."""

    name: str
    model: str

    @property
    def available(self) -> bool:
        """True when the provider has the configuration it needs."""

    def complete(self, request: ReasoningRequest) -> ProviderResponse:
        """Return model text, or raise :class:`ProviderError`."""
