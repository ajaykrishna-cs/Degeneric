# Website Ingestion (Phase 2)

Status: implemented. This file is the interface between the API and the web
app. The shapes here are shared; change them only with the client in
`apps/web/lib/api.ts` in the same change.

Phase 2 turns a public URL into stored design evidence. It does not judge the
design, score it or write recommendations.

## 1. Pipeline

```text
URL
 └─ normalise (http/https, no credentials, ports 80/443)
     └─ resolve DNS and reject private / loopback / link-local / metadata IPs
         └─ Chromium (desktop 1440×900, mobile 390×844, separate contexts)
             └─ navigate, settle, scroll for lazy content
                 ├─ metadata (title, description, canonical, lang, favicon, viewport)
                 ├─ structure (landmarks, sections, headings, links, cards, forms)
                 ├─ computed styles (type, colour, layout, assets)
                 └─ full-page PNG, capped at 8000 px height
                     └─ in-memory job + PNG files in a temporary directory (1 h TTL)
```

Every stage output is a Pydantic contract in
`packages/schemas/src/degeneric_schemas/ingestion.py`.

## 2. API

Base path: `/api/v1/ingestions`.

### Start an ingestion

```http
POST /api/v1/ingestions
Content-Type: application/json

{ "url": "https://example.com", "viewports": [{ "name": "desktop", "width": 1440, "height": 900 }] }
```

`viewports` is optional (default: desktop and mobile, maximum 4, unique
lower-case names). `"url": "example.com"` is normalised to
`https://example.com/`. Response: **202 Accepted** with a status object.

### Status

```http
GET /api/v1/ingestions/{id}
```

```json
{
  "id": "e6d2abcb510c408aa6ed2386abebb856",
  "status": "processing",
  "progress": 35,
  "message": "Rendering the desktop view",
  "original_url": "https://example.com/",
  "created_at": "2026-12-11T12:32:34.184575Z",
  "updated_at": "2026-12-11T12:32:36.101000Z",
  "completed_at": null,
  "error": null,
  "result_url": null
}
```

- `status`: `queued` | `processing` | `completed` | `failed`.
- `progress`: 0–100. It never goes backwards; 100 means finished, failed or not.
- `message`: a short step label, safe to show in the UI.
- A failed job is HTTP 200 with `status: "failed"` and an `error` object.
- `result_url` is set only when `status` is `completed`.

### Result

```http
GET /api/v1/ingestions/{id}/result
```

**200** when completed. **409** `INGESTION_NOT_READY` while queued or
processing. **409** `INGESTION_FAILED` when the job failed (the original error
is in `details.error`).

Top-level keys: `id`, `status`, `website`, `captures`, `structure`, `styles`,
`dom`, `rendering`, `completed_at`.

```json
{
  "id": "…",
  "status": "completed",
  "website": {
    "original_url": "https://example.com/",
    "final_url": "https://example.com/",
    "canonical_url": null,
    "title": "Example Domain",
    "description": null,
    "language": "en",
    "charset": "UTF-8",
    "favicon_url": null,
    "viewport_meta": "width=device-width, initial-scale=1",
    "http_status": 200,
    "redirect_count": 0,
    "document": { "width": 1440, "height": 900 },
    "captured_at": "2026-12-11T12:32:38.518905Z"
  },
  "captures": {
    "desktop": {
      "viewport": { "name": "desktop", "width": 1440, "height": 900 },
      "screenshot_url": "/api/v1/ingestions/…/artifacts/desktop.png",
      "image_width": 1440,
      "image_height": 900,
      "full_page": true,
      "truncated": false,
      "document": { "width": 1440, "height": 900 },
      "http_status": 200,
      "final_url": "https://example.com/",
      "captured_at": "…"
    },
    "mobile": { "…": "same shape" }
  },
  "structure": { "desktop": { "…": "StructureExtraction" }, "mobile": { "…": "…" } },
  "styles": { "desktop": { "typography": {}, "colors": {}, "layout": {}, "assets": {} }, "mobile": {} },
  "dom": { "desktop": { "…": "DomStats" }, "mobile": {} },
  "rendering": {
    "engine": "chromium",
    "engine_version": "160.0.8195.19",
    "user_agent": "Mozilla/5.0 …",
    "redirect_count": 0,
    "duration_ms": 4313,
    "requested_at": "…",
    "completed_at": "…"
  },
  "completed_at": "…"
}
```

`screenshot_url` is a path on the API, not on the web app. In development the
web app forwards `/api/*` to the API with a Next rewrite, so the path works as
written:

