"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { ActionPlan, ActionPriority, ActionTask } from "@/lib/api";
import {
  ACTION_EFFORT_LABELS,
  ACTION_PRIORITY_LABELS,
  VERIFICATION_LABELS,
  findingAnchorId,
  planFileName,
  planToMarkdown,
  startHereTasks,
  taskAnchorId,
  taskNumber,
  taskToMarkdown,
} from "@/lib/action-plan";
import { dimensionLabel } from "@/lib/analysis";
import { cn } from "@/lib/utils";

const PRIORITY_STYLES: Record<ActionPriority, string> = {
  high: "border-accent text-accent",
  medium: "border-ink-soft text-ink-soft",
  low: "border-line text-muted",
};

function PriorityChip({ priority }: { priority: ActionPriority }) {
  return (
    <span
      className={cn(
        "shrink-0 border px-2 py-0.5 font-mono text-[0.6rem] uppercase tracking-[0.16em]",
        PRIORITY_STYLES[priority],
      )}
    >
      {ACTION_PRIORITY_LABELS[priority]}
    </span>
  );
}

function Heading({
  plan,
  index,
}: {
  plan: ActionPlan | null;
  index: string;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-3">
      <div className="flex items-baseline gap-4">
        <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">{index}</span>
        <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">Action plan</h2>
      </div>
      {plan ? (
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Engine {plan.engine.version} · {plan.summary.total} task
          {plan.summary.total === 1 ? "" : "s"}
        </p>
      ) : null}
    </div>
  );
}

