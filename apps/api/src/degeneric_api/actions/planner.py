"""Deterministic action-plan builder (Phase 9).

The planner reads existing findings and recommendations. It does not measure
anything, change a measured value or add a finding.

Grouping rule: one task answers one theme. The Phase 4 rules already group
related findings by theme, so their recommendations are the preferred source.
When recommendations are absent, the planner groups the findings directly with
the same theme function.

Prioritisation rule: start from the finding severity and the recommendation
priority, then apply three transparent adjustments:

- a mobile accessibility or reflow finding is raised to high;
- a difference that repeats on two or more pages is raised to at least medium;
- a task that rests on low-confidence evidence is kept at medium or below.

The recommended order puts high-priority work first and a dependency before the
task that needs it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from degeneric_schemas import (
    ActionEvidence,
    ActionPlan,
    ActionPlanSummary,
    ActionTask,
    DesignAnalysis,
    DesignIntelligence,
    DesignRecommendation,
    EngineInfo,
    MultiPageComparison,
    MultiPageFinding,
)
from degeneric_schemas.action_plan import ActionInputType
from degeneric_schemas.design_analysis import AnalysisFinding
from degeneric_schemas.findings import Dimension

from degeneric_api.actions.playbook import (
    DEPENDS_ON,
    MULTI_THEME_BY_TITLE,
    template_for,
)
from degeneric_api.intelligence.rules import DIMENSION_ORDER, group_findings, theme_for

ENGINE_NAME = "degeneric-action-plan"
ENGINE_VERSION = "0.9.0"
MAX_TASKS = 30

PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
PRIORITY_ORDER = ("high", "medium", "low")
EFFORT_ORDER = ("small", "medium", "large")
SEVERITY_TO_PRIORITY = {"high": "high", "medium": "medium", "low": "low"}


@dataclass(frozen=True)
class _SourceFinding:
    """One finding and the page it came from (when it has one)."""

    finding: AnalysisFinding | MultiPageFinding
    page_url: str | None = None


@dataclass
class _Group:
    """Findings that one task answers."""

    theme: str
    dimension: Dimension
    sources: list[_SourceFinding] = field(default_factory=list)
    recommendations: list[DesignRecommendation] = field(default_factory=list)
    extra_pages: list[str] = field(default_factory=list)

    @property
    def primary(self) -> DesignRecommendation | None:
        return self.recommendations[0] if self.recommendations else None

    @property
    def first_finding(self) -> AnalysisFinding | MultiPageFinding:
        return self.sources[0].finding


def _confidence(sources: list[_SourceFinding]) -> float:
    return min((source.finding.confidence for source in sources), default=0.0)


def _worst_severity(sources: list[_SourceFinding]) -> str:
    return max(
        (source.finding.severity for source in sources),
        key=lambda severity: -PRIORITY_RANK[SEVERITY_TO_PRIORITY[severity]],
    )


def _single_theme(finding: AnalysisFinding) -> str:
    return theme_for(finding)


def _multi_theme(finding: MultiPageFinding) -> str:
    return MULTI_THEME_BY_TITLE.get(finding.title, f"multi:{finding.dimension}")


def _collect_single(
    analysis: DesignAnalysis,
    intelligence: DesignIntelligence | None,
    *,
    page_url: str | None,
) -> tuple[dict[str, _Group], list[str]]:
    """Group one analysis by theme. Return the groups and omitted notes."""
    groups: dict[str, _Group] = {}
    notes: list[str] = []
    known = {finding.id: finding for finding in analysis.findings}

    if intelligence is not None and intelligence.recommendations:
        used: set[str] = set()
        for recommendation in intelligence.recommendations:
            findings = [
                known[finding_id]
                for finding_id in recommendation.finding_ids
                if finding_id in known
            ]
            if not findings:
                notes.append(
                    f"Recommendation '{recommendation.title}' was omitted because it references "
                    "no finding in this analysis."
                )
                continue
            theme = _single_theme(findings[0])
            group = groups.setdefault(
                theme,
                _Group(theme=theme, dimension=findings[0].dimension),
            )
            for finding in findings:
                if finding.id not in used:
                    group.sources.append(_SourceFinding(finding, page_url))
                    used.add(finding.id)
            group.recommendations.append(recommendation)
        uncovered = len(known) - len(used)
        if uncovered:
            notes.append(
                f"{uncovered} finding(s) had no recommendation, so no task was written for them."
            )
        return groups, notes

    for finding_group in group_findings(analysis.findings):
        group = _Group(
            theme=finding_group.theme,
            dimension=finding_group.dimension,
            sources=[_SourceFinding(finding, page_url) for finding in finding_group.findings],
        )
        groups[group.theme] = group
    return groups, notes


def _merge(groups: dict[str, _Group], incoming: dict[str, _Group]) -> None:
    for theme, group in incoming.items():
        existing = groups.get(theme)
        if existing is None:
            groups[theme] = group
            continue
        existing.sources.extend(group.sources)
        existing.recommendations.extend(group.recommendations)


def _priority(
    group: _Group,
    *,
    input_type: ActionInputType,
    affected_pages: list[str],
) -> tuple[str, str]:
    """Return the task priority and the reason a reader can check."""
    recommendation = group.primary
    if recommendation is not None:
        base = (
            "high"
            if recommendation.priority in {"critical", "high"}
            else recommendation.priority
        )
        reasons = [recommendation.priority_reason]
    else:
        base = SEVERITY_TO_PRIORITY[_worst_severity(group.sources)]
        reasons = [f"Measured severity {_worst_severity(group.sources)}."]

    mobile_evidence = any(
        "mobile" in source.finding.evidence.viewports for source in group.sources
    )
    if (
        mobile_evidence
        and group.dimension in {"responsiveness", "accessibility"}
        and PRIORITY_RANK[base] > PRIORITY_RANK["high"]
    ):
        base = "high"
        reasons.append("The evidence includes the mobile viewport.")

    if (
        input_type == "multi_page"
        and len(affected_pages) >= 2
        and group.dimension
        in {"typography", "colour", "components", "layout", "accessibility"}
        and PRIORITY_RANK[base] > PRIORITY_RANK["medium"]
    ):
        base = "medium"
        reasons.append(f"The difference repeats on {len(affected_pages)} pages.")

    lowest_confidence = _confidence(group.sources)
    if lowest_confidence < 0.45 and base == "high":
        accessibility_failure = (
            group.dimension == "accessibility" and _worst_severity(group.sources) == "high"
        )
        if not accessibility_failure:
            base = "medium"
            reasons.append(
                "The evidence confidence is low, so the task is not raised above medium."
            )

    reason = " ".join(reason for reason in reasons if reason).strip()
    return base, reason[:500]


def _affected_pages(
    group: _Group, fallback_pages: list[str]
) -> list[str]:
    pages: list[str] = []
    for source in group.sources:
        if source.page_url and source.page_url not in pages:
            pages.append(source.page_url)
    for page in group.extra_pages:
        if page and page not in pages:
            pages.append(page)
    if not pages:
        pages.extend(fallback_pages)
    return pages[:10]


def _steps(group: _Group, *, input_type: ActionInputType, pages: list[str]) -> list[str]:
    template = template_for(group.theme)
    steps = list(template.implementation_steps)
    count = len(group.sources)
    if count > 1:
        steps.insert(
            0,
            f"Review the {count} measured findings in Evidence; this task answers all of them.",
        )
    if input_type == "screenshot":
        steps.append(
            "Use the screenshot to locate the matching element in the page. No selector, "
            "component name or source file was inspected."
        )
    elif input_type == "project":
        steps.append(
            "Search the inspected source files listed under Affected pages for the relevant "
            "markup or style rule. The analysis does not know which file renders a given element."
        )
    elif input_type == "multi_page" and not group.theme.startswith("multi:"):
        steps.append(
            "Apply the change on each affected page: "
            + ", ".join(pages[:5])
            + ("." if len(pages) <= 5 else ", and the other affected pages.")
        )
    return steps[:12]


def _acceptance(
    group: _Group, *, input_type: ActionInputType
) -> list[str]:
    template = template_for(group.theme)
    criteria = list(template.acceptance_criteria)
    if template.verification == "reanalysis":
        target = group.first_finding.title
        if input_type == "screenshot":
            criteria.append(
                f'Upload a new screenshot of the same page and confirm that "{target}" is no '
                "longer reported, where the measurement is available."
            )
        elif input_type == "project":
            criteria.append(
                f'Re-analyse the updated project and confirm that "{target}" is no longer '
                "reported, where the measurement is available."
            )
        elif input_type == "multi_page":
            criteria.append(
                f'Run the multi-page analysis again and confirm that "{target}" is no longer '
                "reported on the affected pages."
            )
        else:
            criteria.append(
                f'Run Degeneric on the same page again and confirm that "{target}" is no '
                "longer reported, where the measurement is available."
            )
    criteria.append(
        "Implementation is complete only when these conditions are observed. Following the "
        "steps is not proof."
    )
    return criteria[:8]


def _limitations(group: _Group, *, input_type: ActionInputType) -> list[str]:
    template = template_for(group.theme)
    notes = list(template.limitations)
    if input_type == "screenshot":
        notes.append(
            "The input is one image. No markup, CSS, component name or source path was read."
        )
    elif input_type == "project":
        notes.append(
            "The project was read as static source. Runtime layout and computed styles were "
            "not measured."
        )
    elif input_type == "multi_page":
        notes.append(
            "Pages are assumed to belong to one site. A deliberate template difference can "
            "explain a measured difference."
        )
    else:
        notes.append("Only the captured page was analysed. Other pages of the site may differ.")
    if _confidence(group.sources) < 0.45:
        notes.append(
            f"The supporting evidence has {round(_confidence(group.sources) * 100)}% confidence. "
            "Check the pattern by eye before changing code."
        )
    return notes[:10]


def _task(
    group: _Group,
    *,
    input_type: ActionInputType,
    fallback_pages: list[str],
    dependency_ids: dict[str, str],
) -> ActionTask:
    template = template_for(group.theme)
    recommendation = group.primary
    pages = _affected_pages(group, fallback_pages)
    priority, reason = _priority(group, input_type=input_type, affected_pages=pages)
    effort = recommendation.effort if recommendation is not None else template.effort
    evidence = [
        ActionEvidence(
            finding_id=source.finding.id,
            dimension=source.finding.dimension,
            title=source.finding.title,
            observed=source.finding.evidence.observed,
            elements=source.finding.evidence.elements,
            viewports=source.finding.evidence.viewports,
            analysis_method=source.finding.analysis_method,
            page_url=source.page_url,
        )
        for source in group.sources
    ]
    dependencies = [
        dependency_ids[theme]
        for theme in DEPENDS_ON.get(group.theme, ())
        if theme in dependency_ids
    ]
    return ActionTask(
        id=f"task-{group.theme.replace(':', '-').replace('_', '-')}",
        title=recommendation.title if recommendation is not None else template.title,
        dimension=group.dimension,
        theme=group.theme,
        priority=priority,  # type: ignore[arg-type]
        effort=effort,
        priority_reason=reason or "Priority follows the measured severity.",
        why_it_matters=(
            recommendation.why_it_matters if recommendation is not None else template.why_it_matters
        ),
        evidence=evidence,
        recommendation_ids=[item.id for item in group.recommendations],
        affected_pages=pages,
        implementation_steps=_steps(group, input_type=input_type, pages=pages),
        expected_outcome=(
            recommendation.expected_impact
            if recommendation is not None
            else template.expected_outcome
        ),
        acceptance_criteria=_acceptance(group, input_type=input_type),
        dependencies=dependencies,
        limitations=_limitations(group, input_type=input_type),
        verification=template.verification,
    )


def _order(tasks: list[ActionTask]) -> list[str]:
    """Topological order with priority as the tie-breaker."""
    by_id = {task.id: task for task in tasks}
    remaining = set(by_id)
    done: list[str] = []
    while remaining:
        ready = [
            task
            for task in by_id.values()
            if task.id in remaining and all(dependency in done for dependency in task.dependencies)
        ]
        if not ready:
            # The schema rejects cycles, so this is only a defensive fallback.
            ready = [by_id[task_id] for task_id in remaining]
        ready.sort(
            key=lambda task: (
                PRIORITY_RANK[task.priority],
                DIMENSION_ORDER.get(task.dimension, 9),
                task.id,
            )
        )
        chosen = ready[0]
        done.append(chosen.id)
        remaining.remove(chosen.id)
    return done


def _finish(
    groups: dict[str, _Group],
    *,
    plan_id: str,
    input_type: ActionInputType,
    fallback_pages: list[str],
    limitations: list[str],
) -> ActionPlan:
    ordered_groups = sorted(
        groups.values(),
        key=lambda group: (
            PRIORITY_RANK[
                _priority(
                    group,
                    input_type=input_type,
                    affected_pages=_affected_pages(group, fallback_pages),
                )[0]
            ],
            DIMENSION_ORDER.get(group.dimension, 9),
            group.theme,
        ),
    )[:MAX_TASKS]
    dependency_ids = {
        group.theme: f"task-{group.theme.replace(':', '-').replace('_', '-')}"
        for group in ordered_groups
    }
    tasks = [
        _task(
            group,
            input_type=input_type,
            fallback_pages=fallback_pages,
            dependency_ids=dependency_ids,
        )
        for group in ordered_groups
    ]
    order = _order(tasks)
    by_id = {task.id: task for task in tasks}
    ordered_tasks = [by_id[task_id] for task_id in order]
    by_priority = {priority: 0 for priority in PRIORITY_ORDER}
    by_effort = {effort: 0 for effort in EFFORT_ORDER}
    for task in ordered_tasks:
        by_priority[task.priority] = by_priority.get(task.priority, 0) + 1
        by_effort[task.effort] = by_effort.get(task.effort, 0) + 1
    if not ordered_tasks:
        limitations = [
            *limitations,
            "No measured finding produced an actionable task. This is not a statement that the "
            "design is complete.",
        ]
    return ActionPlan(
        id=plan_id,
        input_type=input_type,
        tasks=ordered_tasks,
        summary=ActionPlanSummary(
            total=len(ordered_tasks),
            by_priority=by_priority,
            by_effort=by_effort,
            start_here=order[:3],
            recommended_order=order,
        ),
        limitations=limitations[:12],
        engine=EngineInfo(name=ENGINE_NAME, version=ENGINE_VERSION),
        generated_at=datetime.now(UTC),
    )


def _base_limitations(input_type: ActionInputType, *, has_intelligence: bool) -> list[str]:
    notes = [
        "The action plan translates existing findings and recommendations. It adds no "
        "measurement and no finding.",
        "A task can be implemented but still unverified. The acceptance criteria say what to "
        "observe before calling it complete.",
        "The plan does not estimate time, cost, conversion or business impact.",
    ]
    if not has_intelligence:
        notes.append(
            "Recommendations were not available, so tasks were grouped directly from the "
            "findings with conservative wording."
        )
    if input_type == "screenshot":
        notes.append(
            "The input is an image. Locate elements by their appearance; no source or selector "
            "is known."
        )
    elif input_type == "project":
        notes.append(
            "The input is static source. Runtime layout and computed styles are unavailable."
        )
    elif input_type == "multi_page":
        notes.append(
            "The plan covers the submitted pages only. Repeated differences are not "
            "automatically defects."
        )
    else:
        notes.append("Only the captured page was analysed. Other pages may differ.")
    return notes


def build_action_plan(
    analysis: DesignAnalysis,
    intelligence: DesignIntelligence | None = None,
    *,
    input_type: ActionInputType | None = None,
    page_url: str | None = None,
    page_labels: list[str] | None = None,
) -> ActionPlan:
    """Build one plan from a completed analysis and optional recommendations."""
    resolved_type: ActionInputType = input_type or analysis.input_type  # type: ignore[assignment]
    fallback_pages = page_labels or ([page_url] if page_url else [])
    if resolved_type == "project" and not fallback_pages:
        fallback_pages = list(analysis.project_pages)
    groups, notes = _collect_single(analysis, intelligence, page_url=page_url)
    limitations = [
        *_base_limitations(resolved_type, has_intelligence=intelligence is not None),
        *notes,
    ]
    return _finish(
        groups,
        plan_id=analysis.id,
        input_type=resolved_type,
        fallback_pages=fallback_pages,
        limitations=limitations,
    )


def build_multi_page_action_plan(
    pages: list[tuple[str, DesignAnalysis, DesignIntelligence | None]],
    comparison: MultiPageComparison | None = None,
) -> ActionPlan:
    """Build one plan across the submitted pages, without duplicating tasks."""
    groups: dict[str, _Group] = {}
    notes: list[str] = []
    for label, analysis, intelligence in pages:
        incoming, page_notes = _collect_single(analysis, intelligence, page_url=label)
        _merge(groups, incoming)
        notes.extend(page_notes)

    if comparison is not None:
        for finding in comparison.findings:
            theme = _multi_theme(finding)
            group = groups.setdefault(
                theme,
                _Group(theme=theme, dimension=finding.dimension),
            )
            group.sources.append(_SourceFinding(finding, None))
            group.extra_pages.extend(finding.pages_affected)

    limitations = [
        *_base_limitations("multi_page", has_intelligence=any(item[2] for item in pages)),
        *notes,
    ]
    plan_id = f"{pages[0][1].id}-multi" if pages else "multi-page-plan"
    return _finish(
        groups,
        plan_id=plan_id,
        input_type="multi_page",
        fallback_pages=[label for label, _, _ in pages],
        limitations=limitations,
    )
