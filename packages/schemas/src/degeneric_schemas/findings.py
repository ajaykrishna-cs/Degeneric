"""Finding and recommendation contracts.

A finding is an observation about the design. A recommendation is a suggested
change that answers one or more findings. They stay separate so a report can
state a problem without forcing a solution, and so several findings can share
one fix.
"""

from typing import Literal

from pydantic import Field

from degeneric_schemas.base import DegenericModel
from degeneric_schemas.evidence import Evidence

Dimension = Literal[
    "visual_identity",
    "typography",
    "layout",
    "colour",
    "components",
    "imagery",
    "content",
    "responsiveness",
    "accessibility",
]
FindingKind = Literal["measurable", "subjective"]
Priority = Literal["high", "medium", "low"]
Effort = Literal["small", "medium", "large"]


class DesignFinding(DegenericModel):
    """A single design problem or opportunity.

    ``kind`` separates objective problems from design opportunities:

    - ``measurable``: backed by a threshold or DOM fact; a defect.
    - ``subjective``: a judgement of intent; an opportunity, never a defect.
    """

    id: str = Field(min_length=1, max_length=64)
    dimension: Dimension
    kind: FindingKind
    title: str = Field(min_length=1, max_length=160)
    location: str = Field(min_length=1, max_length=300)
    evidence: list[Evidence] = Field(min_length=1)
    rationale: str = Field(min_length=1, max_length=2000)
    suggestion: str = Field(min_length=1, max_length=2000)
    priority: Priority
    effort: Effort
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class Recommendation(DegenericModel):
    """A concrete suggested change, linked to the findings it answers.

    ``measurable`` mirrors the findings: a recommendation that only answers
    subjective findings must not be presented as a defect to fix.
    """

    id: str = Field(min_length=1, max_length=64)
    finding_ids: list[str] = Field(min_length=1)
    title: str = Field(min_length=1, max_length=160)
    detail: str = Field(min_length=1, max_length=2000)
    priority: Priority
    effort: Effort
    measurable: bool = True
