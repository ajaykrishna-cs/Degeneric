# Windows packaging audit

Status: **audit only.** No installer, build script, dependency or application change was made.

Date: 2026-12-14
Repository: `C:\Users\fafai\Documents\Degeneric`
Commit inspected: `b8550f4` (`add end-to-end workflow coverage`)

## 0. Scope, method and evidence

This audit inspects the repository as it is on disk and the installed runtime on this
machine. It separates three levels of evidence:

- **Measured:** a command ran here and printed the value.
- **Read:** the value comes from a source file, lockfile or built manifest.
- **Estimated:** a reasoned number from measured parts. Not measured.

No Windows installer was built. No clean virtual machine was used. No code signing,
SmartScreen, Windows Defender, MSIX, PyInstaller or standalone-Next build was tried.
Section 12 lists the Windows tests that are still required.

Checks that did run here:

- `git status --short` and `git log -1`: the staged Phase work is unchanged.
- `python -m pytest apps/api/tests/test_browser_extraction.py -q`: **6 passed**.
- One real capture through `BrowserRenderer` against a local page (temporary script
  outside the repository, deleted after use). Result: engine `chromium`
  `160.0.8195.19`, desktop `1440 x 2634`, mobile `390 x 2634`, headings extracted,
  no truncation. The launch log shows the browser was
  `chromium_headless_shell-1259\chrome-headless-shell-win64\chrome-headless-shell.exe`.
- Disc and download sizes with `du`, `ls`, `curl -I`.

Existing uncommitted work is untouched. `git status --short` still lists:

```
A  apps/web/app/about/page.tsx
M  apps/web/app/layout.tsx
M  apps/web/app/page.tsx
A  apps/web/app/privacy/page.tsx
A  apps/web/app/terms/page.tsx
A  apps/web/components/content-page.tsx
A  apps/web/components/site-footer.tsx
M  apps/web/lib/api.test.ts
M  apps/web/lib/api.ts
```

## 1. What the repository actually contains

| Area | Actual state | Evidence |
| --- | --- | --- |
| Web app | Next.js `15.5.29`, React `19.3.1`, TypeScript 5, Tailwind 4, App Router | `apps/web/package.json`, `bun.lock` |
| Web scripts | `dev`/`start` hardcode port `3000`; `build` is `next build` | `apps/web/package.json` |
| Next config | `reactStrictMode`, `distDir` `.next-dev` in development, one `rewrites()` rule `/api/:path*` → `API_PROXY_TARGET` | `apps/web/next.config.ts` |
| Web routes | `/`, `/about`, `/privacy`, `/terms`; no `route.ts`, no server actions, no `next/image`, no `public/` | file listing, `code_search` |
| API client | `API_BASE_URL` from `NEXT_PUBLIC_API_BASE_URL`, empty by default, so `/api/...` stays same-origin | `apps/web/lib/api.ts:13` |
| Backend | FastAPI, `uvicorn[standard]>=0.32`, Pydantic 2, `pydantic-settings`, `python-multipart` | `apps/api/pyproject.toml` |
| Browser | `playwright>=1.48`, resolved **1.66.0** | `uv.lock:498` |
| Images | `pillow>=13.0.0`, resolved **13.0.0** | `uv.lock:408` |
| OCR | Optional. `pytesseract` and `tesseract` are not dependencies | `apps/api/src/degeneric_api/screenshot/ocr.py` |
| OpenCV / NumPy | Not used anywhere in `apps/api/src` | `code_search` |
| Python workspace | uv workspace `apps/api` + `packages/schemas`; `requires-python >=3.11`; local venv is **3.14.9** | `pyproject.toml`, `.venv` |
| JS workspace | Bun workspaces `apps/web`, `bun.lock`, Bun **1.4.2** on this machine | `package.json`, `bun --version` |
| Node.js | **Not installed** on this machine (`node` not found) | terminal |
| Jobs and results | In-memory dicts, `ThreadPoolExecutor`, 1-hour TTL, lost on restart | `ingestion/service.py`, `screenshot/service.py` |
| Temporary files | `<temp>/degeneric/ingestions`, `<temp>/degeneric/screenshots` | same files, `_default_storage_root` |
| Database | None | repository |
| Docker | **No Dockerfile, no compose file** | `glob` |
| Playwright config file | **None.** Browser tests are pytest + Python Playwright | `apps/api/tests/test_browser_extraction.py` |
| CI | One workflow, `ubuntu-latest` only. No Windows job, no release job, no signing | `.github/workflows/ci.yml` |
| Installer config | None | repository |

Important details that a packaging step must respect:

1. **The Next rewrite target is baked at build time.** `apps/web/.next/routes-manifest.json`
   contains `127.0.0.1:8000` after the last production build. `rewrites()` runs during
   `next build`. A different `API_PROXY_TARGET` at start time does **not** change the
   manifest. This kills the "just set an env var at launch" idea for the proxy.
