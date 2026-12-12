/**
 * Client-side checks for screenshot uploads.
 *
 * These checks only save a round trip. The server repeats every check with
 * Pillow, because the browser can be wrong or bypassed.
 */

export const ACCEPTED_TYPES = ["image/png", "image/jpeg", "image/webp"] as const;
export const ACCEPTED_EXTENSIONS = [".png", ".jpg", ".jpeg", ".webp"] as const;
export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
export const MAX_WIDTH = 2560;
export const MAX_HEIGHT = 6000;

export type ScreenshotReason = "type" | "size" | "empty";

export type ScreenshotCheck =
  | { ok: true }
  | { ok: false; reason: ScreenshotReason };

/** Check the type and size the browser reports for a chosen file. */
export function checkScreenshotFile(file: { name: string; type: string; size: number }): ScreenshotCheck {
  if (file.size === 0) return { ok: false, reason: "empty" };
  if (file.size > MAX_UPLOAD_BYTES) return { ok: false, reason: "size" };
  const type = file.type.toLowerCase();
  if (type.length > 0) {
    return ACCEPTED_TYPES.includes(type as (typeof ACCEPTED_TYPES)[number])
      ? { ok: true }
      : { ok: false, reason: "type" };
  }
  // Some browsers report an empty type. Fall back to the file extension.
  const name = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension))
    ? { ok: true }
    : { ok: false, reason: "type" };
}

/** A short message for a rejected file. */
export function screenshotErrorMessage(reason: ScreenshotReason): string {
  switch (reason) {
    case "type":
      return "Use a PNG, JPEG or WebP image.";
    case "size":
      return "That image is over 5 MB. Use a smaller file or a lower resolution.";
    case "empty":
      return "That file is empty. Choose another image.";
  }
}

/** Human-readable file size, e.g. "820 KB". */
export function fileSizeLabel(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
