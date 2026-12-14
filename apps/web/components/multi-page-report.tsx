"use client";

import { ActionPlanPanel } from "@/components/action-plan";
import { Report } from "@/components/report";
import type { MultiPageResult } from "@/lib/api";

export function MultiPageReport({
  report,
  onReset,
}: {
  report: MultiPageResult;
  onReset: () => void;
}) {
  const comparison = report.comparison;
  return (
    <div className="mt-12">
      <section className="border-y border-line py-6">
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
          Multi-page analysis complete
        </p>
        <h2 className="mt-3 font-serif text-3xl text-ink md:text-4xl">
          Cross-page consistency
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted">
          Compared {report.pages.length} submitted pages using measured typography, accent colors,
          navigation labels, container widths, and corner radii. Differences can be intentional
          across distinct templates.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          {report.pages.map(({ result: page }) => (
            <a
              key={page.id}
              href={`#page-${page.id}`}
              className="border border-line px-3 py-2 font-mono text-xs text-ink-soft underline decoration-line underline-offset-4"
            >
              {page.website.title || page.website.final_url}
            </a>
          ))}
          <button
            type="button"
            onClick={onReset}
            className="border border-line px-3 py-2 font-mono text-xs text-ink-soft"
          >
            New analysis
          </button>
        </div>
      </section>

      <section className="mt-12 border-t border-line pt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h3 className="font-serif text-2xl text-ink">Cross-page findings</h3>
          <span className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            {comparison.findings.length} measured differences
          </span>
        </div>
        {comparison.findings.length ? (
          <div className="mt-4 overflow-x-auto border border-line">
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead className="border-b border-line bg-paper-deep/50">
                <tr>
                  <th className="px-3 py-2 font-mono text-[0.65rem] font-normal uppercase text-muted">Metric</th>
                  <th className="px-3 py-2 font-mono text-[0.65rem] font-normal uppercase text-muted">Pages involved</th>
                  <th className="px-3 py-2 font-mono text-[0.65rem] font-normal uppercase text-muted">Severity</th>
                </tr>
              </thead>
              <tbody>
                {comparison.findings.map((finding) => (
                  <tr
                    key={finding.id}
                    id={`finding-${finding.id}`}
                    className="scroll-mt-6 border-b border-line align-top last:border-0"
                  >
                    <td className="px-3 py-3">
                      <p className="font-medium text-ink">{finding.title}</p>
                      <p className="mt-1 max-w-xl text-xs leading-relaxed text-muted">{finding.description}</p>
                      <pre className="mt-2 max-w-xl overflow-x-auto whitespace-pre-wrap break-words bg-paper-deep/50 p-2 font-mono text-[0.65rem] text-ink-soft">
                        {JSON.stringify(finding.evidence.observed, null, 2)}
                      </pre>
                      {finding.limitations ? <p className="mt-2 text-xs text-muted">{finding.limitations}</p> : null}
                    </td>
                    <td className="px-3 py-3 text-xs text-ink-soft">
                      <ul className="list-disc space-y-1 pl-4">
                        {finding.pages_affected.map((page) => <li key={page} className="break-all">{page}</li>)}
                      </ul>
                    </td>
                    <td className="px-3 py-3 font-mono text-xs uppercase text-ink-soft">{finding.severity}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-4 border border-line px-4 py-5 text-sm text-ink-soft">
            No cross-page differences exceeded the comparison thresholds. Missing measurements are
            reported as limitations rather than treated as consistent.
          </p>
        )}

        {comparison.action_prompts.length ? (
          <div className="mt-6">
            <h4 className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">Actionable prompts</h4>
            <ul className="mt-2 space-y-2">
              {comparison.action_prompts.map((prompt, index) => (
                <li key={index} className="border border-line p-3 text-sm text-ink-soft">{prompt}</li>
              ))}
            </ul>
          </div>
        ) : null}
        <ul className="mt-5 list-disc space-y-1 pl-5 text-xs text-muted">
          {comparison.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
        </ul>
        <p className="mt-4 text-xs text-muted">
          Navigation order relates to WCAG 2.2 SC 3.2.3; consistent identification relates to SC 3.2.4.
          This comparison is informational and is not a conformance audit. See the{" "}
          <a className="underline" href="https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation" target="_blank" rel="noreferrer">W3C navigation guidance</a>{" "}
          and <a className="underline" href="https://www.w3.org/WAI/WCAG22/Understanding/consistent-identification" target="_blank" rel="noreferrer">consistent identification guidance</a>.
        </p>
      </section>

      <ActionPlanPanel plan={report.action_plan} index="02" />

      {report.pages.map(({ result, analysis, intelligence }, index) => (
        <section key={result.id} id={`page-${result.id}`} className="mt-16 scroll-mt-6 border-t-2 border-ink/20 pt-2">
          <p className="mt-4 font-mono text-[0.65rem] uppercase tracking-[0.2em] text-accent">
            Page {index + 1} · {result.website.final_url}
          </p>
          <Report
            result={result}
            analysis={analysis}
            intelligence={intelligence}
            onReset={onReset}
            showReset={false}
            showActionPlan={false}
          />
        </section>
      ))}
    </div>
  );
}
