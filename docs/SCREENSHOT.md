# Screenshot Analysis (Phase 5)

Status: Phase 5 complete. Screenshots are analysed from image pixels only. The
URL path from Phases 1-4 is unchanged and still runs its own pipeline.

## 1. What this adds

```text
POST /api/v1/screenshots              multipart upload, returns 202
GET  /api/v1/screenshots/{id}          progress and status
GET  /api/v1/screenshots/{id}/report   findings and recommendations
GET  /api/v1/screenshots/{id}/image    the stored PNG
```

The report reuses the Phase 3 and Phase 4 contracts. A screenshot finding has
`analysis_method: "screenshot"`, and `DesignAnalysis.input_type` is
`"screenshot"` instead of `"url"`. Nothing else about a finding changed.

The URL endpoints are untouched. There is no new queue, database or process:
the job runs in a small thread pool inside the API, and its files expire with
the job (one hour by default).

Error codes:

| Code | Status | Meaning |
| --- | --- | --- |
| `UNSUPPORTED_IMAGE` | 400 | Not an image, or not PNG, JPEG or WebP |
| `IMAGE_INVALID` | 422 | Could not be decoded, or smaller than 80x80 |
| `IMAGE_TOO_LARGE` | 413 | Over the byte, width, height or pixel limit |
| `SCREENSHOT_NOT_READY` | 409 | The report was requested too early |
| `SCREENSHOT_UNAVAILABLE` | 409 | The job failed, so no report exists |
| `NOT_FOUND` | 404 | Unknown or expired job |

## 2. Input rules

| Limit | Value | Setting |
| --- | --- | --- |
| File size | 5 MB | `SCREENSHOT_MAX_MB` |
| Width | 2560 px | `SCREENSHOT_MAX_WIDTH` |
| Height | 6000 px | `SCREENSHOT_MAX_HEIGHT` |
| Total pixels | 10,000,000 | `SCREENSHOT_MAX_PIXELS` |
| Minimum side | 80 px | fixed |
| Formats | PNG, JPEG, WebP | fixed |

The browser checks the type and size before upload. The server repeats every
check with Pillow, because the browser can be wrong or bypassed.

Security rules:

- The file is decoded by Pillow, verified, rotated by EXIF orientation and
  converted to RGB. A file whose bytes are not a valid image is refused.
- The stored file is the **re-encoded PNG**, never the uploaded bytes. No
  payload from the upload reaches storage or a later step.
- The declared MIME type is only used for a first check. The stored media type
  is the format Pillow detected.
- Measurement runs on a copy whose longest side is at most 900 px, so a large
  upload stays cheap. The stored image keeps its full size.
- The display filename is cleaned and is never used as a path.

## 3. Pipeline

```text
apps/api/src/degeneric_api/screenshot/
├── image.py         decode, verify, limit, re-encode, downscale
├── pixels.py        WCAG luminance and contrast, CIE Lab distance, palettes
├── regions.py       content blocks, text lines, image regions
├── ocr.py           optional Tesseract reader (not a dependency)
├── modules.py       one module per design dimension
├── orchestrator.py  runs the modules and builds the shared contract
└── service.py       upload validation, job state, storage, worker
```

Everything is measured once in `ShotContext`: the background colour, the
content blocks, the palette, the text regions and, when available, the OCR
words.

Block detection works by projection:

1. A pixel is content ("ink") when one channel differs from the page
   background by more than 28. The background is the colour with the largest
   share of pixels.
2. Rows with enough ink form bands. Column runs inside a band form blocks.
   Small row gaps (up to ~12 px at 900 px high) are bridged so the lines of a
   paragraph stay in one block; the line structure is measured again inside it.
3. Each block reports geometry only: position, size, ink share.

## 4. What each dimension measures

