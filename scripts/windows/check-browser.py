"""Check the packaged Playwright browser.

Runs with the bundled Python and PLAYWRIGHT_BROWSERS_PATH set to the packaged
browser folder. Prints one JSON object:

    {
      "browsers_path": "...",
      "headless_shell_present": true,
      "default_launch": {"ok": true, "version": "160.0.8195.19"},
      "sandbox_launch": {"ok": true, "version": "160.0.8195.19", "error": null}
    }

`default_launch` is what the renderer does today (Playwright adds --no-sandbox
because chromium_sandbox defaults to False). `sandbox_launch` asks for the
sandbox explicitly. This script reports both; it does not change the renderer.
"""

from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


def launch(chromium: object, **kwargs: object) -> dict[str, object]:
    try:
        browser = chromium.launch(headless=True, **kwargs)  # type: ignore[attr-defined]
    except PlaywrightError as exc:
        return {"ok": False, "version": None, "error": str(exc)[:400]}
    try:
        return {"ok": True, "version": browser.version, "error": None}
    finally:
        browser.close()


def main() -> int:
    browsers_path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    shells = sorted(glob.glob(os.path.join(browsers_path, "chromium_headless_shell-*")))
    shell_pattern = os.path.join(
        browsers_path, "chromium_headless_shell-*", "**", "chrome-headless-shell.exe"
    )
    shell_executables = sorted(glob.glob(shell_pattern, recursive=True))
    full_browsers = sorted(glob.glob(os.path.join(browsers_path, "chromium-[0-9]*")))
    with sync_playwright() as playwright:
        configured = playwright.chromium.executable_path
        default = launch(playwright.chromium)
        sandbox = launch(playwright.chromium, chromium_sandbox=True)
    inside_bundle = bool(browsers_path) and configured.lower().startswith(
        browsers_path.lower()
    )
    json.dump(
        {
            "browsers_path": browsers_path,
            # Playwright names the full browser here. This build ships only the
            # headless shell, so a successful headless launch with no full
            # browser folder proves the shell was used.
            "configured_executable_path": configured,
            "executable_inside_bundle": inside_bundle,
            "full_browser_present": bool(full_browsers),
            "headless_shell_builds": [Path(path).name for path in shells],
            "headless_shell_executables": shell_executables,
            "headless_shell_executable_exists": all(
                os.path.isfile(path) for path in shell_executables
            )
            and bool(shell_executables),
            "default_launch": default,
            "sandbox_launch": sandbox,
        },
        sys.stdout,
        indent=2,
    )
    sys.stdout.write("\n")
    return 0 if default["ok"] and shell_executables else 1


if __name__ == "__main__":
    raise SystemExit(main())
