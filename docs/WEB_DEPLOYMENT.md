# Web deployment (Netlify + Google Cloud Run)

This document describes the public web deployment prepared on 2026-12-15. It is based on
the Web Deployment Preparation Audit of 2026-12-15. The Windows packaging files
(`docs/WINDOWS_*.md`, `scripts/windows/`) are separate and are unchanged.

## 1. Architecture

```text
Browser
  |  https://<netlify-site>
  v
Netlify (Next.js App Router, static pages)
  |  direct HTTPS fetch using NEXT_PUBLIC_API_BASE_URL
  v
Google Cloud Run (FastAPI + Python 3.12 + Playwright + Chromium headless shell)
  |
  +-- POST /api/v1/ingestions, /project, /multi-analysis, /screenshots
  +-- GET  status, report, analysis, action plan, artifacts
  +-- GET  /health
```

The browser calls the API directly. Netlify does not proxy `/api`. Netlify Functions
have a 6 MB buffered payload limit and a 60 second synchronous limit, and Netlify proxy
rewrites time out after 26 seconds. ZIP uploads are up to 20 MB and multi-page analysis
can run about 200 seconds, so both would fail through Netlify. The API allows the exact
Netlify origin through `CORS_ORIGINS`.

## 2. Frontend on Netlify

Files that configure Netlify:

- `netlify.toml` (repository root): base directory `apps/web`, command
  `npm install --workspaces=false && npm run build`, publish directory `.next`, Node.js
  `22`, and `NPM_FLAGS = "--workspaces=false"`. Netlify detects Next.js 15 and
  automatically applies its OpenNext adapter during the build. Do not add a `[[plugins]]`
  entry or put `@netlify/plugin-nextjs` in `package.json`: Netlify's documentation says
  an explicit plugin entry reverts the site to the legacy plugin system and opts out of
  automatic adapter updates.
  - **Why `--workspaces=false`:** the root `package.json` declares `apps/web` as an npm
    workspace. A plain `npm install` in `apps/web` hoists `next` to the repository root
    `node_modules`. Because `outputFileTracingRoot` is pinned to `apps/web`, Next.js
    excludes that hoisted `node_modules` from `.next/standalone`, so the Netlify server
    function bundle has no `next` package and crashes at runtime with
    `Cannot find module 'next/dist/server/lib/start-server.js'`. The flag installs
    dependencies in `apps/web/node_modules`, inside the trace root and the function
    bundle.
- `apps/web/package-lock.json`: used by `npm install` in `apps/web`.
- `apps/web/next.config.ts`:
  - keeps `output: "standalone"` conditional on `NEXT_STANDALONE=1`; Netlify never needs
    it, so **leave `NEXT_STANDALONE` unset**. The Windows build still sets it.
  - adds the `/api` rewrite only when a proxy target is useful: always in development
    (default `http://127.0.0.1:8000`), or in production when `API_PROXY_TARGET` is set
    and `NEXT_PUBLIC_API_BASE_URL` is empty. A production build with
    `NEXT_PUBLIC_API_BASE_URL` set contains no `127.0.0.1` target in its routes manifest.

Manual dashboard setup:

1. Connect the repository. Netlify reads `netlify.toml` and detects Next.js 15 through the
   OpenNext adapter. Do not override the base, command or publish directory.
2. Set these build environment variables in **Site configuration → Environment variables**:
   - `NEXT_PUBLIC_API_BASE_URL=https://<cloud-run-service-url>` (public value, inlined at
     build time).
   - `API_PROXY_TARGET` — leave unset for the normal direct-API setup. Set it only if you
     want the build-time rewrite to point at another API.
   - Do not set `NEXT_STANDALONE`.
   - `NODE_VERSION` is set to `22` in `netlify.toml`.
3. Deploy. Changing `NEXT_PUBLIC_API_BASE_URL` requires a new deploy because
   `NEXT_PUBLIC_*` values are inlined at build time.
4. Copy the final site URL (for example `https://degeneric.netlify.app`) into the backend
   `CORS_ORIGINS`. Add a custom domain to `CORS_ORIGINS` too. Preview deploys have separate
   origins; add each origin only if previews must call the API.
