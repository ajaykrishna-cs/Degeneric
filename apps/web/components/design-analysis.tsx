"use client";

import type { AnalysisFinding, DesignAnalysis, DimensionReport, Severity } from "@/lib/api";
import {
  confidencePercent,
  dimensionLabel,
  formatObservedValue,
  sortFindings,
} from "@/lib/analysis";
import { findingAnchorId } from "@/lib/action-plan";
import { label } from "@/lib/format";
import { cn } from "@/lib/utils";

const SEVERITY_LABEL: Record<Severity, string> = {
  high: "High",
  medium: "Medium",
  low: "Low",
};

function SeverityChip({ severity }: { severity: Severity }) {
  return (
    <span
      className={cn(
        "shrink-0 border px-2 py-0.5 font-mono text-[0.6rem] uppercase tracking-[0.16em]",
        severity === "high" && "border-accent text-accent",
        severity === "medium" && "border-ink-soft text-ink-soft",
        severity === "low" && "border-line text-muted",
      )}
    >
      {SEVERITY_LABEL[severity]}
    </span>
  );
}

function EvidenceList({ finding }: { finding: AnalysisFinding }) {
  const entries = Object.entries(finding.evidence.observed);
  return (
    <div className="border-t border-line pt-3">
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">Evidence</p>
      {entries.length > 0 ? (
        <dl className="mt-2 grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
          {entries.slice(0, 8).map(([key, value]) => (
            <div key={key} className="min-w-0">
              <dt className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
                {label(key)}
              </dt>
              <dd className="break-words font-mono text-[0.7rem] leading-relaxed text-ink-soft">
                {formatObservedValue(value).join(" · ")}
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="mt-1 text-sm text-muted">No measurements recorded.</p>
      )}
      {finding.evidence.elements.length > 0 ? (
        <p className="mt-2 break-all font-mono text-[0.65rem] text-muted">
          {finding.evidence.elements.slice(0, 5).join("  ·  ")}
        </p>
      ) : null}
      <p className="mt-2 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
        {finding.evidence.viewports.join(" + ") || "page"} · {finding.analysis_method}
        {finding.limitations ? ` · ${finding.limitations}` : ""}
      </p>
    </div>
  );
}

function FindingRow({ finding }: { finding: AnalysisFinding }) {
  return (
    <li
      id={findingAnchorId(finding.id)}
      className="scroll-mt-6 border-b border-line py-4 last:border-b-0"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="max-w-xl text-base leading-snug text-ink">{finding.title}</h4>
        <div className="flex shrink-0 items-center gap-2">
          <span className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
            {confidencePercent(finding.confidence)} confidence
          </span>
          <SeverityChip severity={finding.severity} />
        </div>
      </div>
      <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-ink-soft">
        {finding.description}
      </p>
      <details className="mt-3 group">
        <summary className="cursor-pointer font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink">
          Show evidence
        </summary>
        <div className="mt-2">
          <EvidenceList finding={finding} />
        </div>
      </details>
    </li>
  );
}

function DimensionBlock({ report, index }: { report: DimensionReport; index: number }) {
  const findings = sortFindings(report.findings);
  return (
    <div className="border-t border-line py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex items-baseline gap-3">
          <span className="font-mono text-[0.6rem] text-muted">
            {String(index + 1).padStart(2, "0")}
          </span>
          <h3 className="text-lg leading-tight text-ink">{dimensionLabel(report.dimension)}</h3>
        </div>
        <span className="font-mono text-[0.6rem] uppercase tracking-[0.16em] text-muted">
          {findings.length === 0
            ? report.status === "complete"
              ? "No findings"
              : `Checked ${report.checked.length}, ${report.status}`
            : `${findings.length} finding${findings.length === 1 ? "" : "s"}`}
        </span>
      </div>

      {findings.length > 0 ? (
        <ul className="mt-2">
          {findings.map((finding) => (
            <FindingRow key={finding.id} finding={finding} />
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted">
          {report.status === "unavailable"
            ? "This dimension could not be evaluated for this capture."
            : "No measured problem was found in this dimension."}
        </p>
      )}

      {report.unavailable.length > 0 ? (
        <ul className="mt-2 space-y-1">
          {report.unavailable.map((note) => (
            <li key={note} className="text-xs leading-relaxed text-muted">
              — {note}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function DesignAnalysisPanel({ analysis }: { analysis: DesignAnalysis | null }) {
  if (!analysis) {
    return (
      <section className="mt-16 border-t border-line pt-5">
        <div className="flex items-baseline gap-4">
          <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">02</span>
          <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">
            Design analysis
          </h2>
        </div>
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-muted">
          The design analysis is not available for this capture. The measurements below are still
          the real captured values.
        </p>
      </section>
    );
  }

  const { summary } = analysis;
  return (
    <section className="mt-16 border-t border-line pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex items-baseline gap-4">
          <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">02</span>
          <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">
            Design analysis
          </h2>
        </div>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Engine {analysis.engine.version} · {summary.total} finding
          {summary.total === 1 ? "" : "s"}
        </p>
      </div>

      <dl className="mt-4 grid max-w-xl grid-cols-3 gap-3">
        {(["high", "medium", "low"] as Severity[]).map((severity) => (
          <div key={severity} className="border border-line px-3 py-2">
            <dt className="font-mono text-[0.6rem] uppercase tracking-[0.16em] text-muted">
              {SEVERITY_LABEL[severity]}
            </dt>
            <dd className="mt-1 font-mono text-xl text-ink">{summary.by_severity[severity] ?? 0}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted">
        These are counted observations, not a design score. A finding lists the measurement behind
        it. A clean dimension means the check ran and found nothing, not that the design is good.
      </p>

      <div className="mt-6 border-b border-line">
        {analysis.dimensions.map((report, index) => (
          <DimensionBlock key={report.dimension} report={report} index={index} />
        ))}
      </div>

      <details className="mt-5">
        <summary className="cursor-pointer font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink">
          What this analysis checked, and what it could not
        </summary>
        <div className="mt-3 grid gap-6 md:grid-cols-2">
          <ul className="space-y-2">
            {analysis.dimensions.map((report) => (
              <li key={report.dimension}>
                <p className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
                  {dimensionLabel(report.dimension)}
                </p>
                <p className="text-xs leading-relaxed text-muted">
                  {report.checked.length > 0 ? report.checked.join(" · ") : "No checks ran."}
                </p>
              </li>
            ))}
          </ul>
          <div>
            {analysis.data_quality.missing.length > 0 ? (
              <div>
                <p className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
                  Missing input
                </p>
                <ul className="mt-1 space-y-1">
                  {analysis.data_quality.missing.map((note) => (
                    <li key={note} className="text-xs leading-relaxed text-muted">
                      — {note}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Viewports analysed: {analysis.data_quality.viewports.join(", ") || "none"}.
            </p>
          </div>
        </div>
      </details>
    </section>
  );
}
