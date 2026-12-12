# Initial release checklist

Use this list before publishing a public instance or tagging an initial release. A code change alone does not establish that an item has been verified in the target deployment.

## Must verify before release

- [ ] Run `uv run pytest`, `uv run ruff check .`, `bun run typecheck:web`, `bun run test:web` and `bun run build:web`; review the CI result as well as local output.
- [ ] Install the Playwright Chromium version for the locked dependency and confirm the real-browser fixture tests run (not skipped).
- [ ] Run the production-build landing-page slider check at desktop and mobile sizes; confirm keyboard changes, mouse and touch dragging, and no horizontal overflow.
- [ ] Confirm URL capture is deployed with private-network access disabled and test redirect, DNS, timeout and blocked-address behavior in the target environment.
- [ ] Confirm uploads enforce limits, uploaded ZIP source is never executed, and temporary files are stored outside publicly served paths.
- [ ] Configure environment values from placeholders; keep AI disabled unless its endpoint, data handling and key are reviewed.
- [ ] Ensure the deployment is a single API process while jobs and job state remain in memory; set appropriate request/body limits and a public abuse boundary.
- [ ] Review deployment network egress and restrict access to cloud metadata and internal services independently of application checks.
- [ ] Before accepting untrusted public URL submissions, add a strict streamed response-byte budget or equivalent network proxy, and verify the per-page resource budget under load.
- [ ] Read the known limitations below and in [README.md](../README.md); avoid describing this as a WCAG audit or scientific quality score.
- [ ] Review release notes and verify the final repository contains no credentials, local environment files or generated artifacts.

## Recommended before wider public use

- [ ] Add authentication or rate limiting at an edge gateway if the API is reachable by unknown users.
- [ ] Consider outbound network isolation or a validating proxy to reduce DNS rebinding risk for subresource requests.
- [ ] Add persistence only when restart survival, multiple API workers or report history is needed.
- [ ] Run a dependency vulnerability review in an environment with package-registry access and triage findings before deployment.
- [ ] Manually review desktop and narrow-screen layouts, keyboard operation, focus visibility, error states and representative reports with assistive technology.

## Acceptable documented limitations

- Jobs and captures are in-memory/process-local and expire; an API restart loses them.
- URL capture needs Chromium and a reachable public HTTP(S) site on port 80 or 443.
- A DNS change for a public subresource could happen after its request check and before Chromium connects. The main destination is pinned; a network proxy would provide a stronger boundary.
- Screenshot analysis cannot recover DOM or CSS. Static ZIP analysis cannot determine runtime behavior or viewport layout. Multi-page differences may be intentional.
- Accessibility checks are limited heuristics and do not establish WCAG conformance.

## Release blockers versus recommendations

Any failing required CI check, unresolved security finding, leaked secret, or workflow that contradicts its report is a release blocker. The operational constraints above are acceptable only when the deployment matches them and the product's intended exposure is clear. Additional persistence, broader accessibility auditing, and stronger network isolation are recommended according to deployment scale and exposure; they are not implemented as speculative infrastructure in this repository.
