/** Display helpers for the design intelligence report. */

import type {
  DesignAnalysis,
  DesignIntelligence,
  DesignRecommendation,
  ImpactLevel,
  ImplementationEffort,
  RecommendationPriority,
  ReasoningInfo,
  WebsiteCategory,
} from "@/lib/api";
import { dimensionLabel } from "@/lib/analysis";

export const CATEGORY_LABELS: Record<WebsiteCategory, string> = {
  saas: "SaaS product",
  portfolio: "Portfolio",
  ecommerce: "Online shop",
  editorial: "Editorial publication",
  corporate: "Corporate site",
  creative_studio: "Creative studio",
  blog: "Blog",
  documentation: "Documentation",
  landing_page: "Landing page",
  other: "Unclear page type",
};

export const PRIORITY_LABELS: Record<RecommendationPriority, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export const PRIORITY_ORDER: Record<RecommendationPriority, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
};

export const EFFORT_LABELS: Record<ImplementationEffort, string> = {
  small: "Small effort",
  medium: "Medium effort",
  large: "Large effort",
};

export const IMPACT_LABELS: Record<ImpactLevel, string> = {
  high: "High impact",
  medium: "Medium impact",
  low: "Low impact",
};

export function categoryLabel(category: WebsiteCategory | string): string {
  return CATEGORY_LABELS[category as WebsiteCategory] ?? String(category);
}

export function priorityLabel(priority: RecommendationPriority | string): string {
  return PRIORITY_LABELS[priority as RecommendationPriority] ?? String(priority);
}

/** Critical first, then the most confident recommendation. */
export function sortRecommendations(
  recommendations: DesignRecommendation[],
): DesignRecommendation[] {
  return [...recommendations].sort(
    (first, second) =>
      (PRIORITY_ORDER[first.priority] ?? 4) - (PRIORITY_ORDER[second.priority] ?? 4) ||
      second.confidence - first.confidence,
  );
}

/** Recommendations grouped by dimension, in the order the report receives. */
export function recommendationsByDimension(
  intelligence: DesignIntelligence,
): { dimension: DesignRecommendation["dimension"]; recommendations: DesignRecommendation[] }[] {
  const groups: {
    dimension: DesignRecommendation["dimension"];
    recommendations: DesignRecommendation[];
  }[] = [];
  for (const recommendation of sortRecommendations(intelligence.recommendations)) {
    const group = groups.find((item) => item.dimension === recommendation.dimension);
    if (group) {
      group.recommendations.push(recommendation);
    } else {
      groups.push({ dimension: recommendation.dimension, recommendations: [recommendation] });
    }
  }
  return groups;
}

/** Look up the Phase 3 findings a recommendation cites. */
export function relatedFindings(analysis: DesignAnalysis | null, recommendation: DesignRecommendation) {
  if (!analysis) return [];
  const byId = new Map(analysis.findings.map((finding) => [finding.id, finding]));
  return recommendation.finding_ids
    .map((id) => byId.get(id))
    .filter((finding) => finding !== undefined);
}

/** Say plainly where the interpretations came from. */
export function reasoningLabel(reasoning: ReasoningInfo): string {
  switch (reasoning.status) {
    case "completed":
      return `Model reasoning · ${reasoning.provider}${reasoning.model ? ` · ${reasoning.model}` : ""}`;
    case "failed":
      return "Model reasoning failed · rule-based advice shown";
    case "unavailable":
      return "Model not configured · rule-based advice shown";
    default:
      return "Rule-based advice · no model configured";
  }
}

export function costLabel(reasoning: ReasoningInfo): string {
  if (!reasoning.calls) return "No model call";
  const cost =
    reasoning.estimated_cost_usd > 0
      ? `$${reasoning.estimated_cost_usd.toFixed(4)}`
      : "cost not priced";
  return `${reasoning.calls} call · ${reasoning.input_tokens} in / ${reasoning.output_tokens} out tokens · ${cost} · ${reasoning.latency_ms} ms`;
}

export function recommendationDimensionLabel(recommendation: DesignRecommendation): string {
  return dimensionLabel(recommendation.dimension);
}