```ts
// Same-origin proxy (default). No CORS or private-network prompt.
const imageUrl = capture.screenshot_url;
```

When `NEXT_PUBLIC_API_BASE_URL` is set, the browser calls the API directly.
Then join the path with that base and allow the web origin in `CORS_ORIGINS`:

```ts
const imageUrl = `${process.env.NEXT_PUBLIC_API_BASE_URL}${capture.screenshot_url}`;
```

### Artifact

```http
GET /api/v1/ingestions/{id}/artifacts/{name}.png
```

Returns `image/png`. Only names created by the service are readable. Unknown
jobs, expired jobs and other paths return 404.

## 3. Extraction payload

`structure.<viewport>` is capped to keep results useful but small:

| Field | Content |
| --- | --- |
| `landmarks` | header, nav, main, footer, aside |
| `sections` | up to 30 visible sections, with boxes |
| `main_containers` | main content wrappers |
| `hero` | first large section with an `h1`, or a hero class/id |
| `headings` | up to 60 headings with `heading_level` |
| `paragraphs`, `buttons`, `links`, `images`, `forms` | visible elements with boxes |
| `repeated_groups` | 3+ siblings with the same tag and classes |
| `counts`, `heading_outline` | cheap totals for comparisons |

Each `PageElement` has `role`, a short `selector`, `tag`, `text`, `box`,
`parent_role`, and optional `heading_level`, `href`, `src`, `alt`,
`field_count`. Selectors are paths, not a DOM dump.

`styles.<viewport>`:

- `typography`: repeated signatures (family, size, weight, line height, letter
  spacing, alignment, colour), families, sizes, one style per heading level,
  body text size and line height.
- `colors`: `palette`, `text`, `background`, `border`, `accent`, each with a
  usage count.
- `layout`: samples for landmarks/sections/buttons/images (display, position,
  size, padding, margin, gap, flex/grid, radius, shadow, overflow), spacing
  values, radii and container widths.
- `assets`: images (URL, alt, rendered and natural size, format) and CSS
  background images.

`dom.<viewport>` has element count, depth, text length, document and viewport
sizes, and a horizontal overflow flag. It is a summary, not the DOM.

## 4. Errors

All API errors use the existing envelope:

```json
{ "error": { "code": "TARGET_BLOCKED", "message": "…", "details": null }, "request_id": "…" }
```

| HTTP | Code | Meaning |
| --- | --- | --- |
| 400 | `UNSUPPORTED_INPUT` | Scheme, port or address shape is not accepted |
| 400 | `TARGET_BLOCKED` | Local, private, metadata or internal destination |
| 404 | `NOT_FOUND` | Unknown job or artifact |
| 409 | `INGESTION_NOT_READY` | Result requested too early |
| 409 | `INGESTION_FAILED` | Result requested for a failed job |
| 422 | `VALIDATION_FAILED` | Request body does not match the contract |

Job failures also carry a code in `status.error.code`:

| Code | Meaning |
| --- | --- |
| `TARGET_BLOCKED` | A redirect or request tried to reach a blocked address |
| `TARGET_UNREACHABLE` | DNS, TLS, connection or navigation failed |
| `TARGET_TIMEOUT` | The page did not render in time |
| `RENDER_FAILED` | Chromium or capture failed |
| `EXTRACTION_INVALID` | Page data did not match the contract |
| `INTERNAL_ERROR` | Unexpected failure |

## 5. Security

- URLs are resolved with DNS. Any non-public address rejects the job.
  `is_global` is required, so loopback, RFC1918, link-local (including
  `169.254.169.254`), CGNAT, IPv6 ULA and documentation ranges are blocked.
- Host names such as `localhost`, `*.internal`, `*.local` and `metadata.google.internal`
  are blocked before DNS.
- Credentials in the URL are rejected. Only ports 80 and 443 are allowed.
- Every browser request and every redirect is checked again. A blocked request
  is aborted; it cannot be loaded and then ignored.
- The primary host is pinned to the validated IP with a Chromium host-resolver
  rule, which closes the check-then-resolve window for the page itself.
- `ALLOW_PRIVATE_NETWORK=true` disables the IP checks and allows any port. It
  exists for tests with a local server. Never set it in production.
- Browser contexts are isolated per viewport. Downloads are cancelled, dialogs
  are dismissed, popups are closed, and the browser is closed in `finally`.
- Jobs run in a small thread pool (`INGESTION_MAX_WORKERS`), so one request
  cannot exhaust the process.

