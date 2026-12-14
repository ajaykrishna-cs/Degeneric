import { describe, expect, it } from "vitest";

import type { ActionPlan, ActionTask } from "@/lib/api";
import {
  ACTION_PRIORITY_LABELS,
  findingAnchorId,
  planToMarkdown,
  startHereTasks,
  taskAnchorId,
  taskNumber,
  taskToMarkdown,
} from "@/lib/action-plan";

function task(overrides: Partial<ActionTask> = {}): ActionTask {
  return {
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
        observed: { ratio: 3.1, required: 4.5 },
        elements: [".muted"],
        viewports: ["desktop"],
        analysis_method: "heuristic",
        page_url: "https://example.com/",
      },
    ],
    recommendation_ids: ["rec-accessibility-contrast"],
    affected_pages: ["https://example.com/"],
    implementation_steps: ["Darken the measured text colour.", "Measure the new pair again."],
    expected_outcome: "Text meets the normal-text contrast rule.",
    acceptance_criteria: ["The pair reaches at least 4.5:1.", "Re-analysis no longer reports it."],
    dependencies: [],
    limitations: ["Text over images is not measured."],
    verification: "reanalysis",
    ...overrides,
  };
}

function plan(overrides: Partial<ActionPlan> = {}): ActionPlan {
  const first = task();
  const second = task({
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
    dependencies: [first.id],
    limitations: [],
    verification: "manual",
  });
  return {
    id: "analysis-1",
    status: "completed",
    input_type: "url",
    tasks: [first, second],
    summary: {
      total: 2,
      by_priority: { high: 1, medium: 0, low: 1 },
      by_effort: { small: 1, medium: 1, large: 0 },
      start_here: [first.id, second.id],
      recommended_order: [first.id, second.id],
    },
    limitations: ["The plan adds no measurement.", "A task can be unverified."],
    engine: { name: "degeneric-action-plan", version: "0.9.0", prompt_versions: {} },
    generated_at: "2026-12-13T00:00:00Z",
    ...overrides,
  };
}

describe("action plan helpers", () => {
  it("orders start-here tasks and numbers them by the recommended order", () => {
    const current = plan();
    expect(startHereTasks(current).map((item) => item.id)).toEqual([
      "task-accessibility-contrast",
      "task-layout-spacing",
    ]);
    expect(taskNumber(current, "task-layout-spacing")).toBe(2);
    expect(taskNumber(current, "missing-task")).toBe(0);
  });

  it("maps finding and task ids to stable anchors", () => {
    expect(findingAnchorId("accessibility-001")).toBe("finding-accessibility-001");
    expect(taskAnchorId("task-accessibility-contrast")).toBe(
      "action-task-accessibility-contrast",
    );
  });

  it("renders one task as useful Markdown", () => {
    const markdown = taskToMarkdown(task(), 1);

    expect(markdown).toContain("### 1. Raise text contrast to the WCAG AA level");
    expect(markdown).toContain("**Priority:** High");
    expect(markdown).toContain("**Effort:** Small");
    expect(markdown).toContain("**Evidence**");
    expect(markdown).toContain("accessibility-001");
    expect(markdown).toContain("**Implementation steps**");
    expect(markdown).toContain("**Acceptance criteria**");
    expect(markdown).toContain("- [ ]");
  });

  it("renders the full plan with a summary, start-here list and limitations", () => {
    const markdown = planToMarkdown(plan());

    expect(markdown.startsWith("# Degeneric action plan")).toBe(true);
    expect(markdown).toContain("**Input:** Website URL");
    expect(markdown).toContain("**Tasks:** 2 · High 1 · Medium 0 · Low 1");
    expect(markdown).toContain("## Start here");
    expect(markdown).toContain("## Full plan");
    expect(markdown).toContain("**Do after:** task-accessibility-contrast");
    expect(markdown).toContain("## Plan limitations");
  });

  it("renders a valid empty plan without inventing work", () => {
    const empty = plan({
      tasks: [],
      summary: {
        total: 0,
        by_priority: { high: 0, medium: 0, low: 0 },
        by_effort: { small: 0, medium: 0, large: 0 },
        start_here: [],
        recommended_order: [],
      },
    });

    const markdown = planToMarkdown(empty);
    expect(markdown).toContain("## No actionable tasks");
    expect(markdown).toContain("This is not a statement that the design is complete");
    expect(markdown).not.toContain("## Full plan");
    expect(ACTION_PRIORITY_LABELS.high).toBe("High");
  });
});
