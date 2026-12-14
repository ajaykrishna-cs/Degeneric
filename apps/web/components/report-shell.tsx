"use client";

import { useId, useState } from "react";

type ReportView = "improvement" | "technical";

/**
 * Switch between the concise improvement report and the existing technical
 * report. The concise view is the default when it exists. The technical view
 * is always available, so a composition failure never hides the analysis.
 */
export function ReportShell({
  improvement,
  technical,
  improvementAvailable,
  improvementError,
}: {
  improvement: React.ReactNode;
  technical: React.ReactNode;
  improvementAvailable: boolean;
  improvementError?: string | null;
}) {
  const id = useId();
  const [view, setView] = useState<ReportView>(
    improvementAvailable ? "improvement" : "technical",
  );

  return (
    <div>
      <div
        role="tablist"
        aria-label="Report view"
        className="mt-10 flex flex-wrap gap-x-6 border-b border-line"
      >
        <button
          type="button"
          role="tab"
          id={`${id}-improvement-tab`}
          aria-controls={`${id}-improvement`}
          aria-selected={view === "improvement"}
          disabled={!improvementAvailable}
          onClick={() => setView("improvement")}
          className={
            view === "improvement"
              ? "-mb-px border-b-2 border-accent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink"
              : "-mb-px border-b-2 border-transparent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted hover:text-ink disabled:cursor-not-allowed disabled:text-muted/50"
          }
        >
          Improvement report
        </button>
        <button
          type="button"
          role="tab"
          id={`${id}-technical-tab`}
          aria-controls={`${id}-technical`}
          aria-selected={view === "technical"}
          onClick={() => setView("technical")}
          className={
            view === "technical"
              ? "-mb-px border-b-2 border-accent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink"
              : "-mb-px border-b-2 border-transparent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted hover:text-ink"
          }
        >
          Technical report
        </button>
      </div>

      {!improvementAvailable ? (
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-muted">
          {improvementError ??
            "The concise improvement report is not available. The technical report is shown."}
        </p>
      ) : null}

      <div
        role="tabpanel"
        id={`${id}-${view}`}
        aria-labelledby={`${id}-${view}-tab`}
      >
        {view === "improvement" && improvementAvailable
          ? improvement
          : technical}
      </div>
    </div>
  );
}
