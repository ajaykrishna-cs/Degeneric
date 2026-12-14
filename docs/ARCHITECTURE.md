# Architecture

Degeneric is a small monorepo with a Next.js web app, a FastAPI service, and shared Pydantic contracts. The browser is responsible for presentation and sending inputs. The API validates inputs, performs capture or static analysis, and returns evidence-backed reports.

## Repository layout

```text
apps/web/                     Next.js App Router, UI components and typed client
apps/api/src/degeneric_api/   API routes and analysis services
apps/api/tests/               API, analysis, upload and controlled-browser tests
packages/schemas/             Shared Pydantic contracts
docs/                         Architecture, methods, setup and release notes
```

## Runtime flow

| Input | Processing | Report limitations |
| --- | --- | --- |
| URL | Validate URL and DNS, render with Playwright Chromium, extract DOM and computed styles, analyse findings, build recommendations | Requires a reachable public site and browser; primary host is DNS-pinned, subresource requests are guarded |
| Screenshot | Validate image type, dimensions and pixel count; decode and re-encode; run pixel measurements | No DOM, CSS, semantic or interactive measurements |
| ZIP project | Inspect bounded archive entries and read supported source as text; run static analysis | No uploaded code execution or runtime/viewport measurements |
| Multi-page URLs | Run URL analysis per page, then compare selected measurements across 2–5 pages | Not every dimension can be compared; difference is not automatically a defect |
| Action plan | Read stored findings and recommendations, group them by theme, then order tasks by priority and dependencies | Adds no measurement, cannot verify a change and does not modify code |

Reports preserve observations, interpretation, recommendations and the action plan as distinct fields. Missing data is reported as unavailable rather than treated as a negative finding. Optional AI interpretation is behind a provider interface and disabled by default; deterministic rules remain available without it.

## Main boundaries

- `apps/web` presents forms, progress, reports and exports. It does not make server-side network or security decisions.
- `apps/api/api/routes` validates HTTP input and coordinates services.
- `apps/api/ingestion` handles URL capture and bounded static ZIP inspection.
- `apps/api/screenshot` validates images and measures pixel-level evidence.
- `apps/api/analysis` evaluates evidence against documented checks.
- `apps/api/intelligence` adds context and recommendations tied to findings.
- `apps/api/actions` turns findings and recommendations into an ordered, verifiable action plan without adding evidence.
- `packages/schemas` owns strict request and response models shared through JSON contracts.

## Persistence and operational shape

Jobs are held in process-local dictionaries and artifacts in temporary storage with a TTL. There is no database, distributed queue, authentication, rate limit or report history. This keeps setup simple for a low-volume evaluation, but it requires deployment-level protection and a single API process. Restarting the API loses in-memory jobs.

## Security boundaries

- URL ingestion accepts HTTP(S), blocks non-public destinations and rechecks browser requests and redirects. The primary host uses a validated DNS pin. See [INGESTION.md](INGESTION.md) for details and residual risk.
- Screenshot data is size- and dimension-bounded before decoding and re-encoded before analysis.
- ZIP processing rejects unsafe paths, links, nested archives, oversized members, excessive expansion and excessive compression ratios. Files are read under limits in memory; nothing is extracted or executed.
- Environment files are ignored by Git; `.env.example` contains defaults and placeholders only.

These safeguards reduce input risk but do not replace a restricted deployment network, process isolation, public-service abuse controls or a full security audit.

## Tests and checks

`uv run pytest` exercises analysis, API contracts, controlled uploads and local browser fixtures. `uv run ruff check .` checks Python style. The frontend uses `bun run typecheck:web`, `bun run test:web` and `bun run build:web`. CI provisions Chromium for the controlled browser tests. See the [release checklist](RELEASE_CHECKLIST.md) for how to interpret environment-blocked checks and current limitations.
