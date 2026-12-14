"""Build a deterministic Improvement Report from an existing ActionPlan.

The report is a composition layer. It does not measure, rank or plan. It
groups the plan's tasks by their existing theme, attaches the evidence that
already exists, and keeps verified research, standards, practice and direct
measurement in separate evidence bases.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime

from degeneric_schemas import (
    ActionPlan,
    ActionTask,
    DesignAnalysis,
    DesignIntelligence,
    EngineInfo,
    ImprovementOpportunity,
    ImprovementReport,
    ImprovementSource,
    ImprovementSummary,
    IngestionResult,
    MeasurementBasis,
    PracticeBasis,
    ResearchBasis,
    ResearchReference,
    ScreenshotReport,
    StandardBasis,
    UnverifiedReference,
    VisualEvidenceRef,
)

from degeneric_api.improvement.limitations import input_limitations
from degeneric_api.improvement.selection import (
    DEFAULT_SELECTION_LIMIT,
    build_selection,
    default_candidates,
)
from degeneric_api.intelligence.knowledge import PLAYBOOK
from degeneric_api.research import REGISTRY, ResearchRegistry


@dataclass(frozen=True)
class ReportInput:
    """Everything the report needs, already produced by an earlier phase."""

    source: ImprovementSource
    action_plan: ActionPlan
    analysis: DesignAnalysis | None = None
    intelligence: DesignIntelligence | None = None
    result: IngestionResult | None = None
    screenshot: ScreenshotReport | None = None
    page_results: tuple[tuple[str, IngestionResult], ...] = ()
    page_labels: tuple[str, ...] = ()
    inspected_files: tuple[str, ...] = ()


def build_improvement_report(
    data: ReportInput,
    *,
    registry: ResearchRegistry = REGISTRY,
    generated_at: datetime | None = None,
) -> ImprovementReport:
    """Compose a report without adding findings, measurements or priority."""
    groups = _group_tasks(data.action_plan)
    selected = groups[:5]

    opportunities: list[ImprovementOpportunity] = []
    verified_references: list[ResearchReference] = []
    unverified_references: list[UnverifiedReference] = []
    visual_evidence: list[VisualEvidenceRef] = []

    for tasks in selected:
        bases, verified, unverified = _evidence_bases(tasks, registry)
        opportunity = _opportunity(tasks, data, bases)
        opportunities.append(opportunity)
        verified_references.extend(verified)
        unverified_references.extend(unverified)
        visual_evidence.extend(opportunity.visual_evidence)

    verified_references = _dedupe_references(verified_references)[:50]
    unverified_references = _dedupe_unverified(unverified_references)[:50]
    visual_evidence = _dedupe_visual(visual_evidence)

    represented = {
        task_id for opportunity in opportunities for task_id in opportunity.task_ids
    }
    remaining = len(data.action_plan.tasks) - len(represented)
    selection = build_selection(data.action_plan, mode="conservative")
    defaults_truncated = any(
        len(default_candidates(data.action_plan, mode)) > DEFAULT_SELECTION_LIMIT
        for mode in ("conservative", "ambitious")
    )
    has_practice = any(
        isinstance(basis, PracticeBasis)
        for opportunity in opportunities
        for basis in opportunity.evidence_bases
    )

    summary = ImprovementSummary(
        headline=_headline(
            len(data.action_plan.tasks), len(opportunities), remaining
        ),
        task_count=len(data.action_plan.tasks),
        opportunity_count=len(opportunities),
        remaining_task_count=remaining,
        verified_reference_count=len(verified_references),
        unverified_reference_count=len(unverified_references),
        default_selected_ids=selection.selected_task_ids,
    )
    limitations = _report_limitations(
        data,
        opportunities,
        remaining,
        unverified_references,
        has_practice,
        defaults_truncated=defaults_truncated,
    )
    engine = EngineInfo(
        name="degeneric-improvement",
        version="1.0.0",
        prompt_versions={"research_registry": registry.version},
    )

    return ImprovementReport(
        id=f"{data.action_plan.id}-improvement"[:96],
        input_type=data.source.input_type,
        mode=selection.mode,
        source=data.source,
        summary=summary,
        selection=selection,
        opportunities=opportunities,
        verified_references=verified_references,
        unverified_references=unverified_references,
        action_plan=data.action_plan,
        intelligence=data.intelligence,
        context=data.intelligence.context if data.intelligence is not None else None,
        visual_evidence=visual_evidence,
        limitations=limitations,
        engine=engine,
        generated_at=generated_at or datetime.now(UTC),
    )


def _group_tasks(plan: ActionPlan) -> list[list[ActionTask]]:
    """Group only tasks whose existing descriptions are the same.

    A shared theme is not enough. Two tasks can share a theme and still need
    different titles, reasons or changes. The signature below keeps those
    tasks apart, so the first task's words never stand in for another task.
    A task without a theme is always its own group.
    """
    by_id = {task.id: task for task in plan.tasks}
    groups: dict[tuple[object, ...], list[ActionTask]] = {}
    order: list[tuple[object, ...]] = []
    for task_id in plan.summary.recommended_order:
        task = by_id[task_id]
        if task.theme is None:
            key: tuple[object, ...] = ("task", task.id)
        else:
            key = (
                "theme",
                task.theme,
                task.dimension,
                task.title,
                task.why_it_matters,
                task.expected_outcome,
                task.priority,
                tuple(task.recommendation_ids),
                tuple(task.implementation_steps),
            )
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(task)
    return [groups[key] for key in order]


def _measurement_basis(tasks: list[ActionTask]) -> MeasurementBasis:
    evidence = []
    seen: set[tuple[str, str]] = set()
    for task in tasks:
        for item in task.evidence:
            key = (item.finding_id, item.page_url or "")
            if key in seen:
                continue
            seen.add(key)
            evidence.append(item)

    finding_ids = list(dict.fromkeys(item.finding_id for item in evidence))[:30]
    viewports = sorted({viewport for item in evidence for viewport in item.viewports})[:6]
    method = evidence[0].analysis_method if evidence else "deterministic"
    parts = []
    for item in evidence[:3]:
        observed = (
            json.dumps(item.observed, sort_keys=True, default=str)
            if item.observed
            else "no numeric observation"
        )
        parts.append(f"{item.title}: {observed[:180]}")
    summary = "; ".join(parts)[:600] or "Measured finding."

    return MeasurementBasis(
        finding_ids=finding_ids,
        summary=summary,
        viewports=viewports,
        analysis_method=method,
    )


def _practice_basis(theme: str, task: ActionTask) -> PracticeBasis:
    entry = PLAYBOOK.get(theme)
    if entry is not None:
        return PracticeBasis(
            practice_type="design_principle",
            name=entry.title[:200],
            note=entry.improvement[:800],
            principle_id=entry.principles[0] if entry.principles else None,
            limitations=["This is design practice, not a controlled study."],
        )
    note = (
        task.implementation_steps[0]
        if task.implementation_steps
        else task.expected_outcome
    )
    return PracticeBasis(
        practice_type="engineering_recommendation",
        name="Review the measured pattern",
        note=note[:800],
        limitations=["No verified research or standard is linked to this theme."],
    )


def _evidence_bases(
    tasks: list[ActionTask], registry: ResearchRegistry
) -> tuple[list, list[ResearchReference], list[UnverifiedReference]]:
    primary = tasks[0]
    theme = primary.theme or f"{primary.dimension}:general"
    bases: list = [_measurement_basis(tasks)]
    verified: list[ResearchReference] = []
    unverified = list(registry.unverified_references_for_theme(theme))

    for reference in registry.verified_references_for_theme(theme):
        if (
            reference.source_type == "standard"
            and reference.claim_kind == "normative"
            and reference.locator.criterion
        ):
            bases.append(StandardBasis(reference=reference))
            verified.append(reference)
        elif (
            reference.source_type != "standard"
            and reference.study_design in {"experiment", "observational", "review"}
            and reference.claim_kind in {"causal", "associative"}
            and reference.locator.present
        ):
            bases.append(ResearchBasis(reference=reference))
            verified.append(reference)
        else:
            reason = (
                "This verified reference is not used as research or standard "
                "support."
            )
            if (
                reference.study_design in {"experiment", "observational", "review"}
                and reference.claim_kind in {"causal", "associative"}
                and not reference.locator.present
            ):
                reason = (
                    "This research claim has no locator, so it is not used as "
                    "research support."
                )
            elif reference.source_type == "standard" and not reference.locator.criterion:
                reason = (
                    "This standard reference has no criterion locator, so it is "
                    "not used as standard support."
                )
            bases.append(
                PracticeBasis(
                    practice_type="design_principle",
                    name=reference.title[:200],
                    note=reference.claim[:800],
                    limitations=[reason, *reference.limitations[:7]],
                )
            )

    has_verified_support = any(
        isinstance(basis, (ResearchBasis, StandardBasis)) for basis in bases
    )
    has_practice = any(isinstance(basis, PracticeBasis) for basis in bases)
    if not has_verified_support and not has_practice:
        bases.append(_practice_basis(theme, primary))

    return bases, verified, unverified


def _recommended_change(
    task: ActionTask, intelligence: DesignIntelligence | None
) -> str:
    if intelligence is not None:
        by_id = {item.id: item for item in intelligence.recommendations}
        for recommendation_id in task.recommendation_ids:
            recommendation = by_id.get(recommendation_id)
            if recommendation is not None and recommendation.suggested_improvement:
                return recommendation.suggested_improvement[:1000]
    if task.implementation_steps:
        return " ".join(task.implementation_steps[:2])[:1000]
    return task.expected_outcome[:1000]


def _visual_evidence(
    data: ReportInput, tasks: list[ActionTask]
) -> list[VisualEvidenceRef]:
    finding_ids = list(
        dict.fromkeys(
            item.finding_id for task in tasks for item in task.evidence
        )
    )[:20]
    refs: list[VisualEvidenceRef] = []

    if data.screenshot is not None:
        refs.append(
            VisualEvidenceRef(
                kind="image",
                label="Uploaded screenshot",
                url=data.screenshot.asset.image_url,
                finding_ids=finding_ids,
            )
        )
    if data.result is not None:
        for viewport, capture in data.result.captures.items():
            if capture.screenshot_url:
                refs.append(
                    VisualEvidenceRef(
                        kind="page_capture",
                        label=f"{viewport} capture",
                        url=capture.screenshot_url,
                        finding_ids=finding_ids,
                        viewport=viewport,
                    )
                )
    for label, result in data.page_results:
        for viewport, capture in result.captures.items():
            if capture.screenshot_url:
                refs.append(
                    VisualEvidenceRef(
                        kind="page_capture",
                        label=f"{label[:120]} · {viewport}"[:200],
                        url=capture.screenshot_url,
                        finding_ids=finding_ids,
                        viewport=viewport,
                    )
                )
    return refs[:10]


def _opportunity(
    tasks: list[ActionTask],
    data: ReportInput,
    bases: list,
) -> ImprovementOpportunity:
    primary = tasks[0]
    task_ids = [task.id for task in tasks]
    recommendation_ids = list(
        dict.fromkeys(
            recommendation_id
            for task in tasks
            for recommendation_id in task.recommendation_ids
        )
    )[:8]
    affected_pages = list(
        dict.fromkeys(page for task in tasks for page in task.affected_pages)
    )[:10]
    acceptance = list(
        dict.fromkeys(
            criterion for task in tasks for criterion in task.acceptance_criteria
        )
    )[:8]
    limitations = list(
        dict.fromkeys(note for task in tasks for note in task.limitations)
    )
    finding_ids = {item.finding_id for task in tasks for item in task.evidence}
    if len(finding_ids) > 30:
        limitations.insert(
            0,
            "Only the first 30 measured evidence references are summarized "
            "here. The full action plan keeps every reference.",
        )
    methods = {item.analysis_method for task in tasks for item in task.evidence}
    if len(methods) > 1:
        limitations.append(
            "This group combines evidence from more than one analysis method."
        )
    limitations = limitations[:10]
    verification = (
        "manual"
        if any(task.verification == "manual" for task in tasks)
        else "reanalysis"
    )

    return ImprovementOpportunity(
        task_id=primary.id,
        task_ids=task_ids,
        title=primary.title,
        dimension=primary.dimension,
        priority=primary.priority,
        why_it_matters=primary.why_it_matters,
        recommended_change=_recommended_change(primary, data.intelligence),
        evidence_bases=bases,
        recommendation_ids=recommendation_ids,
        expected_outcome=primary.expected_outcome,
        acceptance_criteria=acceptance,
        verification=verification,
        affected_pages=affected_pages,
        limitations=limitations,
        visual_evidence=_visual_evidence(data, tasks),
        anchor=f"action-{primary.id}",
    )


def _dedupe_references(
    references: list[ResearchReference],
) -> list[ResearchReference]:
    seen: set[tuple[str, str]] = set()
    result = []
    for reference in references:
        key = (reference.source_id, reference.claim_id)
        if key in seen:
            continue
        seen.add(key)
        result.append(reference)
    return result


def _dedupe_unverified(
    references: list[UnverifiedReference],
) -> list[UnverifiedReference]:
    seen: set[tuple[str, str]] = set()
    result = []
    for reference in references:
        key = (reference.source_id, reference.claim_id)
        if key in seen:
            continue
        seen.add(key)
        result.append(reference)
    return result


def _dedupe_visual(refs: list[VisualEvidenceRef]) -> list[VisualEvidenceRef]:
    merged: dict[tuple[str, str | None, str | None, str], VisualEvidenceRef] = {}
    order: list[tuple[str, str | None, str | None, str]] = []
    for ref in refs:
        key = (ref.kind, ref.url, ref.viewport, ref.label)
        if key not in merged:
            merged[key] = ref
            order.append(key)
            continue
        existing = merged[key]
        finding_ids = list(
            dict.fromkeys([*existing.finding_ids, *ref.finding_ids])
        )[:20]
        merged[key] = existing.model_copy(update={"finding_ids": finding_ids})
    return [merged[key] for key in order][:10]


def _headline(task_count: int, opportunity_count: int, remaining: int) -> str:
    if task_count == 0:
        return "No measured finding produced an actionable improvement."
    if remaining:
        return (
            f"{task_count} measured issues are ready to address. The first "
            f"{opportunity_count} are shown; {remaining} more are in the full plan."
        )
    if opportunity_count == 1:
        return "1 measured issue is ready to address."
    return (
        f"{task_count} measured issues are ready to address. All "
        f"{opportunity_count} are shown."
    )


def _report_limitations(
    data: ReportInput,
    opportunities: list[ImprovementOpportunity],
    remaining: int,
    unverified: list[UnverifiedReference],
    has_practice: bool,
    *,
    defaults_truncated: bool,
) -> list[str]:
    page_labels = data.page_labels
    if not page_labels and data.source.input_type == "multi_page":
        page_labels = (data.source.label,)
    inspected_files = data.inspected_files
    if not inspected_files and data.analysis is not None:
        inspected_files = tuple(data.analysis.project_pages)

    notes = list(
        input_limitations(
            data.source.input_type,
            label=data.source.label,
            page_labels=page_labels,
            inspected_files=inspected_files,
        )
    )
    notes.extend(data.action_plan.limitations)
    if data.screenshot is not None:
        notes.extend(data.screenshot.limitations[:4])
    if remaining:
        notes.append(
            f"The report shows {len(opportunities)} grouped improvements. "
            f"{remaining} more task(s) are in the full action plan."
        )
    if any(len(opportunity.task_ids) > 12 for opportunity in opportunities):
        notes.append(
            "Some opportunities group more than 12 tasks. The report keeps "
            "every task id; the default selection is limited to 12."
        )
    if defaults_truncated:
        notes.append(
            "The automatic selection is limited to 12 tasks. Select or clear "
            "improvements below to choose which ones."
        )
    if unverified:
        notes.append(
            "Some linked references are partial or unverified. They are listed "
            "separately and are not used as support."
        )
    if has_practice:
        notes.append(
            "Some opportunities use design practice or direct measurement "
            "because no verified research or standard is linked to their theme."
        )
    return list(dict.fromkeys(notes))[:12]
