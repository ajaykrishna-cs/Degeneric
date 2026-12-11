# Product Specification

Status: Phase 1. Scope for later phases is planned, not implemented.

## 1. Problem

AI website builders made site creation cheap. The result is a web full of similar sites: the same hero, the same card grid, the same typefaces, weak hierarchy and no clear identity.

## 2. Mission

Help websites become more distinctive, intentional, cohesive and human-centred.

Degeneric is not a website builder, a generator or a generic score. It analyses a site, finds design weaknesses and returns evidence-backed recommendations.

## 3. Target users

| User | Needs |
| --- | --- |
| Developer shipping a site | A second opinion on design choices, with reasons it can act on |
| Designer reviewing work | A structured checklist of visual and semantic problems |
| Founder without a designer | Plain explanations of what feels generic and what to change first |
| Agency reviewer | A repeatable way to compare and document review findings |

## 4. Core functionality (target)

1. Accept a website URL, a screenshot or a source project.
2. Capture the page: desktop and mobile rendering, DOM and CSS.
3. Measure design characteristics across nine dimensions.
4. Judge them against the site's purpose.
5. Return findings with evidence, priority and effort, and recommendations that cite them.

## 5. Inputs

| Input | Phase | Notes |
| --- | --- | --- |
| Website URL | 2 | Real browser, desktop and mobile viewports |
| Screenshot | 5 | Visual analysis only; no DOM evidence |
| Source project / ZIP | 5 | Static inspection; code is never executed |

## 6. Output

A report. Each finding contains issue, location, evidence, why it matters, suggestion, priority and effort. Findings marked `measurable` are defects; findings marked `subjective` are opportunities.

## 7. Product scope

In scope for v1:

- One site, one page (plus a small page set if Phase 2 allows).
- Nine evaluation dimensions.
- A readable report in the web app.
- Report history for a signed-in user (Phase 3+).

## 8. Non-goals

- Generating or rewriting website code.
- Deciding whether a site was made by AI or a human.
- A single numeric design score with no explanation.
- Forcing every site into one design system.
- Automated fixes or pull requests.

## 9. User journey

1. User enters a URL.
2. The API validates it and creates a job.
3. The pipeline runs; the page shows progress.
4. The user reads the report and can reopen it later.

## 10. Success signals

- Users act on recommendations.
- Findings are specific to the site's purpose, not generic advice.
- Reports contain no contradictions and no unsupported claims.
- The same input produces similar results.

## 11. Open questions

- Anonymous usage limit before an account is required?
- Which page is the primary target on a multi-page site?
- How is the site's purpose chosen: user pick, metadata, model inference, or all three?
