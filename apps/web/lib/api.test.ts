import { afterEach, describe, expect, it, vi } from "vitest";

import {
  API_BASE_URL,
  ApiError,
  artifactUrl,
  errorMessage,
  startIngestion,
  startScreenshot,
} from "./api";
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
      "TOO_MANY_REQUESTS",
      "REQUEST_TOO_LARGE",
      "NETWORK_ERROR",
      "API_UNAVAILABLE",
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

describe("server failures", () => {
  afterEach(() => vi.unstubAllGlobals());

  const proxyFailure = () => new Response("Internal Server Error", { status: 500 });

  it("reports an unavailable API for a plain URL submit failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => proxyFailure()));

    const caught = await startIngestion("https://example.com").catch(
      (error: unknown) => error,
    );

    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({ code: "API_UNAVAILABLE", status: 500 });
    expect((caught as Error).message).toBe(
      "The analysis server is unavailable. Start or restart the API and try again.",
    );
  });

  it("reports an unavailable API for a plain screenshot submit failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => proxyFailure()));
    const file = new File(["image"], "page.png", { type: "image/png" });

    const caught = await startScreenshot(file).catch((error: unknown) => error);

    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({ code: "API_UNAVAILABLE", status: 500 });
    expect((caught as Error).message).toContain("Start or restart the API");
  });

  it("keeps a structured API error instead of masking it as unavailable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              error: { code: "INGESTION_FAILED", message: "The capture failed." },
            }),
            { status: 500, headers: { "Content-Type": "application/json" } },
          ),
      ),
    );

    const caught = await startIngestion("https://example.com").catch(
      (error: unknown) => error,
    );

    expect(caught).toMatchObject({
      code: "INGESTION_FAILED",
      status: 500,
      message: "The capture failed.",
    });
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
