# Design Intelligence & Recommendation Engine (Phase 4)

Status: Phase 4 complete. The deterministic rules always produce a report. A
model provider is optional, and its text is validated before it is shown.

The layer reads the Phase 3 findings. It never changes them. `GET
/api/v1/ingestions/{id}/analysis` returns the same findings whether the
intelligence layer runs or fails.

## 1. Where it sits

```text
POST /api/v1/ingestions                     capture job
GET  /api/v1/ingestions/{id}                progress and status
GET  /api/v1/ingestions/{id}/result         captured evidence (Phase 2)
GET  /api/v1/ingestions/{id}/analysis       measured findings (Phase 3)
GET  /api/v1/ingestions/{id}/intelligence   context and recommendations (Phase 4)
```

The intelligence report is built once, inside the existing job worker, after
the analysis and before the job is marked `completed`. It adds no queue, no
database and no new process.

Errors on `/intelligence`:

- `404` for an unknown or expired job.
- `409 INGESTION_NOT_READY` while the capture runs.
- `409 INGESTION_FAILED` when the capture failed.
- `409 INTELLIGENCE_UNAVAILABLE` when the capture completed but no report
  could be built. The findings are still at `/analysis`.

## 2. Architecture

```text
apps/api/src/degeneric_api/intelligence/
├── __init__.py          public entry points
├── orchestrator.py      build one report; optional provider call; combine
├── context.py           deterministic website-category classification
├── knowledge.py         principles and the per-theme playbook
├── rules.py             grouping, priority floors, baseline recommendations
├── reasoning.py         one grouped prompt, strict parsing, graceful failure
├── validator.py         traceability, evidence, priority and consistency checks
└── providers/
    ├── base.py                  provider protocol and usage types
    ├── openai_compatible.py     standard-library HTTP client
    └── __init__.py              provider registry from settings
```

The data contracts are in
`packages/schemas/src/degeneric_schemas/intelligence.py`.

## 3. The separation the report keeps

Three things never merge:

1. **Measured finding.** Copied from Phase 3 into `measured_observations`.
   The fields come from the finding, not from a model.
2. **Interpretation.** What the pattern may mean for this page. The
   `authored_by` field says `rules` or `model`.
3. **Suggested improvement.** What to change, without inventing a value.

The interface labels each block: "Measured finding · Phase 3", "Interpretation
· model" and "Suggested improvement".

## 4. Website context

`classify_website` reads four kinds of signal:

- page title and description keywords;
- visible text in headings, buttons, links and the first paragraphs;
- URL path, for example `/docs`, `/shop`, `/work`;
- measured structure: forms, repeated groups, heading count, sections, images,
  text length and landmark count.

Each match adds a small weight. The score maps to confidence with
`score / (score + 0.8)`, capped at 0.9. A score below 0.32 gives `other`.
Several close scores keep alternatives and mark the result `ambiguous`.

Rules for using context:

- A model is told the context and its confidence.
- Context-specific terms ("add to cart", "API reference") are flagged when
  they do not fit the classified category.
- Context may raise a priority by one step for a confident category, never to
  critical.
- On a confident portfolio, creative-studio, editorial or blog page with no
  accessibility problem, aesthetic findings stay `low`. Deliberate minimalism
  is not a defect.

## 5. Grouping and priorities

Findings are grouped by dimension and theme, for example all heading-step
findings become `rec-typography-hierarchy`, and readability findings share
`rec-typography-readability`. One fix answers the group.

Priority comes from deterministic rules:

| Priority | Use |
| --- | --- |
| Critical | Measured contrast failure below 3:1, or high-severity mobile overflow. |
| High | Accessibility failures, small body text, serious usability weakness. |
| Medium | A meaningful design weakness with a clear fix. |
| Low | Optional refinement. |

A finding's measured severity can raise the floor but not lower it. Only
`accessibility:contrast` and `responsiveness:overflow` may reach `critical`,
and only with high-severity evidence. A model may move one step from the rule
priority; the validator corrects anything outside that range.

Effort (`small`, `medium`, `large`) and expected impact come from the playbook
for the theme, so they stay stable across runs.

## 6. Recommendation contract

Each recommendation holds:

- `id`, `title`, `dimension`;
- `finding_ids` — at least one existing finding;
- `measured_observations` — copied finding text;
- `affected_elements`;
- `interpretation`, `why_it_matters`, `suggested_improvement`,
  `expected_impact`;
- `impact`, `priority`, `priority_reason`, `effort`, `confidence`;
- `principles` — id, name, source and strength;
- `authored_by` and an optional `context_note`.

The schema rejects a recommendation without a finding reference or a principle.

## 7. Model provider

The provider interface is in `providers/base.py`: one request, one response,
with token usage and latency. `providers/__init__.py` builds the configured
provider.

