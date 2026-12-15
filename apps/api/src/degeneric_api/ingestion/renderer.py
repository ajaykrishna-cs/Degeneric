"""Playwright rendering service.

One job gets one isolated Chromium instance. Each viewport gets a fresh
browser context, so cookies and storage never leak between the desktop and
mobile captures. Service Workers are disabled and WebSocket connections are
refused so the route-level URL checks see all browser network traffic. The
browser is closed in ``finally`` even when navigation fails.

Timeouts are explicit. The page is never awaited until "network idle": many
sites keep long-lived connections open. Instead the render waits for
``domcontentloaded``, a bounded ``load``, a short scroll pass for lazy content
and a configurable settle delay.
"""

from __future__ import annotations

import base64
import contextlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from degeneric_schemas import Viewport
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Response,
    sync_playwright,
)
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from degeneric_api.config import Settings
from degeneric_api.core.errors import (
    AppError,
    RenderFailedError,
    TargetBlockedError,
    TargetTimeoutError,
    TargetUnreachableError,
)
from degeneric_api.ingestion.extraction import EXTRACT_JS, METADATA_JS, read_png_size
from degeneric_api.ingestion.ssrf import SafeTarget, UrlGuard

logger = logging.getLogger(__name__)

SCROLL_JS = """async () => {
  const step = Math.max(window.innerHeight * 0.8, 400);
  const limit = Math.min(document.documentElement.scrollHeight, 30000);
  for (let y = 0; y < limit; y += step) {
    window.scrollTo(0, y);
    await new Promise((resolve) => setTimeout(resolve, 40));
  }
  window.scrollTo(0, 0);
  await new Promise((resolve) => setTimeout(resolve, 150));
  return true;
}"""


@dataclass(frozen=True)
class ViewportRender:
    """Everything captured at one viewport size."""

    viewport: Viewport
    screenshot: bytes
    image_width: int
    image_height: int
    truncated: bool
    document_width: int
    document_height: int
    final_url: str
    http_status: int | None
    redirect_count: int
    metadata: dict[str, Any]
    extraction: dict[str, Any]
    captured_at: datetime


@dataclass(frozen=True)
class RenderResult:
    """The output of one render job, before storage."""

    target: SafeTarget
    views: list[ViewportRender]
    engine: str
    engine_version: str | None
    user_agent: str | None
    duration_ms: int
    requested_at: datetime
    completed_at: datetime


ProgressCallback = Callable[[int, str], None]


