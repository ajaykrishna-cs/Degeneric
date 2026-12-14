"use client";

import { ActionPlanPanel } from "@/components/action-plan";
import { DesignAnalysisPanel } from "@/components/design-analysis";
import { DesignIntelligencePanel } from "@/components/design-intelligence";
import { Button } from "@/components/ui/button";
import type { ScreenshotReport } from "@/lib/api";
import { artifactUrl } from "@/lib/api";
import { timestamp } from "@/lib/format";

/**
 * The report for an image upload. It shows the image first, then states what
 * an image can and cannot prove, then reuses the Phase 3 and Phase 4 panels.
 */
export function ScreenshotReportView({
  report,
  onReset,
}: {
  report: ScreenshotReport;
  onReset: () => void;
}) {
  const src = artifactUrl(report.asset.image_url);
  const { analysis, intelligence } = report;
  const measured = analysis.dimensions.filter((dimension) => dimension.status !== "unavailable");

  function downloadJson() {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "degeneric-screenshot.json";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <header className="mt-12 border-y border-line py-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="min-w-0">
            <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
              Screenshot analysis complete
            </p>
            <h2 className="mt-3 max-w-2xl break-words font-serif text-3xl leading-tight text-ink md:text-4xl">
              {report.asset.filename}
            </h2>
            <p className="mt-2 font-mono text-xs text-ink-soft">
              {report.asset.width} × {report.asset.height} px · {report.asset.media_type} ·{" "}
              {analysis.summary.total} finding{analysis.summary.total === 1 ? "" : "s"}
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
              Download JSON
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={onReset}>
              New analysis
            </Button>
          </div>
        </div>
        <p className="mt-4 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Method: screenshot · Engine {analysis.engine.version} ·{" "}
          {timestamp(report.asset.uploaded_at)}
        </p>
      </header>

      <section className="mt-16 border-t border-line pt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <div className="flex items-baseline gap-4">
            <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">01</span>
            <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">Screenshot</h2>
          </div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            The only input
          </p>
        </div>
        <figure className="mt-5 border border-line bg-paper-deep/50">
          {src ? (
            <div className="max-h-[620px] overflow-auto">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={src}
                alt={`Analysed screenshot ${report.asset.filename}`}
                width={report.asset.width}
                height={report.asset.height}
                className="block h-auto w-full"
                decoding="async"
              />
            </div>
          ) : (
            <div className="px-4 py-10 text-sm text-muted">The stored image is not available.</div>
          )}
          <figcaption className="flex flex-wrap items-baseline justify-between gap-2 border-t border-line px-4 py-3">
            <span className="font-mono text-[0.65rem] text-muted">
              {report.asset.width} × {report.asset.height} stored pixels
            </span>
            {src ? (
              <a
                href={src}
                target="_blank"
                rel="noreferrer noopener"
                className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-ink-soft underline decoration-line underline-offset-4 hover:text-ink"
              >
                Open full image
              </a>
            ) : null}
          </figcaption>
        </figure>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              What was measured
            </p>
            <p className="mt-2 text-sm leading-relaxed text-ink-soft">
              {measured.length} of {analysis.dimensions.length} dimensions ran on the image.
              Colours, text regions, block geometry and estimated contrast come from pixels.
            </p>
            <ul className="mt-3 space-y-1">
              {analysis.data_quality.notes.slice(0, 4).map((note) => (
                <li key={note} className="text-xs leading-relaxed text-muted">
                  — {note}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              What an image cannot show
            </p>
            <ul className="mt-2 space-y-1">
              {report.limitations.map((note) => (
                <li key={note} className="text-xs leading-relaxed text-muted">
                  — {note}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <DesignAnalysisPanel analysis={analysis} />

      <DesignIntelligencePanel intelligence={intelligence} analysis={analysis} />

      <ActionPlanPanel plan={report.action_plan} />

      <section className="mt-16 border-t border-line pt-5">
        <p className="max-w-2xl text-sm leading-relaxed text-muted">
          Every finding above cites the measurement it came from, and every recommendation cites
          the findings behind it. A screenshot proves less than a rendered page, so the limits are
          listed with the results.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
            Download JSON
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={onReset}>
            Clear
          </Button>
        </div>
      </section>
    </div>
  );
}
