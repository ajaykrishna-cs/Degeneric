import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { DesignAnalysisPanel } from "@/components/design-analysis";
import type { DesignAnalysis } from "@/lib/api";

const dimensions = [
  "visual_identity",
  "typography",
  "layout",
  "colour",
  "components",
  "imagery",
  "content",
  "responsiveness",
  "accessibility",
] as const;

const zeroFindingsReport: DesignAnalysis = {
  id: "fixture-zero-findings",
  status: "completed",
  input_type: "screenshot",
  dimensions: dimensions.map((dimension) => ({
    dimension,
    status: "complete",
    findings: [],
    checked: ["fixture measurement"],
    unavailable: [],
  })),
  findings: [],
  summary: { total: 0, by_severity: { high: 0, medium: 0, low: 0 }, by_dimension: {} },
  data_quality: { viewports: ["screenshot"], missing: [], notes: [] },
  engine: { name: "fixture", version: "1", prompt_versions: {} },
  generated_at: "2026-01-01T00:00:00Z",
};

describe("DesignAnalysisPanel", () => {
  it("renders a valid zero-findings report as a completed analysis", () => {
    const html = renderToStaticMarkup(
      createElement(DesignAnalysisPanel, { analysis: zeroFindingsReport }),
    );

    expect(html).toContain("Design analysis");
    expect(html).toContain("Engine 1 · 0 findings");
    expect(html).toContain("No findings");
    expect(html).toContain("No measured problem was found");
    expect(html).not.toContain("analysis is not available");
  });
});
