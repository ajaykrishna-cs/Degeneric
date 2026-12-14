# Degeneric

Degeneric analyses website design and reports measured findings with their evidence. It accepts a public URL, a screenshot, a ZIP of website source, or 2–5 related page URLs. It helps teams inspect typography, colour, layout, components, content presentation, responsiveness and selected accessibility signals, then gives an ordered action plan with evidence and acceptance criteria. It does not rewrite source code or produce an overall design score.

## How it works

- **URL:** Chromium captures desktop and mobile views, DOM structure and computed styles. Findings cite the measurements used.
- **Screenshot:** PNG, JPEG and WebP files are validated, re-encoded and analysed as pixels. The report states that DOM and CSS measurements are unavailable.
- **ZIP project:** HTML, React and Next.js source is inspected statically. Uploaded code is never run; runtime layout and viewport measurements are unavailable.
- **Multi-page URLs:** 2–5 pages are captured and analysed individually, then compared on selected repeated design patterns. Differences are evidence for review, not automatic defects.
- **Action plan:** findings and recommendations become ordered tasks with evidence, implementation steps, dependencies, expected outcomes and acceptance criteria. Each task says whether it is verified by re-analysis or by hand.

All input modes use the same finding and recommendation contracts, while reporting their different limits. Optional AI interpretation is off by default; deterministic rules work without an AI service.

## Project status

Phases 1–9 are implemented. The current implementation supports all four input modes and adds an actionable redesign plan to every report. Release readiness still depends on running the checks in CI and completing the checklist in [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md). Jobs and screenshots are held in process-local storage with a time-to-live; this is intended for low-volume evaluation, not a multi-instance production service.

## Requirements

- [Bun](https://bun.sh/) 1.2 or later for the web app.
- [uv](https://docs.astral.sh/uv/) for Python dependencies and commands.
- Chromium installed through Playwright for live URL capture.
- Git.

## Setup

From the repository root:

```powershell
Copy-Item .env.example .env
bun install
uv sync
uv run playwright install chromium
```

`.env.example` contains placeholders and defaults only. The app can run without an AI key. Never commit `.env` or real credentials.

Start the API and web app in separate terminals:

```powershell
uv run uvicorn degeneric_api.main:app --reload --port 8000
```

```powershell
bun run dev:web
```

Open <http://127.0.0.1:3000>. The API health endpoint is <http://127.0.0.1:8000/health>. The development web server proxies `/api` requests to `API_PROXY_TARGET` (default `http://127.0.0.1:8000`). Set `NEXT_PUBLIC_API_BASE_URL` only when the browser should call a separately hosted API; configure `CORS_ORIGINS` to match.

## Checks

```powershell
uv run pytest
uv run ruff check .
bun run typecheck:web
bun run test:web
bun run build:web
```

Playwright browser tests run against a local controlled fixture. Install Chromium as above before running them. The Vitest suite covers pure frontend helpers; the comparison slider is a keyboard- and pointer-operable UI component.

To run the landing-page browser check against a built web app, start the production web server in one terminal, then run this in PowerShell:

```powershell
$env:WEB_E2E_BASE_URL = "http://127.0.0.1:3000/"
uv run pytest apps/api/tests/test_landing_page_slider.py -v
```

That check covers the initial position, keyboard and mouse interaction, mobile touch dragging and narrow-screen overflow. CI builds and starts the web app, installs Chromium, and runs the same check.

## Architecture

The repository is a small monorepo:

- `apps/web` — Next.js App Router, React, TypeScript and Tailwind CSS.
- `apps/api` — FastAPI ingestion, analysis, recommendation and report endpoints.
- `packages/schemas` — Pydantic request and response contracts.
- `docs` — product, architecture, analysis, ingestion, screenshot and release documentation.

The API performs URL validation and capture, validates uploads, inspects ZIP contents without extracting or executing them, runs the analysis pipeline and returns reports. Jobs and artifacts currently live in process-local memory and temporary storage. There is no database or queue.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Analysis methods and limits](docs/ANALYSIS.md)
- [Website ingestion and URL safety](docs/INGESTION.md)
- [Screenshot processing](docs/SCREENSHOT.md)
- [Recommendation engine](docs/INTELLIGENCE.md)
- [Action plan engine](docs/ACTION_PLAN.md)
- [Initial release checklist](docs/RELEASE_CHECKLIST.md)
- [Product specification](docs/PRODUCT_SPEC.md)
- [Design principles](docs/DESIGN_FRAMEWORK.md)
- [Research behind recommendations](docs/DESIGN_KNOWLEDGE.md)
- [Data contracts](docs/DATA_MODELS.md)

## Current limitations

- URL analysis requires a reachable public site and installed Chromium. Private, local and nonstandard-port URLs are blocked.
- URL capture checks the primary host and each browser request, and pins the primary host after DNS validation. A subresource host could still change its DNS answer between the per-request check and Chromium's connection; a dedicated network proxy would provide a stronger boundary.
- URL capture does not enforce a strict total response-byte budget across the page and its subresources. Treat public capture as untrusted network work and apply process and egress controls.
- Jobs are process-local, expire, and are lost when the API restarts. There is no authentication, rate limiting or report history. Do not expose the API publicly without an appropriate deployment boundary and abuse controls.
- Screenshot pixel analysis cannot identify DOM semantics, exact CSS, device pixel ratio or interactive behavior.
- ZIP inspection is static and bounded; it cannot measure runtime styles, JavaScript behavior or responsive rendering.
- Multi-page analysis only compares selected measurable patterns and cannot infer whether a difference is intentional.
- The action plan is deterministic guidance. It cannot verify a change by itself, and it does not estimate time, cost or business impact. Screenshot and ZIP tasks stay conceptual because source or runtime access is limited.
- Accessibility findings are a limited heuristic review, not a WCAG conformance audit.

## License

MIT. See [LICENSE](LICENSE).