2. **`NEXT_PUBLIC_*` values are inlined at build time**, so the browser API URL cannot be
   chosen at launch through that variable.
3. **The start script is `next start -p 3000`**, so a supervisor must not call
   `bun run start` when it needs another port.
4. **Settings read `.env` and `../../.env` relative to the working directory**
   (`config.py`, `SettingsConfigDict(env_file=(".env", "../../.env"))`). A packaged app
   must ship no `.env`, pass values as environment variables, and start with a
   controlled working directory.
5. **`distDir` changes in development**, so release builds must run with
   `NODE_ENV=production` and use `.next`.
6. **`tempfile.gettempdir()`** honours `TEMP`/`TMP`, so a supervisor can give each run a
   private temp root.
7. **Playwright launches Chromium without its sandbox.** The measured launch command
   contains `--no-sandbox`. This is Playwright's default (`chromium_sandbox=False`);
   `BrowserRenderer._launch` does not set it. See section 8.

## 2. Frontend packaging feasibility

### 2.1 What a production build needs

- `next build` with `NODE_ENV=production`, producing `.next/` with `static/` and `server/`.
- A Node-compatible runtime for `next start` or for `.next/standalone/server.js`.
- No native build tools at run time. `@next/swc-win32-x64-msvc` and `sharp` are
  optional binaries already resolved for Windows.
- Fonts come from `next/font/google` and are downloaded at build time, then served
  locally. No network access is needed at run time for fonts.
- No runtime environment variable is required today. `NEXT_PUBLIC_API_BASE_URL` is empty,
  and `API_PROXY_TARGET` only matters at build time because of the baked rewrite.

### 2.2 Standalone server: yes, with one change

Next 15 can emit a self-contained server with `output: "standalone"`. The repository
does **not** set it, so `.next/standalone` does not exist. Adding it is a small config
change, and it requires copying `.next/static` and, when present, `public/` into the
standalone folder. This repository has no `public/` folder, so only `.next/static` must
be copied.

Risks:

- **Bun's install layout.** `node_modules` is a Bun store (`node_modules/.bun/...`) with
  symlinks under `apps/web/node_modules`. Next's file tracing walks module resolution and
  copies files. This usually works, but it is not the tested path for Bun stores.
  A release build with `npm ci` (and a committed `package-lock.json`) removes the
  uncertainty.
- **Runtime choice.** This machine has no Node.js; the project builds and starts with Bun.
  Next.js officially supports Node.js `>=18.18`, not Bun. Bun happens to work here, but
  for a consumer installer the official runtime is the safer choice.

### 2.3 Static export: possible, not recommended as the first step

Every page is static and every interactive component is a client component. There are no
route handlers, no server actions, no ISR and no `next/image`. A static export would
therefore build.

It is still not the first choice, because:

- `output: "export"` drops `rewrites()`, so the same-origin `/api` proxy disappears. The
  supervisor would have to serve the exported files and proxy `/api` itself, including
  clean URLs (`/about` → `about.html`), 404s and cache headers.
- The API address would have to be absolute and chosen at build time, or the supervisor
  must proxy. With a supervisor proxy, the export is viable and saves the whole Next
  server plus Node.
- It replaces a tested server with custom file serving. That is the opposite of "least
  complicated reliable" for a first release.

Keep static export as a size optimisation for a later stage, after the proxy exists.

### 2.4 How the frontend finds the backend

- Browser: `fetch("/api/...")` because `API_BASE_URL` is `""`.
- Next server: the baked rewrite sends `/api/:path*` to `http://127.0.0.1:8000/api/:path*`.
- API: `CORS_ORIGINS` defaults to `http://localhost:3000,http://127.0.0.1:3000`, and CORS
  is not needed while the request stays same-origin.

### 2.5 Dynamic ports: the real constraint

Three facts conflict with "pick a free port at launch":

1. The rewrite destination is fixed at build time (measured).
2. `NEXT_PUBLIC_API_BASE_URL` is fixed at build time.
3. `next start -p 3000` is fixed in the script.

So a dynamic port needs one of these:

| Option | What changes | Cost | Verdict |
| --- | --- | --- | --- |
| A. Fixed ports (web 4318, API 4319) baked at build | Nothing in the app | A port clash stops startup | Simplest; acceptable first cut |
| B. Supervisor owns the origin and proxies | New supervisor code only | Must stream uploads and downloads | **Recommended** |
| C. Rebuild the web app on first launch | Installer complexity, slow | Not acceptable |
| D. Absolute API URL at build + CORS per launch | Port still fixed at build | No benefit |