5. Do not add a Netlify redirect or function proxy for `/api/*`.

Local Bun development is unchanged: `bun run dev:web`, `bun run test:web`,
`bun run typecheck:web` and `bun run build:web`.

## 3. Backend container

The `Dockerfile` at the repository root builds the API image:

- Base: `python:3.12-slim-bookworm` (Debian; the lockfile has `cp312` Linux wheels for
  the native packages, including pydantic-core, greenlet, Pillow and uvloop).
- Dependencies: `uv sync --locked --no-dev` with `uv 0.13.14`, installing the locked
  workspace packages `degeneric-api` and `degeneric-schemas`.
- Browser: `playwright install --with-deps --only-shell chromium` installs Playwright
  1.66.0's matching **Chromium headless shell** only, plus its Linux libraries. The full
  Chromium browser is not installed.
- Runtime user: non-root `degeneric`; `/tmp/degeneric` is writable.
- Process control: `tini` is PID 1 and forwards signals; the start command uses `exec`
  so `uvicorn` is one process and receives SIGTERM. Uvicorn runs one worker.
- Secrets: `.dockerignore` excludes `.env` and `.env.*`; the Dockerfile copies only source
  and lock files. No `.env` exists in the image.
- Defaults baked into the image: `APP_ENV=production`, `LOG_LEVEL=INFO`,
  `ALLOW_PRIVATE_NETWORK=false`, `INGESTION_MAX_WORKERS=1`, `INGESTION_MAX_QUEUE=4`,
  `INGESTION_STORAGE_DIR=/tmp/degeneric`, `SCREENSHOT_MAX_WORKERS=1`,
  `SCREENSHOT_MAX_QUEUE=4`, `TRUST_PROXY_HEADERS=true`, `CHROMIUM_SANDBOX=false`,
  `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`, `PORT=8080`. `TRUST_PROXY_HEADERS=true` is
  safe for the direct Cloud Run `run.app` front end; set it to `false` when exposing the
  container directly.
- Start command:
  `uvicorn degeneric_api.main:app --host 0.0.0.0 --port ${PORT:-8080}`.

Build and run locally when Docker is available:

```bash
docker build -t degeneric-api .
docker run --rm -p 8080:8080 \
  -e CORS_ORIGINS=http://localhost:3000 \
  degeneric-api
curl http://127.0.0.1:8080/health
```

For a local capture test against a local fixture only, add
`-e ALLOW_PRIVATE_NETWORK=true` and a local fixture URL. Never set that variable on the
public service.

Quick container smoke tests (replace `<id>` with the returned job id):

```bash
# URL capture
curl -s -X POST http://127.0.0.1:8080/api/v1/ingestions \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com"}'
curl -s http://127.0.0.1:8080/api/v1/ingestions/<id>
curl -s http://127.0.0.1:8080/api/v1/ingestions/<id>/result
curl -s http://127.0.0.1:8080/api/v1/ingestions/<id>/analysis
curl -s http://127.0.0.1:8080/api/v1/ingestions/<id>/action-plan | head -c 400

# Screenshot upload
curl -s -X POST http://127.0.0.1:8080/api/v1/screenshots \
  -F 'file=@page.png;type=image/png'

# ZIP project upload
curl -s -X POST http://127.0.0.1:8080/api/v1/ingestions/project \
  -F 'file=@site.zip;type=application/zip'

# Multi-page analysis
curl -s -X POST http://127.0.0.1:8080/api/v1/multi-analysis \
  -H 'Content-Type: application/json' \
  -d '{"urls":["https://example.com","https://example.com/about"]}'
```

`POST /api/v1/improvement-report` and `POST /api/v1/improvement-prompt` compose from the
action plan returned by the analysis endpoints. They are covered by the Phase 10 tests.

## 4. Deploy to Google Cloud Run

Prerequisites: a Google Cloud project with a billing account, the `gcloud` CLI, and these
APIs enabled. These commands are documentation only; nothing was deployed or billed here.

