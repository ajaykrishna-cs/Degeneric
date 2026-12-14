# Design Analysis Engine (Phase 3)

Status: Phase 3 complete and unchanged. Deterministic and heuristic checks
only. No model calls, no design score, no recommendations here.
Recommendations are a separate layer; see [INTELLIGENCE.md](INTELLIGENCE.md).
The findings endpoint and the finding meaning stay the same.

## 1. Where it sits

```text
POST /api/v1/ingestions            capture job
GET  /api/v1/ingestions/{id}       progress and status
GET  /api/v1/ingestions/{id}/result    captured evidence (Phase 2)
GET  /api/v1/ingestions/{id}/analysis  design findings (Phase 3)
GET  /api/v1/ingestions/{id}/action-plan  ordered redesign tasks (Phase 9)
```

The analysis runs once, inside the existing job worker, after the captures are
stored and before the job is marked `completed`. It adds no queue, no database
and no new process. `GET .../analysis` returns the stored result:

- `404` when the job is unknown or expired.
- `409 INGESTION_NOT_READY` while the capture runs.
- `409 INGESTION_FAILED` when the capture failed.
- `409 ANALYSIS_UNAVAILABLE` when the capture completed but the analysis could
  not be built.

A failed analysis never removes the captured evidence: `/result` still works.

The Phase 9 action plan reads these findings and the Phase 4 recommendations.
It groups related findings into one task, orders the tasks and adds acceptance
criteria. It does not measure anything; see [ACTION_PLAN.md](ACTION_PLAN.md).

## 2. Architecture

```text
apps/api/src/degeneric_api/analysis/
├── __init__.py        public entry point
├── orchestrator.py    runs the modules, normalises and summarises
├── context.py         read-only view over the ingestion result
├── collector.py       finding builder, per-dimension ids and coverage
├── colour.py          colour parsing, WCAG contrast, CIE Lab distance
├── identity.py        visual identity
├── typography.py      typography
├── layout.py          layout and spacing
├── colour_analysis.py colour
├── components.py      components
├── imagery.py         imagery
├── content.py         content presentation
├── responsiveness.py  desktop/mobile comparison
└── accessibility.py   accessibility
```

Each module is one function `analyse_x(context) -> DimensionReport`. A module
reads only through `AnalysisContext`, writes findings through
`FindingCollector`, and states what it checked and what it could not check.

`orchestrator.analyse(result, modules=None)` runs every module. An exception in
one module is logged and recorded as `unavailable`; the other modules still
complete. Findings are de-duplicated by title within a dimension, keeping the
version with higher confidence, then sorted by severity and confidence.

## 3. Finding contract

`packages/schemas/src/degeneric_schemas/design_analysis.py`

```json
{
  "id": "typography-001",
  "dimension": "typography",
  "title": "Heading levels are close in size",
  "description": "Consecutive heading levels differ by less than 12 percent in font size.",
  "severity": "medium",
  "confidence": 0.9,
  "analysis_method": "deterministic",
  "evidence": {
    "observed": {"sizes_px": {"h1": 32.0, "h2": 30.0}},
    "elements": ["h1", "h2"],
    "viewports": ["desktop"]
  },
  "limitations": null
}
```

Rules:

- `severity` is `high`, `medium` or `low`. There is no numeric score.
- `confidence` is 0-1. Fixed-threshold checks sit at 0.85-0.95. Checks that
  infer a fact (contrast background, line length, off-grid spacing) sit at
  0.5-0.7 and say why in `limitations`.
- `analysis_method` is `deterministic`, `heuristic`, `pixels` or
  `screenshot`. Phase 3 uses the first two. `screenshot` marks a finding
  measured from image pixels by the Phase 5 pipeline; see
  [SCREENSHOT.md](SCREENSHOT.md).
- `evidence.observed` holds the numbers the check used. A finding without
  observed evidence is rejected by the schema.
- Every dimension report has `status` (`complete`, `partial`, `unavailable`)
  and lists `checked` and `unavailable`. A thin report cannot look clean.

## 4. What each dimension checks

### Visual identity (`identity.py`)

- Share of measured text elements covered by the five most used type styles.
  Below 55% with 8+ styles is reported.
- Accent colours: six or more distinct accents on links and buttons.
- One heading level styled in two or more font families.

Not checked: distinctiveness against a corpus, personality, originality.

### Typography (`typography.py`)

- Consecutive heading levels closer than a 1.12 size ratio, or a deeper level
  that is not smaller than the level above it.
- Body text below 14px.
- Body line height below 1.35 times the font size.
- Four or more font families each used by five or more elements.
- Twelve or more distinct font sizes.
- Body text with letter spacing of -0.5px or less.
- Estimated line length above 100 characters (heuristic, confidence 0.5).