**Recommendation: option B.** The supervisor listens on `127.0.0.1:<origin>` (found at
launch), forwards `/api/*` to the API on a private port, and forwards everything else to
the Next server on another private port. Then:

- The baked `127.0.0.1:8000` rewrite is never reached, because the supervisor answers
  `/api` first.
- The browser sees one origin, so `NEXT_PUBLIC_API_BASE_URL` stays empty and CORS stays
  out of the picture. `CORS_ORIGINS` can still be set to the exact origin for defence.
- Ports can change per launch with no rebuild.
- The proxy is also the natural place for the Host/Origin checks in section 8.

The proxy must stream request bodies (ZIP up to 20 MB, screenshots up to 5 MB) and
responses (PNG artifacts), not buffer them.

## 3. Backend packaging feasibility

### 3.1 Runtime facts

- Local venv: CPython **3.14.9** (64-bit), `.venv` = **195 MB** including dev tools
  (pytest, ruff, httpx).
- Runtime dependencies are pure-Python plus compiled wheels: `pydantic-core`,
  `greenlet` (via Playwright), `Pillow`, `watchfiles`/`websockets` from
  `uvicorn[standard]`. All installed successfully as cp314 win_amd64 wheels, so wheels
  exist for this interpreter.
- `playwright` is **116 MB** on disk. **110 MB** of that is the bundled Node driver
  (`playwright/driver/node.exe` is **99.9 MB**). Playwright always starts that driver as
  a child process; the API itself never speaks CDP directly.
- `Pillow` is **16 MB**. No OpenCV, no NumPy, no Tesseract.
- Startup is `uvicorn degeneric_api.main:app`. The app factory reads settings, starts two
  thread pools and creates two storage directories. No subprocess is started by our code;
  the only subprocess is Playwright's driver.

### 3.2 PyInstaller: viable, not the first choice

PyInstaller 6.15.0 added Python 3.14 support (6.21.0 added 3.15; current release 6.22.3).
Playwright's own documentation shows the supported pattern:

```
PLAYWRIGHT_BROWSERS_PATH=0 playwright install chromium
pyinstaller -F main.py
```

So freezing is a documented path, with the Playwright driver and browsers collected.
Practical problems:

- One-file mode unpacks ~150–200 MB on every launch. Startup is slow and antivirus engines
  dislike it. Use one-folder mode.
- PyInstaller must collect `playwright/driver` (binary assets, not importable modules).
  Without a hook, the exe fails at browser launch.
- Browsers must be collected with `PLAYWRIGHT_BROWSERS_PATH=0`, or found through an
  absolute path at run time.
- Frozen builds are harder to debug in the field, and each Python upgrade re-opens hook
  problems.

### 3.3 Bundled Python runtime: recommended

An embeddable CPython 3.14 (or 3.12) folder plus the runtime wheels is simpler:

- `runtime\python.exe -m uvicorn degeneric_api.main:app --host 127.0.0.1 --port <p>`
  works today, with no code change.
- No hooks, no unpack step, no new failure mode for Pydantic or Playwright.
- Startup is fast and the process tree is inspectable.
- The folder is roughly the size of the trimmed venv (estimate 140–160 MB), mostly the
  Playwright driver.

Costs: the user can see a `python.exe` process; the install tree is a normal folder, not a
single exe. For a desktop product that is acceptable, and it is much easier to test.

**Recommendation: bundled Python runtime (one folder).** Keep PyInstaller as a later
option if a single exe is a hard requirement.

### 3.4 Things that will break or need care when packaged

| Item | Risk | Mitigation |
| --- | --- | --- |
| Playwright driver path | Driver is resolved relative to the `playwright` package | Ship the package tree unchanged; never move `driver/` |
| Browser path | Defaults to `%LOCALAPPDATA%\ms-playwright` | Set `PLAYWRIGHT_BROWSERS_PATH` to the packaged folder at launch |
| `.env` lookup | `(".env", "../../.env")` relative to CWD | Ship no `.env`, set CWD to a controlled folder, pass env vars |
| Temp root | `<temp>/degeneric/...`, cleaned by Windows and by TTL | Set `INGESTION_STORAGE_DIR` under `%LOCALAPPDATA%` |
| `APP_ENV` | Default `development` keeps `/docs` and colours logs as dev | Set `APP_ENV=production` |
| Chromium sandbox | Playwright default disables it (`--no-sandbox` measured) | Set `chromium_sandbox=True` (app change, see section 8) |
| Long paths | User profile paths, Chromium cache | Keep install and data paths short; test a long user name |
| `tempfile` cleanup | Windows Storage Sense may delete a running job folder | Move storage out of `%TEMP%` |
| Optional OCR | `shutil.which("tesseract")` may find a user install | Keep it optional; declare it unsupported in v1 |
| Locale | Time and number formatting are fine (UTC ISO) | No action |

