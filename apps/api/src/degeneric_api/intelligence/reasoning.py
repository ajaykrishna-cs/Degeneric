"""Model reasoning: one grouped request, strict parsing, graceful failure.

Every group is sent once, in one request. A group is a set of related findings,
so the model can connect them instead of repeating itself finding by finding.

The model never receives the report format it must fill in detail. It returns
plain fields; the orchestrator keeps the measured fields, the rule priority
floor and the principle references, and the validator checks the rest.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from degeneric_schemas import IngestionResult
from degeneric_schemas.intelligence import ReasoningInfo, WebsiteContext
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from degeneric_api.intelligence.knowledge import PRINCIPLES
from degeneric_api.intelligence.providers import ProviderError, ReasoningProvider, ReasoningRequest
from degeneric_api.intelligence.rules import FindingGroup, entry_for

PROMPT_VERSION = "1.0"
MAX_GROUPS = 12
MAX_PRINCIPLES = 12

SYSTEM_PROMPT = """\
You are the design reasoning layer of Degeneric, a website design audit tool.

You receive measured findings from a deterministic analysis, the likely page \
context, and a list of documented design principles. Write one recommendation \
per finding group.

Hard rules:
1. Use only the numbers and elements in the supplied findings. Never invent a \
measurement, a colour, a selector or a page element.
2. Do not contradict the evidence. If text is too small, do not suggest making \
it smaller.
3. Do not recommend changes unrelated to the group. Do not ask for a redesign.
4. A popular pattern is not automatically better. Intentional minimalism is not \
a defect.
5. Advice must fit the page context. Do not give commerce advice to an editorial \
page, or documentation advice to a shop.
6. Reference at least one supplied principle id per recommendation. Use only \
supplied ids.
7. The priority must be critical, high, medium or low. Use critical only for a \
measured accessibility or mobile layout failure. Never call a taste preference \
critical.
8. Confidence must be between 0 and 1 and must not exceed the lowest confidence \
of the findings you cite.

Reply with JSON only, in this shape:
{"recommendations": [{"group_id": "...", "title": "...", "interpretation": "...", \
"why_it_matters": "...", "suggested_improvement": "...", "expected_impact": "...", \
"priority": "...", "effort": "small|medium|large", "confidence": 0.0, \
"principle_ids": ["..."]}]}

