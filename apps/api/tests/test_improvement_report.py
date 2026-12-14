"""Tests for the Phase 10 Improvement Report backend.

The report is a composition layer. These tests prove that it keeps the action
plan's order, separates evidence kinds, and never invents a finding or a
research claim.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from analysis_data import make_result
from degeneric_api.actions import build_action_plan, build_multi_page_action_plan
from degeneric_api.analysis import analyse
from degeneric_api.analysis.multi_page import compare_pages
from degeneric_api.improvement import ReportInput, build_improvement_report
from degeneric_api.intelligence import build_intelligence
from degeneric_api.research import REGISTRY, ResearchRegistry
from degeneric_schemas import (
    ActionEvidence,
    ActionPlan,
    ActionPlanSummary,
    ActionTask,
    EngineInfo,
    ImprovementReport,
    ImprovementSource,
    InputRef,
    MeasurementBasis,
    PracticeBasis,
    ResearchBasis,
    ResearchClaim,
    ResearchLink,
    ResearchSource,
    ScreenshotAsset,
    ScreenshotReport,
    StandardBasis,
    Verification,
)
from pydantic import ValidationError

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def _problem_result():
    return make_result(
        desktop={
            "body_size": 12.0,
            "body_line_height": 14.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
            "alt_texts": [None, "Logo"],
        },
        mobile={"horizontal_overflow": True, "document_height": 6000},
    )


def _analysis_and_intelligence(result):
    analysis = analyse(result)
    return analysis, build_intelligence(analysis, result)


def _url_report(result, *, registry=REGISTRY, generated_at=NOW):
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label=result.website.final_url
    )
    data = ReportInput(
        source=source,
        action_plan=plan,
        analysis=analysis,
        intelligence=intelligence,
        result=result,
    )
    return build_improvement_report(
        data, registry=registry, generated_at=generated_at
    )


def _task_for(plan: ActionPlan, theme: str) -> ActionTask:
    return next(task for task in plan.tasks if task.theme == theme)


def _opportunity_for(report: ImprovementReport, plan: ActionPlan, theme: str):
    task = _task_for(plan, theme)
    return next(item for item in report.opportunities if item.task_id == task.id)


def _manual_task(
    task_id: str,
    theme: str,
    *,
    finding_id: str | None = None,
    verification: str = "reanalysis",
    limitations: list[str] | None = None,
) -> ActionTask:
    dimension = theme.split(":", 1)[0]
    return ActionTask(
        id=task_id,
        title=f"Task {theme}",
        dimension=dimension,
        theme=theme,
        priority="medium",
        effort="small",
        priority_reason="Measured severity medium.",
        why_it_matters="The measured pattern affects the page.",
        evidence=[
            ActionEvidence(
                finding_id=finding_id or f"finding-{task_id}",
                dimension=dimension,
                title="Measured finding",
                analysis_method="deterministic",
            )
        ],
        implementation_steps=["Change the measured pattern."],
        expected_outcome="The measured pattern is improved.",
        acceptance_criteria=["The measured pattern is improved."],
        limitations=limitations or [],
        verification=verification,
    )


def _manual_plan(tasks: list[ActionTask]) -> ActionPlan:
    ids = [task.id for task in tasks]
    return ActionPlan(
        id="manual-plan",
        input_type="url",
        tasks=tasks,
        summary=ActionPlanSummary(
            total=len(tasks),
            by_priority={
                priority: sum(1 for task in tasks if task.priority == priority)
                for priority in ("high", "medium", "low")
            },
            by_effort={
                effort: sum(1 for task in tasks if task.effort == effort)
                for effort in ("small", "medium", "large")
            },
            start_here=ids[:3],
            recommended_order=ids,
        ),
        engine=EngineInfo(name="test", version="1"),
        generated_at=NOW,
    )


def _partial_registry() -> ResearchRegistry:
    source = ResearchSource(
        id="partial-source",
        title="Partial source",
        publisher="Test publisher",
        published={"year": 2020, "precision": "year"},
        url="https://example.org/partial",
        source_type="peer_reviewed",
        study_design="experiment",
        claims=[
            ResearchClaim(
                id="partial-source#claim",
                text="A partial claim about spacing.",
                claim_kind="causal",
                locator={"section": "Results"},
                verification=Verification(state="partial", notes="Not verified."),
            )
        ],
        principles=["spacing-system"],
        limitations=["Test limitation."],
        evidence_strength="moderate",
        verification=Verification(state="partial", notes="Not verified."),
        version="1",
    )
    link = ResearchLink(
        theme="layout:spacing",
        source_id=source.id,
        claim_id="partial-source#claim",
        relevance="A test relevance note.",
    )
    return ResearchRegistry(sources=(source,), links=(link,))


def test_report_generation_from_a_valid_action_plan() -> None:
    result = _problem_result()
    report = _url_report(result)

    assert report.status == "completed"
    assert report.input_type == "url"
    assert report.mode == "conservative"
    assert report.source.job_id == "job-1"
    assert 1 <= len(report.opportunities) <= 5
    assert report.summary.task_count == len(report.action_plan.tasks)
    assert report.summary.opportunity_count == len(report.opportunities)
    assert report.summary.remaining_task_count == 0
    assert report.summary.headline
    assert report.engine.name == "degeneric-improvement"
    assert report.engine.prompt_versions["research_registry"] == "1"

    for opportunity in report.opportunities:
        assert opportunity.recommended_change
        assert opportunity.expected_outcome
        assert opportunity.acceptance_criteria
        assert opportunity.verification in {"reanalysis", "manual"}
        assert opportunity.anchor == f"action-{opportunity.task_id}"
        assert any(
            isinstance(basis, MeasurementBasis)
            for basis in opportunity.evidence_bases
        )


def test_zero_opportunities_is_a_valid_report() -> None:
    result = make_result()
    report = _url_report(result)

    assert report.action_plan.tasks == []
    assert report.opportunities == []
    assert report.summary.task_count == 0
    assert report.summary.opportunity_count == 0
    assert report.summary.remaining_task_count == 0
    assert "No measured finding" in report.summary.headline
    assert report.limitations


def test_fewer_than_five_opportunities_are_all_shown() -> None:
    result = make_result(
        desktop={
            "body_size": 12.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )
    report = _url_report(result)

    assert len(report.opportunities) == 2
    assert report.summary.opportunity_count == 2
    assert report.summary.remaining_task_count == 0
    assert "All 2 are shown" in report.summary.headline


def test_related_tasks_are_grouped_by_theme() -> None:
    first = _manual_task("task-a", "typography:readability", finding_id="finding-a")
    second = _manual_task("task-b", "typography:readability", finding_id="finding-b")
    plan = _manual_plan([first, second])
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 1
    opportunity = report.opportunities[0]
    assert opportunity.task_id == "task-a"
    assert opportunity.task_ids == ["task-a", "task-b"]
    measurement = next(
        basis
        for basis in opportunity.evidence_bases
        if isinstance(basis, MeasurementBasis)
    )
    assert measurement.finding_ids == ["finding-a", "finding-b"]
    assert report.summary.task_count == 2
    assert report.summary.remaining_task_count == 0


def test_unthemed_tasks_are_not_merged() -> None:
    first = _manual_task("task-a", "typography:readability").model_copy(
        update={
            "theme": None,
            "title": "First unthemed task",
            "why_it_matters": "The first reason.",
        }
    )
    second = _manual_task("task-b", "typography:readability").model_copy(
        update={
            "theme": None,
            "title": "Second unthemed task",
            "why_it_matters": "The second reason.",
        }
    )
    plan = _manual_plan([first, second])
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 2
    assert [item.task_ids for item in report.opportunities] == [
        ["task-a"],
        ["task-b"],
    ]
    assert report.summary.remaining_task_count == 0
    assert set(report.summary.default_selected_ids) == {"task-a", "task-b"}


def test_same_theme_with_different_explanations_is_split() -> None:
    first = _manual_task(
        "task-a", "typography:readability", finding_id="finding-a"
    )
    second = _manual_task(
        "task-b", "typography:readability", finding_id="finding-b"
    ).model_copy(
        update={
            "title": "A different change",
            "why_it_matters": "A different reason.",
        }
    )
    plan = _manual_plan([first, second])
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 2
    for opportunity in report.opportunities:
        measurement = next(
            basis
            for basis in opportunity.evidence_bases
            if isinstance(basis, MeasurementBasis)
        )
        task = next(
            item for item in plan.tasks if item.id == opportunity.task_id
        )
        assert measurement.finding_ids == [task.evidence[0].finding_id]


def test_more_than_eight_tasks_are_not_truncated() -> None:
    tasks = [
        _manual_task(
            f"task-{index}",
            "typography:readability",
            finding_id=f"finding-{index}",
        )
        for index in range(10)
    ]
    plan = _manual_plan(tasks)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 1
    opportunity = report.opportunities[0]
    assert len(opportunity.task_ids) == 10
    assert set(opportunity.task_ids) == {task.id for task in tasks}
    assert report.summary.remaining_task_count == 0
    assert report.selection is not None
    assert report.selection.conservative_default_ids == ["task-0", "task-1", "task-2"]
    assert set(report.selection.ambitious_default_ids) == {task.id for task in tasks}
    assert set(report.summary.default_selected_ids) == {"task-0", "task-1", "task-2"}


def test_default_selection_limit_is_reported() -> None:
    tasks = [
        _manual_task(
            f"task-{index}",
            "typography:readability",
            finding_id=f"finding-{index}",
        ).model_copy(update={"priority": "high"})
        for index in range(15)
    ]
    plan = _manual_plan(tasks)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    opportunity = report.opportunities[0]
    assert len(opportunity.task_ids) == 15
    assert report.summary.remaining_task_count == 0
    assert len(report.summary.default_selected_ids) == 12
    assert set(report.summary.default_selected_ids) <= set(opportunity.task_ids)
    assert any(
        "default selection is limited to 12" in note
        for note in report.limitations
    )
    assert any(
        "automatic selection is limited to 12" in note
        for note in report.limitations
    )


def test_evidence_traceability_is_preserved() -> None:
    result = _problem_result()
    report = _url_report(result)
    tasks = {task.id: task for task in report.action_plan.tasks}

    for opportunity in report.opportunities:
        group = [tasks[task_id] for task_id in opportunity.task_ids]
        finding_ids = {
            evidence.finding_id for task in group for evidence in task.evidence
        }
        recommendation_ids = {
            item for task in group for item in task.recommendation_ids
        }
        pages = {page for task in group for page in task.affected_pages}
        criteria = {
            item for task in group for item in task.acceptance_criteria
        }
        limitations = {item for task in group for item in task.limitations}

        for basis in opportunity.evidence_bases:
            if isinstance(basis, MeasurementBasis):
                assert set(basis.finding_ids) <= finding_ids
        assert set(opportunity.recommendation_ids) <= recommendation_ids
        assert set(opportunity.affected_pages) <= pages
        assert set(opportunity.acceptance_criteria) <= criteria
        assert set(opportunity.limitations) <= limitations


def test_multiple_evidence_bases_stay_separate() -> None:
    result = _problem_result()
    report = _url_report(result)
    contrast = _opportunity_for(report, report.action_plan, "accessibility:contrast")
    readability = _opportunity_for(
        report, report.action_plan, "typography:readability"
    )

    assert any(isinstance(basis, StandardBasis) for basis in contrast.evidence_bases)
    assert not any(
        isinstance(basis, ResearchBasis) for basis in contrast.evidence_bases
    )
    assert any(
        isinstance(basis, ResearchBasis) for basis in readability.evidence_bases
    )
    assert not any(
        isinstance(basis, StandardBasis) for basis in readability.evidence_bases
    )


def test_verified_research_is_not_used_when_the_claim_is_partial() -> None:
    task = _manual_task("task-spacing", "layout:spacing")
    plan = _manual_plan([task])
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan),
        registry=_partial_registry(),
        generated_at=NOW,
    )

    opportunity = report.opportunities[0]
    assert not any(
        isinstance(basis, (ResearchBasis, StandardBasis))
        for basis in opportunity.evidence_bases
    )
    assert any(
        isinstance(basis, PracticeBasis) for basis in opportunity.evidence_bases
    )
    assert report.verified_references == []
    assert len(report.unverified_references) == 1
    assert report.unverified_references[0].verification_state == "partial"
    assert report.summary.unverified_reference_count == 1


def test_ordinary_practice_is_not_presented_as_a_standard() -> None:
    result = _problem_result()
    report = _url_report(result)
    alt_text = _opportunity_for(report, report.action_plan, "accessibility:alt-text")

    assert any(
        isinstance(basis, PracticeBasis) for basis in alt_text.evidence_bases
    )
    assert not any(
        isinstance(basis, (ResearchBasis, StandardBasis))
        for basis in alt_text.evidence_bases
    )


def test_missing_evidence_reference_is_rejected() -> None:
    report = _url_report(_problem_result())
    data = report.model_dump()
    data["opportunities"][0]["evidence_bases"] = [
        MeasurementBasis(
            finding_ids=["missing-finding"],
            summary="A missing finding.",
            analysis_method="deterministic",
        ).model_dump()
    ]

    with pytest.raises(ValidationError, match="outside the task"):
        ImprovementReport.model_validate(data)


def test_url_report_states_its_input_limits() -> None:
    report = _url_report(_problem_result())

    notes = " ".join(report.limitations)
    assert "did not read the source repository" in notes
    assert any(item.kind == "page_capture" for item in report.visual_evidence)


def test_screenshot_report_states_its_input_limits() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(update={"input_type": "screenshot"})
    plan = build_action_plan(analysis, None, input_type="screenshot")
    screenshot = ScreenshotReport(
        id="shot-1",
        input=InputRef(type="screenshot", label="page.png"),
        asset=ScreenshotAsset(
            filename="page.png",
            media_type="image/png",
            width=1200,
            height=900,
            bytes=1000,
            image_url="/api/v1/screenshots/shot-1/image",
            uploaded_at=NOW,
        ),
        analysis=analysis,
        limitations=["The input is one image."],
        generated_at=NOW,
    )
    source = ImprovementSource(
        input_type="screenshot", job_id="shot-1", label="page.png"
    )

    report = build_improvement_report(
        ReportInput(
            source=source,
            action_plan=plan,
            analysis=analysis,
            screenshot=screenshot,
        ),
        generated_at=NOW,
    )

    notes = " ".join(report.limitations)
    assert report.input_type == "screenshot"
    assert "no URL, DOM, CSS" in notes
    assert any(item.kind == "image" for item in report.visual_evidence)
    assert not any(item.kind == "page_capture" for item in report.visual_evidence)


def test_project_report_states_its_input_limits() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(
        update={
            "input_type": "project",
            "project_pages": ["index.html", "styles.css"],
        }
    )
    plan = build_action_plan(analysis, None, input_type="project")
    source = ImprovementSource(
        input_type="project", job_id="proj-1", label="site.zip"
    )

    report = build_improvement_report(
        ReportInput(
            source=source,
            action_plan=plan,
            analysis=analysis,
            inspected_files=("index.html", "styles.css"),
        ),
        generated_at=NOW,
    )

    notes = " ".join(report.limitations)
    assert report.input_type == "project"
    assert "without running the project" in notes
    assert "index.html" in notes
    assert report.visual_evidence == []


def test_multi_page_report_keeps_page_context() -> None:
    first = make_result(
        desktop={"body_size": 12.0}, final_url="https://example.com/"
    )
    second = make_result(
        desktop={"body_size": 12.0}, final_url="https://example.com/about"
    )
    first_analysis, first_intelligence = _analysis_and_intelligence(first)
    second_analysis, second_intelligence = _analysis_and_intelligence(second)
    plan = build_multi_page_action_plan(
        [
            (first.website.final_url, first_analysis, first_intelligence),
            (second.website.final_url, second_analysis, second_intelligence),
        ]
    )
    source = ImprovementSource(
        input_type="multi_page", job_ids=["job-1", "job-2"], label="2 pages"
    )

    report = build_improvement_report(
        ReportInput(
            source=source,
            action_plan=plan,
            page_results=(
                (first.website.final_url, first),
                (second.website.final_url, second),
            ),
            page_labels=(first.website.final_url, second.website.final_url),
        ),
        generated_at=NOW,
    )

    notes = " ".join(report.limitations)
    assert report.input_type == "multi_page"
    assert "rendered these pages only" in notes
    assert "Other pages" in notes
    assert report.intelligence is None
    assert report.context is None
    assert any(
        "https://example.com/about" in page
        for opportunity in report.opportunities
        for page in opportunity.affected_pages
    )
    assert any(item.kind == "page_capture" for item in report.visual_evidence)


def test_report_is_deterministic() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label=result.website.final_url
    )
    data = ReportInput(
        source=source,
        action_plan=plan,
        analysis=analysis,
        intelligence=intelligence,
        result=result,
    )

    first = build_improvement_report(data, generated_at=NOW)
    second = build_improvement_report(data, generated_at=NOW)

    assert first.model_dump() == second.model_dump()
    assert first.id == second.id


def test_report_and_action_plan_round_trip() -> None:
    report = _url_report(_problem_result())

    restored = ImprovementReport.model_validate_json(report.model_dump_json())

    assert restored.id == report.id
    assert restored.action_plan.summary.total == report.action_plan.summary.total
    assert [item.task_id for item in restored.opportunities] == [
        item.task_id for item in report.opportunities
    ]
    assert restored.opportunities[0].task_ids == report.opportunities[0].task_ids


def test_remaining_tasks_stay_in_the_full_plan() -> None:
    themes = [
        "typography:hierarchy",
        "typography:readability",
        "typography:system",
        "layout:spacing",
        "layout:width",
        "colour:palette",
        "components:consistency",
    ]
    tasks = [
        _manual_task(f"task-{index}", theme)
        for index, theme in enumerate(themes)
    ]
    plan = _manual_plan(tasks)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 5
    assert report.summary.task_count == 7
    assert report.summary.remaining_task_count == 2
    assert report.selection is not None
    assert report.selection.available_task_ids == [task.id for task in tasks]
    assert report.selection.conservative_default_ids == ["task-0", "task-1", "task-2"]
    assert report.selection.ambitious_default_ids == [task.id for task in tasks]
    assert len(report.summary.default_selected_ids) == 3
    assert len(report.action_plan.tasks) == 7
    assert "2 more" in report.summary.headline
    assert any("2 more task(s)" in note for note in report.limitations)


def test_manual_verification_and_task_limits_are_kept() -> None:
    task = _manual_task(
        "task-a",
        "layout:spacing",
        verification="manual",
        limitations=["Check the spacing by eye."],
    )
    plan = _manual_plan([task])
    source = ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    opportunity = report.opportunities[0]
    assert opportunity.verification == "manual"
    assert "Check the spacing by eye." in opportunity.limitations
    assert opportunity.recommended_change == "Change the measured pattern."


def test_multi_page_comparison_finding_is_traceable() -> None:
    first = make_result(
        desktop={"heading_sizes": {1: 48.0, 2: 32.0, 3: 24.0}},
        final_url="https://example.com/",
    )
    second = make_result(
        desktop={"heading_sizes": {1: 36.0, 2: 32.0, 3: 24.0}},
        final_url="https://example.com/about",
    )
    first_analysis, first_intelligence = _analysis_and_intelligence(first)
    second_analysis, second_intelligence = _analysis_and_intelligence(second)
    comparison = compare_pages(
        [first, second],
        [first_analysis, second_analysis],
        [first_intelligence, second_intelligence],
    )
    plan = build_multi_page_action_plan(
        [
            (first.website.final_url, first_analysis, first_intelligence),
            (second.website.final_url, second_analysis, second_intelligence),
        ],
        comparison,
    )
    source = ImprovementSource(
        input_type="multi_page", job_ids=["job-1", "job-2"], label="2 pages"
    )

    report = build_improvement_report(
        ReportInput(
            source=source,
            action_plan=plan,
            page_results=(
                (first.website.final_url, first),
                (second.website.final_url, second),
            ),
            page_labels=(first.website.final_url, second.website.final_url),
        ),
        generated_at=NOW,
    )

    comparison_task = next(
        task for task in plan.tasks if task.theme == "multi:typography"
    )
    opportunity = next(
        item for item in report.opportunities if item.task_id == comparison_task.id
    )
    measurement = next(
        basis
        for basis in opportunity.evidence_bases
        if isinstance(basis, MeasurementBasis)
    )
    assert measurement.analysis_method == "multi_page"
    assert set(measurement.finding_ids) <= {
        evidence.finding_id for evidence in comparison_task.evidence
    }