class BrowserRenderer:
    """Render a validated URL at one or more viewport sizes."""

    def __init__(self, settings: Settings, guard: UrlGuard | None = None) -> None:
        self.settings = settings
        self.guard = guard or UrlGuard(allow_private_network=settings.allow_private_network)

    def render(
        self,
        url: str,
        viewports: list[Viewport],
        progress: ProgressCallback | None = None,
    ) -> RenderResult:
        requested_at = datetime.now(UTC)
        started = time.perf_counter()
        target = self.guard.resolve(url)
        self._notify(progress, 20, "Opening the website in a browser")

        views: list[ViewportRender] = []
        engine = "chromium"
        engine_version: str | None = None
        user_agent: str | None = None

        with sync_playwright() as playwright:
            browser = self._launch(playwright, target)
            try:
                engine_version = browser.version
                for index, viewport in enumerate(viewports):
                    self._notify(
                        progress,
                        25 + int(45 * index / max(len(viewports), 1)),
                        f"Rendering the {viewport.name} view",
                    )
                    view = self._capture(browser, target, viewport)
                    views.append(view)
                    user_agent = user_agent or self._user_agent(browser)
            finally:
                try:
                    browser.close()
                except PlaywrightError:  # pragma: no cover - close is best effort
                    logger.warning("browser_close_failed")

        completed_at = datetime.now(UTC)
        duration_ms = int((time.perf_counter() - started) * 1000)
        return RenderResult(
            target=target,
            views=views,
            engine=engine,
            engine_version=engine_version,
            user_agent=user_agent,
            duration_ms=duration_ms,
            requested_at=requested_at,
            completed_at=completed_at,
        )

    # -- browser ---------------------------------------------------------

    def _launch(self, playwright: Any, target: SafeTarget) -> Browser:
        args = [
            "--no-proxy-server",
            "--disable-dev-shm-usage",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-default-apps",
            "--disable-sync",
            "--metrics-recording-only",
            "--no-first-run",
        ]
        if not self.settings.allow_private_network:
            args.append(f"--host-resolver-rules={self.guard.host_resolver_rule(target)}")
        try:
            return playwright.chromium.launch(
                headless=True,
                args=args,
                chromium_sandbox=self.settings.chromium_sandbox,
            )
        except PlaywrightError as exc:
            logger.error("browser_launch_failed", exc_info=exc)
            raise RenderFailedError(
                "The browser could not start. Install Chromium with 'playwright install chromium'."
            ) from exc

    def _new_context(self, browser: Browser, viewport: Viewport) -> BrowserContext:
        is_mobile = viewport.name.lower() == "mobile"
        return browser.new_context(
            viewport={"width": viewport.width, "height": viewport.height},
            screen={"width": viewport.width, "height": viewport.height},
            device_scale_factor=1,
            is_mobile=is_mobile,
            has_touch=is_mobile,
            locale="en-US",
            color_scheme="light",
            reduced_motion="reduce",
            ignore_https_errors=False,
            # Playwright request routes do not see page requests handled by a
            # Service Worker. Block them so every network request goes through
            # the URL guard.
            service_workers="block",
        )

    def _capture(self, browser: Browser, target: SafeTarget, viewport: Viewport) -> ViewportRender:
        timeout = self.settings.browser_timeout_ms
        captured_at = datetime.now(UTC)
        guarded = {"blocked": False}

        def guard_request(route: Any) -> None:
            try:
                if self.guard.is_request_allowed(route.request.url):
                    route.continue_()
                else:
                    guarded["blocked"] = True
                    route.abort("blockedbyclient")
            except PlaywrightError:  # pragma: no cover - page may already close
                guarded["blocked"] = True

        context = self._new_context(browser, viewport)
        try:
            context.route("**/*", guard_request)
            # WebSocket traffic is not part of context.route(). Do not connect
            # to any WebSocket destination; the capture flow never needs one.
            context.route_web_socket(lambda _url: True, self._block_websocket)
            page = context.new_page()
            page.set_default_timeout(timeout)
            page.set_default_navigation_timeout(timeout)
            page.on("dialog", lambda dialog: dialog.dismiss())
            page.on("download", lambda download: download.cancel())
            context.on("page", self._close_extra_page(page))

            response = self._navigate(page, target)
            self._settle(page)
            final_url = page.url
            self._verify_final_url(final_url, guarded)

            redirect_count = self._redirect_count(response)
            if redirect_count > self.settings.ingestion_max_redirects:
                raise TargetUnreachableError("The website redirected too many times.")

            metadata = page.evaluate(METADATA_JS)
            extraction = page.evaluate(EXTRACT_JS)
            if not isinstance(metadata, dict) or not isinstance(extraction, dict):
                raise RenderFailedError("The page could not be measured.")

            screenshot, image_width, image_height, truncated = self._screenshot(
                context, page, viewport
            )
            document = metadata.get("document") or {}
            return ViewportRender(
                viewport=viewport,
                screenshot=screenshot,
                image_width=image_width,
                image_height=image_height,
                truncated=truncated,
                document_width=int(document.get("width") or viewport.width),
                document_height=int(document.get("height") or viewport.height),
                final_url=final_url,
                http_status=response.status if response else None,
                redirect_count=redirect_count,
                metadata=metadata,
                extraction=extraction,
                captured_at=captured_at,
            )
        except AppError:
            raise
        except PlaywrightTimeoutError as exc:
            raise TargetTimeoutError(
                "The website did not finish rendering within the time limit."
            ) from exc
        except PlaywrightError as exc:
            if guarded["blocked"]:
                raise TargetBlockedError(
                    "The website tried to reach a blocked destination."
                ) from exc
            raise TargetUnreachableError(self._navigation_message(str(exc))) from exc
        finally:
            try:
                context.close()
            except PlaywrightError:  # pragma: no cover - close is best effort
                logger.warning(
                    "context_close_failed",
                    extra={"extra_fields": {"viewport": viewport.name}},
                )

    def _navigate(self, page: Page, target: SafeTarget) -> Response | None:
        try:
            return page.goto(
                target.url,
                wait_until="domcontentloaded",
                timeout=self.settings.browser_timeout_ms,
            )
        except PlaywrightError as exc:
            message = str(exc)
            if "ERR_TOO_MANY_REDIRECTS" in message:
                raise TargetUnreachableError("The website redirected too many times.") from exc
            raise

    def _settle(self, page: Page) -> None:
        try:
            page.wait_for_load_state("load", timeout=min(10_000, self.settings.browser_timeout_ms))
        except PlaywrightTimeoutError:
            # A persistent connection is not a failure; the DOM is already there.
            logger.info("load_state_timeout")
        try:
            page.evaluate(SCROLL_JS)
        except PlaywrightError:  # pragma: no cover - scrolling is best effort
            logger.info("scroll_pass_failed")
        try:
            page.evaluate(
                "() => (document.fonts && document.fonts.ready)"
                " ? document.fonts.ready.then(() => true) : true"
            )
        except PlaywrightError:  # pragma: no cover - fonts are best effort
            logger.info("font_wait_failed")
        page.wait_for_timeout(self.settings.ingestion_settle_ms)

    def _verify_final_url(self, final_url: str, guarded: dict[str, bool]) -> None:
        if guarded["blocked"]:
            raise TargetBlockedError("The website redirected to a blocked destination.")
        if not final_url.startswith(("http://", "https://")):
            raise TargetUnreachableError("The website did not return a web page.")
        # Resolve the final host again. ``goto`` followed redirects already,
        # and every hop was checked by the request guard; this is the final
        # assertion that the page we measured is a public destination.
        self.guard.resolve(final_url)

    def _screenshot(
        self, context: BrowserContext, page: Page, viewport: Viewport
    ) -> tuple[bytes, int, int, bool]:
        content_height = float(viewport.height)
        height = 0
        try:
            session = context.new_cdp_session(page)
            metrics = session.send("Page.getLayoutMetrics")
            content = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
            content_height = float(content.get("height") or viewport.height)
            height = int(
                min(
                    max(content_height, viewport.height),
                    self.settings.ingestion_max_screenshot_height,
                )
            )
            width = viewport.width
            result = session.send(
                "Page.captureScreenshot",
                {
                    "format": "png",
                    "fromSurface": True,
                    "captureBeyondViewport": True,
                    "clip": {"x": 0, "y": 0, "width": width, "height": height, "scale": 1},
                },
            )
            data = base64.b64decode(result["data"])
        except (PlaywrightError, KeyError, ValueError) as exc:
            logger.warning("cdp_screenshot_failed", exc_info=exc)
            try:
                data = page.screenshot(full_page=True, type="png")
            except PlaywrightError as fallback_exc:
                raise RenderFailedError("The page could not be captured.") from fallback_exc
            height = 0

        image_width, image_height = read_png_size(data)
        if image_width == 0 and image_height == 0:
            raise RenderFailedError("The page screenshot was not a valid image.")
        truncated = bool(height) and content_height > height
        return data, image_width, image_height, truncated

    @staticmethod
    def _block_websocket(websocket: Any) -> None:
        websocket.close()

    @staticmethod
    def _close_extra_page(main_page: Page) -> Callable[[Page], None]:
        def close(page: Page) -> None:
            if page is not main_page:
                with contextlib.suppress(PlaywrightError):  # pragma: no cover
                    page.close()

        return close

    @staticmethod
    def _redirect_count(response: Response | None) -> int:
        count = 0
        request = response.request if response else None
        while request is not None and request.redirected_from is not None:
            count += 1
            request = request.redirected_from
        return min(count, 20)

    def _user_agent(self, browser: Browser) -> str | None:
        # Chromium's default UA is enough for reproducibility; read it once so
        # a stored result states exactly which client produced the capture.
        try:
            with browser.new_context() as context:
                page = context.new_page()
                agent = page.evaluate("() => navigator.userAgent")
                return str(agent)[:500] if agent else None
        except PlaywrightError:  # pragma: no cover - metadata only
            return None

    @staticmethod
    def _navigation_message(message: str) -> str:
        if "ERR_NAME_NOT_RESOLVED" in message:
            return "The website address could not be resolved."
        if "ERR_CERT_" in message or "SSL" in message:
            return "The website has an invalid TLS certificate."
        if "ERR_TOO_MANY_REDIRECTS" in message:
            return "The website redirected too many times."
        connection_errors = (
            "ERR_CONNECTION_REFUSED",
            "ERR_CONNECTION_TIMED_OUT",
            "ERR_CONNECTION_CLOSED",
            "ERR_CONNECTION_RESET",
        )
        if any(code in message for code in connection_errors):
            return "The website refused or dropped the connection."
        return "The website could not be reached."

    @staticmethod
    def _notify(progress: ProgressCallback | None, value: int, message: str) -> None:
        if progress is not None:
            progress(value, message)
