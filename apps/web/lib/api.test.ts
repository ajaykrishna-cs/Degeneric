import { describe, expect, it } from "vitest";

import { API_BASE_URL, artifactUrl, errorMessage } from "./api";
import { px, timestamp } from "./format";

describe("artifactUrl", () => {
  it("joins an API path with the API base", () => {
    expect(artifactUrl("/api/v1/ingestions/abc/artifacts/desktop.png")).toBe(
      `${API_BASE_URL}/api/v1/ingestions/abc/artifacts/desktop.png`,
    );
  });

  it("keeps absolute URLs and empty values", () => {
    expect(artifactUrl("https://cdn.example.com/a.png")).toBe("https://cdn.example.com/a.png");
    expect(artifactUrl(null)).toBeNull();
  });
});

describe("errorMessage", () => {
  it("maps every documented code to a sentence", () => {
    for (const code of [
      "TARGET_BLOCKED",
      "UNSUPPORTED_INPUT",
      "TARGET_UNREACHABLE",
      "TARGET_TIMEOUT",
      "RENDER_FAILED",
      "VALIDATION_FAILED",
      "NOT_FOUND",
      "API_ROUTE_NOT_FOUND",
      "INGESTION_NOT_READY",
      "INGESTION_FAILED",
      "NETWORK_ERROR",
    ]) {
      expect(errorMessage(code).length).toBeGreaterThan(10);
    }
  });

  it("uses the server message for unknown codes", () => {
    expect(errorMessage("SOMETHING_NEW", "Server says no.")).toBe("Server says no.");
  });

  it("does not report every missing job as expired", () => {
    expect(errorMessage("NOT_FOUND")).toContain("API server");
    expect(errorMessage("NOT_FOUND")).not.toContain("expired");
  });

  it("explains when the configured API does not expose a submit route", () => {
    expect(errorMessage("API_ROUTE_NOT_FOUND")).toContain("current analysis routes");
    expect(errorMessage("API_ROUTE_NOT_FOUND")).toContain("project folder");
  });
});

describe("format helpers", () => {
  it("rounds pixel values", () => {
    expect(px(16.456)).toBe("16.5px");
    expect(px(null)).toBe("—");
  });

  it("handles bad timestamps", () => {
    expect(timestamp("not a date")).toBe("—");
    expect(timestamp(null)).toBe("—");
  });
});