The renderer applies navigation and browser timeouts, bounds redirect hops,
and caps the height of stored screenshots. It does not impose a strict total
response-byte budget across the page and all subresources. Treat URL capture as
untrusted network work: public deployment needs process and egress limits, and
a streaming validating proxy is the stronger control for response-size and
DNS-rebinding limits.

Residual risk: a redirect or public subresource host can change its DNS answer
between the guard check and Chromium's lookup. The guard checks every request
and pins the initial page host; a full proxy is the next step if stronger
isolation is needed. DNS answers are cached briefly for each guard instance.
See "Known limitations".

## 6. Storage and lifecycle

- Jobs live in memory in the API process.
- Screenshots live under `INGESTION_STORAGE_DIR`, or
  `<system temp>/degeneric/ingestions/<job-id>/` by default.
- Jobs and files expire after `INGESTION_JOB_TTL_SECONDS` (default 3600).
  Expiry is applied when a new job is submitted.
- A restart loses jobs. This is deliberate for Phase 2; Phase 3 adds
  PostgreSQL, object storage and a queue when reports must persist.

## 7. Running and testing

```bash
# once per machine
uv sync
uv run playwright install chromium

# run
uv run uvicorn degeneric_api.main:app --reload --port 8000

# checks
uv run pytest
uv run ruff check .
```

Test coverage:

- `test_ssrf.py`: normalisation, blocked names, private and mixed DNS answers,
  literal IPs, per-request guard, the private-network switch.
- `test_ingestion.py`: job lifecycle, result shape, artifacts, failure mapping,
  API status codes and error envelopes. Uses a fake renderer, no browser.
- `test_browser_extraction.py`: real Chromium against a local controlled site:
  desktop and mobile sizes, JavaScript-rendered content, missing metadata,
  redirects, timeout, cleanup after failure.
- `test_ingestion_contracts.py`: defaults, viewport names, bounds, strict fields.

## 8. Web integration

The web app uses this API in four files:

| File | Role |
| --- | --- |
| `apps/web/lib/api.ts` | Typed client, error codes, artifact URLs |
| `apps/web/components/analysis-form.tsx` | Submit, poll every 1.2 s, cancel, errors |
| `apps/web/components/report.tsx` | Screenshots, facts, type, colour, structure, imagery |
| `apps/web/next.config.ts` | `/api` proxy to `API_PROXY_TARGET` |

The form polls `GET /api/v1/ingestions/{id}` until `completed` or `failed`, then
loads the result once. A job that reports `failed` shows `error.message`, or a
message mapped from `error.code`. Captures expire after the job TTL, so the
page says so and offers a new capture.

## 9. Known limitations

- Single page per job. No crawl and no link following.
- One browser instance per job; no pooling. Suitable for low volume.
- Full-page PNGs are capped (default 8000 px). `truncated` is true when the
  document is taller. Very tall pages lose the lower part of the image but keep
  the measured document size.
- Negative margins are recorded as 0; `BoxEdges` only holds non-negative values.
- Text is capped at 300 characters per element. The rest is not stored.
- Screenshots are PNG only; no image analysis in Phase 2.
- Jobs are in memory and expire. There is no report history.
- No rate limit yet. Put the API behind a gateway before public deployment.
- Only default ports 80/443. Sites on other ports are rejected by design.
- Multi-page URL comparisons are documented below; each URL still uses the
  same DNS, request, timeout and browser protections as an individual capture.

## 10. Multi-page analysis

Submit two to five URLs to `POST /api/v1/multi-analysis`:

```json
{ "urls": ["https://example.com/", "https://example.com/pricing"] }
```

The endpoint validates each URL with the existing SSRF guard, starts the
ordinary ingestion and nine-dimension analysis for every page, and then runs a
cross-page comparison. It returns each page's `result`, `analysis`, and
`intelligence` together with a `comparison` object containing `findings`, a
summary, limitations, and coding prompts. Each cross-page finding has
`analysis_method: "multi_page"`, measured evidence, `pages_affected`, and any
related individual finding IDs.

The comparison checks heading typography, dominant accent colors, repeated
navigation order, median container widths, repeated spacing, and median corner
radii. It uses 15% heading-size and 20% container/spacing tolerances. Explicit `dark`, `light`,
or `theme-*` signals suppress accent-color mismatch findings. The endpoint
rejects malformed or duplicate URLs and lists outside the 2–5 page limit. If
any page fails, it returns an error and skips comparison instead of presenting
a partial set as complete. This endpoint waits for the normal capture jobs to
finish, so response time depends on all submitted pages.
