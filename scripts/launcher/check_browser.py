"""Report whether the Playwright Chromium browser can launch locally.

Runs with the project virtual environment Python and prints one JSON object:

    {
      "ok": true,
      "version": "160.0.8195.19",
      "executable_path": "...",
      "error": null
    }

The launcher uses this to check the browser installation before starting the
application and during status checks. It only launches a temporary headless
browser and closes it again.
"""

from __future__ import annotations

import json
import sys

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


def main() -> int:
    result: dict[str, object] = {
        "ok": False,
        "version": None,
        "executable_path": None,
        "error": None,
    }
    try:
        with sync_playwright() as playwright:
            result["executable_path"] = playwright.chromium.executable_path
            try:
                browser = playwright.chromium.launch(headless=True)
            except PlaywrightError as exc:
                result["error"] = str(exc)[:500]
            else:
                try:
                    result["version"] = browser.version
                    result["ok"] = True
                finally:
                    browser.close()
    except Exception as exc:  # noqa: BLE001 - report any launch failure as JSON
        result["error"] = str(exc)[:500]

    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
