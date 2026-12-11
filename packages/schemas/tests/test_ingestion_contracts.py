"""Rules for the Phase 2 ingestion contracts."""

import pytest
from degeneric_schemas import IngestionRequest, IngestionStatusResponse, Viewport
from pydantic import ValidationError


def test_request_defaults_to_desktop_and_mobile() -> None:
    request = IngestionRequest(url="example.com")
    assert [(view.name, view.width, view.height) for view in request.viewports] == [
        ("desktop", 1440, 900),
        ("mobile", 390, 844),
    ]


def test_viewport_names_are_unique() -> None:
    with pytest.raises(ValidationError):
        IngestionRequest(
            url="example.com",
            viewports=[
                Viewport(name="desktop", width=1440, height=900),
                Viewport(name="desktop", width=1024, height=768),
            ],
        )


def test_viewport_names_cannot_escape_storage() -> None:
    with pytest.raises(ValidationError):
        IngestionRequest(
            url="example.com",
            viewports=[Viewport(name="../etc/passwd", width=1440, height=900)],
        )


def test_status_progress_is_bounded() -> None:
    with pytest.raises(ValidationError):
        IngestionStatusResponse(
            id="job",
            status="processing",
            progress=101,
            message="Working",
            original_url="https://example.com/",
            created_at="2026-01-01T00:00:00Z",
            updated_at="2026-01-01T00:00:00Z",
        )


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        IngestionRequest(url="example.com", unexpected=True)  # type: ignore[call-arg]
