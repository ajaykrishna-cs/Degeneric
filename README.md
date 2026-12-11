# Degeneric

### Beyond generic design.

Degeneric is an open-source website design intelligence platform. It analyses a website and reports what makes its design feel generic, inconsistent or poorly considered — with the evidence behind each finding.

It gives analysis and recommendations. It does not modify or rewrite website source code.

---

## The problem

AI website builders made site creation cheap. The result is a web full of similar sites:

- The same hero, the same card grid, the same typefaces.
- Weak visual hierarchy and inconsistent spacing.
- Visual identities that feel automated rather than intentional.

Degeneric answers with evidence, not with an opinion.

## Current status

**Phase 1 — Foundation.** Complete.

What works today:

- A landing page that explains the product and takes a website address.
- A URL check in the browser and a preview of the report shape (no analysis runs).
- An API with a health endpoint, typed settings, JSON logging and one error format.
- Shared data contracts for a request, website metadata, findings, recommendations and a report.

What is not built yet: website crawling, rendering, screenshots, the analysis engine and any AI model call.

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
│       └── tests/               # Pytest tests
├── packages/
│   └── schemas/                 # Shared Pydantic contracts
├── docs/
│   ├── ARCHITECTURE.md
│   ├── PRODUCT_SPEC.md
│   ├── DESIGN_FRAMEWORK.md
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
| Later phases | Playwright rendering, OpenCV, PostgreSQL, Redis and Celery |

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system shape, boundaries, decisions.
- [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) — mission, users, scope, non-goals.
- [docs/DESIGN_FRAMEWORK.md](docs/DESIGN_FRAMEWORK.md) — evaluation principles and dimensions.
- [docs/DATA_MODELS.md](docs/DATA_MODELS.md) — contracts and validation rules.

## Roadmap

- [x] Phase 1 — Foundation.
- [ ] Phase 2 — Website ingestion and rendering.
- [ ] Phase 3 — Design analysis engine.
- [ ] Phase 4 — Design intelligence and recommendations.
- [ ] Phase 5 — Screenshot and source-code input.
- [ ] Phase 6 — Evaluation and reliability.
- [ ] Phase 7 — Public release.

## Philosophy

- **Intentionality over trends.** A common pattern is not a defect.
- **Evidence over assumptions.** No finding without evidence.
- **Distinctiveness over uniformity.** No single house style.
- **Useful criticism over scoring.** Say what to change and why.
- **Accessibility matters.** Distinctiveness never excuses an unusable page.

## License

MIT. See [LICENSE](LICENSE).

---

Degeneric — beyond generic design.
