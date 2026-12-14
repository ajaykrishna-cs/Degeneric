import { describe, expect, it } from "vitest";

import type { ActionPlan, DesignAnalysis, DesignIntelligence, IngestionResult } from "@/lib/api";
import { serializeReportExport } from "@/lib/report-export";

describe("serializeReportExport", () => {
  it("includes capture evidence, findings, recommendations and the action plan", () => {
    const result = { id: "job-1", status: "completed" } as IngestionResult;
    const analysis = { id: "analysis-1", findings: [{ id: "finding-1" }] } as DesignAnalysis;
    const intelligence = {
      id: "intelligence-1",
      recommendations: [{ id: "recommendation-1", suggested_improvement: "Use a consistent type scale." }],
    } as DesignIntelligence;
    const actionPlan = {
      id: "plan-1",
      tasks: [{ id: "task-1", title: "Fix the type scale" }],
    } as ActionPlan;

    const exported = JSON.parse(
      serializeReportExport(result, analysis, intelligence, actionPlan),
    );

    expect(exported.id).toBe("job-1");
    expect(exported.analysis.findings[0].id).toBe("finding-1");
    expect(exported.intelligence.recommendations[0].suggested_improvement).toBe(
      "Use a consistent type scale.",
    );
    expect(exported.action_plan.tasks[0].title).toBe("Fix the type scale");
  });
});
