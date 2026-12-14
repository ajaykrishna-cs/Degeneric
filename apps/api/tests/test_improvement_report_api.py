"""Tests for the improvement report composition endpoint."""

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


def _problem_result():
    return make_result(
        desktop={
            "body_size": 12.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )


def _url_payload() -> dict:
    result = _problem_result()
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(
        analysis, intelligence, page_url=result.website.final_url
    )
    return {
        "source": {
            "input_type": "url",
            "job_id": "job-1",
            "job_ids": [],
            "label": result.website.final_url,
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": analysis.model_dump(mode="json"),
        "intelligence": intelligence.model_dump(mode="json"),
        "page_labels": [],
        "inspected_files": [],
    }


def test_url_request_returns_a_composed_report() -> None:
    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=_url_payload())

    assert response.status_code == 200
    body = response.json()
    assert body["input_type"] == "url"
    assert body["source"]["label"] == "https://example.com/"
    assert body["summary"]["task_count"] == len(body["action_plan"]["tasks"])
    assert body["summary"]["remaining_task_count"] == 0
    assert body["opportunities"]
    assert any(
        basis["kind"] == "direct_measurement"
        for opportunity in body["opportunities"]
        for basis in opportunity["evidence_bases"]
    )
    assert any(
        basis["kind"] == "normative_standard"
        for opportunity in body["opportunities"]
        for basis in opportunity["evidence_bases"]
    )
    assert body["engine"]["prompt_versions"]["research_registry"] == "1"
    selection = body["selection"]
    assert selection["mode"] == "conservative"
    assert selection["available_task_ids"] == body["action_plan"]["summary"]["recommended_order"]
    assert selection["selected_task_ids"] == body["summary"]["default_selected_ids"]
    assert selection["selected_task_count"] == len(selection["selected_task_ids"])
    assert selection["total_task_count"] == len(body["action_plan"]["tasks"])
    assert any(
        "did not read the source repository" in note
        for note in body["limitations"]
    )


def test_screenshot_request_is_honest_about_the_image() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(update={"input_type": "screenshot"})
    plan = build_action_plan(analysis, None, input_type="screenshot")
    payload = {
        "source": {
            "input_type": "screenshot",
            "job_id": "shot-1",
            "job_ids": [],
            "label": "page.png",
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": analysis.model_dump(mode="json"),
        "intelligence": None,
        "page_labels": [],
        "inspected_files": [],
    }

    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["input_type"] == "screenshot"
    assert any("no URL, DOM, CSS" in note for note in body["limitations"])
    assert body["visual_evidence"] == []


def test_project_request_lists_inspected_files() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(
        update={
            "input_type": "project",
            "project_pages": ["index.html", "styles.css"],
        }
    )
    plan = build_action_plan(analysis, None, input_type="project")
    payload = {
        "source": {
            "input_type": "project",
            "job_id": "proj-1",
            "job_ids": [],
            "label": "site.zip",
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": analysis.model_dump(mode="json"),
        "intelligence": None,
        "page_labels": [],
        "inspected_files": ["index.html", "styles.css"],
    }

    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["input_type"] == "project"
    notes = " ".join(body["limitations"])
    assert "without running the project" in notes
    assert "index.html" in notes
    assert body["visual_evidence"] == []


def test_multi_page_request_keeps_page_labels() -> None:
    first = make_result(
        desktop={"body_size": 12.0}, final_url="https://example.com/"
    )
    second = make_result(
        desktop={"body_size": 12.0}, final_url="https://example.com/about"
    )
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
    payload = {
        "source": {
            "input_type": "multi_page",
            "job_id": None,
            "job_ids": ["job-1", "job-2"],
            "label": "2 pages",
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": None,
        "intelligence": None,
        "page_labels": [
            first.website.final_url,
            second.website.final_url,
        ],
        "inspected_files": [],
    }

    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["input_type"] == "multi_page"
    notes = " ".join(body["limitations"])
    assert "rendered these pages only" in notes
    assert "https://example.com/about" in notes


def test_empty_plan_returns_a_valid_empty_report() -> None:
    result = make_result()
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(
        analysis, intelligence, page_url=result.website.final_url
    )
    payload = {
        "source": {
            "input_type": "url",
            "job_id": "job-1",
            "job_ids": [],
            "label": result.website.final_url,
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": analysis.model_dump(mode="json"),
        "intelligence": intelligence.model_dump(mode="json"),
        "page_labels": [],
        "inspected_files": [],
    }

    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["opportunities"] == []
    assert body["summary"]["task_count"] == 0
    assert body["summary"]["opportunity_count"] == 0


def test_mismatched_source_and_plan_are_rejected() -> None:
    result = _problem_result()
    analysis = analyse(result).model_copy(update={"input_type": "screenshot"})
    plan = build_action_plan(analysis, None, input_type="screenshot")
    payload = {
        "source": {
            "input_type": "url",
            "job_id": "job-1",
            "job_ids": [],
            "label": "https://example.com/",
        },
        "action_plan": plan.model_dump(mode="json"),
        "analysis": None,
        "intelligence": None,
        "page_labels": [],
        "inspected_files": [],
    }

    with _client() as client:
        response = client.post("/api/v1/improvement-report", json=payload)

    assert response.status_code == 422
