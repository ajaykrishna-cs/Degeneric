# Local setup (Windows)

Run Degeneric on your Windows computer with one command from any directory. No
Docker, installer or administrator rights are needed.

## Requirements

- Windows 10 or 11, 64-bit.
- PowerShell 5.1 or later (included with Windows).
- [Bun](https://bun.sh/docs/installation) 1.2 or later. The web app runs with
  Bun. Node.js is not required; Next.js 15 itself supports Node.js 18.18 or
  later if you run it with Node directly.
- [uv](https://docs.astral.sh/uv/). uv manages the Python environment and
  installs the Python dependencies. The project requires Python 3.11 or later
  and is tested with Python 3.14. If no compatible Python is found, uv can
  install managed Python 3.14.
- Network access during the first setup for the repository download,
  dependencies and the Playwright Chromium browser. Chromium is about 300 MB
  on disk.

The setup script checks Bun and uv. If one is missing, it explains the
official installer and asks before downloading and running it. Existing
versions are never changed without your confirmation.

## One-command install from GitHub

Open PowerShell in any directory and run:

```powershell
irm https://raw.githubusercontent.com/ajaykrishna-cs/Degeneric/main/scripts/launcher/install.ps1 | iex
```

The script:

1. Detects that it is running remotely and uses
   `%LOCALAPPDATA%\Programs\Degeneric` as the installation directory.
2. Downloads the latest public `main` branch from GitHub.
3. When updating an existing installation, stops the recorded Degeneric
   processes and copies the new source over the old files. The existing
   `.env`, `.venv`, `node_modules` and logs are kept.
4. Runs the installed launcher setup:
   - checks Windows, PowerShell 5.1, Bun, uv and Python 3.11 or later;
   - creates `.env` from `.env.example` only when `.env` does not exist;
   - installs Python dependencies with `uv sync --locked`;
   - installs web dependencies with `bun install --frozen-lockfile`;
   - installs Playwright Chromium with `uv run playwright install chromium`
     when the browser check fails (it asks before the download);
   - checks that the API packages import and that Chromium launches.
5. Starts the FastAPI backend and the Next.js frontend.
6. Creates an **Open Degeneric** shortcut on the current user's desktop. The
   shortcut opens the app in the default browser. If the app is stopped, it
   starts the app with the launcher first. If the app is already running, it
   opens the existing app. No administrator rights are needed.
7. Opens the default browser at `http://127.0.0.1:3000/` after the app is
   ready.
8. Prints the app address, installation directory, update command and stop
   command, or a clear failure message.

For scripted use, set `DEGENERIC_NO_BROWSER=1` before the command to skip
opening the browser. Set `DEGENERIC_INSTALL_DIR` to use a different
installation directory. Set `DEGENERIC_DESKTOP_DIR` to put the shortcut in a
different folder.

## Local source checkout setup

For development from a repository checkout, run these commands in the
repository root instead. They use the same installer without the remote
bootstrap step.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\install.ps1
```

Then start the app:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launcher\start.ps1
```

## Starting Degeneric

The installed launcher starts the FastAPI backend on `http://127.0.0.1:8000`
and the Next.js frontend on `http://127.0.0.1:3000`. It waits for the backend
health endpoint, the frontend page and the `/api` proxy, then opens the default
browser at `http://127.0.0.1:3000/`.

For an installed copy, use the full script path:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\Degeneric\scripts\launcher\start.ps1"
```

- The frontend calls `/api` on the same origin. In development Next.js
  proxies `/api` to the local API, so `NEXT_PUBLIC_API_BASE_URL` stays empty.
- The launcher sets `API_PROXY_TARGET` for the web process to match `API_PORT`
  in `.env` (default `8000`).
- Logs are written to `logs\launcher\api.out.log`, `api.err.log`,
  `web.out.log` and `web.err.log` inside the repository or installation
  directory.
- Add `-NoBrowser` to skip opening the browser.

If Degeneric is already running, `start.ps1` does not start duplicate
processes. It shows the existing address and opens the browser.

The **Open Degeneric** desktop shortcut runs `open.ps1`. It opens the existing
app when Degeneric is running. When Degeneric is stopped, it runs `start.ps1`
without opening a browser, waits for readiness, then opens the browser.
Repeated shortcut clicks do not start duplicate servers. If startup fails, a
dialog shows the error and the details are written to
`logs\launcher\open.log`.

## Checking status

For an installed copy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\Degeneric\scripts\launcher\status.ps1"
```

This shows:

- whether the recorded frontend and backend processes are running;
- the backend `/health` endpoint;
- the frontend page;
- API connectivity through the frontend `/api` proxy;
- whether Playwright Chromium is installed and launches.

Exit code `0` means the launcher is running and every check passes.

## Verifying all four analysis modes

Start Degeneric, then run the matching `verify.ps1` path:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\Degeneric\scripts\launcher\verify.ps1"
```

This checks launcher health, readiness, `/api` connectivity and the browser.
It then tests screenshot analysis and ZIP project analysis through the running
frontend origin, and URL capture and multi-page analysis against a local
fixture site and a temporary API process. The temporary API sets
`ALLOW_PRIVATE_NETWORK=true` only for that process so it can capture the
local fixture. The normal launcher API keeps `ALLOW_PRIVATE_NETWORK=false`.

## Stopping Degeneric

For an installed copy:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\Degeneric\scripts\launcher\stop.ps1"
```

For a source checkout, use `scripts\launcher\stop.ps1` from the repository
root.

The launcher records its PIDs in `logs\launcher\state.json`. `stop.ps1`
checks each PID against its recorded start time, executable and command line
before stopping the process tree. Unrelated Node.js or Python processes are
never stopped.

## Updating to a newer version

Run the same one-command installation again from any directory:

```powershell
irm https://raw.githubusercontent.com/ajaykrishna-cs/Degeneric/main/scripts/launcher/install.ps1 | iex
```

The script stops any processes from the existing installation, downloads
the latest `main` branch, keeps `.env` and other local files, updates
dependencies, and starts the app again. You can stop the app first with
`stop.ps1` if you prefer.

For a source checkout, stop Degeneric with `stop.ps1`, update the repository
with `git pull` (keep your local changes with Git as usual), run `install.ps1`
again, then run `start.ps1`.

## Troubleshooting

**Port 3000 or 8000 is already in use.** `start.ps1` stops with a message and
shows the process that owns the port. Stop that process and run `start.ps1`
again. To change the API port, set `API_PORT` in `.env`; the launcher updates
the web proxy target to match. The web app uses port 3000.

**Bun, uv or Chromium is reported as missing.** Run the install command again
and approve the download when asked. If you decline, the script prints the
manual command. Open a new PowerShell window after a Bun or uv install so
`PATH` is updated.

**The backend or frontend does not start.** Read the log files in
`logs\launcher\`. The start script prints the last lines of the logs when a
startup check fails. If one process exits early, `start.ps1` stops the other
and removes the state file.

**URL capture fails.** Confirm Chromium is ready with `status.ps1`. URL
capture only accepts public HTTP/HTTPS sites on standard ports. Localhost,
private network addresses and unusual ports are blocked. `ALLOW_PRIVATE_NETWORK`
must stay `false` for normal use.

**Status says stopped but processes remain.** Delete nothing by guesswork.
`stop.ps1` can only stop processes listed in `logs\launcher\state.json`. If
that file was deleted while the app was running, find the processes with
`Get-NetTCPConnection -LocalPort 3000,8000` and stop only those you started.

**PowerShell blocks the script.** Use the commands shown here, which pass
`-ExecutionPolicy Bypass` for that command only. They do not change the
system-wide PowerShell policy.

## How local processing and privacy work

- All analysis runs on your computer. The API listens on `127.0.0.1` only.
- Screenshots and ZIP files you upload stay local. Stored captures and
  reports are kept in the system temporary folder or `INGESTION_STORAGE_DIR`,
  expire after one hour, and are lost when the API restarts.
- URL capture uses Playwright Chromium on your computer to load the public URL
  you enter. Chromium contacts that website and its subresources directly.
- Logs are local files under `logs\launcher\`.
- AI interpretation is off by default (`AI_PROVIDER=none`). If you configure
  an AI provider and key in `.env`, analysis text is sent to that provider.
  Deterministic rules work without any AI service.
- No Degeneric account or cloud service is needed for local use.
