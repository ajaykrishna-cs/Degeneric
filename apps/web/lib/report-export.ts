import type {
  ActionPlan,
  DesignAnalysis,
  DesignIntelligence,
  IngestionResult,
} from "@/lib/api";

/** Export the evidence, the interpretation and the action plan together. */
export function serializeReportExport(
  result: IngestionResult,
  analysis: DesignAnalysis | null,
  intelligence: DesignIntelligence | null,
  actionPlan: ActionPlan | null = null,
): string {
  return JSON.stringify({ ...result, analysis, intelligence, action_plan: actionPlan }, null, 2);
}
