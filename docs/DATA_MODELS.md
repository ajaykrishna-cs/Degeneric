# Data Models

Status: draft for Phase 1 review. These are contracts, not tables. No database exists yet.

The JSON Schema in `packages/schemas` is the source of truth. Pydantic models and TypeScript types are generated from it.

## AnalysisRequest

```text
AnalysisRequest
├── input_type     url | screenshot | source
├── url            https URL            (input_type=url)
├── screenshot     file reference       (input_type=screenshot)
├── archive        file reference       (input_type=source)
├── site_context   auto | portfolio | saas | ecommerce | editorial | marketing
└── viewports      default [desktop 1440x900, mobile 390x844]
```

## AnalysisJob

```text
AnalysisJob
├── id             uuid
├── status         queued | running | failed | completed
├── stage          ingest | inspect | analyse | reason | recommend | report
├── progress       0..1
├── error          { code, message } | null
├── created_at     timestamp
└── updated_at     timestamp
```

Error codes are stable strings (`INVALID_URL`, `BLOCKED_HOST`, `RENDER_TIMEOUT`, `UPLOAD_TOO_LARGE`, `ARCHIVE_UNSAFE`, `ANALYSIS_FAILED`) so the frontend can map each to a message.

## Evidence

```text
Evidence
├── id             string
├── type           dom | css | metric | pixels | model
├── scene          desktop | mobile | source
├── selector       string | null
├── detail         type-specific payload
└── source_stage   1..4
```

## Finding

```text
Finding
├── id             string
├── dimension      visual_identity | typography | layout | colour |
│                  components | imagery | content | responsiveness | accessibility
├── kind           measurable | subjective
├── title          string
├── location       string
├── evidence_ids   string[]
├── rationale      string
├── suggestion     string
├── priority       high | medium | low
├── effort         small | medium | large
└── confidence    0..1
```

## Report

```text
Report
├── id             uuid
├── job_id         uuid
├── input          { type, url | file_name }
├── context        detected or chosen profile
├── summary        short narrative
├── findings       Finding[]
├── screenshots    { desktop, mobile } file references
├── generated_at   timestamp
└── engine_version string
```

`engine_version` and the prompt versions are recorded so a report can be reproduced and compared across engine releases.

## Storage plan

| Phase | Storage |
| --- | --- |
| 1–2 | In-memory job store; artifacts on local disk under `storage/` with a TTL |
| 3+ | PostgreSQL for jobs and reports (SQLAlchemy), local or object storage for artifacts |

The report contract does not change when storage changes.
