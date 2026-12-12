/** Display helpers for the design analysis report. */

import type { AnalysisFinding, DesignAnalysis, Dimension, Severity } from "@/lib/api";

export const DIMENSION_LABELS: Record<Dimension, string> = {
  visual_identity: "Visual identity",
  typography: "Typography",
  layout: "Layout",
  colour: "Colour",
  components: "Components",
  imagery: "Imagery",
  content: "Content presentation",
  responsiveness: "Responsiveness",
  accessibility: "Accessibility",
};

export const SEVERITY_ORDER: Record<Severity, number> = {
  high: 0,
  medium: 1,
  low: 2,
};

export function dimensionLabel(dimension: Dimension | string): string {
  return DIMENSION_LABELS[dimension as Dimension] ?? String(dimension);
}

/** Highest severity first, then the most confident finding. */
export function sortFindings(findings: AnalysisFinding[]): AnalysisFinding[] {
  return [...findings].sort(
    (first, second) =>
      (SEVERITY_ORDER[first.severity] ?? 3) - (SEVERITY_ORDER[second.severity] ?? 3) ||
      second.confidence - first.confidence,
  );
}

export function confidencePercent(confidence: number): string {
  return `${Math.round(Math.max(0, Math.min(1, confidence)) * 100)}%`;
}

/** One line per observed value, so evidence stays readable in a list. */
export function formatObservedValue(value: unknown): string[] {
  if (value === null || value === undefined) return ["—"];
  if (Array.isArray(value)) {
    if (value.length === 0) return ["none"];
    return value.map((item) =>
      typeof item === "object" && item !== null ? JSON.stringify(item) : String(item),
    );
  }
  if (typeof value === "object") return [JSON.stringify(value)];
  if (typeof value === "number") return [Number.isInteger(value) ? String(value) : String(value)];
  return [String(value)];
}

/** Findings grouped by dimension in the fixed report order. */
export function findingsByDimension(
  analysis: DesignAnalysis,
): { dimension: Dimension; findings: AnalysisFinding[] }[] {
  return analysis.dimensions.map((report) => ({
    dimension: report.dimension,
    findings: sortFindings(report.findings),
  }));
}