## 4. Playwright and Chromium

### 4.1 Exact versions

| Item | Value | Source |
| --- | --- | --- |
| Playwright Python | 1.66.0 | `uv.lock:498` |
| Browser build | `chromium-1259` | installed folder |
| Chromium version | 160.0.8195.19 | launched browser `version` |
| Full browser | 682 MB (`chromium-1259`) | measured |
| Headless shell | 293 MB (`chromium_headless_shell-1259`), exe 231 MB | measured |
| ffmpeg | 3.9 MB | measured |
| winldd | 0.25 MB | measured |
| Whole `ms-playwright` folder | 979 MB | measured |

`headless=True` launches the **headless shell**, not the full browser. This was measured
in the launch log above, and the full capture path (CDP `Page.captureScreenshot`,
`Page.getLayoutMetrics`, `page.evaluate` extraction, two viewports) worked through it.

### 4.2 Bundling strategy

- Ship one browser build only: `chromium_headless_shell-1259` (293 MB) if the application
  never needs a headed browser. This application only uses `headless=True`.
- Set `PLAYWRIGHT_BROWSERS_PATH` at launch to the packaged folder (absolute path). The
  value must match the folder used at install time.
- Do **not** pass `executable_path` at run time. The renderer does not, and that keeps a
  version mismatch impossible.
- Do not ship ffmpeg (no video) or winldd (dependency inspection only) unless a stage
  proves otherwise. That saves ~4 MB.
- The folder may live under the install directory. It is read-only at run time.
- If disk size matters more than start time, the browser can be downloaded on first run
  instead. That adds a network dependency and a failure state. Not recommended for v1.

### 4.3 Windows requirements and compatibility

- Chromium's own DLLs are inside the folder. No Visual C++ redistributable or WebView2 is
  required.
- No system-wide browser is needed. The user's Chrome or Edge **cannot** replace it:
  Playwright pins the build, and its API warns against foreign builds. The channel option
  (`channel="chrome"`) exists but changes the measured browser and depends on the user's
  installation.
- Launch flags in `renderer.py` are Windows-safe. `--host-resolver-rules` enforces the DNS
  pin; `--disable-dev-shm-usage` is harmless on Windows.
- Chromium writes a temporary profile per launch under `%TEMP%\playwright_chromiumdev_profile-*`.
  The supervisor should clean stale folders at startup.
- **Sandbox:** the measured launch contains `--no-sandbox` because Playwright's
  `chromium_sandbox` defaults to `False`. Rendering untrusted public pages without the
  sandbox is a real weakening. Set `chromium_sandbox=True` in `BrowserRenderer._launch`
  (one line) and test it on Windows. This is an application change and needs approval.
- Windows Defender and EDR products sometimes block a browser that is launched by a
  scripted host. Expect false positives and test with Defender real-time protection on.

## 5. Windows launcher and process management

### 5.1 Responsibilities

The supervisor is one small executable that:

1. Takes a named mutex or a lock file. If another copy runs, it reads the saved origin
   from `%LOCALAPPDATA%\Degeneric\run.json`, health-checks it, opens the browser and exits.
2. Finds three free loopback ports: origin, web, API.
3. Starts the API: `runtime\python.exe -m uvicorn degeneric_api.main:app --host 127.0.0.1 --port <api>`,
   with the packaged environment (section 6).
4. Polls `http://127.0.0.1:<api>/health` until `{"status":"ok"}`, with a timeout.
5. Starts the web server: `node.exe web\server.js` with `PORT=<web>`, `HOSTNAME=127.0.0.1`,
   and `NODE_ENV=production`.
6. Polls `http://127.0.0.1:<web>/` until HTTP 200.
7. Opens `http://127.0.0.1:<origin>/` with the default browser.
8. Serves the proxy on the origin port. Adds a Host/Origin check (section 8).
9. Watches child exit codes. Restarts the API up to 3 times in 10 minutes with backoff;
   restarts the web server the same way. Stops restarting after that and shows a message.
10. Writes JSON-line logs to `%LOCALAPPDATA%\Degeneric\logs\supervisor.log`, rotating at
    5 MB with 3 files, and captures child stdout/stderr into `api.log` and `web.log`.
11. On exit: stops the children with `taskkill /PID <pid> /T /F`, removes `run.json`,
    removes stale Chromium profile folders, releases the lock.

A tray icon is optional. The supervisor must survive the browser being closed, because a
report can be open in a second tab. It should exit after an idle timeout only if the user
asks for that behaviour. Default: keep running until the user quits from the tray or the
Start Menu shortcut is run again.

### 5.2 Windows specifics

