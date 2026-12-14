import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ActionPlanPanel } from "@/components/action-plan";
import type { ActionPlan } from "@/lib/api";

function fixture(): ActionPlan {
  return {
    id: "analysis-1",
    status: "completed",
    input_type: "url",
    tasks: [
      {
        id: "task-accessibility-contrast",
        title: "Raise text contrast to the WCAG AA level",
        dimension: "accessibility",
        priority: "high",
        effort: "small",
        priority_reason: "High impact, measured severity high.",
        why_it_matters: "Low contrast makes text unreadable for people with low vision.",
        evidence: [
          {
            finding_id: "accessibility-001",
            dimension: "accessibility",
            title: "Text contrast is below the WCAG AA threshold",
            observed: { ratio: 3.1 },
            elements: [".muted"],
            viewports: ["desktop"],
            analysis_method: "heuristic",
            page_url: "https://example.com/",
          },
        ],
        recommendation_ids: ["rec-accessibility-contrast"],
        affected_pages: ["https://example.com/"],
        implementation_steps: ["Darken the measured text colour."],
        expected_outcome: "Text meets the normal-text contrast rule.",
        acceptance_criteria: ["The pair reaches at least 4.5:1."],
        dependencies: [],
        limitations: ["Text over images is not measured."],
        verification: "reanalysis",
      },
      {
        id: "task-layout-spacing",
        title: "Consolidate spacing into one scale",
        dimension: "layout",
        priority: "low",
        effort: "medium",
        priority_reason: "Measured severity low.",
        why_it_matters: "Uneven gaps make related blocks look unrelated.",
        evidence: [
          {
            finding_id: "layout-001",
            dimension: "layout",
            title: "Spacing is not consolidated",
            observed: { values: 13 },
            elements: ["section"],
            viewports: ["desktop"],
            analysis_method: "deterministic",
            page_url: null,
          },
        ],
        recommendation_ids: ["rec-layout-spacing"],
        affected_pages: [],
        implementation_steps: ["Choose a small spacing scale."],
        expected_outcome: "Sections read as deliberate groups.",
        acceptance_criteria: ["Repeated spacing uses one scale."],
        dependencies: ["task-accessibility-contrast"],
        limitations: [],
        verification: "manual",
      },
    ],
    summary: {
      total: 2,
      by_priority: { high: 1, medium: 0, low: 1 },
      by_effort: { small: 1, medium: 1, large: 0 },
      start_here: ["task-accessibility-contrast", "task-layout-spacing"],
      recommended_order: ["task-accessibility-contrast", "task-layout-spacing"],
    },
    limitations: ["The plan adds no measurement."],
    engine: { name: "degeneric-action-plan", version: "0.9.0", prompt_versions: {} },
    generated_at: "2026-12-13T00:00:00Z",
  };
}

describe("ActionPlanPanel", () => {
  it("renders the summary, start-here tasks and expandable full plan", () => {
    const html = renderToStaticMarkup(createElement(ActionPlanPanel, { plan: fixture() }));

    expect(html).toContain("Action plan");
    expect(html).toContain("Engine 0.9.0 · 2 tasks");
    expect(html).toContain("Recommended order");
    expect(html).toContain("Start here");
    expect(html).toContain("Full implementation plan");
    expect(html).toContain("Raise text contrast to the WCAG AA level");
    expect(html).toContain("Implementation steps");
    expect(html).toContain("Acceptance criteria");
    expect(html).toContain("Do after");
    expect(html).toContain("Copy task");
    expect(html).toContain("Copy plan as Markdown");
    expect(html).toContain("Download plan JSON");
    expect(html).toContain("<details");
  });

  it("shows the priority distribution and a responsive summary layout", () => {
    const html = renderToStaticMarkup(createElement(ActionPlanPanel, { plan: fixture() }));

    expect(html).toContain("High");
    expect(html).toContain("Medium");
    expect(html).toContain("Low");
    expect(html).toContain("1");
    expect(html).toContain("md:grid-cols-3");
  });

  it("links each evidence item back to the measured finding", () => {
    const html = renderToStaticMarkup(createElement(ActionPlanPanel, { plan: fixture() }));

    expect(html).toContain('href="#finding-accessibility-001"');
    expect(html).toContain('href="#finding-layout-001"');
    expect(html).toContain('id="action-task-accessibility-contrast"');
  });

  it("renders a valid empty plan as a result, not a missing check", () => {
    const empty = fixture();
    empty.tasks = [];
    empty.summary = {
      total: 0,
      by_priority: { high: 0, medium: 0, low: 0 },
      by_effort: { small: 0, medium: 0, large: 0 },
      start_here: [],
      recommended_order: [],
    };

    const html = renderToStaticMarkup(createElement(ActionPlanPanel, { plan: empty }));

    expect(html).toContain("No measured finding produced an actionable task");
    expect(html).toContain("does not mean the design is complete");
    expect(html).not.toContain("Full implementation plan");
  });

  it("states when the plan is unavailable", () => {
    const html = renderToStaticMarkup(createElement(ActionPlanPanel, { plan: null }));

    expect(html).toContain("The action plan is not available");
    expect(html).toContain("findings and the recommendations above are unaffected");
  });
});
