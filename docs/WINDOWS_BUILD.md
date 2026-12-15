# Windows release build (stage 1)

This document describes how to build and check the Degeneric distributable on Windows.
It is stage 1 of the roadmap in [WINDOWS_PACKAGING_AUDIT.md](WINDOWS_PACKAGING_AUDIT.md).

Stage 1 builds the application runtime only. It does **not** build the installer, the
supervisor (the launcher that starts the services and opens the browser), automatic
updates or code signing. Those are stage 2 and later.

The build was run on Windows with the scripts in this document. See section 7 for what was
checked and section 9 for what was not.

## 1. One command

From the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\build.ps1
```

Then check the result:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\verify.ps1
```

Add `-MinimalPath` to the verify command to run it with `PATH` reduced to the Windows
system folders. That proves the packaged app does not use a developer Node.js, Python, uv
or Bun.

### Prerequisites

| Requirement | Why |
| --- | --- |
| Windows 10 or later, 64-bit | The build assembles Windows binaries. |
| PowerShell 5.1 or later | The scripts use it. Windows has it. |
| [uv](https://docs.astral.sh/uv/) | Downloads the Python runtime, exports the pinned wheel list and installs the wheels. |
| Network access on the first build | Downloads Node.js and the browser. Later builds reuse `dist\cache`. |
| About 1.5 GB of free disk space | Cache (about 350 MB) and the staged tree (about 675 MB). |

Node.js, Python, npm and Playwright browsers do **not** need to be installed. The build
downloads a pinned Node.js and a uv-managed CPython into `dist\cache`.

### Options

| Option | Effect |
| --- | --- |
| `-Clean` | Delete the staged tree and the build folder first. The download cache is kept. |
| `-SkipWeb` | Keep the existing `app\web`. |
| `-SkipPython` | Keep the existing `app\runtime\python`. |
| `-SkipBrowser` | Keep the existing `browser\playwright`. |
| `-NodeVersion` | Node.js version to bundle. Default `26.15.0` (LTS). |
| `-PythonVersion` | Python version for the bundled runtime. Default `3.14`. |
| `-OutputDir`, `-CacheDir` | Change the output and cache folders. |

`build.ps1` fails with a clear message when uv is missing, when a download or its SHA-256
check fails, when the copied Python is not relocatable, when an expected import is missing,
or when Next.js does not produce a standalone server.

## 2. Output layout

```text
dist\windows\Degeneric\
├── app\
│   ├── web\                      Next.js standalone server
│   │   ├── server.js
│   │   ├── package.json
│   │   ├── node_modules\         only the traced runtime modules
│   │   └── .next\                server chunks and static assets
│   └── runtime\
│       ├── node\                 node.exe, npm, npx, corepack
│       └── python\               CPython 3.14 + the API and its wheels
├── browser\
│   └── playwright\               chromium_headless_shell-<build>
├── resources\
│   └── version.json              versions and the build time
└── launch\
    └── README.txt                notes for the stage 2 supervisor
```

The API package (`degeneric_api`) and the schemas package (`degeneric_schemas`) are
installed into `app\runtime\python\Lib\site-packages`, not copied to a separate `app\api`
folder. One copy avoids two versions of the same code.

`dist\` is ignored by Git. Nothing in this document is committed.

## 3. Frontend

- `apps/web/next.config.ts` enables `output: "standalone"` only when `NEXT_STANDALONE=1`.
  The release build sets it; `bun run dev:web` and `bun run build:web` do not, so the
  normal Bun workflow and its output are unchanged.
- `outputFileTracingRoot` is pinned to `apps/web`. Without it, Next.js walks up to the
  repository lockfiles and traces the whole repository.
- The release build installs dependencies with `npm ci` from the committed
  `apps/web/package-lock.json`. Bun keeps its `bun.lock`; the two are independent.
- Next.js copies `.next/static` into the standalone folder. This repository has no
  `public` folder; the script copies one if it appears later.
- The `/api/:path*` rewrite is still baked at build time to `http://127.0.0.1:8000`.
  This is an internal target, not a new external port. In stage 2 the supervisor listens
  on the origin and answers `/api` before the rewrite is reached, so the target is never
  used in the installed app.
- `npm ci` puts the downloaded Node.js first on `PATH` for the build. Some npm lifecycle
  scripts (`esbuild`) call `node`.

## 4. Python runtime

- The runtime is the uv-managed CPython 3.14.9 for `win_amd64`, copied from
  `uv python dir`. Do not use `uv python find`: inside this repository it returns the
  project `.venv`.
- The copy is checked after staging: `python.exe` must have the same SHA-256 as the
  source, and `sys.prefix` must point inside the staged folder. The build fails if the
  runtime is not relocatable.
- The uv-managed runtime contains a PEP 668 `EXTERNALLY-MANAGED` marker. The build removes
  it from the copy and passes `--break-system-packages`, because this copy is Degeneric's
  own runtime.
- Runtime wheels come from `uv export --locked --no-dev --no-emit-project`, so the
  versions match `uv.lock`. The two workspace packages are then installed from their
  source folders with `--no-deps`.
- `degeneric_api` and `degeneric_schemas` must import, or the build fails. Pillow is
  included. OpenCV and NumPy are not dependencies and are not bundled. Tesseract OCR stays
  optional and unsupported, as the audit decided.
- Start command: `app\runtime\python\python.exe -m uvicorn degeneric_api.main:app
  --host 127.0.0.1 --port <port>`. Configuration is read from environment variables.
  The staged tree contains no `.env`.

## 5. Playwright and Chromium

- The bundle contains the exact browser revision for the installed Playwright
  (`playwright 1.66.0` → `chromium_headless_shell-1259`, Chromium `160.0.8195.19`).
  The command is `python -m playwright install chromium-headless-shell` with
  `PLAYWRIGHT_BROWSERS_PATH` set to `browser\playwright`.
- Only the headless shell is installed. The full Chromium folder (`chromium-1259`) is not
  present, and headless launches still work. That proves the launch used the shell.
- `PLAYWRIGHT_BROWSERS_PATH` must be set to the installed `browser\playwright` folder at
  launch. The verifier sets it; the stage 2 supervisor must set it too.
- Playwright also installs `ffmpeg-1013` and `winldd-1007` (about 4 MB). They are not used
  by this app. Keep them: a later Playwright version may expect them, and 4 MB is small.
- The renderer launches with `headless=True` and its existing guard flags. Playwright adds
  `--no-sandbox` because `chromium_sandbox` defaults to `False`.

### Sandbox finding

Both launch modes were tested with the bundled browser on this Windows machine:

| Launch | Result |
| --- | --- |
| Default (`chromium_sandbox` not set, Playwright adds `--no-sandbox`) | Launches. Version `160.0.8195.19`. |
| `chromium_sandbox=True` (sandbox on) | Launches. Version `160.0.8195.19`. |

So the sandbox works here and the correct configuration for stage 2 is the sandboxed
launch. `apps/api/src/degenergic_api/ingestion/renderer.py` was **not** changed: enabling
the sandbox is an application behaviour change and waits for decision 6 in the audit.
Launching a bundled browser next to a scripted host is unusual, so this must be tested
again on a clean Windows 10 and Windows 11 machine before it ships.

## 6. Verification script

`scripts\windows\verify.ps1` starts only packaged executables:

- the fixture page: `app\runtime\python\python.exe -m http.server`
- the API: `app\runtime\python\python.exe -m uvicorn`, with `APP_ENV=production`,
  `ALLOW_PRIVATE_NETWORK=true` (local fixture only), a data folder under
  `dist\verify\userdata`, and the working directory set to an empty user folder
- the web server: `app\runtime\node\node.exe app\web\server.js` with `PORT`, `HOSTNAME`
  and `NODE_ENV=production`
- the browser check: `app\runtime\python\python.exe scripts\windows\check-browser.py`

It checks:

1. `/health` on the API returns `{"status":"ok"}` (**not** `/api/health`; the API health
   route is `/health`).
2. `/`, `/about`, `/privacy`, `/terms` return 200, and three `/_next/static` files load.
3. `/api/v1/ingestions/<missing>` through the Next server returns the FastAPI
   `NOT_FOUND` error envelope. A plain 404 page would mean the rewrite did not reach the
   API.
4. A URL capture completes with desktop and mobile screenshots and extracted headings.
5. The analysis and action plan endpoints answer. A deliberately clean page may produce
   zero findings; that is allowed.
6. A second page with deliberate design problems produces at least one finding and one
   action plan task.
7. The packaged Chromium launches in both modes, and the headless shell executable exists
   inside the bundle.

The script prints a JSON summary and exits non-zero if a required check fails. It stops
only the processes it started.

## 7. Validation record

Run on this Windows machine on 2026-12-14, with `verify.ps1 -MinimalPath`
(`PATH` = `%SystemRoot%\system32;%SystemRoot%`).

| Check | Result |
| --- | --- |
| Bundled Python runs FastAPI; `/health` returns `ok` | PASS |
| `/`, `/about`, `/privacy`, `/terms` | PASS (all 200) |
| Three static assets from the built app | PASS (all 200) |
| `/api` through the baked rewrite reaches FastAPI | PASS (404 `NOT_FOUND` envelope) |
| Desktop and mobile screenshots | PASS (1440×934, 390×1047, not truncated) |
| Page extraction (headings, structure) | PASS (4 headings on the fixture) |
| Analysis pipeline on a clean page | PASS (completed, 0 findings) |
| Analysis pipeline on a page with issues | PASS (completed, 8 findings, 5 tasks) |
| Packaged Chromium: default launch | PASS (160.0.8195.19) |
| Packaged Chromium: sandbox launch | PASS (160.0.8195.19) |
| Browser executable inside the bundle | PASS (headless shell; full browser absent) |
| `uv run pytest` | PASS (332 tests) |
| `uv run ruff check .` | PASS |
| `bun run typecheck:web` | PASS |
| `bun run test:web` | PASS (14 files, 95 tests) |
| `bun run build:web` | PASS (no standalone output, Bun workflow unchanged) |

The backend tests were run with `--basetemp dist\pytest-tmp`. A stale
`%TEMP%\pytest-of-fafai\pytest-current` junction on this machine makes pytest's own
temporary-folder cleanup fail after the tests finish (`WinError 5`). That is a local temp
problem, not a test failure, and the tests pass with a fresh base folder.

## 8. Size (measured)

File sizes of the staged tree:

| Component | Size |
| --- | --- |
| `app\web` (Next.js standalone) | 58.8 MB |
| `app\runtime\node` (Node.js 26.15.0) | 107.6 MB |
| `app\runtime\python` (CPython 3.14.9 + wheels) | 207.8 MB |
| `browser\playwright` (headless shell, ffmpeg, winldd) | 295.9 MB |
| `resources` and `launch` | < 0.1 MB |
| **Total staged, fresh build** | **670.1 MB** |

After the first real run, Python writes `__pycache__` files and the tree grows to about
675 MB. That is normal.

This is larger than the audit estimate (580–660 MB) because the Python runtime carries the
Playwright driver (`driver\node.exe` is about 100 MB) and the headless shell grew to
296 MB.

`version.json` in the build records the exact versions. For this build: Node.js
`v26.15.0`, npm `11.21.3`, Python `3.14.9`, FastAPI `0.167.0`, Uvicorn `0.56.0`, Pillow
`13.0.0`, Playwright `1.66.0`, `chromium_headless_shell-1259`.

## 9. Not verified

These remain unverified and belong to stage 2 or later:

- No clean Windows machine without developer tools was used. The verifier removed `PATH`
  but the machine still has developer Python, Node.js, uv and a Playwright browser cache
  installed.
- No Windows 10 22H2 machine, no non-admin account, no long user path, no non-ASCII user
  name.
- No install directory other than `C:\Users\<user>\Documents\Degeneric\dist\...`.
  Relocation of the whole staged folder was not tested.
- No Windows Defender, EDR or SmartScreen test, and no code signing.
- No installer and no supervisor. The staged app has no single entry point yet.
- No `%LOCALAPPDATA%` or `%APPDATA%` data layout. That is stage 2.
- The `/api` capture path through the web origin was only tested with the API on a private
  port; the baked target `127.0.0.1:8000` was occupied by a development server on this
  machine. The rewrite itself was proven with a real FastAPI response through Next.js.

## 10. Cleaning up

- Rebuild from scratch: `build.ps1 -Clean`.
- Remove all build output, including downloads: delete `dist\`. It is ignored by Git and
  safe to delete.
- Keep `dist\cache`: later builds reuse the Node.js zip, the Python runtime and the npm
  cache.
