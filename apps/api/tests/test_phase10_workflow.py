"""Cross-layer Phase 10 workflow tests.

Each input type goes from a representative analysis result through the action
plan and improvement report endpoints to the master prompt endpoint. The tests
check that the plan, its order and its evidence are unchanged, and that a
manual selection reaches the prompt exactly once.
"""

from __future__ import annotations

from analysis_data import make_result
from degeneric_api.actions import build_action_plan, build_multi_page_action_plan
from degeneric_api.analysis import analyse
from degeneric_api.analysis.multi_page import compare_pages
from degeneric_api.config import Settings
from degeneric_api.intelligence import build_intelligence
from degeneric_api.main import create_app
from fastapi.testclient import TestClient


def _client() -> TestClient:
    return TestClient(create_app(Settings(app_env="test", log_level="ERROR")))


def _problem_result(final_url: str = "https://example.com/"):
    return make_result(
        desktop={
            "body_size": 12.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
        },
        final_url=final_url,
    )


def _source(
    input_type: str,
    label: str,
    *,
    job_id: str | None = "job-1",
    job_ids: list[str] | None = None,
) -> dict:
    return {
        "input_type": input_type,
        "job_id": job_id if input_type != "multi_page" else None,
        "job_ids": job_ids or [],
        "label": label,
    }


def _report_payload(
    source: dict,
    plan,
    *,
    analysis=None,
    intelligence=None,
    page_labels: list[str] | None = None,
    inspected_files: list[str] | None = None,
) -> dict:
    return {
        "source": source,
        "action_plan": plan.model_dump(mode="json"),
        "analysis": analysis.model_dump(mode="json") if analysis is not None else None,
        "intelligence": (
            intelligence.model_dump(mode="json") if intelligence is not None else None
        ),
        "page_labels": page_labels or [],
        "inspected_files": inspected_files or [],
    }


def _prompt_payload(
    source: dict,
    plan,
    selected: list[str],
    *,
    mode: str = "conservative",
    analysis=None,
    intelligence=None,
    page_labels: list[str] | None = None,
    inspected_files: list[str] | None = None,
    page_title: str | None = None,
) -> dict:
    return {
        "source": source,
        "action_plan": plan.model_dump(mode="json"),
        "mode": mode,
        "selected_task_ids": selected,
        "analysis": analysis.model_dump(mode="json") if analysis is not None else None,
        "intelligence": (
            intelligence.model_dump(mode="json") if intelligence is not None else None
        ),
        "page_labels": page_labels or [],
        "inspected_files": inspected_files or [],
        "page_title": page_title,
    }


def _assert_prompt_holds_tasks(prompt: dict, plan, selected: list[str]) -> None:
    assert prompt["selected_task_ids"] == selected
    assert [task["task_id"] for task in prompt["included_tasks"]] == selected
    assert len(prompt["included_tasks"]) == len(selected)
    for task_id in selected:
        task = next(item for item in plan.tasks if item.id == task_id)
        assert task.title in prompt["markdown"]
        for evidence in task.evidence:
            assert evidence.finding_id in prompt["markdown"]


def test_url_workflow_keeps_plan_order_evidence_and_manual_selection() -> None:
    result = _problem_result()
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(
        analysis, intelligence, page_url=result.website.final_url
    )
    assert plan.tasks
    source = _source("url", result.website.final_url)

    with _client() as client:
        report_response = client.post(
            "/api/v1/improvement-report",
            json=_report_payload(
                source, plan, analysis=analysis, intelligence=intelligence
            ),
        )
        assert report_response.status_code == 200, report_response.text
        report = report_response.json()

        assert report["input_type"] == "url"
        assert report["action_plan"]["tasks"] == plan.model_dump(mode="json")["tasks"]
        assert (
            report["action_plan"]["summary"]["recommended_order"]
            == plan.summary.recommended_order
        )
        assert (
            report["selection"]["available_task_ids"]
            == plan.summary.recommended_order
        )
        assert (
            report["selection"]["selected_task_ids"]
            == report["summary"]["default_selected_ids"]
        )

        selected = plan.summary.recommended_order[-2:]
        prompt_response = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(
                source,
                plan,
                selected,
                analysis=analysis,
                intelligence=intelligence,
            ),
        )
        assert prompt_response.status_code == 200, prompt_response.text
        prompt = prompt_response.json()

        _assert_prompt_holds_tasks(prompt, plan, selected)
        assert prompt["truncated"] is False
        assert prompt["character_count"] == len(prompt["markdown"])
        assert "Conservative — preserve and refine" in prompt["markdown"]

        again = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(
                source,
                plan,
                selected,
                analysis=analysis,
                intelligence=intelligence,
            ),
        ).json()
        assert again["markdown"] == prompt["markdown"]
        assert again["fingerprint"] == prompt["fingerprint"]

        ambitious = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(
                source,
                plan,
                selected,
                mode="ambitious",
                analysis=analysis,
                intelligence=intelligence,
            ),
        ).json()
        assert "Ambitious — broader coordinated improvements" in ambitious["markdown"]
        assert "Conservative — preserve and refine" not in ambitious["markdown"]