Write in short, plain English. Do not use first person and do not talk about \
yourself. One recommendation per group id, and use every group id once.
"""


class DraftRecommendation(BaseModel):
    """Lenient model output. Strict contracts are built after validation."""

    model_config = ConfigDict(extra="ignore")

    group_id: str = Field(min_length=1, max_length=120)
    title: str = Field(default="", max_length=160)
    interpretation: str = Field(default="", max_length=1200)
    why_it_matters: str = Field(default="", max_length=1200)
    suggested_improvement: str = Field(default="", max_length=1200)
    expected_impact: str = Field(default="", max_length=600)
    priority: str | None = None
    effort: str | None = None
    confidence: float | None = None
    principle_ids: list[str] = Field(default_factory=list)


class ReasoningOutputError(ValueError):
    """The provider answered, but not with usable structured output."""


@dataclass(frozen=True)
class ReasoningOutcome:
    """Drafts plus the usage record for the report."""

    drafts: dict[str, DraftRecommendation]
    info: ReasoningInfo


def _finding_payload(finding) -> dict[str, object]:
    observed = json.dumps(finding.evidence.observed, default=str)[:700]
    return {
        "id": finding.id,
        "title": finding.title,
        "description": finding.description,
        "severity": finding.severity,
        "confidence": round(finding.confidence, 2),
        "method": finding.analysis_method,
        "evidence": observed,
        "elements": finding.evidence.elements[:5],
        "viewports": finding.evidence.viewports,
        "limitations": finding.limitations,
    }


def build_prompt(
    result: IngestionResult,
    context: WebsiteContext,
    groups: list[FindingGroup],
) -> str:
    """Build the single user message. The payload is JSON for stability."""
    selected = groups[:MAX_GROUPS]
    principle_ids = {
        principle_id for group in selected for principle_id in entry_for(group).principles
    } or {"consistency", "visual-hierarchy"}
    payload = {
        "page": {
            "title": (result.website.title or "")[:160],
            "description": (result.website.description or "")[:400],
            "language": result.website.language,
            "final_url": result.website.final_url,
            "context": {
                "primary_category": context.primary_category,
                "confidence": context.primary_confidence,
                "ambiguous": context.ambiguous,
                "alternatives": [
                    {"category": estimate.category, "confidence": estimate.confidence}
                    for estimate in context.alternatives
                ],
            },
        },
        "groups": [
            {
                "group_id": group.id,
                "dimension": group.dimension,
                "theme": group.theme,
                "findings": [_finding_payload(finding) for finding in group.findings[:5]],
            }
            for group in selected
        ],
        "principles": [
            {
                "id": PRINCIPLES[principle_id].id,
                "name": PRINCIPLES[principle_id].name,
                "supports": PRINCIPLES[principle_id].supports,
            }
            for principle_id in sorted(principle_ids)[:MAX_PRINCIPLES]
            if principle_id in PRINCIPLES
        ],
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def parse_drafts(text: str) -> list[DraftRecommendation]:
    """Read the model output. Anything that is not the agreed shape fails."""
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ReasoningOutputError("The model reply did not contain a JSON object.")
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        raise ReasoningOutputError("The model reply was not valid JSON.") from error
    if not isinstance(payload, dict):
        raise ReasoningOutputError("The model reply was not a JSON object.")
    items = payload.get("recommendations")
    if not isinstance(items, list) or not items:
        raise ReasoningOutputError("The model reply held no recommendations.")
    drafts: list[DraftRecommendation] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            drafts.append(DraftRecommendation.model_validate(item))
        except ValidationError:
            continue
    if not drafts:
        raise ReasoningOutputError("No recommendation in the reply matched the schema.")
    return drafts


def request_reasoning(
    provider: ReasoningProvider,
    result: IngestionResult,
    context: WebsiteContext,
    groups: list[FindingGroup],
) -> ReasoningOutcome:
    """Call the provider once. Failures leave the rules in charge."""
    base = ReasoningInfo(
        provider=getattr(provider, "name", "unknown"),
        model=getattr(provider, "model", None),
        prompt_version=PROMPT_VERSION,
    )
    if not groups:
        return ReasoningOutcome({}, base)
    if not getattr(provider, "available", True):
        return ReasoningOutcome(
            {},
            base.model_copy(
                update={"status": "unavailable", "error": "The provider is not configured."}
            ),
        )

    user = build_prompt(result, context, groups)
    request = ReasoningRequest(
        system=SYSTEM_PROMPT,
        user=user,
        max_output_tokens=max(600, min(2400, 180 * min(len(groups), MAX_GROUPS))),
    )
    try:
        response = provider.complete(request)
    except ProviderError as error:
        return ReasoningOutcome(
            {},
            base.model_copy(
                update={
                    "status": "failed",
                    "calls": 1,
                    "attempts": 1,
                    "error": str(error)[:500],
                }
            ),
        )
    except Exception as error:  # noqa: BLE001 - a provider bug must not stop the report
        return ReasoningOutcome(
            {},
            base.model_copy(
                update={"status": "failed", "calls": 1, "error": f"Provider failure: {error}"[:500]}
            ),
        )

    info = base.model_copy(
        update={
            "model": response.model or base.model,
            "status": "completed",
            "calls": 1,
            "attempts": response.attempts,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "estimated_cost_usd": response.cost_usd,
            "latency_ms": response.latency_ms,
        }
    )
    try:
        parsed = parse_drafts(response.text)
    except ReasoningOutputError as error:
        return ReasoningOutcome(
            {}, info.model_copy(update={"status": "failed", "error": str(error)})
        )

    known = {group.id for group in groups}
    drafts: dict[str, DraftRecommendation] = {}
    for draft in parsed:
        if draft.group_id not in known:
            continue
        drafts.setdefault(draft.group_id, draft)
    if not drafts:
        info = info.model_copy(
            update={
                "status": "failed",
                "error": "The model cited no known finding group.",
            }
        )
    return ReasoningOutcome(drafts, info)