### Layout (`layout.py`)

- Twelve or more spacing values, each repeated at least twice.
- 35% or more of repeated spacing values that are not multiples of 4px.
- No `max-width` when the widest container exceeds 1200px.
- Four or more distinct section padding pairs.

### Colour (`colour_analysis.py`)

- Twenty or more distinct colours in the palette.
- Colour pairs with a CIE Lab distance below 3.

Contrast lives under accessibility, because it is a WCAG criterion.

### Components (`components.py`)

- Buttons with three or more font/size/weight combinations across six or more
  button text elements.
- Five or more distinct corner radii.
- Three or more shadow styles.
- Sampled button heights with a spread above 8px.

### Imagery (`imagery.py`)

- Images rendered more than 1.25 times their natural width.
- Aspect ratio changed by more than 5%.
- Natural width 2.5 times the rendered width.
- Six or more images with six or more aspect ratios (heuristic).

Not checked: image content, quality, relevance or art direction.

### Content presentation (`content.py`)

- Fewer than three headings on a page with five or more sections.
- Median paragraph above 320 characters.

### Responsiveness (`responsiveness.py`)

- Horizontal overflow at either viewport; mobile overflow is `high`.
- Measured elements that end beyond the mobile viewport.
- A navigation landmark at desktop size with none at mobile size.
- A median mobile button height below 36px.
- Body text that shrinks below 14px on mobile when desktop is 14px or larger.

### Accessibility (`accessibility.py`)

- Text colours below 4.5:1 against the dominant background (heuristic: the
  background is inferred).
- Images with no `alt` attribute. `alt=""` counts as decorative and is not
  reported.
- No `main` landmark; no `nav` or `header` landmark.
- No headings, no `h1`, more than one `h1`, skipped heading levels.
- No page language.

Not checked: form label association, keyboard order, focus visibility, ARIA
correctness. No audit library runs, so this is not a compliance audit.

## 5. Missing data

Modules never invent evidence. When an input is absent the module records it in
`unavailable` and returns no finding for that check. `DesignAnalysis.data_quality`
lists missing viewports and every module note.

## 6. Known limitations

- Only the first 24 palette colours, 20 type styles, 60 headings and 80 images
  are captured. Counts can be lower than the page total; findings say so.
- Paragraph text is capped at 400 characters during capture.
- Contrast compares text colours with the most used background only.
- The engine does not know intent. A deliberate six-colour palette and an
  accidental one look the same to a threshold.
- Multi-page comparison is a separate pass over 2–5 individually captured
  pages. It compares desktop H1 styles, dominant accent colours, captured
  navigation labels/order, median container widths, repeated spacing values,
  and median corner radii. Size and width/spacing checks use 15% and 20%
  tolerances. Explicit `dark`, `light` or `theme-*` hints suppress
  accent-colour findings.
- Multi-page mode assumes the submitted pages share a site and repeated
  navigation. Separate products or templates can differ intentionally; each
  cross-page finding carries this limitation and a confidence estimate.
- Dynamic interactions, icon semantics, hover/active states, and screenshot
  pixel differences are not compared across pages. Missing measurements do
  not count as consistent.
- Navigation comparisons support review against WCAG 2.2 SC 3.2.3, which
  covers the relative order of repeated navigation, and SC 3.2.4, which covers
  consistent identification of repeated functionality. This is not a WCAG
  conformance audit. See the W3C's [consistent navigation guidance](https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation)
  and [consistent identification guidance](https://www.w3.org/WAI/WCAG22/Understanding/consistent-identification).
- No screenshot pixel analysis in this engine. An uploaded image runs a
  separate pixel pipeline that produces the same finding contract; see
  [SCREENSHOT.md](SCREENSHOT.md). Interpretation and recommendations live in
  the Phase 4 intelligence layer, not in these modules.

## 7. Tests

`apps/api/tests/test_analysis.py` builds controlled captures
(`analysis_data.py`) and checks each finding and each clean case.
`test_colour.py` covers the colour maths. `test_ingestion.py` checks the
endpoint and that a capture still works when analysis is requested.
`test_multi_page_analysis.py` checks identical pages, heading and navigation
differences, explicit theme variation, and request validation.

## 8. Adding a module

1. Add a function to a module file, or a new file, that reads
   `AnalysisContext` and returns a `DimensionReport`.
2. Register it in `orchestrator.MODULES` under its dimension.
3. Add a controlled fixture test that proves both the finding and a clean case.
4. Update this document and the coverage list in the report.
