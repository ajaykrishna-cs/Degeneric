"""Exercise the four Degeneric analysis modes against real HTTP endpoints.

Used by scripts/launcher/verify.ps1. Screenshot and ZIP analysis go through
the running local frontend origin (so the /api proxy is tested). URL capture
and multi-page analysis go to a temporary API started with
ALLOW_PRIVATE_NETWORK=true so the checks can use a local fixture website.

Prints one PASS or FAIL line per check and exits non-zero if any check fails.
"""

from __future__ import annotations

import argparse
import io
import json
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

WHITE = (250, 250, 250)
INK = (24, 24, 24)


class CheckError(RuntimeError):
    pass


def http_request(
    method: str,
    url: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    ok_statuses: tuple[int, ...] = (200, 202),
) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            body = response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        body = error.read()
    if status not in ok_statuses:
        text = body[:500].decode("utf-8", "replace")
        raise CheckError(f"{method} {url} returned HTTP {status}: {text}")
    return status, body


def request_json(
    method: str,
    url: str,
    *,
    payload: dict[str, object] | None = None,
    timeout: float = 30.0,
    ok_statuses: tuple[int, ...] = (200, 202),
) -> dict[str, object]:
    data = None
    headers: dict[str, str] = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    _, body = http_request(
        method, url, data=data, headers=headers, timeout=timeout, ok_statuses=ok_statuses
    )
    return json.loads(body.decode("utf-8"))


def post_multipart(
    url: str,
    field: str,
    filename: str,
    content: bytes,
    content_type: str,
    *,
    timeout: float = 30.0,
) -> dict[str, object]:
    boundary = "----degeneric-launcher-" + uuid.uuid4().hex
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    status, body = http_request(
        "POST", url, data=head + content + tail, headers=headers, timeout=timeout
    )
    if status != 202:
        raise CheckError(f"POST {url} returned HTTP {status}, expected 202")
    return json.loads(body.decode("utf-8"))


def wait_for_job(
    base_url: str, path_prefix: str, job_id: str, *, timeout: float = 120.0
) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    status: dict[str, object] = {}
    while time.monotonic() < deadline:
        status = request_json("GET", f"{base_url}{path_prefix}/{job_id}")
        if status.get("status") in {"completed", "failed"}:
            break
        time.sleep(0.3)
    if status.get("status") != "completed":
        raise CheckError(f"job {job_id} ended as {status.get('status')}: {status.get('error')}")
    return status


def make_screenshot(path: Path) -> bytes:
    image = Image.new("RGB", (1200, 900), WHITE)
    draw = ImageDraw.Draw(image)

    def bars(x: int, y: int, width: int, height: int, lines: int = 1, colour=INK) -> None:
        for index in range(lines):
            top = y + index * (height + 8)
            draw.rectangle([x, top, x + width, top + height], fill=colour)

    bars(120, 80, 600, 44)
    bars(120, 150, 420, 26)
    bars(120, 240, 520, 15, lines=5)
    for index, width in enumerate((260, 300, 240)):
        left = 120 + index * 320
        draw.rectangle([left, 420, left + width, 600], fill=(200, 197, 190))
        bars(left + 20, 450, width - 40, 12, lines=3, colour=(70, 70, 70))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    data = buffer.getvalue()
    path.write_bytes(data)
    return data


