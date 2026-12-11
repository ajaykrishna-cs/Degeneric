"""Evidence contract: the proof behind a finding.

No finding is accepted without at least one evidence item. The validator in
the recommendation engine drops findings whose evidence does not support them.
"""

from typing import Any, Literal

from pydantic import Field

from degeneric_schemas.base import DegenericModel

EvidenceType = Literal["dom", "css", "metric", "pixels", "model"]
Scene = Literal["desktop", "mobile", "source"]


class Evidence(DegenericModel):
    """One observable fact that supports a finding.

    - ``dom``: a selector plus an element property.
    - ``css``: a rule or computed value.
    - ``metric``: a measured number and the threshold it is compared against.
    - ``pixels``: an image region, e.g. a bounding box on a screenshot.
    - ``model``: a model claim that cites other evidence ids.
    """

    id: str = Field(min_length=1, max_length=64)
    type: EvidenceType
    scene: Scene = "desktop"
    selector: str | None = Field(default=None, max_length=512)
    detail: dict[str, Any] = Field(default_factory=dict)
    source_stage: int = Field(ge=1, le=4)
