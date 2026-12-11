# Architecture

Status: draft for Phase 1 review. This document records decisions, not aspirations.

## 1. System shape

Two applications, one shared contract package.

```text
apps/web (Next.js)  ──HTTP──▶  apps/api (FastAPI)
                                     │
                    ┌────────────────┴────────────────┐
                    │        analysis pipeline        │
                    │  1 ingest → 2/3 inspect+analyse │
                    │  → 4 intelligence → 5 recommend │
                    │  → 6 report                     │
                    └────────────────┬────────────────┘
                                     │
                     Playwright · OpenCV · AI provider layer
```

`packages/schemas` holds the JSON contracts. The frontend and backend both derive types from it.

## 2. Pipeline stages

| Stage | Module (`apps/api/app/...`) | Input | Output |
| --- | --- | --- | --- |
| 1 Input processing | `ingestion/` | URL, screenshot, ZIP | Normalised, validated target |
| 2 Visual analysis | `analysis/visual/` | Screenshots | Visual measurements |
| 3 Structural analysis | `inspection/` | Live page or files | DOM + CSS evidence |
| 4 Design intelligence | `intelligence/` | Stages 2–3 + context | Observations, candidate findings |
| 5 Recommendation engine | `intelligence/recommend/` | Candidate findings | Validated, prioritised, de-duplicated findings |
| 6 Report generation | `report/` | Findings + evidence | Report contract |

Rules:

- Each stage has a typed input and output, defined in `packages/schemas`.
- A stage is pure where possible: same input, same output.
- Network, browser and model access happen only in the stage that owns them.
- Each stage is testable alone with saved fixtures.

## 3. Deterministic first, model second

Most findings must come from measurement, not a model:

- DOM/CSS: font families and sizes, spacing scale, colour values, contrast ratios, heading order, image dimensions, landmark elements.
- Computer vision: colour clustering, whitespace ratio, alignment, text density, image quality signals.

The vision-language model does the parts rules cannot: judge whether a choice fits the site's purpose, name an identity, catch composition problems. Every model claim must cite evidence from earlier stages. The validator drops claims it cannot trace.

## 4. AI provider layer

`intelligence/providers/` defines one interface — text completion and image understanding — with one adapter per provider. Nothing in the pipeline imports a vendor SDK directly.

- Model choice lives in configuration, per task.
- Prompts are versioned files with tests.
- Responses are requested as structured output and validated with Pydantic.
- Model calls are logged with cost and latency estimates.

## 5. Security model

| Risk | Control |
| --- | --- |
| SSRF via URL input | Resolve DNS first, reject private/loopback/link-local ranges, re-check on every redirect |
| Unsafe redirects | Follow at most N redirects, validate each hop |
| ZIP bombs / path traversal | Size and entry caps, reject absolute and `..` paths, read in memory with a limit |
| Untrusted code execution | Never run uploaded code; static inspection only |
| Browser sandbox escape | Run the browser in a container with restricted networking and no host mounts |
| Resource abuse | Per-request timeouts, page count limits, rate limits |
| Secret leakage | Secrets only in environment variables, never in logs or responses |

## 6. Asynchronous work

Analysis is slow (seconds to minutes). Phase 2 runs it as a background task inside the API with a job record. Redis + Celery is added only when the API must serve more than one worker or survive restarts mid-job, since a job must then be resumeable and shared.

## 7. Persistence

Phase 1–2 needs no database: jobs are in memory or on disk. PostgreSQL arrives with user accounts and report history, via SQLAlchemy. The report contract is storage-agnostic so this switch does not touch the pipeline.

## 8. Decisions to resolve before Phase 2

1. **Rendering isolation** — separate Playwright container/service, or a process inside the API container? Separate service is safer, but adds a deployment unit.
2. **Screenshot storage** — object storage, local disk with a TTL, or regenerate on demand?
3. **Site context detection** — infer the site type (portfolio, SaaS, e-commerce, editorial) from DOM signals, ask the user, or both?
4. **Job transport** — in-process background task with polling vs. Redis queue from the start.
5. **Vision provider** — which provider is the default, and how are cost limits enforced?
6. **Multi-page scope** — single landing page first, or crawl a small page set in Phase 2?

## 9. Observability

Structured JSON logs with a request/job id that flows through every stage. Each stage logs its duration and its output counts. Errors carry a stable code so the frontend can show a clear message.