```bash
export PROJECT_ID=your-project-id
export REGION=us-central1
export SERVICE=degeneric-api

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com

# One-time Artifact Registry repository
gcloud artifacts repositories create degeneric \
  --repository-format=docker --location="$REGION"

# Build and push the image from the repository root
gcloud builds submit \
  --tag "$REGION-docker.pkg.dev/$PROJECT_ID/degeneric/api:0.1.0" .

# Deploy. CORS_ORIGINS must be the exact Netlify origin.
gcloud run deploy "$SERVICE" \
  --image "$REGION-docker.pkg.dev/$PROJECT_ID/degeneric/api:0.1.0" \
  --region "$REGION" \
  --platform managed \
  --execution-environment gen2 \
  --no-cpu-throttling \
  --allow-unauthenticated \
  --cpu 1 \
  --memory 2Gi \
  --timeout 300 \
  --max-instances 1 \
  --min-instances 0 \
  --concurrency 8 \
  --port 8080 \
  --set-env-vars "APP_ENV=production,LOG_LEVEL=INFO,CORS_ORIGINS=https://your-site.netlify.app,ALLOW_PRIVATE_NETWORK=false,INGESTION_MAX_WORKERS=1,INGESTION_MAX_QUEUE=4,INGESTION_STORAGE_DIR=/tmp/degeneric,SCREENSHOT_MAX_WORKERS=1,SCREENSHOT_MAX_QUEUE=4,MAX_REQUEST_BODY_MB=25,RATE_LIMIT_REQUESTS=30,RATE_LIMIT_WINDOW_SECONDS=60,TRUST_PROXY_HEADERS=true,CHROMIUM_SANDBOX=false,PLAYWRIGHT_BROWSERS_PATH=/ms-playwright"
```

Notes:

- **One instance only.** Jobs and screenshots are in memory and in `/tmp`. More than one
  instance can route a status poll to an instance that does not have the job. Keep
  `--max-instances 1` and one API process.
- **CPU outside requests (`--no-cpu-throttling`).** Cloud Run's default request-based
  billing removes CPU when no request is active. This API returns `202` and does capture
  work in background threads, so jobs stall between polls under that default. Deploy with
  instance-based billing (`--no-cpu-throttling`) so CPU stays allocated while the instance
  lives.
- **Second-generation execution environment (`--execution-environment gen2`).** Cloud Run
  gen2 is a microVM with full Linux compatibility, including namespaces. This is the
  intended runtime for Chromium. Gen1 uses gVisor syscall emulation. The Chromium sandbox
  still needs an explicit launch test (see section 6).
