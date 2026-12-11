# Architecture

Status: Phase 1 (foundation) implemented. Phase 2 designs are marked as decisions to resolve.

## 1. System shape

Two applications and one shared contract package, in a single repository.

```text
apps/web (Next.js)  ──HTTP──▶  apps/api (FastAPI)
                                     │
                          analysis pipeline (Phase 2–5)
                          1 ingest → 2/3 inspect + analyse
                          → 4 intelligence → 5 recommend → 6 report
```

The API is the only place that will touch the network, a browser or a model. The web app renders data and sends requests.

## 2. Repository layout

```text
apps/web/                    Next.js app (App Router)
  app/                       Routes, layout, global styles
  components/                UI primitives (shadcn style) and feature components
  lib/                       Pure helpers with unit tests
apps/api/
  src/degeneric_api/         Importable package
    main.py                  App factory
    config.py                Settings from environment
    core/                    logging, errors, middleware
    api/routes/              HTTP routes
  tests/                     Pytest tests
packages/schemas/src/        Shared Pydantic contracts
```

## 3. Component responsibilities

| Component | Owns | Must not |
| --- | --- | --- |
| `apps/web` | Presentation, form input, report display | Validate security, call third parties |
| `apps/api` | Input validation, pipeline, persistence, AI calls | Render HTML templates |
| `packages/schemas` | Data contracts shared by both sides | Import either app |

## 4. Data flow (target pipeline)

| Stage | Module (planned) | Input | Output |
| --- | --- | --- | --- |
| 1 Input processing | `degeneric_api/ingestion/` | URL, screenshot, ZIP | `AnalysisRequest` + safe target |
| 2 Visual analysis | `degeneric_api/analysis/visual/` | Screenshots | Visual measurements |
| 3 Structural analysis | `degeneric_api/inspection/` | Rendered page | DOM and CSS evidence |
| 4 Design intelligence | `degeneric_api/intelligence/` | Stages 2–3 + context | Candidate findings |
| 5 Recommendation engine | `degeneric_api/intelligence/recommend/` | Candidate findings | Validated findings |
| 6 Report generation | `degeneric_api/report/` | Findings + evidence | `AnalysisReport` |

Rules:

- Every stage input and output is a contract in `packages/schemas`.
- A stage is testable alone, with saved fixtures and no network.
- Model access happens only behind the provider interface in stage 4.

## 5. Technology choices

| Area | Choice | Why |
| --- | --- | --- |
| Web framework | Next.js 15, React 19, TypeScript | Server rendering, typed UI, one build tool |
| Styling | Tailwind CSS v4, shadcn-style components | Tokens in CSS, components owned in the repo |
| API | FastAPI + Pydantic | Typed contracts, automatic docs, fast tests |
| Python tooling | uv workspace | One lockfile, one virtualenv, pins the Python version |
| JS tooling | Bun | Installs and builds without a separate Node install |
| Logging | JSON lines with a request id | Machine-readable from day one |

## 6. Architectural boundaries

1. **Contracts are the only shared code path.** The web app and API exchange JSON that follows `packages/schemas`. No shared database model, no shared mutable state.
2. **Strict contracts.** Models forbid unknown fields (`extra="forbid"`). A new field is a deliberate change on both sides.
3. **Errors have one shape.** `{"error": {"code", "message", "details"}, "request_id"}`. Codes are stable.
4. **Settings are validated at startup.** A bad value stops the process, not a request.
5. **No infrastructure before need.** No PostgreSQL, Redis or Celery in Phase 1.

## 7. Security model (Phase 2 work, decided now)

| Risk | Control |
| --- | --- |
| SSRF via URL | Resolve DNS, reject private/loopback/link-local ranges, re-check every redirect |
| Redirect abuse | Cap redirect count, validate each hop |
| ZIP bombs, path traversal | Entry and size caps, reject absolute and `..` paths |
| Untrusted code | Never execute uploaded code; static inspection only |
| Browser escape | Render in a container with restricted network, no host mounts |
| Abuse | Per-request timeout, page and rate limits |
| Secrets | Environment only; never logged or returned |

The web-side URL check is a convenience, not a security control.

## 8. Decisions resolved in Phase 1

- **Python package layout**: `apps/api/src/degeneric_api`, installed as an editable package. Tests import the package, not a local path.
- **Monorepo tooling**: Bun workspaces for JS, uv workspace for Python. No Turborepo/Nx: two apps do not justify it yet.
- **Shared contracts**: Pydantic is the source of truth. TypeScript types for the web app will be generated from the JSON Schema export when the first endpoint returns a report (Phase 2/4).
- **Frontend components**: shadcn/ui pattern (code in the repo, `components.json` present) with a custom token set instead of default themes.

## 9. Decisions to resolve before Phase 2

1. **Rendering isolation** — separate Playwright service, or a process inside the API container?
2. **Screenshot storage** — local disk with a TTL, or object storage?
3. **Job transport** — in-process background task with polling, or Redis queue from the start?
4. **Site context detection** — infer from DOM signals, ask the user, or both?
5. **Multi-page scope** — single page first, or a small crawl set?
6. **Type sharing** — generate TS types from JSON Schema, or hand-maintain a thin client?

## 10. Observability

- One JSON log line per request: method, path, duration, request id.
- Request id also returned in the `X-Request-ID` header and in every error body.
- Later stages log duration and output counts per stage.