| Dimension | Measured from pixels | Finding |
| --- | --- | --- |
| Visual identity | Nothing | Unavailable: brand, logo, originality and personality need the source |
| Typography | Text line groups and glyph heights | `Many distinct text sizes` at 7 or more height groups (merged within 12%). `Text lines are tightly set` when the median gap is under 12% of the glyph height |
| Layout | Block positions, left edges, ink weight per half | `Content blocks are not aligned to a common left edge` at 4 or more edges. `One side of the image carries most of the visual weight` when one half holds under 25% of the other's ink |
| Colour | Palette from median-cut quantisation, merged in CIE Lab within a distance of 6 | `Large colour palette` at 9 or more colours, each covering at least 0.4% of the image |
| Components | Repeated blocks that share a row and a height | `Similar components have inconsistent widths` when a set of 3 or more differs by more than 6%. `Spacing between repeated components is uneven` when the gaps spread by more than 60% |
| Imagery | 48 px tiles with many distinct colours and little flat area | No finding. Count and area share are reported, because image content and quality cannot be judged from pixels |
| Content | Text region count and the share of the image that is text | No finding. Word count is added only when OCR is installed |
| Responsiveness | Margins between content and the image edge | `Content reaches the edge of the viewport` when 3 or more blocks end within 2 px of the edge |
| Accessibility | Estimated contrast for each text region | `Text contrast is below the WCAG AA threshold` at 4.5:1 for normal text and 3:1 for text that is at least 1.8 times the median glyph height |

Contrast estimates use the most common colour inside a text region as the
background and the colour furthest from it as the text. On a gradient or a
photo this is an estimate, not a computed style, and the finding says so.

Typography findings report **image pixels**. A screenshot taken at 2x device
pixel ratio shows glyph heights twice as large, so no finding claims a CSS
size. Size-group counts and ratios are device-independent.

## 5. Recommendations

The Phase 4 layer runs unchanged on the screenshot findings, with two limits:

- The page context is `other` with zero confidence, because an image has no
  URL, metadata or visible text to classify. Category-specific advice is
  withheld.
- No model is called. `reasoning.status` is `unavailable`, and the reason is
  stored with it. Model reasoning needs page text and structure.

Every screenshot finding maps to an existing playbook theme, so the advice
cites the same documented principles as the URL path.

## 6. Frontend

The form has two tabs: **Analyse URL** and **Analyse screenshot**. The image tab
accepts drag and drop or a file choice, shows a preview, the file size, and
Clear or Replace. The report shows the image first, states what was measured
and what an image cannot show, then reuses the Phase 3 and Phase 4 panels.

## 7. Limitations

- One image, one viewport, one moment. Behaviour and other screens are unknown.
- No DOM, so no alt text, ARIA, keyboard order, focus visibility, link
  behaviour, container widths or breakpoints.
- No OCR unless Tesseract and `pytesseract` are installed. Lines are measured
  without reading the words.
- A photographic hero becomes the background estimate, which can shift the
  palette and contrast values.
- Decorative panels count as content blocks.
- A screenshot that is cropped at the edge looks like content at the edge.
- No image quality, relevance or art-direction judgement.
- No design score.

## 8. Tests

`apps/api/tests/test_screenshot.py` builds synthetic images with known
geometry and colour:

- decoding: empty, corrupt, truncated, GIF, oversized bytes, oversized
  dimensions, oversized pixel count and a too-small image;
- modules: size groups, merged palette, WCAG contrast, repeated component
  widths, left-edge alignment;
- edge cases: a blank image and a single-colour image;
- contract: nine dimensions, unique ids, evidence on every finding;
- service and API: upload, poll, report, image download, error codes;
- recommendations: rule authorship, context `other`, and finding ids that
  exist in the analysis.

`apps/web/lib/screenshot.test.ts` covers the client-side file checks.

## 9. Adding a module

1. Add a function `analyse_x(context: ShotContext) -> DimensionReport` in
   `modules.py`, using `finding(...)` so the evidence and method are set.
2. Register it in `MODULES`.
3. Add a synthetic fixture that proves both the finding and the clean case.
4. Add the finding title to `THEME_BY_TITLE` and, if the advice is new, a
   playbook entry in `knowledge.py`.
5. Update this document.
