import { describe, expect, it } from "vitest";

import type { DesignIntelligence, DesignRecommendation, ReasoningInfo } from "@/lib/api";
import {
  categoryLabel,
  costLabel,
  PRIORITY_ORDER,
  reasoningLabel,
  recommendationsByDimension,
  sortRecommendations,
} from "@/lib/intelligence";

function recommendation(overrides: Partial<DesignRecommendation>): DesignRecommendation {
  return {
    id: "rec-typography-hierarchy",
    title: "Make the heading levels read as a clear order",
    dimension: "typography",
    finding_ids: ["typography-001"],
    measured_observations: ["Heading levels are close in size — measured."],
    affected_elements: [],
    interpretation: "The steps are small.",
    why_it_matters: "Scanning takes longer.",
    suggested_improvement: "Widen the step.",
    expected_impact: "Headings are easier to tell apart.",
    impact: "medium",
    priority: "medium",
    priority_reason: "Medium impact.",
    effort: "small",
    confidence: 0.8,
    principles: [
      { id: "visual-hierarchy", name: "Visual hierarchy", source: "Gestalt", strength: "moderate" },
    ],
    authored_by: "rules",
    context_note: null,
    ...overrides,
  };
}

describe("intelligence display helpers", () => {
  it("sorts critical recommendations first, then by confidence", () => {
    const sorted = sortRecommendations([
      recommendation({ id: "low", priority: "low" }),
      recommendation({ id: "critical", priority: "critical", confidence: 0.5 }),
      recommendation({ id: "high", priority: "high", confidence: 0.6 }),
      recommendation({ id: "high-2", priority: "high", confidence: 0.9 }),
    ]);
    expect(sorted.map((item) => item.id)).toEqual(["critical", "high-2", "high", "low"]);
    expect(PRIORITY_ORDER.critical).toBeLessThan(PRIORITY_ORDER.low);
  });

  it("groups recommendations by dimension and keeps priority order", () => {
    const intelligence = {
      recommendations: [
        recommendation({ id: "a", dimension: "typography", priority: "low" }),
        recommendation({ id: "b", dimension: "accessibility", priority: "high" }),
        recommendation({ id: "c", dimension: "typography", priority: "medium" }),
      ],
    } as DesignIntelligence;
    const groups = recommendationsByDimension(intelligence);
    expect(groups.map((group) => group.dimension)).toEqual(["accessibility", "typography"]);
    expect(groups[1].recommendations.map((item) => item.id)).toEqual(["c", "a"]);
  });

  it("labels categories and priorities in plain words", () => {
    expect(categoryLabel("ecommerce")).toBe("Online shop");
    expect(categoryLabel("unknown-value")).toBe("unknown-value");
  });

  it("says plainly when the rules wrote the advice", () => {
    const rules: ReasoningInfo = {
      provider: "rules",
      model: null,
      status: "not_configured",
      prompt_version: null,
      calls: 0,
      attempts: 0,
      input_tokens: 0,
      output_tokens: 0,
      estimated_cost_usd: 0,
      latency_ms: 0,
      error: null,
    };
    expect(reasoningLabel(rules)).toContain("no model configured");
    expect(costLabel(rules)).toBe("No model call");
    expect(reasoningLabel({ ...rules, status: "failed" })).toContain("failed");
    expect(reasoningLabel({ ...rules, status: "completed", provider: "mock", model: "m" })).toContain(
      "mock",
    );
  });

  it("formats usage and cost without inventing a price", () => {
    const reasoning: ReasoningInfo = {
      provider: "mock",
      model: "m",
      status: "completed",
      prompt_version: "1.0",
      calls: 1,
      attempts: 1,
      input_tokens: 120,
      output_tokens: 60,
      estimated_cost_usd: 0,
      latency_ms: 7,
      error: null,
    };
    expect(costLabel(reasoning)).toContain("cost not priced");
    expect(costLabel({ ...reasoning, estimated_cost_usd: 0.0012 })).toContain("$0.0012");
  });
});
