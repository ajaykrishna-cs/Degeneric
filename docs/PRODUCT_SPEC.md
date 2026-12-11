# Product Specification

Status: draft for Phase 1 review.

## 1. Problem

AI website builders made site creation cheap. The result is a web full of similar sites: the same hero, the same card grid, the same fonts, weak hierarchy and no clear identity.

## 2. Mission

Help websites become more distinctive, intentional, cohesive and human-centred.

Degeneric is not a website builder, a generator or a generic score. It is a design intelligence platform: it analyses a site, finds design weaknesses and returns evidence-backed recommendations.

## 3. Non-goals

- Generating or rewriting website code.
- Deciding whether a site was made by AI or a human.
- A single numeric "design score" with no explanation.
- Forcing every site into one design system.

## 4. Inputs

| Input | Phase | Notes |
| --- | --- | --- |
| Website URL | 2 | Rendered in a real browser; desktop and mobile viewports |
| Screenshot | 5 | Visual analysis only; no DOM evidence |
| Source project / ZIP | 5 | Static inspection; code is never executed |

## 5. Output

A report. Each finding contains:

- **Issue** — what is wrong.
- **Location** — page, section or selector.
- **Evidence** — measurement, DOM fact or image region.
- **Why it matters** — the design consequence.
- **Suggestion** — a concrete improvement.
- **Priority** — how much it hurts the result.
- **Effort** — rough implementation cost.

Findings are marked **measurable** (objective, defensible by data) or **subjective** (a design opportunity, not a defect).

## 6. User journey

1. User submits an input.
2. The API validates the input and creates an analysis job.
3. The pipeline runs: ingest → inspect → analyse → reason → recommend → report.
4. The user sees progress, then the report.
5. The user can reopen past reports.

## 7. Success signals

- Users act on recommendations.
- Recommendations are specific to the site's purpose, not generic advice.
- Users do not find contradictions or unsupported claims.
- Reports are stable: the same input gives similar results.

## 8. Open questions

- Should an anonymous user get one free analysis before an account is needed?
- Which page of a multi-page site is the primary analysis target?
- How is the site's purpose detected: user choice, metadata, or model inference?
