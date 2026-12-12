import { describe, expect, it } from "vitest";

import {
  checkScreenshotFile,
  fileSizeLabel,
  MAX_UPLOAD_BYTES,
  screenshotErrorMessage,
} from "@/lib/screenshot";

describe("checkScreenshotFile", () => {
  it("accepts a PNG", () => {
    expect(checkScreenshotFile({ name: "page.png", type: "image/png", size: 1200 })).toEqual({
      ok: true,
    });
  });

  it("accepts a JPEG and a WebP", () => {
    expect(checkScreenshotFile({ name: "page.jpg", type: "image/jpeg", size: 900 }).ok).toBe(true);
    expect(checkScreenshotFile({ name: "page.webp", type: "image/webp", size: 900 }).ok).toBe(true);
  });

  it("rejects another type", () => {
    expect(checkScreenshotFile({ name: "notes.txt", type: "text/plain", size: 20 })).toEqual({
      ok: false,
      reason: "type",
    });
  });

  it("falls back to the extension when the browser sends no type", () => {
    expect(checkScreenshotFile({ name: "shot.PNG", type: "", size: 500 }).ok).toBe(true);
    expect(checkScreenshotFile({ name: "shot.pdf", type: "", size: 500 }).ok).toBe(false);
  });

  it("rejects an empty or oversized file", () => {
    expect(checkScreenshotFile({ name: "a.png", type: "image/png", size: 0 })).toEqual({
      ok: false,
      reason: "empty",
    });
    expect(
      checkScreenshotFile({ name: "a.png", type: "image/png", size: MAX_UPLOAD_BYTES + 1 }),
    ).toEqual({ ok: false, reason: "size" });
  });
});

describe("messages", () => {
  it("explains every rejection", () => {
    expect(screenshotErrorMessage("type")).toContain("PNG");
    expect(screenshotErrorMessage("size")).toContain("5 MB");
    expect(screenshotErrorMessage("empty")).toContain("empty");
  });

  it("formats sizes", () => {
    expect(fileSizeLabel(500)).toBe("500 B");
    expect(fileSizeLabel(2048)).toBe("2 KB");
    expect(fileSizeLabel(3 * 1024 * 1024)).toBe("3.0 MB");
  });
});
