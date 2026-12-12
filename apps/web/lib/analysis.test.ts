import { describe, expect, it } from "vitest";

import type { AnalysisFinding, DesignAnalysis, DimensionReport } from "@/lib/api";
import {
  confidencePercent,
  dimensionLabel,
  formatObservedValue,
  sortFindings,
} from "@/lib/analysis";

function finding(overrides: Partial<AnalysisFinding>): AnalysisFinding {
  return {
    id: "typography-001",
    dimension: "typography",
    title: "Body text is small",
    description: "Body text is 13px.",
    severity: "medium",
    confidence: 0.9,
    analysis_method: "deterministic",
    evidence: { observed: { body_text_px: 13 }, elements: ["p"], viewports: ["desktop"] },
    limitations: null,
    ...overrides,
  };
}

describe("dimensionLabel", () => {
  it("maps every dimension to a readable name", () => {
    expect(dimensionLabel("visual_identity")).toBe("Visual identity");
    expect(dimensionLabel("content")).toBe("Content presentation");
    expect(dimensionLabel("accessibility")).toBe("Accessibility");
  });

  it("falls back to the raw value for an unknown dimension", () => {
    expect(dimensionLabel("unexpected")).toBe("unexpected");
  });
});

describe("sortFindings", () => {
  it("puts high severity first, then higher confidence", () => {
    const sorted = sortFindings([
      finding({ id: "a", severity: "low", confidence: 0.9 }),
      finding({ id: "b", severity: "high", confidence: 0.6 }),
      finding({ id: "c", severity: "high", confidence: 0.8 }),
    ]);
    expect(sorted.map((item) => item.id)).toEqual(["c", "b", "a"]);
  });

  it("does not change the input array", () => {
    const input = [finding({ id: "a", severity: "low" }), finding({ id: "b", severity: "high" })];
    sortFindings(input);
    expect(input.map((item) => item.id)).toEqual(["a", "b"]);
  });
});

describe("confidencePercent", () => {
  it("rounds to whole percent and clamps", () => {
    expect(confidencePercent(0.91)).toBe("91%");
    expect(confidencePercent(1.4)).toBe("100%");
    expect(confidencePercent(-0.2)).toBe("0%");
  });
});

describe("formatObservedValue", () => {
  it("formats scalars, lists and objects", () => {
    expect(formatObservedValue(13)).toEqual(["13"]);
    expect(formatObservedValue("inter")).toEqual(["inter"]);
    expect(formatObservedValue([32, 30])).toEqual(["32", "30"]);
    expect(formatObservedValue([{ level: 1 }])).toEqual(['{"level":1}']);
    expect(formatObservedValue({ a: 1 })).toEqual(['{"a":1}']);
  });

  it("marks empty values instead of inventing evidence", () => {
    expect(formatObservedValue(null)).toEqual(["—"]);
    expect(formatObservedValue([])).toEqual(["none"]);
  });
});

describe("analysis shape", () => {
  it("keeps findings attached to their dimension", () => {
    const report: DimensionReport = {
      dimension: "typography",
      status: "complete",
      findings: [finding({})],
      checked: ["Body text size"],
      unavailable: [],
    };
    const analysis = {
      id: "job",
      status: "completed",
      input_type: "url",
      dimensions: [report],
      findings: report.findings,
      summary: { total: 1, by_severity: { high: 0, medium: 1, low: 0 }, by_dimension: {} },
      data_quality: { viewports: ["desktop"], missing: [], notes: [] },
      engine: { name: "degeneric-analysis", version: "0.3.0", prompt_versions: {} },
      generated_at: "2026-01-01T00:00:00Z",
    } satisfies DesignAnalysis;
    expect(analysis.dimensions[0].findings[0].evidence.observed).toEqual({ body_text_px: 13 });
  });
});