def make_project_zip() -> bytes:
    index = (
        b"<!doctype html><html><head><title>Launcher ZIP fixture</title>"
        b"<link rel=\"stylesheet\" href=\"style.css\"></head><body>"
        b"<main><h1>Launcher ZIP fixture</h1>"
        b"<p>Source inspection reads headings, colours and structure without running code.</p>"
        b"<img src=\"missing.png\" alt=\"\">"
        b"<div class=\"card\"><h2>Card</h2></div>"
        b"</main></body></html>"
    )
    css = (
        b"body { font-size: 14px; color: #888888; } "
        b"h1 { font-size: 30px; } h2 { font-size: 28px; }"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.html", index)
        archive.writestr("style.css", css)
    return buffer.getvalue()


def check_screenshot(app_base: str, work_dir: Path) -> str:
    png = make_screenshot(work_dir / "screenshot.png")
    created = post_multipart(
        f"{app_base}/api/v1/screenshots", "file", "screenshot.png", png, "image/png"
    )
    job_id = str(created["id"])
    wait_for_job(app_base, "/api/v1/screenshots", job_id)
    report = request_json("GET", f"{app_base}/api/v1/screenshots/{job_id}/report")
    analysis = report.get("analysis", {})
    if isinstance(analysis, dict):
        if analysis.get("status") != "completed":
            raise CheckError("screenshot analysis did not complete")
        if len(analysis.get("dimensions", [])) != 9:
            raise CheckError("screenshot analysis did not return 9 dimensions")
        finding_count = len(analysis.get("findings", []))
    else:
        raise CheckError("screenshot report has no analysis object")
    _, image = http_request(
        "GET", f"{app_base}/api/v1/screenshots/{job_id}/image", ok_statuses=(200,)
    )
    if not image.startswith(b"\x89PNG"):
        raise CheckError("stored screenshot is not a PNG")
    plan = request_json("GET", f"{app_base}/api/v1/screenshots/{job_id}/action-plan")
    tasks = plan.get("tasks", [])
    return f"job {job_id}, {finding_count} findings, {len(tasks)} action tasks"


def check_project_zip(app_base: str) -> str:
    archive = make_project_zip()
    created = post_multipart(
        f"{app_base}/api/v1/ingestions/project",
        "file",
        "site.zip",
        archive,
        "application/zip",
    )
    job_id = str(created["id"])
    wait_for_job(app_base, "/api/v1/ingestions", job_id)
    result = request_json("GET", f"{app_base}/api/v1/ingestions/{job_id}/result")
    source = result.get("structure", {}).get("source", {})
    headings = source.get("headings", [])
    if not headings:
        raise CheckError("ZIP inspection returned no headings")
    analysis = request_json("GET", f"{app_base}/api/v1/ingestions/{job_id}/analysis")
    if analysis.get("input_type") != "project" or analysis.get("status") != "completed":
        raise CheckError("ZIP analysis did not complete as a project analysis")
    return f"job {job_id}, {len(headings)} headings, {len(analysis.get('findings', []))} findings"


def check_url_capture(local_api: str, fixture_url: str) -> str:
    created = request_json("POST", f"{local_api}/api/v1/ingestions", payload={"url": fixture_url})
    job_id = str(created["id"])
    wait_for_job(local_api, "/api/v1/ingestions", job_id, timeout=120.0)
    result = request_json("GET", f"{local_api}/api/v1/ingestions/{job_id}/result")
    captures = result.get("captures", {})
    if not isinstance(captures, dict) or "desktop" not in captures or "mobile" not in captures:
        raise CheckError("URL capture did not return desktop and mobile screenshots")
    desktop = captures["desktop"]
    headings = result.get("structure", {}).get("desktop", {}).get("headings", [])
    if not headings:
        raise CheckError("URL capture returned no headings")
    screenshot_url = desktop.get("screenshot_url")
    if not screenshot_url:
        raise CheckError("URL capture returned no screenshot URL")
    _, shot = http_request("GET", f"{local_api}{screenshot_url}", ok_statuses=(200,), timeout=60.0)
    if len(shot) < 1000 or not shot.startswith(b"\x89PNG"):
        raise CheckError("captured screenshot is not a valid PNG")
    analysis = request_json("GET", f"{local_api}/api/v1/ingestions/{job_id}/analysis")
    if analysis.get("status") != "completed":
        raise CheckError("URL analysis did not complete")
    plan = request_json("GET", f"{local_api}/api/v1/ingestions/{job_id}/action-plan")
    tasks = plan.get("tasks", [])
    return (
        f"job {job_id}, desktop {desktop.get('image_width')}x{desktop.get('image_height')}, "
        f"{len(headings)} headings, {len(analysis.get('findings', []))} findings, "
        f"{len(tasks)} action tasks"
    )


def check_multi_page(local_api: str, pages: list[str]) -> str:
    result = request_json(
        "POST",
        f"{local_api}/api/v1/multi-analysis",
        payload={"urls": pages},
        timeout=180.0,
        ok_statuses=(200,),
    )
    page_results = result.get("pages", [])
    if len(page_results) != len(pages):
        raise CheckError(
            f"multi-page analysis returned {len(page_results)} pages, expected {len(pages)}"
        )
    for page in page_results:
        analysis = page.get("analysis", {})
        if analysis.get("status") != "completed":
            raise CheckError("a multi-page analysis page did not complete")
    comparison = result.get("comparison", {})
    plan = result.get("action_plan") or {}
    tasks = plan.get("tasks", [])
    return (
        f"{len(page_results)} pages, {len(comparison.get('findings', []))} comparison findings, "
        f"{len(tasks)} action tasks"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--app-base", required=True)
    parser.add_argument("--local-api", required=True)
    parser.add_argument("--fixture-a", required=True)
    parser.add_argument("--fixture-b", required=True)
    parser.add_argument("--work-dir", required=True)
    args = parser.parse_args()

    app_base = args.app_base.rstrip("/")
    local_api = args.local_api.rstrip("/")
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    failures: list[str] = []

    def run(name: str, check) -> None:
        try:
            detail = check()
        except Exception as exc:  # noqa: BLE001 - report every mode failure
            failures.append(name)
            print(f"FAIL {name}: {exc}", flush=True)
        else:
            print(f"PASS {name}: {detail}", flush=True)

    run("screenshot analysis", lambda: check_screenshot(app_base, work_dir))
    run("ZIP analysis", lambda: check_project_zip(app_base))
    run("URL capture", lambda: check_url_capture(local_api, args.fixture_a))
    run(
        "multi-page analysis",
        lambda: check_multi_page(local_api, [args.fixture_a, args.fixture_b]),
    )

    if failures:
        print(f"FAILED checks: {', '.join(failures)}", flush=True)
        return 1
    print("All four analysis modes passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