| Concern | Approach |
| --- | --- |
| Multiple instances | Named mutex (`CreateMutexW`) or an exclusive lock file; both are simple in Node or Python |
| Port clashes | Bind-test each candidate port on `127.0.0.1`, retry a small range, log the choice |
| Orphaned children | `taskkill /T /F` on normal exit; a lock file with PIDs cleans up after a crash. A Job Object with kill-on-close is stronger, but needs a native call. Add it as hardening, not v1 |
| Console windows | `windowsHide: true`; build the supervisor as a GUI subsystem exe so no console appears |
| Elevation | Per-user install, no admin, no UAC prompt |
| Antivirus | Sign the binaries; avoid self-extracting single exes; keep stable paths |
| Firewall prompt | Binding only to `127.0.0.1` avoids the Windows Firewall prompt that a `0.0.0.0` bind triggers |

### 5.3 Supervisor runtime

Use the same bundled Node.js that runs Next. Node has `http`, `net`, `child_process` and
`fs`, which cover the whole design. Do not add a framework.

## 6. Storage and configuration

Proposed layout, per user, no admin rights:

| Data | Location | Why |
| --- | --- | --- |
| Binaries, Python runtime, Node, Chromium | `%LOCALAPPDATA%\Programs\Degeneric` | Per-user install; no admin; uninstaller removes it |
| User settings | `%APPDATA%\Degeneric\config.json` | Roams with the user profile; small |
| Uploads and captures | `%LOCALAPPDATA%\Degeneric\data\ingestions` | `INGESTION_STORAGE_DIR`; survives Windows temp cleanup |
| Screenshots | `%LOCALAPPDATA%\Degeneric\data\ingestions\screenshots` | The service adds this subfolder itself |
| Logs | `%LOCALAPPDATA%\Degeneric\logs` | Rotated, user can attach them to a bug report |
| Runtime state | `%LOCALAPPDATA%\Degeneric\run.json` | Origin, PIDs, start time |
| Temp | `%LOCALAPPDATA%\Degeneric\tmp` (passed as `TEMP`/`TMP`) | Keeps Chromium profiles and spill files together |

Rules:

- Ship no `.env`. The supervisor builds the environment from `config.json` plus defaults.
- The AI key, if the user enables it, stays in `config.json`. Encrypt it with DPAPI
  (`CryptProtectData`) in a later stage; do not log it.
- `APP_ENV=production`, `LOG_LEVEL=INFO`, `ALLOW_PRIVATE_NETWORK=false`, and
  `PLAYWRIGHT_BROWSERS_PATH` are set by the supervisor, not by the user.
- The working directory is the data folder, not the install folder. That keeps
  `(".env", "../../.env")` from finding anything unexpected.

Upgrade and uninstall:

- Upgrade installs over the old files. `%APPDATA%` and `%LOCALAPPDATA%` data are never
  touched by the installer.
- Uninstall removes binaries, shortcuts, the `run.json` lock and the temp folder. It asks
  once whether to delete user data, defaulting to keep.
- There is no schema yet. Jobs are in memory and expire, so no data migration is needed.
  Add a `config_version` field now so a later migration has an anchor.

## 7. Installer technology comparison

| Criterion | Inno Setup | WiX Toolset (MSI) | MSIX | Velopack | NSIS |
| --- | --- | --- | --- | --- | --- |
| Wizard quality | Familiar, good | Basic, customisable | OS-managed, minimal | Simple | Basic |
| Large payload (600 MB+) | Fine, LZMA2 | Fine | Fine, but slow first launch | Fine | Fine |
| Per-user install without admin | Yes | Yes, with extra work | Yes, but signed and mostly Store-shaped | Yes | Yes |
| Shortcuts | Yes | Yes | Start Menu via manifest | Yes | Yes |
| Background app at login | Optional Startup shortcut | Same | `windows.startupTask` only | Startup shortcut | Same |
| Uninstall | Built-in, scriptable | MSI, enterprise-friendly | Package removal, limited hooks | Built-in | Built-in |
| Updates | Built-in `DownloadTemporaryFile`/own updater | Patch/MSP, complex | App Installer / Store | Designed for auto-update | Own updater |
| Code signing | `SignTool` directive | `signtool` in build | Required in practice | SignTool | SignTool |
| Maintenance | Low, one `.iss` file | High, XML authoring | Medium, manifest + signing | Low, but a framework dependency | Medium, scripting |
| Fit for Degeneric | **Best** | Overkill | Poor for a local-server app | Good later | Acceptable |

Notes that matter here:

- **MSIX** does not support per-user Windows services, and its background tasks are
  MSIX-specific. Its install location is managed by Windows, and it needs a trusted
  signature to install without developer mode. That conflicts with "install and run a
  local server with a tray icon".
- **WiX/MSI** is the right choice if enterprise deployment becomes a requirement. It is
  more work for one product and one developer.
