# Degeneric

**Evidence-backed website design analysis — findings you can check, not opinions you must trust.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](apps/web/package.json)

[GitHub repository](https://github.com/ajaykrishna-cs/Degeneric) ·
[Windows setup](docs/LOCAL_SETUP.md) ·
[Documentation](#documentation) ·
[Architecture](#architecture)

Degeneric analyses a website's design and reports measured findings with their evidence. Give it a public URL, a screenshot, a ZIP file of website source, or 2–5 related page URLs. It measures typography, colour, layout, components, content presentation, responsiveness and selected accessibility signals. It then explains what the findings mean and gives an ordered action plan with acceptance criteria.

Degeneric does not rewrite your source code. It does not produce an overall design score.

---

## How it works

```text
Capture → Measure → Findings → Action Plan
```

1. **Capture** — Render the page in Chromium at desktop and mobile sizes, read an uploaded screenshot, or inspect project source as text.
2. **Measure** — Read DOM structure, computed styles or image pixels, and record where each value came from.
3. **Findings** — Compare the measurements against fixed, documented checks. Every finding shows the numbers it used.
4. **Action Plan** — Turn findings and recommendations into ordered tasks with evidence, steps, dependencies and acceptance criteria.

## Input modes

| Mode | What Degeneric does | Main limit |
| --- | --- | --- |
| **URL** | Captures desktop and mobile views in Chromium, with DOM structure and computed styles | Needs a reachable public site and installed Chromium |
| **Screenshot** | Validates and re-encodes PNG, JPEG and WebP files, then analyses them as pixels | No DOM, CSS, semantic or interactive measurements |
| **ZIP project** | Inspects HTML, React and Next.js source statically. Uploaded code is never run | No runtime layout, viewport or JavaScript behaviour measurements |
| **Multi-page URLs** | Analyses 2–5 pages individually, then compares selected repeated patterns | A difference is evidence for review, not proof of a defect |

## The nine dimensions

Every report covers the same nine dimensions. A dimension that could not be measured is marked unavailable — it never looks clean by default.

| # | Dimension | What is measured |
| --- | --- | --- |
| 1 | Visual identity | Consistency of type styles and accent colours |
| 2 | Typography | Heading scale, body size and line height, font count and sizes |
| 3 | Layout | Spacing values, container width, section padding |
| 4 | Colour | Palette size and near-duplicate colours |
| 5 | Components | Button consistency, corner radii, shadow styles |
| 6 | Imagery | Rendered size vs. natural size, aspect ratio changes |
| 7 | Content presentation | Heading structure and paragraph length |
| 8 | Responsiveness | Horizontal overflow, mobile navigation, touch target size |
| 9 | Accessibility | Contrast estimates, alt text, landmarks, heading order, page language |

See [docs/ANALYSIS.md](docs/ANALYSIS.md) for the exact checks and thresholds, and [docs/DESIGN_FRAMEWORK.md](docs/DESIGN_FRAMEWORK.md) for the principles behind them.

## Features

- **Evidence-backed findings.** Each finding cites the measured values, elements and viewports behind it. A finding without evidence is rejected by the schema.
- **Contextual recommendations.** Recommendations cite the findings they answer and the research they apply. Measurable problems and design opportunities stay separate — a popular pattern is not treated as a fault.
- **Ordered action plans.** Related findings become one task, ordered by priority and dependencies. Each task has implementation steps, an expected outcome and observable acceptance criteria.
- **Verified or checked by hand.** Every task states how to check it: re-run the analysis (`reanalysis`) or confirm it manually (`manual`). A task that is implemented is not automatically marked as verified.
- **No score, no code changes.** There is no overall design score, and Degeneric never rewrites your code or verifies a change by itself.
- **Works without AI.** Optional AI interpretation is off by default. Deterministic rules build the full report on their own.

---

## Getting started

### Windows — one-command setup (recommended)

Open PowerShell in any directory and run:

```powershell
irm https://raw.githubusercontent.com/ajaykrishna-cs/Degeneric/main/scripts/launcher/install.ps1 | iex
```

The script installs Degeneric under `%LOCALAPPDATA%\Programs\Degeneric`, installs dependencies and Chromium, starts the app and opens your browser at <http://127.0.0.1:3000>. Run the same command again to update — your `.env` and local files are kept.

Requirements: Windows 10 or 11 (64-bit), PowerShell 5.1 or later, and network access for the first download. See [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) for update, stop, status and troubleshooting commands.

### Manual development setup

Requirements: [Bun](https://bun.sh/) 1.2 or later, [uv](https://docs.astral.sh/uv/), Git, and Chromium installed through Playwright.

From the repository root:

```powershell
Copy-Item .env.example .env
bun install
uv sync
uv run playwright install chromium
```

`.env.example` contains placeholders and defaults only. The app runs without an AI key. Never commit `.env` or real credentials.

Start the API and the web app in separate terminals:

```powershell
uv run uvicorn degeneric_api.main:app --reload --port 8000
```

```powershell
bun run dev:web
```

Open <http://127.0.0.1:3000>. The API health endpoint is <http://127.0.0.1:8000/health>. In development the web server proxies `/api` requests to `API_PROXY_TARGET` (default `http://127.0.0.1:8000`). Set `NEXT_PUBLIC_API_BASE_URL` only when the browser should call a separately hosted API, and configure `CORS_ORIGINS` to match.

### Checks

```powershell
uv run pytest
uv run ruff check .
bun run typecheck:web
bun run test:web
bun run build:web
```

These are the same checks defined in [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Playwright browser tests run against a local controlled fixture, so install Chromium first. See [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) before treating a local pass as a release pass.

---

## Architecture

Degeneric is a small monorepo. The browser presents forms and reports. The API validates inputs, captures or inspects them, and returns reports.

```text
apps/web/                     Next.js web app and typed client
apps/api/src/degeneric_api/   API routes and analysis services
packages/schemas/             Shared Pydantic request and response contracts
docs/                         Setup, architecture and method documentation
```

| Layer | Technology |
| --- | --- |
| Web | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS |
| API | FastAPI, Uvicorn, Pydantic, Pillow, Playwright (Chromium) |
| Contracts | Pydantic models in `packages/schemas`, shared through JSON |
| Tooling | Bun workspaces (web), uv workspace (Python) |

Jobs and artifacts live in process-local memory and temporary storage with a time-to-live. There is no database or queue. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full layout and runtime flow, and [docs/WEB_DEPLOYMENT.md](docs/WEB_DEPLOYMENT.md) for the Netlify and Cloud Run deployment.

## Privacy, security and limitations

- **Local by default.** All analysis runs on your computer. The API listens on `127.0.0.1` only. Captures and reports expire after one hour and are lost when the API restarts.
- **URL safety.** Only public HTTP/HTTPS sites on standard ports are accepted. Private, local and nonstandard-port URLs are blocked, each browser request is rechecked, and the primary host is pinned after DNS validation. A subresource host could still change its DNS answer between the check and Chromium's connection; a dedicated network proxy would give a stronger boundary.
- **No total byte budget.** URL capture does not enforce a strict response-byte limit across the page and its subresources. Treat public capture as untrusted network work and apply process and egress controls.
- **Not a public service yet.** Jobs are process-local and expire. There is no report history. Do not expose the API publicly without an appropriate deployment boundary and abuse controls. This setup suits low-volume evaluation, not a multi-instance production service.
- **Input limits.** Screenshot analysis cannot recover DOM semantics, exact CSS or interactive behaviour. ZIP inspection is static and bounded; it cannot measure runtime styles or responsive rendering. Multi-page comparison covers selected patterns only and cannot tell whether a difference is intentional.
- **Accessibility scope.** Accessibility findings are a limited heuristic review, not a WCAG conformance audit.
- **Action plan limits.** The plan is deterministic guidance. It does not estimate time, cost or business impact, and it cannot verify a change by itself. Screenshot and ZIP tasks stay conceptual because source or runtime access is limited.
- **Optional AI.** If you configure an AI provider and key in `.env`, analysis text is sent to that provider. With the default `AI_PROVIDER=none`, no AI service is called.

## Documentation

**Setup and deployment**

- [Local setup (Windows)](docs/LOCAL_SETUP.md) — one-command install, update, stop and troubleshooting
- [Web deployment](docs/WEB_DEPLOYMENT.md) — Netlify frontend and Cloud Run API
- [Windows build notes](docs/WINDOWS_BUILD.md)
- [Windows packaging audit](docs/WINDOWS_PACKAGING_AUDIT.md)

**How analysis works**

- [Architecture](docs/ARCHITECTURE.md)
- [Analysis methods and limits](docs/ANALYSIS.md)
- [Website ingestion and URL safety](docs/INGESTION.md)
- [Screenshot processing](docs/SCREENSHOT.md)
- [Recommendation engine](docs/INTELLIGENCE.md)
- [Action plan engine](docs/ACTION_PLAN.md)

**Product, data and release**

- [Product specification](docs/PRODUCT_SPEC.md)
- [Design principles](docs/DESIGN_FRAMEWORK.md)
- [Research behind recommendations](docs/DESIGN_KNOWLEDGE.md)
- [Data contracts](docs/DATA_MODELS.md)
- [Initial release checklist](docs/RELEASE_CHECKLIST.md)

## License

MIT. See [LICENSE](LICENSE).
