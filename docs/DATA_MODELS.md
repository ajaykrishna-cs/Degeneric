# Data Models

Status: implemented in `packages/schemas/src/degeneric_schemas/`. No database yet.

The Pydantic models are the source of truth. Every model forbids unknown fields, so a field change is explicit and reviewed.

| Contract | Module | Purpose |
| --- | --- | --- |
| `AnalysisRequest` | `analysis.py` | What the user asks to analyse |
| `Viewport` | `analysis.py` | One render size |
| `WebsiteMetadata` | `website.py` | Observable facts about the page |
| `Evidence` | `evidence.py` | The proof behind a finding |
| `DesignFinding` | `findings.py` | One design problem or opportunity |
| `Recommendation` | `findings.py` | A suggested change, linked to findings |
| `AnalysisReport` | `report.py` | The document returned to the user |

## AnalysisRequest

| Field | Type | Rule |
| --- | --- | --- |
| `input_type` | `url` \| `screenshot` \| `source` | Default `url` |
| `url` | http(s) URL, optional | Required when `input_type=url`; forbidden otherwise |
| `asset_reference` | string, optional | Required for screenshot/source; a stored upload reference |
| `site_context` | `auto` \| `portfolio` \| `saas` \| `ecommerce` \| `editorial` \| `marketing` | Default `auto` |
| `viewports` | `Viewport[]`, 1–6 | Defaults to desktop 1440×900 and mobile 390×844 |

Validation: exactly one input reference, matching the declared type. The URL scheme must be http or https. Network safety checks (private ranges, redirects) belong to ingestion in Phase 2.

## Viewport

`name` (≤32 chars), `width` (240–3840), `height` (240–4320).

## WebsiteMetadata

`url`, optional `title` (≤300), `description` (≤2000), `language` (≤35), `site_context`, `favicon_url`, `captured_at`.

Holds facts only. Judgements belong in findings.

## Evidence

| Field | Rule |
| --- | --- |
| `id` | ≤64 chars, unique in a report |
| `type` | `dom` \| `css` \| `metric` \| `pixels` \| `model` |
| `scene` | `desktop` \| `mobile` \| `source` |
| `selector` | Optional CSS selector or location |
| `detail` | Type-specific payload (property, value, threshold, box) |
| `source_stage` | 1–4: the stage that observed it |

## DesignFinding

| Field | Rule |
| --- | --- |
| `id` | ≤64 chars |
| `dimension` | One of the nine dimensions |
| `kind` | `measurable` (defect) or `subjective` (opportunity) |
| `title` | ≤160 chars |
| `location` | Where on the page |
| `evidence` | At least one item |
| `rationale` | Why it matters here |
| `suggestion` | What to change |
| `priority` | `high` \| `medium` \| `low` |
| `effort` | `small` \| `medium` \| `large` |
| `confidence` | 0.0–1.0 |

## Recommendation

`id`, `finding_ids` (at least one), `title`, `detail`, `priority`, `effort`, `measurable`.

Separate from findings because one fix can answer several findings, and a finding can be reported without prescribing a change.

## AnalysisReport

`id` (UUID), optional `job_id`, `input` (`InputRef`), optional `metadata`, `context`, `summary`, `findings`, `recommendations`, `engine` (`EngineInfo`: name, version, prompt versions), `generated_at`, `extra`.

Cross-field rule: every `Recommendation.finding_ids` entry must exist in `findings`. A recommendation that points at a missing finding fails validation.

## Relationships

```text
AnalysisRequest ──▶ (Phase 2 pipeline) ──▶ AnalysisReport
                                            ├── WebsiteMetadata
                                            ├── DesignFinding ──▶ Evidence[]
                                            └── Recommendation ──▶ finding ids
```

## Storage plan

| Phase | Storage |
| --- | --- |
| 1–2 | Jobs in memory; artifacts on local disk under `storage/` (ignored by git) |
| 3+ | PostgreSQL for jobs and reports via SQLAlchemy; artifacts in object storage |

The report contract does not change when storage changes.