- **Velopack** is worth adding later for delta updates. Using it as the first installer
  adds a framework, a feed and a bootstrap exe.
- **NSIS** works but gives less structure than Inno Setup for a large payload and service
  style install.

**Recommendation: Inno Setup 6, per-user install, LZMA2, no admin.** One `.iss` file, a
`SignTool` entry, `[Run]` to start the app after install, and an uninstaller that keeps
user data by default.

## 8. Security considerations

### 8.1 Current posture (from code)

Good already:

- API binds `127.0.0.1` by default (`API_HOST`).
- CORS is an explicit origin list, `allow_credentials=False`, methods `GET`/`POST`.
- `/docs` is disabled when `APP_ENV=production`.
- URL ingestion validates scheme, port, credentials, IDNA host, resolved IPs, redirects and
  every browser request; the primary host is DNS-pinned.
- ZIP uploads are bounded and never extracted or executed.
- Screenshots are bounded before decode and re-encoded before storage.
- Artifact filenames are validated by a strict regex.
- No cookies, no analytics, no localStorage in the web app.

Gaps that matter for a desktop installer:

| Gap | Effect | Fix |
| --- | --- | --- |
| No authentication on the local API | Any local process can start jobs, upload files and read reports | Accept for v1; add a supervisor-issued token later |
| No Host header check | A DNS-rebinding page can reach `127.0.0.1:<port>` with a foreign Host | Supervisor rejects any Host other than `127.0.0.1:<port>` / `localhost:<port>` |
| No Origin / Fetch Metadata check | A cross-site form can POST a multipart upload (a "simple" request) and start work | Supervisor rejects cross-site `Origin` and `Sec-Fetch-Site: cross-site` on `/api` |
| Chromium sandbox disabled | Untrusted public pages render unsandboxed | Set `chromium_sandbox=True` in the renderer (one line, needs approval) |
| Loopback is machine-wide | Other Windows users can connect to the port | Per-user install, short lifetimes, no secrets in responses |
| No rate limit | A local bug can queue many jobs | Supervisor caps concurrent proxy requests; API already has small thread pools |
| Unsigned binaries | SmartScreen warning, Defender suspicion | Code signing (below) |

### 8.2 Required before public distribution

1. Both services bind `127.0.0.1` only. Verify with `netstat -ano` and a second-machine
   connection attempt. Never bind `0.0.0.0`.
2. Supervisor enforces the Host allow-list and the cross-site check on every request.
3. `CORS_ORIGINS` is set at launch to the exact origin, never `*`.
4. `APP_ENV=production` and `ALLOW_PRIVATE_NETWORK=false` in the packaged environment.
5. Chromium sandbox enabled and verified, or the limitation is documented in About.
6. Uploaded files stay under `%LOCALAPPDATA%\Degeneric\data`, with the existing TTL, and
   are never served as static files by the web server.
7. The installer and both exes are signed, with a stable publisher name.
8. No secret is written to logs. The AI key is opt-in and stored outside the install tree.
9. Release artifacts have SHA-256 checksums.

### 8.3 Code signing and SmartScreen

- An unsigned `Degeneric-Setup.exe` shows "Windows protected your PC" until it builds
  reputation. Most users stop there.
- An OV certificate removes the warning only after reputation accumulates. An EV
  certificate, or Azure Trusted Signing, gives immediate reputation for new files.
- Sign the installer, the supervisor exe, and any exe that Windows may inspect. Signing
  `python.exe`, `node.exe` and Chromium with your own certificate is not possible; keep
  their original signatures intact and hash them in your release notes.
- Budget and lead time are decisions for you. A certificate is the only reliable way to
  avoid the warning.

## 9. Distribution and update strategy

- **Channel:** GitHub Releases. Tag `v0.1.0`, attach `Degeneric-Setup-0.1.0.exe`, a
  `.sha256` file and a short release note.
- **Versioning:** keep `0.1.0` in `pyproject.toml`, `apps/web/package.json` and the
  installer in step. The API already reports `settings.version` at `/health`; the
  supervisor can compare it with its own version and warn on a stale running instance.
- **Build location:** a `windows-latest` GitHub Actions job. PyInstaller cannot
  cross-compile, and a bundled runtime must be assembled on Windows. The current CI is
  Ubuntu-only.
- **Upgrade:** install over the old version. Stop a running instance first: the installer
  runs `taskkill` on the supervisor, or the supervisor exposes a "quit" control the
  installer calls. Data folders are untouched.
- **Migration:** none needed now. Add `config_version` to `config.json` and handle unknown
  keys by ignoring them.
- **Release validation:** clean Windows 10 22H2 and Windows 11 VMs, no Node, no Python, no
  Playwright browsers, no admin rights; URL capture, screenshot, ZIP, multi-page and the
  action plan; then uninstall and confirm user data behaviour.
