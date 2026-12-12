# Degeneric

### Beyond generic design.

Degeneric is an open-source website design intelligence platform. It analyses a website and reports what makes its design feel generic, inconsistent or poorly considered — with the evidence behind each finding.

It gives analysis and recommendations. It does not modify or rewrite website source code.

Degeneric also supports **multi-page URL analysis**: submit 2–5 pages from a
site to compare their typography, accent colors, repeated navigation, container
widths, and component radii alongside each page's normal report.

---

## The problem

AI website builders made site creation cheap. The result is a web full of similar sites:

- The same hero, the same card grid, the same typefaces.
- Weak visual hierarchy and inconsistent spacing.
- Visual identities that feel automated rather than intentional.

Degeneric answers with evidence, not with an opinion.

## Current status

**Phase 5 — Screenshot input.** Complete.

What works today:

- A landing page that explains the product and takes a website address or a screenshot.
- A real browser capture at desktop 1440×900 and mobile 390×844.
- Full-page screenshots, page metadata, structure, typography, colour, layout, imagery and DOM counts.
- Nine analysis dimensions with evidence-backed findings, severity and confidence.
- A website-context estimate, kept with its confidence and alternatives.
- Recommendations that cite the findings behind them, with priority, effort, expected impact and research sources.
- A deterministic rules path that always works, and an optional model provider whose text is validated before it is shown.
- Screenshot analysis: PNG, JPEG or WebP upload, checked and re-encoded before storage, then measured from pixels only.
- Live progress, cancel, error states and a report you can download as JSON.
- SSRF protection: DNS checks, private and metadata address blocking, redirect re-checks and host pinning.

What is not built yet: source-code input, report history, and any overall design score.

## Repository layout

```text
Degeneric/
├── apps/
│   ├── web/                     # Next.js frontend
│   │   ├── app/                 # Routes and global styles
│   │   ├── components/          # UI, shadcn-style primitives
│   │   └── lib/                 # Helpers and their tests
│   └── api/                     # FastAPI backend
│       ├── src/degeneric_api/   # Package: main, config, core, api routes
│       │   ├── ingestion/       # Capture: renderer, extraction, service
│       │   ├── analysis/        # Phase 3: one module per dimension
│       │   ├── intelligence/    # Phase 4: context, rules, providers, validation
│       │   └── screenshot/      # Phase 5: image decode, pixel modules, service
│       └── tests/               # Pytest tests
├── packages/
│   └── schemas/                 # Shared Pydantic contracts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── PRODUCT_SPEC.md
│   ├── DESIGN_FRAMEWORK.md
│   ├── ANALYSIS.md
│   ├── INTELLIGENCE.md
│   ├── SCREENSHOT.md
│   ├── DESIGN_KNOWLEDGE.md
│   └── DATA_MODELS.md
├── tests/                       # Cross-service and end-to-end tests (empty)
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Requirements

- [Bun](https://bun.sh) 1.2 or later — runs the frontend and installs its packages. No Node.js install is needed.
- [uv](https://docs.astral.sh/uv/) — installs Python and the backend dependencies.
- Git.

## Setup

```bash
# 1. Environment file
cp .env.example .env

# 2. Frontend dependencies
bun install

# 3. Backend: create the virtualenv and install the workspace
uv sync
```

## Run

Terminal 1 — API:

```bash
uv run uvicorn degeneric_api.main:app --reload --port 8000
```

Terminal 2 — web:

```bash
bun run dev:web
```

Then open:

- Web: http://127.0.0.1:3000
- API health: http://127.0.0.1:8000/health
- API docs: http://127.0.0.1:8000/docs

The browser capture needs Chromium once per machine:

```bash
uv run playwright install chromium
```

## Checks

```bash
# Backend tests and lint
uv run pytest
uv run ruff check .

# Frontend typecheck, unit tests and production build
bun run typecheck:web
bun run test:web
bun run build:web
```

In development the web app forwards `/api` to `http://127.0.0.1:8000`
(`API_PROXY_TARGET`). The browser stays same-origin, so CORS and private-network
prompts do not apply. Set `NEXT_PUBLIC_API_BASE_URL` only when the browser must
call the API on another host.

## Evaluation dimensions

| Dimension | Looks at |
| --- | --- |
| Visual identity | Uniqueness, personality, consistency |
| Typography | Hierarchy, readability, font choices |
| Layout | Composition, spacing, balance |
| Colour | Palette, contrast, relationships |
| Components | Consistency and repetition |
| Imagery | Relevance, quality, direction |
| Content presentation | Hierarchy and readability |
| Responsiveness | Behaviour across screen sizes |
| Accessibility | Contrast, semantics, usability |

## Technology

| Part | Choice |
| --- | --- |
| Web | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui |
| API | Python, FastAPI, Pydantic |
| Contracts | Pydantic models, shared by both sides |
| Tests | Pytest, Vitest, Playwright (Phase 6) |
| Image analysis | Pillow (decode, verify, quantise); NumPy and OpenCV are not used |
| Later phases | Source-code input, PostgreSQL, Redis and Celery |

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system shape, boundaries, decisions.
- [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) — mission, users, scope, non-goals.
- [docs/DESIGN_FRAMEWORK.md](docs/DESIGN_FRAMEWORK.md) — evaluation principles and dimensions.
- [docs/ANALYSIS.md](docs/ANALYSIS.md) — Phase 3 engine, checks, thresholds and limits.
- [docs/INTELLIGENCE.md](docs/INTELLIGENCE.md) — Phase 4 context, rules, model provider and validation.
- [docs/SCREENSHOT.md](docs/SCREENSHOT.md) — Phase 5 upload rules, pixel modules, thresholds and limits.
- [docs/DESIGN_KNOWLEDGE.md](docs/DESIGN_KNOWLEDGE.md) — the research behind each recommendation.
- [docs/DATA_MODELS.md](docs/DATA_MODELS.md) — contracts and validation rules.

## Roadmap

- [x] Phase 1 — Foundation.
- [x] Phase 2 — Website ingestion and rendering.
- [x] Phase 3 — Design analysis engine.
- [x] Phase 4 — Design intelligence and recommendations.
- [x] Phase 5 — Screenshot input.
- [ ] Phase 6 — Evaluation and reliability.
- [ ] Phase 7 — Public release.

## Philosophy

- **Intentionality over trends.** A common pattern is not a defect.
- **Evidence over assumptions.** No finding without evidence.
- **Distinctiveness over uniformity.** No single house style.
- **Useful criticism over scoring.** Say what to change, why it matters and how to check it.
- **Accessibility matters.** Distinctiveness never excuses an unusable page.

## License

MIT. See [LICENSE](LICENSE).

---

Degeneric — beyond generic design.