def test_screenshot_workflow_keeps_image_limits_and_selected_task() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(update={"input_type": "screenshot"})
    plan = build_action_plan(analysis, None, input_type="screenshot")
    assert plan.tasks
    source = _source("screenshot", "page.png")

    with _client() as client:
        report = client.post(
            "/api/v1/improvement-report",
            json=_report_payload(source, plan, analysis=analysis),
        ).json()
        notes = " ".join(report["limitations"])
        assert "no URL, DOM, CSS" in notes
        assert "Pixel measurements" in notes

        selected = plan.summary.recommended_order[:1]
        prompt = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(source, plan, selected, analysis=analysis),
        ).json()

        _assert_prompt_holds_tasks(prompt, plan, selected)
        assert "Degeneric read one image" in prompt["markdown"]
        assert "no URL, DOM, CSS" in prompt["markdown"]
        assert "page.png" in prompt["markdown"]


def test_project_workflow_keeps_inspected_files_and_selected_task() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(
        update={
            "input_type": "project",
            "project_pages": ["index.html", "styles.css"],
        }
    )
    plan = build_action_plan(analysis, None, input_type="project")
    assert plan.tasks
    source = _source("project", "site.zip")
    inspected = ["index.html", "styles.css"]

    with _client() as client:
        report = client.post(
            "/api/v1/improvement-report",
            json=_report_payload(
                source, plan, analysis=analysis, inspected_files=inspected
            ),
        ).json()
        notes = " ".join(report["limitations"])
        assert "without running the project" in notes
        assert "index.html" in notes

        selected = plan.summary.recommended_order[:1]
        prompt = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(
                source,
                plan,
                selected,
                analysis=analysis,
                inspected_files=inspected,
                page_title="Example site",
            ),
        ).json()

        _assert_prompt_holds_tasks(prompt, plan, selected)
        assert "without running the project" in prompt["markdown"]
        assert "index.html" in prompt["markdown"]
        assert "Example site" in prompt["markdown"]


def test_multi_page_workflow_keeps_page_context_and_selected_tasks() -> None:
    first = _problem_result("https://example.com/")
    second = _problem_result("https://example.com/about")
    first_analysis = analyse(first)
    second_analysis = analyse(second)
    first_intelligence = build_intelligence(first_analysis, first)
    second_intelligence = build_intelligence(second_analysis, second)
    comparison = compare_pages(
        [first, second],
        [first_analysis, second_analysis],
        [first_intelligence, second_intelligence],
    )
    plan = build_multi_page_action_plan(
        [
            (
                first.website.final_url,
                first_analysis,
                first_intelligence,
            ),
            (
                second.website.final_url,
                second_analysis,
                second_intelligence,
            ),
        ],
        comparison,
    )
    assert plan.tasks
    labels = [first.website.final_url, second.website.final_url]
    source = _source(
        "multi_page",
        "2 pages",
        job_id=None,
        job_ids=["job-1", "job-2"],
    )

    with _client() as client:
        report = client.post(
            "/api/v1/improvement-report",
            json=_report_payload(
                source, plan, page_labels=labels
            ),
        ).json()
        notes = " ".join(report["limitations"])
        assert report["input_type"] == "multi_page"
        assert "rendered these pages only" in notes
        assert "https://example.com/about" in notes

        selected = plan.summary.recommended_order[:2]
        prompt = client.post(
            "/api/v1/improvement-prompt",
            json=_prompt_payload(
                source,
                plan,
                selected,
                page_labels=labels,
            ),
        ).json()

        _assert_prompt_holds_tasks(prompt, plan, selected)
        assert "https://example.com/about" in prompt["markdown"]
        assert "not automatically a defect" in prompt["markdown"]