- **Use the direct `run.app` URL as the API base.** `TRUST_PROXY_HEADERS=true` and the
  last-entry parser assume the direct Cloud Run front end. If you add a custom API
  domain, CDN or external Application Load Balancer, the forwarded chain has extra hops
  (Google's external load balancer appends the client IP and the load balancer IP). Do not
  rely on this parser behind that chain until it is adapted and tested. If you put the
  container behind another trusted proxy, ensure that proxy overwrites or appends the
  header it receives.
- **Health endpoint:** `GET /health` returns `{"status":"ok", ...}`. Use `/health` for
  uptime checks and configure the Cloud Run HTTP startup probe path to `/health` in the
  console or service YAML if you want an HTTP probe. Cloud Run also checks the container
  port by default. Health probes require instance-based billing.
- **Scale to zero:** `--min-instances 0` is free-friendly. Cold starts add a few seconds
  to the first request and a new instance has no old jobs. With instance-based billing,
  idle instances are still billed until Cloud Run shuts them down, and Cloud Run can shut
  down an idle instance at any time (at most 15 minutes after the last request).
  `--min-instances 1` keeps an instance warm and is billed continuously.
- **Update CORS or other settings later:**

  ```bash
  gcloud run services update "$SERVICE" --region "$REGION" \
    --set-env-vars CORS_ORIGINS=https://your-site.netlify.app
  ```

- **Optional AI provider:** keep `AI_PROVIDER=none` unless you review the endpoint and
  data handling. If enabled, store `AI_API_KEY` in Secret Manager and attach it with
  `--set-secrets AI_API_KEY=degeneric-ai-key:latest`. Never put the key in the image or
  in a `NEXT_PUBLIC_*` variable.

### Free tier and billing

This service uses instance-based billing because of background jobs. Cloud Run's free
tier for instance-based billing (per billing account per month, at `us-central1` prices
as published in December 2026) includes 240,000 vCPU-seconds and 450,000 GiB-seconds, with
no separate per-request charge. For comparison, request-based billing includes 2 million
requests, 180,000 vCPU-seconds and 360,000 GiB-seconds. A billing account and card are
required to use the service. Any usage over the free allowance is billed. Check the
current Cloud Run pricing page before deploying.

At 1 vCPU and 2 GiB, the instance-based free allowance is about **62.5 running hours per
month** (240,000 vCPU-seconds / 1 vCPU, and 450,000 GiB-seconds / 2 GiB = 225,000 seconds,
which is the smaller limit). Instance-based billing charges for the entire instance
lifecycle, including idle time before Cloud Run shuts the instance down. Other possible
small charges: Artifact Registry image storage, Cloud Build minutes beyond the daily free
allowance, and network egress. A scale-to-zero service uses little of this at low volume.

Set a billing budget alert before deploying:

1. In the Google Cloud console, open **Billing → Budgets & alerts**.
2. Create a budget for the project, for example `$5` per month.
3. Set alert thresholds at 50%, 90% and 100% of actual spend, with an email address.

`gcloud billing accounts list` shows the billing account id if you prefer to manage the
budget with the API. Keep `--max-instances 1` to cap concurrency and cost.

## 5. Environment variables

Frontend (Netlify build time):

| Variable | Value | Notes |
| --- | --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<cloud-run-url>` | Public; inlined at build time |
| `API_PROXY_TARGET` | Usually unset | Only for an explicit build-time `/api` rewrite |
| `NODE_VERSION` | `22` | Set in `netlify.toml` |
| `NEXT_STANDALONE` | Must stay unset | Keeps Netlify on its normal adapter build |

Backend (Cloud Run runtime; most are already in the image):

| Variable | Value | Notes |
| --- | --- | --- |
| `APP_ENV` | `production` | Disables `/docs`; enforces exact CORS |
| `LOG_LEVEL` | `INFO` | JSON logs to stdout |
| `CORS_ORIGINS` | Exact site origin(s), comma-separated | Never `*`; production refuses a wildcard |
| `ALLOW_PRIVATE_NETWORK` | `false` | Must stay false; true disables SSRF IP checks |
| `INGESTION_STORAGE_DIR` | `/tmp/degeneric` | Writable temp root |
| `BROWSER_TIMEOUT_MS` | `30000` | Launch/capture timeout |
| `INGESTION_MAX_WORKERS` | `1` | One browser job at a time |
| `INGESTION_MAX_QUEUE` | `4` | Queued jobs behind the worker (5-page max fits) |
| `INGESTION_JOB_TTL_SECONDS` | `3600` | Job and file lifetime |
| `SCREENSHOT_MAX_WORKERS` | `1` | Screenshot analysis concurrency |
| `SCREENSHOT_MAX_QUEUE` | `4` | Queued screenshot jobs |
| `MAX_REQUEST_BODY_MB` | `25` | Hard request body cap (20 MB ZIP + multipart overhead) |
| `RATE_LIMIT_REQUESTS` | `30` | POST requests per client per window; 0 disables |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window |
| `TRUST_PROXY_HEADERS` | `true` on direct Cloud Run; `false` otherwise | Uses the last `X-Forwarded-For` entry, which Cloud Run appends |
| `PLAYWRIGHT_BROWSERS_PATH` | `/ms-playwright` | Browser location in the image |
| `PORT` | Injected by Cloud Run | Defaults to `8080` |
| `CHROMIUM_SANDBOX` | `false` by default | See the sandbox blocker in section 6 |
| `AI_PROVIDER` | `none` | Set to `openai_compatible` only after review |
| `AI_API_KEY` | Secret Manager | Never in the image or a public variable |
| `AI_BASE_URL`, `AI_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_MAX_RETRIES`, `AI_MAX_OUTPUT_TOKENS`, `AI_*_COST_PER_MILLION` | Optional | AI tuning; defaults are safe |

## 6. Security changes and blockers

Implemented in this change:

- **Exact CORS origins:** when `APP_ENV=production`, `Settings` rejects an empty
  `CORS_ORIGINS` or `*`. `CORS_ORIGINS` must list the exact Netlify origin(s).
- **Private network stays off:** `ALLOW_PRIVATE_NETWORK` defaults to `false` and is
  `false` in the image. Production logs a warning if it is enabled (it stays allowed for
  the Windows local-fixture verifier and tests).
- **Queue limits:** ingestion capacity is `INGESTION_MAX_WORKERS + INGESTION_MAX_QUEUE`
  (5 with production defaults); screenshot capacity is
  `SCREENSHOT_MAX_WORKERS + SCREENSHOT_MAX_QUEUE`. A full queue returns HTTP 429
  `TOO_MANY_REQUESTS` before work starts.
- **Abuse protection:** POST requests are limited per client (`RATE_LIMIT_REQUESTS` in
  `RATE_LIMIT_WINDOW_SECONDS`, default 30 per 60 s) with HTTP 429 and `Retry-After`.
  With `TRUST_PROXY_HEADERS=true`, the rate limiter combines all `X-Forwarded-For` header
  lines and uses only the last valid IP address. For a direct Cloud Run `run.app` front
  end, caller-supplied entries stay before the Cloud Run-appended client IP, so rotating
  the prefix cannot change the rate-limit bucket. A malformed final entry falls back to
  the socket peer. With `TRUST_PROXY_HEADERS=false` (default), forwarded headers are
  ignored. External load balancers and CDNs add different hops and are not covered by
  this rule; verify the chain before enabling it behind one.
- **Request-body cap:** every request over `MAX_REQUEST_BODY_MB` (default 25 MB) returns
  HTTP 413 `REQUEST_TOO_LARGE`, checked from `Content-Length` and from streamed bytes.
  Route limits stay in place: 20 MB ZIP, 5 MB screenshot, image dimension/pixel caps.
- **Uploads are not public files:** artifacts and screenshots are served only by job-id
  routes with validated names; the temporary directory is outside the app.
- **Cleanup:** jobs expire after `INGESTION_JOB_TTL_SECONDS` and their folders are removed
  on purge; each service also removes stale job folders older than the TTL at startup.
- **Image hygiene:** non-root user, no `.env` copied, `.dockerignore` excludes env files,
  `tini` reaps Chromium children and forwards signals, `exec uvicorn` keeps one process.
- **URL protections:** scheme, port, credential and host checks; DNS answer validation;
  per-request and redirect checks; primary-host DNS pinning; metadata hostnames and
  link-local addresses such as `169.254.169.254` are rejected. Service Workers are
  blocked in each browser context and WebSocket connections are closed, so the
  Playwright route guard cannot be bypassed through those paths. These app checks do not
  cover WebRTC, DNS queries or every browser subsystem; network egress control is still
  required.
- **Chromium sandbox decision:** `CHROMIUM_SANDBOX` is `false` in the image and config,
  and production logs `chromium_sandbox_disabled_in_production`. Playwright adds
  `--no-sandbox` while it is `false`. The Windows audit showed both launch modes work on
  Windows. On Linux, Playwright recommends a non-root user plus a seccomp profile that
  allows the namespace calls (`clone`, `setns`, `unshare`) used by Chromium's sandbox; the
  Docker image already uses a non-root user, but Docker's default seccomp profile blocks
  those calls without a custom profile. Cloud Run gen2 provides a microVM with full Linux
  compatibility, but Cloud Run applies its own seccomp policy and you cannot pass a custom
  Docker seccomp profile with `gcloud run deploy`. Sandboxed launch therefore remains
  **unverified** until tested in the Linux image and on Cloud Run. Do not set
  `CHROMIUM_SANDBOX=true` until that test passes.

### Blockers to public release (not verified here)

1. **Docker and Linux Chromium were not tested.** Docker is not available on this
   machine (no Docker Desktop, Podman or usable WSL distribution). The Dockerfile was not
   built, and Chromium was not launched on Linux inside the container. The Linux image,
   `playwright install --with-deps --only-shell chromium`, non-root Chromium launch and
   all four input pipelines inside the container remain to be run on a Linux/Docker host.
   The Service Worker and WebSocket blocks passed real Chromium tests on Windows, not
   inside the Linux container.
2. **Chromium sandbox is not verified on Linux/Cloud Run; this blocks public release.**
   Test the Linux image with `CHROMIUM_SANDBOX=true` under a seccomp profile that allows
   `clone`, `setns` and `unshare`, then test on Cloud Run gen2 with the same setting. If
   sandboxed Chromium cannot launch and complete desktop/mobile captures there, keep using
   the gen2 microVM isolation only with explicit risk acceptance, or do not open the
   service to untrusted websites.
3. **Outbound network restrictions are not configured or verified.** The application
   blocks private, loopback, link-local and metadata destinations on routed HTTP(S)
   requests, blocks Service Workers and closes WebSockets. Network-level egress isolation
   is still required for WebRTC, DNS and any browser path outside Playwright routing.
   Before public release, add Cloud Run egress controls (Direct VPC egress or Serverless
   VPC Access with firewall rules, or an egress proxy) that deny `169.254.169.254`,
   RFC1918/link-local ranges and non-web ports, and give the service a minimal service
   account. The existing residual DNS-rebinding risk for subresources and the absence of a
   total response-byte budget remain as documented in `README.md` and `docs/INGESTION.md`.
4. **No authentication.** The public API can be called by anyone. The in-process rate
   limit is per instance and per IP; add an edge rate limit/WAF (Cloud Armor or a gateway)
   and monitor usage before opening the service widely.
5. **State is not persistent and runs require instance-based billing.** Jobs expire after
   one hour, are lost on restart, and `/tmp` is ephemeral. `--max-instances 1` is
   required. Background jobs also require `--no-cpu-throttling`; without it they stall
   between HTTP polls. This billing setting and the single-instance job flow have not yet
   been tested on Cloud Run.

## 7. Local validation record (2026-12-15)

| Check | Result |
| --- | --- |
| `uv run pytest -q --basetemp dist/pytest-tmp` | PASS (340 tests, before the focused review changes) |
| Focused review tests: `test_production_guards.py` and `test_browser_extraction.py` | PASS (19 tests; includes real Chromium on Windows) |
| `uv run ruff check .` | PASS |
| `bun run typecheck:web` | PASS |
| `bun run test:web` | PASS (14 files, 95 tests; local Bun needed `--linker=hoisted` to match CI) |
| `bun run build:web` | PASS (14 routes, no standalone folder) |
| Netlify CLI 27.29.0 build with @netlify/plugin-nextjs 5.16.11: original config | Reproduced the crash; generated server handler had no `node_modules` and isolated `require.resolve('next/dist/server/lib/start-server.js')` returned `MODULE_NOT_FOUND` |
| Netlify CLI build with `npm install --workspaces=false`: fixed config | PASS; generated server handler contains `node_modules/next/dist/server/lib/start-server.js`, and isolated `require.resolve` from `.netlify/dist/run/next.cjs` resolves Next.js 15.5.29 inside the handler |
| `npm install --workspaces=false` lockfile check | `apps/web/package-lock.json` unchanged |
| Production build with `NEXT_PUBLIC_API_BASE_URL=https://api.example.com` and no `API_PROXY_TARGET` | PASS; URL inlined in a client chunk; 0 references to `127.0.0.1` in `.next/routes-manifest.json` |
| `uv lock --check` | PASS |
| `uv sync --locked --no-dev` in a staged copy of the Docker build inputs | PASS; `degeneric_api` and `degeneric_schemas` import from the fresh environment |
| Docker build / container run | **Not run** (Docker unavailable) |
| Linux Chromium launch and sandbox | **Not run** |
| Cloud Run deployment | **Not run** (no cloud resources created) |