- **Automatic updates:** not for v1. A manual download from Releases is enough for a small
  user base, and it avoids an updater service, a signing chain and rollback design. Add
  Velopack or a signed update feed in a later release.

## 10. Size estimate

### 10.1 Measured on this machine

| Item | Size | Note |
| --- | --- | --- |
| `apps/web/.next/static` | 1.4 MB | shipped assets |
| `apps/web/.next/server` | 1.3 MB | server chunks |
| `apps/web/.next` total | 218 MB | includes 215 MB build cache, not shipped |
| `next` package | 151 MB | all platforms and tooling |
| `next/dist/compiled` | 101 MB | upper bound for the server runtime |
| `react` + `react-dom` | 8.0 MB | |
| Python `.venv` | 195 MB | includes pytest, ruff, httpx |
| `playwright` package | 116 MB | driver 110 MB, `node.exe` 99.9 MB |
| `Pillow` | 16 MB | |
| Bun 1.4.2 exe | 83 MB | reference for a single-exe runtime |
| Node.js 26.15.0 win-x64 | 41.2 MB zip, 26.0 MB 7z | download size |
| Chromium full | 682 MB | `chromium-1259` |
| Chromium headless shell | 293 MB | exe alone 231 MB |
| ffmpeg + winldd | 4.2 MB | not needed |

### 10.2 Estimated shipped payload

Estimates, not measured. They are built from the measured parts above.

| Component | Estimate | Basis |
| --- | --- | --- |
| Next standalone server + assets | 70–100 MB | traced subset of `next/dist` + React + 2.7 MB app output |
| Node.js runtime (~80–110 MB) | 80–110 MB | official zip is 41 MB compressed; `node.exe` is the bulk |
| Python runtime + runtime wheels | 140–160 MB | venv 195 MB minus dev tools; driver dominates |
| Chromium headless shell | 293 MB | measured |
| Supervisor + config | < 1 MB | plain Node |
| **Installed total** | **~580–660 MB** | |
| **Installer download (LZMA2)** | **~200–280 MB** | compressed payload, estimate |
| Variant with full Chromium | ~970–1050 MB installed, ~320–400 MB download | +389 MB, estimate |

If a later stage switches to static export, remove the Node runtime and most of the Next
server: roughly 120–180 MB installed and 40–60 MB of download, at the cost of custom static
serving.

## 11. Final architecture recommendation

| Decision | Recommendation |
| --- | --- |
| Installer | Inno Setup 6, per-user, no admin, LZMA2, signed |
| Frontend | Next.js production build with `output: "standalone"`, served by bundled Node |
| Backend | CPython 3.14 embeddable runtime + wheels, `python -m uvicorn`, `127.0.0.1` only |
| Python packaging | Bundled runtime, not PyInstaller (PyInstaller stays a fallback) |
| Node runtime | Official Node.js LTS win-x64, pinned, bundled |
| Build tool | Release builds with npm and a committed `package-lock.json`; Bun stays for development |
| Chromium | Playwright `chromium_headless_shell-1259` (or the matching build for the pinned Playwright), `PLAYWRIGHT_BROWSERS_PATH` set at launch |
| Supervisor | Small Node app, tray optional, single instance, health checks, restart policy, tree kill, JSON logs |
| Origin and ports | Supervisor owns the origin and proxies `/api`; services use private loopback ports |
| Config and data | `%APPDATA%\Degeneric\config.json`, data and logs in `%LOCALAPPDATA%\Degeneric` |
| Updates | Manual, GitHub Releases, checksums, signing; no auto-updater in v1 |

```text
Start Menu / Desktop shortcut
            |
      Degeneric.exe  (supervisor, bundled Node, GUI subsystem)
            |
            |  listens  127.0.0.1:<origin>   (chosen at launch)
            |
            +---- "/" and assets ---->  Next.js server   127.0.0.1:<web>
            |                              node web\server.js  (PORT=<web>)
            |
            +---- "/api/*" ---------->  FastAPI / uvicorn  127.0.0.1:<api>
            |                              runtime\python.exe -m uvicorn
            |                                    |
            |                                    +-- Playwright driver (node.exe, bundled)
            |                                          |
            |                                          +-- chromium-headless-shell (bundled)
            |
            +---- Host / Origin check, logs, restart policy

  Browser: http://127.0.0.1:<origin>/   (default browser, opened by the supervisor)

  Install:  %LOCALAPPDATA%\Programs\Degeneric\{supervisor, web, runtime, browsers}
  Settings: %APPDATA%\Degeneric\config.json
  Data:     %LOCALAPPDATA%\Degeneric\{data, logs, tmp, run.json}
```