Configuration (`.env`):

```text
AI_PROVIDER=openai_compatible     # none (default) | openai | openai_compatible
AI_API_KEY=...
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=20
AI_MAX_RETRIES=1
AI_MAX_OUTPUT_TOKENS=1200
AI_INPUT_COST_PER_MILLION=0
AI_OUTPUT_COST_PER_MILLION=0
```

Any service with a `POST {AI_BASE_URL}/chat/completions` endpoint works,
including hosted gateways and a local model server. The client uses only the
Python standard library: no SDK and no new runtime dependency.

Cost is an estimate from the configured prices. With the default prices at
zero, the report says "cost not priced" instead of showing a wrong number.

One request covers every group, up to 12 groups. The prompt holds the page
context, the grouped findings with their evidence, and 12 principles. The
expected reply is a JSON object with one recommendation per group id.

## 8. Validation

No model text reaches the report unverified. The validator checks:

| Check | Action when it fails |
| --- | --- |
| Finding ids exist | Reject; the rule recommendation takes its place. |
| Evidence is present | Reject. |
| Every number and colour exists in the cited evidence | Reject the model text. |
| No selector that is not in the evidence | Reject. |
| Principles are in the knowledge base | Remove unknown ids; reject if none remain. |
| Advice does not contradict the finding | Reject. |
| Context-specific terms fit the page category | Flag, and reject the model text. |
| Priority is within the rule range and justified | Correct to the rule priority. |
| Confidence does not exceed the evidence | Lower it to the evidence confidence. |
| No duplicate finding set or duplicate title | Keep the first, reject the rest. |
| No contradictory direction on the same property | Keep the stronger one, reject the other. |
| No chatbot tone or first person | Reject the model text. |
| Prose fields are complete | Reject. |

Rejection never deletes a supported recommendation. The rule version replaces
the rejected model text, and the validation record states what happened.
Every decision is visible in the report under "How these recommendations were
produced".

## 9. Failure handling

- No provider configured: rules build every recommendation,
  `reasoning.status = "not_configured"`.
- Timeout, HTTP error, empty reply, unreadable JSON or unknown group ids:
  `reasoning.status = "failed"` with the error, and the rules still report.
- The provider never runs inside the request that returns the report; a slow
  model delays only the job, up to the timeout.
- A failure in the intelligence layer leaves `/analysis` and `/result`
  untouched.

## 10. Cost and performance

- One model call per capture, not one per finding.
- Prompt input is bounded: 5 findings per group, 700 characters of evidence
  per finding, 12 groups, 12 principles.
- Output is bounded by `AI_MAX_OUTPUT_TOKENS`.
- The deterministic path adds milliseconds. The model path adds one round trip.
- Usage, token counts, estimated cost and latency are stored with the report.
- The report is kept in the job record and expires with the job (3600 seconds
  by default), so a reload does not repeat the call.

## 11. Known limitations

- Context comes from one page. A multi-purpose site may be misread.
- Classification uses keyword and structure evidence, not reading the whole
  page or the site's business model.
- The rules cover the Phase 3 finding themes. A future finding gets a generic,
  conservative interpretation until a playbook entry is added.
- Number checking is textual. A model that states a true measurement in a
  different unit (for example `3rem` for `48px`) is rejected rather than
  converted.
- Recommendations cannot confirm that a fix worked. Degeneric does not change a
  website.
- The validator removes contradictions it can detect from text direction and
  shared nouns. It is not a general natural-language inference engine.
- No overall design score exists, and the summary counts are not a score.

## 12. Tests

`apps/api/tests/test_intelligence.py` covers:

- context classification, including uncertainty and alternatives;
- finding-to-recommendation traceability;
- grouping of related findings;
- priority floors and the critical rule;
- unsupported measurements and colours;
- contradictory advice;
- duplicate recommendations;
- context mismatch;
- chatbot tone;
- confidence inflation;
- missing principles;
- invalid JSON, provider errors and unknown group ids.

The model is always a mock, so the tests are deterministic.
`apps/api/tests/test_ingestion.py` checks the endpoint and that a failed
intelligence report leaves the findings available.
`apps/web/lib/intelligence.test.ts` covers the display helpers.

## 13. Adding a finding theme or a provider

To support a new Phase 3 finding:

1. Add the title to `THEME_BY_TITLE` in `rules.py`.
2. Add a `PlaybookEntry` in `knowledge.py` with interpretation, advice,
   priority floor, effort, impact and at least one principle.
3. Add a test with a controlled fixture and a clean case.

To add a provider:

1. Implement `name`, `model`, `available` and `complete` from
   `providers/base.py`.
2. Return `ProviderResponse` with text, model and usage.
3. Register the name in `providers/__init__.py`.
4. Add a test that a provider error and invalid output fall back to the rules.
