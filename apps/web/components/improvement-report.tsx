"use client";

import { ActionPlanPanel } from "@/components/action-plan";
import { MasterPromptPanel } from "@/components/improvement-prompt";
import { ImprovementApproach } from "@/components/improvement-selection";
import { Button } from "@/components/ui/button";
import type {
  ActionInputType,
  ActionTask,
  ClaimLocator,
  EvidenceBasis,
  ImprovementOpportunity,
  ImprovementReport,
  MeasurementBasis,
  PracticeBasis,
  ResearchBasis,
  ResearchReference,
  StandardBasis,
} from "@/lib/api";
import { artifactUrl } from "@/lib/api";
import { ACTION_PRIORITY_LABELS, VERIFICATION_LABELS } from "@/lib/action-plan";
import { dimensionLabel } from "@/lib/analysis";
import { categoryLabel } from "@/lib/intelligence";
import {
  useImprovementSelection,
  type ImprovementSelectionController,
} from "@/lib/improvement-selection";
import { cn } from "@/lib/utils";

export interface ImprovementVisual {
  label: string;
  url: string | null;
  viewport?: string | null;
  width?: number | null;
  height?: number | null;
}

export interface ImprovementPageRef {
  label: string;
  url: string;
}

const INPUT_LABELS: Record<ActionInputType, string> = {
  url: "Rendered page",
  screenshot: "Screenshot",
  project: "ZIP project",
  multi_page: "Multi-page URLs",
};

const BASIS_LABELS: Record<EvidenceBasis["kind"], string> = {
  direct_measurement: "Measured",
  research_finding: "Research",
  normative_standard: "Standard",
  established_practice: "Practice",
};

function inputTypeLabel(inputType: ActionInputType): string {
  return INPUT_LABELS[inputType] ?? inputType;
}

function isMeasurement(basis: EvidenceBasis): basis is MeasurementBasis {
  return basis.kind === "direct_measurement";
}

function isResearch(basis: EvidenceBasis): basis is ResearchBasis {
  return basis.kind === "research_finding";
}

function isStandard(basis: EvidenceBasis): basis is StandardBasis {
  return basis.kind === "normative_standard";
}

function isPractice(basis: EvidenceBasis): basis is PracticeBasis {
  return basis.kind === "established_practice";
}

function locatorLabel(locator: ClaimLocator): string {
  if (locator.criterion) return `Criterion ${locator.criterion}`;
  if (locator.section) return `Section: ${locator.section}`;
  if (locator.page) return `Page ${locator.page}`;
  if (locator.figure) return `Figure ${locator.figure}`;
  if (locator.table) return `Table ${locator.table}`;
  return "";
}

function sourceLink(reference: ResearchReference): { href: string; label: string } | null {
  if (reference.url) return { href: reference.url, label: "Open source" };
  if (reference.doi) {
    return { href: `https://doi.org/${reference.doi}`, label: "Open DOI" };
  }
  return null;
}

function assessment(report: ImprovementReport): string {
  const context =
    report.context && report.context.primary_category !== "other"
      ? `The page reads as a ${categoryLabel(report.context.primary_category).toLowerCase()}. `
      : "";
  if (report.opportunities.length === 0) {
    return (
      `${context}The measured checks did not produce an actionable improvement. ` +
      "This is not a clean bill of health. It means no measured pattern crossed its threshold."
    );
  }
  const remaining = report.summary.remaining_task_count;
  const tail =
    remaining > 0
      ? `${remaining} more task${remaining === 1 ? "" : "s"} remain in the full plan.`
      : "Every measured task is represented below.";
  return (
    `${context}${report.summary.task_count} measured issue` +
    `${report.summary.task_count === 1 ? "" : "s"} became ` +
    `${report.summary.opportunity_count} improvement` +
    `${report.summary.opportunity_count === 1 ? "" : "s"}. ${tail}`
  );
}

function Label({ children }: { children: React.ReactNode }) {
  return (
    <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
      {children}
    </p>
  );
}

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="border-t border-line pt-3">
      <dt className="font-mono text-[0.6rem] uppercase tracking-[0.16em] text-muted">
        {label}
      </dt>
      <dd className="mt-1 font-mono text-lg text-ink">{value}</dd>
    </div>
  );
}

