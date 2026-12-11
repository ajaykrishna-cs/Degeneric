"""Base model shared by every Degeneric contract."""

from pydantic import BaseModel, ConfigDict


class DegenericModel(BaseModel):
    """Strict base model for all contracts.

    ``extra="forbid"`` keeps contracts honest: an unexpected field is an error,
    not silently dropped. Strip surrounding whitespace on inbound strings so
    stored values are predictable.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )
