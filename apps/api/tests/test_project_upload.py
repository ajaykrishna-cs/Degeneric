"""ZIP project inspection never extracts or executes uploaded files."""

import stat
import time
import zipfile
from io import BytesIO

import pytest
from degeneric_api.config import Settings
from degeneric_api.ingestion.project import UnsafeProject, inspect_project
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.main import create_app
from fastapi.testclient import TestClient


def archive(entries: list[tuple[str, bytes, int | None]]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        for name, content, mode in entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            if mode is not None:
                info.external_attr = mode << 16
            zipped.writestr(info, content)
    return buffer.getvalue()


def test_simple_site_is_parsed_as_static_source() -> None:
    data = archive(
        [
            ("index.html", b"<title>Fixture</title><h1>Hello</h1><img src='x.png'>", None),
            ("style.css", b"h1 { color: #123456; font-size: 28px }", None),
        ]
    )
    result, project_type, pages = inspect_project(data)
    assert project_type == "static"
    assert pages == ["index.html"]
    assert result.website.title == "Fixture"
    assert result.structure["source"].headings[0].text == "Hello"
    assert result.styles["source"].colors.palette[0].value == "#123456"


def test_react_component_is_inspected_without_building() -> None:
    result, project_type, pages = inspect_project(
        archive(
            [
                ("package.json", b'{"dependencies":{"react":"19"}}', None),
                ("src/App.jsx", b"export default () => <main><h1>React page</h1></main>", None),
            ]
        )
    )
    assert project_type == "react"
    assert pages == ["src/App.jsx"]
    assert result.structure["source"].headings[0].text == "React page"


@pytest.mark.parametrize("name", ["../outside.html", "/absolute.html", "folder\\..\\escape.html"])
def test_traversal_paths_are_rejected(name: str) -> None:
    with pytest.raises(UnsafeProject):
        inspect_project(archive([(name, b"<h1>bad</h1>", None)]))


def test_symlink_and_nested_zip_are_rejected() -> None:
    with pytest.raises(UnsafeProject, match="symbolic link"):
        inspect_project(archive([("link.html", b"target", stat.S_IFLNK | 0o777)]))
    with pytest.raises(UnsafeProject, match="Nested ZIP"):
        inspect_project(
            archive([("index.html", b"<h1>ok</h1>", None), ("nested.zip", b"PK", None)])
        )


def test_empty_and_oversized_archives_fail_cleanly() -> None:
    with pytest.raises(UnsafeProject, match="No HTML"):
        inspect_project(archive([]))
    with pytest.raises(UnsafeProject, match="20 MB"):
        inspect_project(b"PK\x03\x04" + b"0" * (20 * 1024 * 1024))
    with pytest.raises(UnsafeProject, match="unusually compressed"):
        inspect_project(archive([("index.html", b"A" * 1024 * 1024, None)]))


def test_project_upload_api_returns_source_analysis(tmp_path) -> None:
    settings = Settings(allow_private_network=True)
    service = IngestionService(settings, storage_root=tmp_path)
    app = create_app(settings, ingestion_service=service)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/ingestions/project",
            files={
                "file": (
                    "site.zip",
                    archive([("index.html", b"<h1>Project</h1>", None)]),
                    "application/zip",
                )
            },
        )
        assert response.status_code == 202
        job_id = response.json()["id"]
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/ingestions/{job_id}").json()
            if status["status"] in {"completed", "failed"}:
                break
            time.sleep(0.02)
        assert status["status"] == "completed"
        result = client.get(f"/api/v1/ingestions/{job_id}/result")
        assert result.status_code == 200
        assert result.json()["structure"]["source"]["headings"]
        analysis = client.get(f"/api/v1/ingestions/{job_id}/analysis").json()
        assert analysis["input_type"] == "project"
        assert analysis["status"] == "completed"
        assert len(analysis["dimensions"]) == 9
        assert analysis["summary"]["total"] == len(analysis["findings"])
        assert all(item["analysis_method"] == "source" for item in analysis["findings"])
