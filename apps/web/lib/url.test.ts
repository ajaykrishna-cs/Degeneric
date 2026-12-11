import { describe, expect, it } from "vitest";

import { checkUrl, urlErrorMessage } from "./url";

describe("checkUrl", () => {
  it("adds https when the scheme is missing", () => {
    expect(checkUrl("degeneric.dev")).toEqual({ ok: true, url: "https://degeneric.dev/" });
  });

  it("keeps an explicit http address", () => {
    const result = checkUrl("http://example.com/page");
    expect(result).toEqual({ ok: true, url: "http://example.com/page" });
  });

  it("drops the hash fragment", () => {
    const result = checkUrl("https://example.com/#pricing");
    expect(result).toEqual({ ok: true, url: "https://example.com/" });
  });

  it.each([
    ["", "empty"],
    ["not a url", "invalid"],
    ["ftp://example.com", "scheme"],
    ["https://localhost:3000", "private_host"],
    ["http://127.0.0.1", "private_host"],
  ])("rejects %j", (input, reason) => {
    expect(checkUrl(input)).toEqual({ ok: false, reason });
  });

  it("gives a readable message for every reason", () => {
    for (const reason of ["empty", "invalid", "scheme", "private_host"]) {
      expect(urlErrorMessage(reason).length).toBeGreaterThan(0);
    }
  });
});