function Summary({ plan }: { plan: ActionPlan }) {
  const priorities: ActionPriority[] = ["high", "medium", "low"];
  return (
    <div className="mt-6 border border-line">
      <dl className="grid grid-cols-3 border-b border-line">
        {priorities.map((priority) => (
          <div key={priority} className="border-r border-line px-3 py-3 last:border-r-0">
            <dt className="font-mono text-[0.6rem] uppercase tracking-[0.16em] text-muted">
              {ACTION_PRIORITY_LABELS[priority]}
            </dt>
            <dd className="mt-1 font-mono text-xl text-ink">
              {plan.summary.by_priority[priority] ?? 0}
            </dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-4 px-4 py-3 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <div>
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Effort distribution
          </p>
          <p className="mt-1 text-sm text-ink-soft">
            Small {plan.summary.by_effort.small ?? 0} · Medium{" "}
            {plan.summary.by_effort.medium ?? 0} · Large {plan.summary.by_effort.large ?? 0}
          </p>
        </div>
        <div>
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Recommended order
          </p>
          {plan.tasks.length > 0 ? (
            <ol className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
              {plan.tasks.slice(0, 6).map((task, index) => (
                <li key={task.id} className="text-xs leading-relaxed text-ink-soft">
                  <a className="underline decoration-line underline-offset-4" href={`#${taskAnchorId(task.id)}`}>
                    {String(index + 1).padStart(2, "0")} {task.title}
                  </a>
                </li>
              ))}
              {plan.tasks.length > 6 ? (
                <li className="text-xs leading-relaxed text-muted">
                  +{plan.tasks.length - 6} more
                </li>
              ) : null}
            </ol>
          ) : (
            <p className="mt-1 text-xs text-muted">No tasks to order.</p>
          )}
        </div>
      </div>
    </div>
  );
}

function StartHere({ plan }: { plan: ActionPlan }) {
  const tasks = startHereTasks(plan);
  if (tasks.length === 0) return null;
  return (
    <div className="mt-8">
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
        Start here
      </p>
      <ol className="mt-3 grid gap-3 md:grid-cols-3">
        {tasks.map((task, index) => (
          <li key={task.id} className="border border-line p-4">
            <div className="flex items-start justify-between gap-2">
              <span className="font-mono text-[0.65rem] text-muted">
                {String(index + 1).padStart(2, "0")}
              </span>
              <PriorityChip priority={task.priority} />
            </div>
            <a
              href={`#${taskAnchorId(task.id)}`}
              className="mt-2 block text-base leading-snug text-ink underline decoration-line underline-offset-4"
            >
              {task.title}
            </a>
            <p className="mt-2 text-xs leading-relaxed text-ink-soft">{task.why_it_matters}</p>
            <p className="mt-3 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
              {ACTION_EFFORT_LABELS[task.effort]} effort · {task.evidence.length} supporting
              finding{task.evidence.length === 1 ? "" : "s"}
            </p>
          </li>
        ))}
      </ol>
    </div>
  );
}

function TaskDetails({
  plan,
  task,
  copied,
  onCopy,
}: {
  plan: ActionPlan;
  task: ActionTask;
  copied: string | null;
  onCopy: (id: string, text: string) => void;
}) {
  const byId = new Map(plan.tasks.map((item) => [item.id, item]));
  const number = taskNumber(plan, task.id);
  return (
    <details
      id={taskAnchorId(task.id)}
      className="scroll-mt-6 border-b border-line py-4 last:border-b-0"
    >
      <summary className="flex cursor-pointer flex-wrap items-baseline justify-between gap-2">
        <span className="flex min-w-0 items-baseline gap-3">
          <span className="font-mono text-[0.65rem] text-muted">
            {String(number).padStart(2, "0")}
          </span>
          <span className="text-base leading-snug text-ink">{task.title}</span>
        </span>
        <span className="flex shrink-0 items-center gap-2">
          <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
            {ACTION_EFFORT_LABELS[task.effort]}
          </span>
          <PriorityChip priority={task.priority} />
        </span>
      </summary>

      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              {dimensionLabel(task.dimension)} · why it matters
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">{task.why_it_matters}</p>
            <p className="mt-2 border-l-2 border-line pl-3 text-xs leading-relaxed text-muted">
              {task.priority_reason}
            </p>
          </div>

          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Supporting evidence
            </p>
            <ul className="mt-2 space-y-2">
              {task.evidence.map((source, index) => (
                <li
                  key={`${source.finding_id}-${source.page_url ?? index}`}
                  className="border-l-2 border-line pl-3"
                >
                  <a
                    href={`#${findingAnchorId(source.finding_id)}`}
                    className="text-sm leading-snug text-ink underline decoration-line underline-offset-4 hover:decoration-ink"
                  >
                    {source.title}
                  </a>
                  <p className="mt-0.5 break-all font-mono text-[0.6rem] text-muted">
                    {source.finding_id}
                    {source.page_url ? ` · ${source.page_url}` : ""}
                    {source.viewports.length > 0 ? ` · ${source.viewports.join(" + ")}` : ""}
                  </p>
                </li>
              ))}
            </ul>
            {task.affected_pages.length > 0 ? (
              <p className="mt-3 text-xs leading-relaxed text-muted">
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.14em]">
                  Affected pages
                </span>{" "}
                {task.affected_pages.join(", ")}
              </p>
            ) : null}
          </div>

          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Expected outcome
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink">{task.expected_outcome}</p>
            <p className="mt-2 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
              {VERIFICATION_LABELS[task.verification]}
            </p>
          </div>
        </div>

        <div className="space-y-4">
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Implementation steps
            </p>
            <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm leading-relaxed text-ink-soft">
              {task.implementation_steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </div>

          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Acceptance criteria
            </p>
            <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-ink-soft">
              {task.acceptance_criteria.map((criterion) => (
                <li key={criterion} className="flex gap-2">
                  <span aria-hidden="true" className="font-mono text-muted">
                    □
                  </span>
                  <span>{criterion}</span>
                </li>
              ))}
            </ul>
          </div>

          {task.dependencies.length > 0 ? (
            <div>
              <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
                Do after
              </p>
              <ul className="mt-1.5 space-y-1">
                {task.dependencies.map((dependency) => (
                  <li key={dependency}>
                    <a
                      href={`#${taskAnchorId(dependency)}`}
                      className="text-sm text-ink-soft underline decoration-line underline-offset-4"
                    >
                      {byId.get(dependency)?.title ?? dependency}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {task.limitations.length > 0 ? (
            <div>
              <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
                Limitations
              </p>
              <ul className="mt-1.5 space-y-1">
                {task.limitations.map((note) => (
                  <li key={note} className="text-xs leading-relaxed text-muted">
                    — {note}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onCopy(task.id, taskToMarkdown(task, number))}
          >
            {copied === task.id ? "Copied" : "Copy task"}
          </Button>
        </div>
      </div>
    </details>
  );
}

export function ActionPlanPanel({
  plan,
  index = "04",
}: {
  plan: ActionPlan | null;
  index?: string;
}) {
  const [copied, setCopied] = useState<string | null>(null);

  async function copy(id: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(id);
      window.setTimeout(() => setCopied(null), 2000);
    } catch {
      setCopied("failed");
    }
  }

  function download() {
    if (!plan) return;
    const blob = new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = planFileName(plan);
    anchor.click();
    URL.revokeObjectURL(url);
  }

  if (!plan) {
    return (
      <section className="mt-16 border-t border-line pt-5">
        <Heading plan={null} index={index} />
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-muted">
          The action plan is not available for this capture. The measured findings and the
          recommendations above are unaffected.
        </p>
      </section>
    );
  }

  return (
    <section className="mt-16 border-t border-line pt-5">
      <Heading plan={plan} index={index} />
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-soft">
        The plan turns the measured findings into ordered work. Each task keeps its evidence, says
        what to change and states how to check the result. A task can be implemented without being
        verified.
      </p>

      <Summary plan={plan} />

      {plan.tasks.length === 0 ? (
        <div className="mt-6 border border-line px-4 py-5">
          <p className="text-sm leading-relaxed text-ink-soft">
            No measured finding produced an actionable task. This is a result, not a missing
            check, and it does not mean the design is complete.
          </p>
        </div>
      ) : (
        <>
          <StartHere plan={plan} />
          <div className="mt-8">
            <div className="flex flex-wrap items-baseline justify-between gap-3">
              <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
                Full implementation plan
              </p>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => copy("plan", planToMarkdown(plan))}
                >
                  {copied === "plan" ? "Copied" : "Copy plan as Markdown"}
                </Button>
                <Button type="button" variant="outline" size="sm" onClick={download}>
                  Download plan JSON
                </Button>
              </div>
            </div>
            <div className="mt-3 border-t border-line">
              {plan.tasks.map((task) => (
                <TaskDetails
                  key={task.id}
                  plan={plan}
                  task={task}
                  copied={copied}
                  onCopy={(id, text) => void copy(id, text)}
                />
              ))}
            </div>
          </div>
        </>
      )}

      {copied === "failed" ? (
        <p className="mt-3 text-xs text-accent" role="alert">
          The browser did not allow copying. Select the task text and copy it by hand.
        </p>
      ) : null}

      {plan.limitations.length > 0 ? (
        <div className="mt-8 border-t border-line pt-4">
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Plan limitations
          </p>
          <ul className="mt-2 space-y-1">
            {plan.limitations.map((note) => (
              <li key={note} className="text-xs leading-relaxed text-muted">
                — {note}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
