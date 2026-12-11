/**
 * URL checks for the analysis form.
 *
 * This is a client-side convenience only. The API repeats every check and
 * adds network-level safety (private ranges, redirects) in Phase 2.
 */

export type UrlCheck =
  | { ok: true; url: string }
  | { ok: false; reason: "empty" | "invalid" | "scheme" | "private_host" };

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "0.0.0.0"]);

/** Normalise a typed address to an absolute https/http URL, or reject it. */
export function checkUrl(input: string): UrlCheck {
  const value = input.trim();
  if (value.length === 0) return { ok: false, reason: "empty" };

  let parsed: URL;
  try {
    parsed = new URL(value.includes("://") ? value : `https://${value}`);
  } catch {
    return { ok: false, reason: "invalid" };
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return { ok: false, reason: "scheme" };
  }
  if (LOOPBACK_HOSTS.has(parsed.hostname)) {
    return { ok: false, reason: "private_host" };
  }
  if (!parsed.hostname.includes(".")) {
    return { ok: false, reason: "invalid" };
  }

  parsed.hash = "";
  return { ok: true, url: parsed.toString() };
}

/** Short, human-readable reason for a rejected URL. */
export function urlErrorMessage(reason: string): string {
  switch (reason) {
    case "empty":
      return "Enter a website address.";
    case "scheme":
      return "Only http and https addresses are supported.";
    case "private_host":
      return "Local addresses are not analysed.";
    default:
      return "That does not look like a website address.";
  }
}
