"""Real Chromium tests against a local, controlled site.

The local server is created by the test, so no real internal service is
touched. The suite proves rendering, JavaScript execution, metadata,
desktop/mobile capture sizes, extraction consistency and cleanup after a
failed navigation.
"""

import functools
import http.server
import threading
from pathlib import Path

import pytest
from degeneric_api.config import Settings
from degeneric_api.core.errors import TargetUnreachableError
from degeneric_api.ingestion.renderer import BrowserRenderer
from degeneric_schemas import PageExtraction, Viewport
from playwright.sync_api import sync_playwright

PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Evidence Test Page</title>
    <meta name="description" content="A controlled page for ingestion tests." />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <link rel="canonical" href="/canonical" />
    <link rel="icon" href="/favicon.ico" />
    <style>
      body { margin: 0; background: #faf8f2; color: #17160f; font-family: Georgia, serif; }
      .nav { display: flex; gap: 24px; }
      .hero { padding: 96px 48px; }
      .hero h2 { font-size: 32px; }
      .hero p { font-size: 18px; line-height: 1.6; max-width: 600px; }
      .cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; padding: 48px; }
      .card { padding: 16px; border: 1px solid #dddddd; }
      .cta {
        padding: 12px 20px; background: #b03e1a; color: #ffffff;
        border: 0; border-radius: 8px;
      }
    </style>
  </head>
  <body>
    <header style="display: flex; gap: 24px; padding: 24px; align-items: baseline">
      <h1 style="font-size: 48px; margin: 0">Evidence Test Page</h1>
      <nav class="nav"><a href="/one">One</a><a href="/two">Two</a></nav>
    </header>
    <main>
      <section class="hero">
        <h2>A considered hero</h2>
        <p>This paragraph is long enough to be used as body text evidence.</p>
        <button class="cta" type="button">Start now</button>
      </section>
      <section>
        <div class="cards">
          <article class="card"><h3>Card one</h3><p>Body</p></article>
          <article class="card"><h3>Card two</h3><p>Body</p></article>
          <article class="card"><h3>Card three</h3><p>Body</p></article>
        </div>
        <img src="/image.svg" alt="A diagram" width="120" height="80" />
      </section>
    </main>
    <footer style="padding: 32px; border-top: 1px solid #dddddd"><p>Footer text</p></footer>
  </body>
</html>
"""

JS_PAGE = """<!doctype html>
<html lang="en">
  <head><title>Client rendered</title></head>
  <body>
    <h1 id="late">Loading</h1>
    <script>
      setTimeout(() => {
        document.getElementById('late').textContent = 'Rendered by JavaScript';
      }, 60);
    </script>
  </body>
</html>
"""

PLAIN_PAGE = """<!doctype html>
<html><body><main><h1>No metadata here</h1><p>Short page.</p></main></body></html>
"""

SERVICE_WORKER_PAGE = """<!doctype html>
<html lang="en">
  <head><title>Service worker policy</title></head>
  <body>
    <main><p>Checking service worker registration.</p></main>
    <script>
      (async () => {
        let state = 'blocked';
        try {
          if (navigator.serviceWorker) {
            await navigator.serviceWorker.register('/sw.js').catch(() => {});
            await new Promise((resolve) => setTimeout(resolve, 200));
            const registrations = await navigator.serviceWorker.getRegistrations();
            state = registrations.length === 0 ? 'blocked' : 'registered';
          }
        } catch (error) {
          state = 'blocked';
        }
        const marker = document.createElement('h1');
        marker.textContent = state;
        document.body.appendChild(marker);
      })();
    </script>
  </body>
</html>
"""

SERVICE_WORKER_SCRIPT = "self.addEventListener('install', () => self.skipWaiting());\n"

WEBSOCKET_PAGE = """<!doctype html>
<html lang="en">
  <head><title>WebSocket policy</title></head>
  <body>
    <main><h1>WebSocket check</h1></main>
    <script>
      const target = new URLSearchParams(location.search).get('target');
      const socket = new WebSocket(target);
      socket.onopen = () => { document.title = 'socket-open'; };
      socket.onerror = () => { document.title = 'socket-blocked'; };
    </script>
  </body>
</html>
"""

IMAGE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80">'
    '<rect width="120" height="80" fill="#b03e1a"/></svg>'
)


def _chromium_is_installed() -> bool:
    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).is_file()


pytestmark = pytest.mark.skipif(
    not _chromium_is_installed(),
    reason="Chromium is not installed; run `uv run playwright install chromium`.",
)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:  # keep test output clean
        pass

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if self.path == "/slow":
            import time

            time.sleep(4)
        super().do_GET()


@pytest.fixture(scope="module")
def site() -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "index.html").write_text(PAGE, encoding="utf-8")
        (root / "js.html").write_text(JS_PAGE, encoding="utf-8")
        (root / "plain.html").write_text(PLAIN_PAGE, encoding="utf-8")
        (root / "sw.html").write_text(SERVICE_WORKER_PAGE, encoding="utf-8")
        (root / "sw.js").write_text(SERVICE_WORKER_SCRIPT, encoding="utf-8")
        (root / "ws.html").write_text(WEBSOCKET_PAGE, encoding="utf-8")
        (root / "image.svg").write_text(IMAGE, encoding="utf-8")
        handler = functools.partial(QuietHandler, directory=str(root))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=5)


def settings() -> Settings:
    return Settings(
        app_env="test",
        log_level="ERROR",
        allow_private_network=True,
        browser_timeout_ms=20_000,
        ingestion_settle_ms=250,
        ingestion_max_screenshot_height=4000,
    )


def render(renderer: BrowserRenderer, url: str, viewports: list[Viewport]):
    return renderer.render(url, viewports)


VIEWPORTS = [
    Viewport(name="desktop", width=1440, height=900),
    Viewport(name="mobile", width=390, height=844),
]


def test_desktop_and_mobile_capture(site: str) -> None:
    result = render(BrowserRenderer(settings()), f"{site}/", VIEWPORTS)
    assert [view.viewport.name for view in result.views] == ["desktop", "mobile"]
    assert [view.image_width for view in result.views] == [1440, 390]
    assert result.views[0].http_status == 200
    assert result.views[0].final_url.endswith("/")

    desktop = PageExtraction.model_validate(result.views[0].extraction)
    mobile = PageExtraction.model_validate(result.views[1].extraction)

    assert desktop.structure.headings[0].text == "Evidence Test Page"
    assert desktop.structure.headings[0].heading_level == 1
    assert desktop.structure.hero is not None
    assert desktop.structure.counts["links"] >= 2
    assert any(group.count == 3 for group in desktop.structure.repeated_groups)
    assert desktop.styles.typography.body_text_px == 18
    assert desktop.styles.typography.headings
    assert any(usage.value == "#b03e1a" for usage in desktop.styles.colors.palette)
    assert desktop.styles.layout.samples
    assert desktop.styles.layout.spacing_values
    assert any(asset.url.endswith("/image.svg") for asset in desktop.styles.assets.images)
    assert desktop.dom.viewport.width == 1440
    assert desktop.dom.has_horizontal_overflow is False

    assert mobile.dom.viewport.width == 390
    # The same format is used for both views, so a later module can compare.
    assert mobile.structure.counts.keys() == desktop.structure.counts.keys()

    assert result.views[0].metadata["title"] == "Evidence Test Page"
    assert result.views[0].metadata["language"] == "en"
    assert result.views[0].metadata["canonical_url"] == f"{site}/canonical"


def test_javascript_rendered_content(site: str) -> None:
    result = render(BrowserRenderer(settings()), f"{site}/js.html", VIEWPORTS[:1])
    extraction = PageExtraction.model_validate(result.views[0].extraction)
    assert extraction.structure.headings[0].text == "Rendered by JavaScript"


def test_missing_metadata_is_tolerated(site: str) -> None:
    result = render(BrowserRenderer(settings()), f"{site}/plain.html", VIEWPORTS[:1])
    assert result.views[0].metadata["title"] is None
    assert result.views[0].metadata["description"] is None
    PageExtraction.model_validate(result.views[0].extraction)


def test_redirect_is_followed_and_counted(site: str) -> None:
    result = render(BrowserRenderer(settings()), f"{site}/redirect", VIEWPORTS[:1])
    assert result.views[0].redirect_count == 1
    assert result.views[0].final_url.endswith("/")


def test_service_workers_are_blocked(site: str) -> None:
    result = render(BrowserRenderer(settings()), f"{site}/sw.html", VIEWPORTS[:1])
    extraction = PageExtraction.model_validate(result.views[0].extraction)
    assert extraction.structure.headings[-1].text == "blocked"


def test_websocket_connections_are_blocked(site: str) -> None:
    import socket
    import time

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    listener.settimeout(0.1)
    port = listener.getsockname()[1]
    accepted: list[tuple[str, int]] = []
    stop = threading.Event()

    def accept_loop() -> None:
        while not stop.is_set():
            try:
                connection, address = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            accepted.append(address)
            connection.close()

    thread = threading.Thread(target=accept_loop, daemon=True)
    thread.start()
    try:
        render(
            BrowserRenderer(settings()),
            f"{site}/ws.html?target=ws://127.0.0.1:{port}/",
            VIEWPORTS[:1],
        )
        time.sleep(0.3)
    finally:
        stop.set()
        listener.close()
        thread.join(timeout=2)
    assert accepted == []


def test_navigation_timeout_is_reported(site: str) -> None:
    from degeneric_api.core.errors import TargetTimeoutError

    timed = settings().model_copy(update={"browser_timeout_ms": 1500})
    with pytest.raises(TargetTimeoutError):
        BrowserRenderer(timed).render(f"{site}/slow", VIEWPORTS[:1])


def test_failed_navigation_cleans_up(site: str) -> None:
    import socket

    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    closed_port = probe.getsockname()[1]
    probe.close()

    renderer = BrowserRenderer(settings())
    with pytest.raises(TargetUnreachableError):
        renderer.render(f"http://127.0.0.1:{closed_port}/", VIEWPORTS[:1])

    # A second run after the failure proves the browser and context were freed.
    result = render(renderer, f"{site}/", VIEWPORTS[:1])
    assert result.views[0].image_width == 1440
