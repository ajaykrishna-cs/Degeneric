"use client";

import { useId } from "react";

import { Button } from "@/components/ui/button";
import { ACTION_PRIORITY_LABELS } from "@/lib/action-plan";
import type { ImprovementMode, ImprovementReport } from "@/lib/api";
import type { ImprovementSelectionController } from "@/lib/improvement-selection";
import { selectionError } from "@/lib/improvement-selection";
import { cn } from "@/lib/utils";

const MODE_OPTIONS: {
  mode: ImprovementMode;
  title: string;
  summary: string;
  detail: string;
}[] = [
  {
    mode: "conservative",
    title: "Conservative",
    summary: "Preserve and refine",
    detail:
      "Keep the current visual identity and recognisable structure where practical. Refine clarity, consistency, usability and accessibility.",
  },
  {
    mode: "ambitious",
    title: "Ambitious",
    summary: "Broader coordinated improvements",
    detail:
      "Allow stronger hierarchy, typography, layout and component changes where measured evidence supports them. Keep the site's purpose, brand and content.",
  },
];

const PRIORITY_STYLES: Record<string, string> = {
  high: "border-accent text-accent",
  medium: "border-ink-soft text-ink-soft",
  low: "border-line text-muted",
};

export function ImprovementApproach({
  report,
  selection,
}: {
  report: ImprovementReport;
  selection: ImprovementSelectionController;
}) {
  const id = useId();
  const known = new Set(report.action_plan.tasks.map((task) => task.id));
  const orderedIds =
    report.action_plan.summary.recommended_order.length > 0
      ? report.action_plan.summary.recommended_order.filter((taskId) => known.has(taskId))
      : report.action_plan.tasks.map((task) => task.id);
  const taskById = new Map(report.action_plan.tasks.map((task) => [task.id, task]));
  const tasks = orderedIds
    .map((taskId) => taskById.get(taskId))
    .filter((task): task is NonNullable<typeof task> => Boolean(task));

  const opportunityByTask = new Map<string, { index: number; title: string }>();
  report.opportunities.forEach((opportunity, index) => {
    opportunity.task_ids.forEach((taskId) => {
      if (!opportunityByTask.has(taskId)) {
        opportunityByTask.set(taskId, { index, title: opportunity.title });
      }
    });
  });

  const selected = new Set(selection.selectedIds);
  const error = selectionError(selection.selectedIds);
  const modeTitle =
    MODE_OPTIONS.find((option) => option.mode === selection.mode)?.title ??
    selection.mode;

  return (
    <section className="mt-10 border-t border-line pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="font-serif text-2xl leading-tight text-ink">Improvement approach</h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Selection only
        </p>
      </div>
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
        Choose how far the work should go. The measured findings, evidence and priorities do not
        change. Only the automatic task selection changes.
      </p>

      <fieldset className="mt-5">
        <legend className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
          Improvement mode
        </legend>
        <div className="mt-2 grid gap-3 md:grid-cols-2">
          {MODE_OPTIONS.map((option) => {
            const active = selection.mode === option.mode;
            return (
              <label
                key={option.mode}
                className={cn(
                  "cursor-pointer border px-4 py-4 transition-colors",
                  active ? "border-accent bg-accent/5" : "border-line hover:border-ink-soft",
                )}
              >
                <span className="flex items-start gap-3">
                  <input
                    type="radio"
                    name={`${id}-mode`}
                    value={option.mode}
                    checked={active}
                    onChange={() => selection.setMode(option.mode)}
                    className="mt-1 h-4 w-4 shrink-0 accent-ink"
                  />
                  <span className="min-w-0">
                    <span className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                      <span className="text-base leading-snug text-ink">{option.title}</span>
                      <span className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                        {option.summary}
                      </span>
                    </span>
                    <span className="mt-1.5 block text-xs leading-relaxed text-ink-soft">
                      {option.detail}
                    </span>
                  </span>
                </span>
              </label>
            );
          })}
        </div>
      </fieldset>

      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="text-sm leading-relaxed text-ink-soft" aria-live="polite">
          Selected <strong className="font-mono text-ink">{selection.selectedIds.length}</strong> of{" "}
          <span className="font-mono text-ink">{tasks.length}</span> tasks
        </p>
        <span className="border border-line px-2 py-0.5 font-mono text-[0.58rem] uppercase tracking-[0.14em] text-muted">
          {selection.source === "default"
            ? `Automatic ${modeTitle} default`
            : "Manual selection"}
        </span>
        {selection.source === "manual" ? (
          <span className="text-xs leading-relaxed text-muted">
            Your choice is kept when you switch modes.
          </span>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="mt-3 border border-accent/40 bg-accent/5 px-3 py-2 text-sm text-accent">
          {error}
        </p>
      ) : null}

      <details className="mt-4 border border-line">
        <summary className="cursor-pointer px-4 py-3 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-ink-soft hover:text-ink">
          Choose improvements · {selection.selectedIds.length} selected
        </summary>
        <div className="border-t border-line">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
            <p className="text-xs leading-relaxed text-muted">
              Every action-plan task is listed, including tasks beyond the highlighted
              opportunities. Up to 12 can go into the implementation brief.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={selection.selectAll}
                disabled={tasks.length === 0}
              >
                Select all
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={selection.clear}
                disabled={selection.selectedIds.length === 0}
              >
                Clear selection
              </Button>
            </div>
          </div>

          {tasks.length === 0 ? (
            <p className="border-t border-line px-4 py-5 text-sm leading-relaxed text-ink-soft">
              No measured finding produced an actionable task, so there is nothing to select.
            </p>
          ) : (
            <ul className="border-t border-line">
              {tasks.map((task) => {
                const opportunity = opportunityByTask.get(task.id);
                return (
                  <li key={task.id} className="border-b border-line last:border-b-0">
                    <label className="flex cursor-pointer gap-3 px-4 py-3 hover:bg-paper-deep/40">
                      <input
                        type="checkbox"
                        value={task.id}
                        checked={selected.has(task.id)}
                        onChange={() => selection.toggleTask(task.id)}
                        className="mt-1 h-4 w-4 shrink-0 accent-ink"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-baseline justify-between gap-2">
                          <span className="text-sm leading-snug text-ink">{task.title}</span>
                          <span
                            className={cn(
                              "shrink-0 border px-2 py-0.5 font-mono text-[0.58rem] uppercase tracking-[0.14em]",
                              PRIORITY_STYLES[task.priority] ?? PRIORITY_STYLES.low,
                            )}
                          >
                            {ACTION_PRIORITY_LABELS[task.priority]} priority
                          </span>
                        </span>
                        <span className="mt-1 block font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                          {opportunity
                            ? `Opportunity ${String(opportunity.index + 1).padStart(2, "0")} · ${opportunity.title}`
                            : "Full plan · not in the highlighted summary"}
                        </span>
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </details>
    </section>
  );
}