Launch sequence: lock → free ports → API → `/health` → web → `/` → open browser → proxy.
Shutdown sequence: close browser tab is irrelevant → supervisor quit → tree kill → cleanup.

## 12. Implementation roadmap

Stages are small and independently testable. Do not start stage N+1 before stage N passes
on Windows.

| Stage | Work | Depends on | Risk | Acceptance criteria |
| --- | --- | --- | --- | --- |
| 1. Release web bundle | Add `output: "standalone"`; build with npm; pin Node LTS; copy `.next/static`; run `node server.js` on Windows | none | Medium (Bun store vs npm layout) | `node server.js` serves all four pages on 127.0.0.1; assets load; no `node_modules` needed |
| 2. Python runtime bundle | Assemble embeddable CPython + wheels; run `python -m uvicorn`; check `/health`; run one capture | none | Medium | Health returns `ok`; a URL capture and a screenshot report complete on a machine with no Python installed |
| 3. Chromium bundle | Ship headless shell only; set `PLAYWRIGHT_BROWSERS_PATH`; verify CDP capture, truncation cap, guard flags | 2 | High | Capture works with no `%LOCALAPPDATA%\ms-playwright` present; both viewports; a blocked URL still fails safely |
| 4. Supervisor | Lock, ports, start order, health, browser open, restart, logs, shutdown, tree kill | 1, 2, 3 | High | Double-click starts everything and opens the browser; second launch reuses the instance; killing a child recovers; no orphan processes after quit |
| 5. Proxy and origin security | Stream proxy, Host allow-list, Origin / Fetch Metadata checks, exact `CORS_ORIGINS` | 4 | High | A foreign Host is rejected; a cross-site POST is rejected; 20 MB ZIP and 5 MB PNG still upload |
| 6. Storage and config | Paths, `config.json`, first-run defaults, temp root, log rotation, cleanup | 4 | Low | Data survives reboot; uninstall leaves data; no file written inside the install folder |
| 7. Installer | Inno Setup script, shortcuts, uninstaller, version key, data-preserving uninstall | 4, 5, 6 | Medium | Install without admin; launch from Start Menu; uninstall removes binaries and keeps data |
| 8. Signing and release | Certificate, `SignTool`, checksums, `windows-latest` workflow, release notes | 7 | High (external) | Clean VM shows no SmartScreen block; checksums match; workflow reproduces the installer |
| 9. Hardening and validation | Chromium sandbox, stale process cleanup, Job Object (optional), VM matrix, long paths, non-ASCII user, offline start | all | Medium | All four inputs work on Win10 22H2 and Win11, no dev tools installed |

High-risk areas, in order:

1. Playwright driver plus headless shell inside a bundled runtime (stage 3).
2. Proxy streaming and origin security (stage 5).
3. Process lifecycle and orphans on Windows (stage 4).
4. Release build of Next with npm instead of Bun (stage 1).
5. Signing, SmartScreen and Defender reputation (external, stage 8).

## 13. Decisions requiring approval

1. **Bundle Node.js LTS and build the web app with npm** for releases, while Bun stays the
   development tool. This adds `output: "standalone"` to `next.config.ts` and a
   `package-lock.json`.
2. **Bundle Python 3.14 (embeddable) instead of PyInstaller.** Accept a visible
   `python.exe` process.
3. **Ship the Chromium headless shell only** (293 MB), not the full browser (682 MB).
4. **Supervisor as the single origin with a reverse proxy**, so ports are dynamic. The
   simpler alternative is fixed ports 4318/4319 with no proxy.
5. **Per-user install without admin** in `%LOCALAPPDATA%\Programs\Degeneric`.
6. **Enable the Chromium sandbox** (`chromium_sandbox=True` in `renderer.py`). This is a
   behaviour change to confirm; it can affect capture on locked-down machines.
7. **Code-signing certificate.** Decide OV, EV or Azure Trusted Signing, and the publisher
   name to show.
8. **No automatic updates in v1.** Manual download from GitHub Releases.
9. **Exclude optional OCR (Tesseract)** from the first release.
10. **Keep the current in-memory job model.** No persistence, so a restart still loses jobs
    and reports.

## 14. What was not verified

- No installer, supervisor or packaging script was built.
- No PyInstaller build and no embeddable-Python bundle were tried.
- No Next standalone build was produced.
- No Node.js runtime was tested (Node is not installed here).
- No clean Windows VM, no Windows 10, no non-admin account, no long path, no non-ASCII
  user name.
- No code signing, SmartScreen, Defender or EDR test.
- No MSIX, WiX, Velopack or NSIS evaluation beyond the comparison table.
- The size figures in section 10.2 are estimates; only section 10.1 is measured.
- The claim that the headless shell covers every capture path rests on one local page with
  two viewports, not on large or unusual sites.