function BasisChip({ kind }: { kind: EvidenceBasis["kind"] }) {
  const strong = kind === "research_finding" || kind === "normative_standard";
  return (
    <span
      className={cn(
        "border px-2 py-0.5 font-mono text-[0.58rem] uppercase tracking-[0.14em]",
        strong ? "border-ink-soft text-ink-soft" : "border-line text-muted",
      )}
    >
      {BASIS_LABELS[kind]}
    </span>
  );
}

function VisualStrip({
  inputType,
  visuals,
  pages,
  projectFiles,
}: {
  inputType: ActionInputType;
  visuals: ImprovementVisual[];
  pages: ImprovementPageRef[];
  projectFiles: string[];
}) {
  const images = visuals.filter((item) => item.url).slice(0, 2);
  if (images.length === 0 && pages.length === 0 && projectFiles.length === 0) {
    return null;
  }
  return (
    <section className="mt-10 border-t border-line pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="font-serif text-2xl leading-tight text-ink">What was inspected</h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          {inputTypeLabel(inputType)}
        </p>
      </div>

      {images.length > 0 ? (
        <div className={cn("mt-4 grid gap-4", images.length > 1 && "md:grid-cols-2")}>
          {images.map((visual) => {
            const src = artifactUrl(visual.url);
            return (
              <figure key={`${visual.label}-${visual.url}`} className="border border-line bg-paper-deep/50">
                <div className="max-h-[360px] overflow-auto">
                  {src ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={src}
                      alt={visual.label}
                      width={visual.width ?? undefined}
                      height={visual.height ?? undefined}
                      className="block h-auto w-full"
                      loading="lazy"
                      decoding="async"
                    />
                  ) : null}
                </div>
                <figcaption className="border-t border-line px-3 py-2 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                  {visual.label}
                  {visual.viewport ? ` · ${visual.viewport}` : ""}
                </figcaption>
              </figure>
            );
          })}
        </div>
      ) : null}

      {pages.length > 0 ? (
        <div className="mt-4">
          <Label>Pages in this analysis</Label>
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            {pages.map((page) => (
              <li key={page.url}>
                <a
                  href={page.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="break-all font-mono text-[0.65rem] text-ink-soft underline decoration-line underline-offset-4 hover:text-ink"
                >
                  {page.label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {projectFiles.length > 0 ? (
        <div className="mt-4">
          <Label>Static files inspected</Label>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-soft">
            No runtime screenshot exists for this input. The report uses inspected source files only.
          </p>
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            {projectFiles.slice(0, 8).map((file) => (
              <li key={file} className="break-all font-mono text-[0.65rem] text-muted">
                {file}
              </li>
            ))}
            {projectFiles.length > 8 ? (
              <li className="font-mono text-[0.65rem] text-muted">
                +{projectFiles.length - 8} more
              </li>
            ) : null}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function ResearchBlock({
  basis,
  kind,
}: {
  basis: ResearchBasis | StandardBasis;
  kind: "research" | "standard";
}) {
  const reference = basis.reference;
  const link = sourceLink(reference);
  const locator = locatorLabel(reference.locator);
  return (
    <div className="border-l-2 border-line pl-4">
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
        {kind === "research" ? "Verified research" : "Normative standard"}
      </p>
      <p className="mt-1 text-sm leading-snug text-ink">{reference.title}</p>
      <p className="mt-1 font-mono text-[0.62rem] text-muted">
        {reference.authors.length > 0 ? reference.authors.join(", ") : reference.publisher}
        {" · "}
        {reference.published.year ?? "year unknown"}
      </p>
      <p className="mt-2 text-sm leading-relaxed text-ink-soft">{reference.claim}</p>
      {locator ? (
        <p className="mt-1 font-mono text-[0.62rem] text-muted">{locator}</p>
      ) : null}
      {reference.relevance ? (
        <p className="mt-1 text-xs leading-relaxed text-muted">{reference.relevance}</p>
      ) : null}
      {reference.limitations.length > 0 ? (
        <ul className="mt-2 space-y-1">
          {reference.limitations.map((note) => (
            <li key={note} className="text-xs leading-relaxed text-muted">
              — {note}
            </li>
          ))}
        </ul>
      ) : null}
      {link ? (
        <a
          href={link.href}
          target="_blank"
          rel="noreferrer noopener"
          className="mt-2 inline-block font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft underline decoration-line underline-offset-4 hover:text-ink"
        >
          {link.label}
        </a>
      ) : null}
    </div>
  );
}

function PracticeBlock({ basis }: { basis: PracticeBasis }) {
  return (
    <div className="border-l-2 border-line pl-4">
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
        Established practice
      </p>
      <p className="mt-1 text-sm leading-snug text-ink">{basis.name}</p>
      <p className="mt-2 text-sm leading-relaxed text-ink-soft">{basis.note}</p>
      {basis.limitations.length > 0 ? (
        <ul className="mt-2 space-y-1">
          {basis.limitations.map((note) => (
            <li key={note} className="text-xs leading-relaxed text-muted">
              — {note}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function Opportunity({
  opportunity,
  tasks,
  index,
}: {
  opportunity: ImprovementOpportunity;
  tasks: ActionTask[];
  index: number;
}) {
  const measurement = opportunity.evidence_bases.find(isMeasurement);
  const research = opportunity.evidence_bases.filter(isResearch);
  const standards = opportunity.evidence_bases.filter(isStandard);
  const practice = opportunity.evidence_bases.filter(isPractice);
  const taskCount = opportunity.task_ids.length;
  const change =
    opportunity.recommended_change ??
    "See the full task below for the specific change.";

  return (
    <article className="border-t border-line py-8 first:border-t-0">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-4">
          <span className="mt-1 font-mono text-[0.65rem] text-accent">
            {String(index + 1).padStart(2, "0")}
          </span>
          <div className="min-w-0">
            <h3 className="max-w-2xl font-serif text-2xl leading-tight text-ink md:text-[1.7rem]">
              {opportunity.title}
            </h3>
            <p className="mt-1 font-mono text-[0.62rem] uppercase tracking-[0.14em] text-muted">
              {dimensionLabel(opportunity.dimension)} ·{" "}
              {ACTION_PRIORITY_LABELS[opportunity.priority]} priority · {taskCount} related task
              {taskCount === 1 ? "" : "s"}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-1.5">
          {opportunity.evidence_bases.map((basis, index) => (
            <BasisChip key={`${basis.kind}-${index}`} kind={basis.kind} />
          ))}
        </div>
      </div>

      {measurement ? (
        <div className="mt-5 border-l-2 border-line pl-4">
          <Label>What was observed</Label>
          <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">
            {measurement.summary}
          </p>
          <p className="mt-1 font-mono text-[0.6rem] text-muted">
            {measurement.finding_ids.length} measured finding
            {measurement.finding_ids.length === 1 ? "" : "s"}
            {measurement.viewports.length > 0 ? ` · ${measurement.viewports.join(" + ")}` : ""}
            {` · ${measurement.analysis_method}`}
          </p>
        </div>
      ) : null}

      <div className="mt-5 grid gap-6 md:grid-cols-2">
        <div>
          <Label>Change to make</Label>
          <p className="mt-1.5 text-base leading-relaxed text-ink">{change}</p>
        </div>
        <div>
          <Label>Why it matters</Label>
          <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">
            {opportunity.why_it_matters}
          </p>
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <Label>Expected outcome</Label>
          <p className="mt-1 text-sm leading-relaxed text-ink-soft">
            {opportunity.expected_outcome}
          </p>
        </div>
        <div>
          <Label>Verification</Label>
          <p className="mt-1 text-sm leading-relaxed text-ink-soft">
            {VERIFICATION_LABELS[opportunity.verification]}
          </p>
        </div>
        <div>
          <Label>Affected pages</Label>
          <p className="mt-1 break-all text-sm leading-relaxed text-ink-soft">
            {opportunity.affected_pages.length > 0
              ? opportunity.affected_pages.join(", ")
              : "The analysed input."}
          </p>
        </div>
      </div>

      <details className="mt-5 border-t border-line pt-4">
        <summary className="cursor-pointer font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink">
          Evidence, sources and acceptance checks
        </summary>
        <div className="mt-4 grid gap-6 lg:grid-cols-2">
          <div className="space-y-5">
            {measurement ? (
              <div>
                <Label>Measured findings</Label>
                <ul className="mt-2 space-y-1">
                  {measurement.finding_ids.map((findingId) => (
                    <li key={findingId} className="break-all font-mono text-[0.65rem] text-ink-soft">
                      {findingId}
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs leading-relaxed text-muted">
                  The technical report shows the values and elements behind each finding.
                </p>
              </div>
            ) : null}

            {research.map((basis) => (
              <ResearchBlock
                key={`research-${basis.reference.source_id}-${basis.reference.claim_id}`}
                basis={basis}
                kind="research"
              />
            ))}
            {standards.map((basis) => (
              <ResearchBlock
                key={`standard-${basis.reference.source_id}-${basis.reference.claim_id}`}
                basis={basis}
                kind="standard"
              />
            ))}
            {practice.map((basis, index) => (
              <PracticeBlock
                key={`practice-${basis.name}-${index}`}
                basis={basis}
              />
            ))}

            {tasks.length > 1 ? (
              <div>
                <Label>Related tasks</Label>
                <ul className="mt-2 space-y-1.5">
                  {tasks.map((task) => (
                    <li key={task.id} className="text-sm leading-relaxed text-ink-soft">
                      <span className="font-mono text-[0.6rem] text-muted">{task.id}</span>
                      {" · "}
                      {task.title}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>

          <div className="space-y-5">
            <div>
              <Label>Acceptance checks</Label>
              <ul className="mt-2 space-y-1.5">
                {opportunity.acceptance_criteria.map((criterion) => (
                  <li key={criterion} className="flex gap-2 text-sm leading-relaxed text-ink-soft">
                    <span aria-hidden="true" className="font-mono text-muted">
                      □
                    </span>
                    <span>{criterion}</span>
                  </li>
                ))}
              </ul>
            </div>

            {opportunity.limitations.length > 0 ? (
              <div>
                <Label>Limitations</Label>
                <ul className="mt-2 space-y-1">
                  {opportunity.limitations.map((note) => (
                    <li key={note} className="text-xs leading-relaxed text-muted">
                      — {note}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        </div>
      </details>
    </article>
  );
}

export function ImprovementReportView({
  report,
  title,
  subtitle,
  visuals = [],
  pages = [],
  projectFiles = [],
  selection,
  onReset,
}: {
  report: ImprovementReport;
  title?: string;
  subtitle?: string | null;
  visuals?: ImprovementVisual[];
  pages?: ImprovementPageRef[];
  projectFiles?: string[];
  selection?: ImprovementSelectionController;
  onReset: () => void;
}) {
  const heading = title ?? report.source.label;
  const ownSelection = useImprovementSelection(report);
  const activeSelection = selection ?? ownSelection;

  function downloadJson() {
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `degeneric-improvement-${report.id}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <header className="mt-12 border-y border-line py-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="min-w-0">
            <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
              Improvement report · {inputTypeLabel(report.input_type)}
            </p>
            <h2 className="mt-3 max-w-3xl break-words font-serif text-3xl leading-tight text-ink md:text-4xl">
              {heading}
            </h2>
            {subtitle ? (
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-soft">
                {subtitle}
              </p>
            ) : null}
            {report.source.label !== heading ? (
              <p className="mt-2 break-all font-mono text-[0.65rem] text-muted">
                {report.source.label}
              </p>
            ) : null}
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
              Download report JSON
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={onReset}>
              New analysis
            </Button>
          </div>
        </div>

        <p className="mt-5 max-w-3xl text-base leading-relaxed text-ink-soft">
          {assessment(report)}
        </p>

        <dl className="mt-6 grid max-w-2xl grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Improvements" value={report.summary.opportunity_count} />
          <Stat label="All tasks" value={report.summary.task_count} />
          <Stat label="More tasks" value={report.summary.remaining_task_count} />
          <Stat label="Input" value={inputTypeLabel(report.input_type)} />
        </dl>

        {report.limitations.length > 0 ? (
          <details className="mt-5 max-w-3xl">
            <summary className="cursor-pointer font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink">
              Input limits and report notes
            </summary>
            <ul className="mt-2 space-y-1">
              {report.limitations.slice(0, 4).map((note) => (
                <li key={note} className="text-xs leading-relaxed text-muted">
                  — {note}
                </li>
              ))}
            </ul>
            {report.limitations.length > 4 ? (
              <p className="mt-1 font-mono text-[0.6rem] text-muted">
                +{report.limitations.length - 4} more in the report notes below
              </p>
            ) : null}
          </details>
        ) : null}
      </header>

      <ImprovementApproach report={report} selection={activeSelection} />

      <MasterPromptPanel
        report={report}
        selection={activeSelection}
        title={title}
        subtitle={subtitle}
        pages={pages}
        projectFiles={projectFiles}
      />

      <VisualStrip
        inputType={report.input_type}
        visuals={visuals}
        pages={pages}
        projectFiles={projectFiles}
      />

      <section className="mt-16 border-t border-line pt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <div className="flex items-baseline gap-4">
            <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">01</span>
            <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">
              Where to start
            </h2>
          </div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            In the action plan’s order
          </p>
        </div>

        {report.opportunities.length > 0 ? (
          <div className="mt-4">
            {report.opportunities.map((opportunity, index) => (
              <Opportunity
                key={opportunity.task_id}
                opportunity={opportunity}
                tasks={opportunity.task_ids
                  .map((taskId) =>
                    report.action_plan.tasks.find((task) => task.id === taskId),
                  )
                  .filter((task): task is ActionTask => Boolean(task))}
                index={index}
              />
            ))}
          </div>
        ) : (
          <div className="mt-4 border border-line px-4 py-5">
            <p className="text-sm leading-relaxed text-ink-soft">
              Nothing crossed a measured threshold. This is not a clean bill of health. The
              technical report lists what was checked and what was unavailable.
            </p>
          </div>
        )}
      </section>

      {report.unverified_references.length > 0 ? (
        <section className="mt-16 border-t border-line pt-5">
          <h2 className="font-serif text-2xl leading-tight text-ink">
            Unverified references
          </h2>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
            These are recorded for traceability. They are not used as support for an
            improvement.
          </p>
          <ul className="mt-4 space-y-3">
            {report.unverified_references.map((reference) => (
              <li
                key={`${reference.source_id}-${reference.claim_id}`}
                className="border-l-2 border-line pl-4"
              >
                <p className="text-sm text-ink">{reference.title}</p>
                <p className="mt-1 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                  {reference.verification_state} · {reference.reason}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  {reference.citation}
                </p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="mt-16 border-t border-line pt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <div className="flex items-baseline gap-4">
            <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">02</span>
            <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">
              All tasks
            </h2>
          </div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            {report.action_plan.summary.total} tasks
          </p>
        </div>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-soft">
          The opportunities above are a summary. This is the complete plan, with priority,
          evidence, steps, outcomes, dependencies and limitations.
        </p>
        <details className="mt-5 border border-line">
          <summary className="cursor-pointer px-4 py-3 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-ink-soft hover:text-ink">
            Show all {report.action_plan.summary.total} tasks
          </summary>
          <div className="border-t border-line">
            <ActionPlanPanel plan={report.action_plan} index="—" />
          </div>
        </details>
      </section>

      <section className="mt-16 border-t border-line pt-5">
        <h2 className="font-serif text-2xl leading-tight text-ink">Limits of this report</h2>
        <ul className="mt-3 grid gap-x-10 gap-y-2 md:grid-cols-2">
          {report.limitations.map((note) => (
            <li key={note} className="text-sm leading-relaxed text-muted">
              — {note}
            </li>
          ))}
        </ul>
        <div className="mt-5 flex flex-wrap gap-2">
          <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
            Download report JSON
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={onReset}>
            Clear
          </Button>
        </div>
      </section>
    </div>
  );
}
