"use client";

import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  ApiError,
  errorMessage,
  getImprovementPrompt,
  type ImprovementPrompt,
  type ImprovementReport,
} from "@/lib/api";
import {
  selectionError,
  type ImprovementSelectionController,
} from "@/lib/improvement-selection";
import { cn } from "@/lib/utils";

const MODE_LABELS = {
  conservative: "Conservative",
  ambitious: "Ambitious",
} as const;

export interface MasterPromptPage {
  label: string;
  url: string;
}

function reportKey(report: ImprovementReport): string {
  return [
    report.id,
    report.source.job_id ?? "",
    report.source.job_ids.join(","),
    report.source.label,
  ].join("|");
}

async function copyText(text: string): Promise<void> {
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  if (typeof document === "undefined") {
    throw new Error("Copy is not available in this environment.");
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  try {
    const copied = document.execCommand?.("copy");
    if (copied === false) throw new Error("Copy was rejected.");
  } finally {
    area.remove();
  }
}

export function MasterPromptPanel({
  report,
  selection,
  title,
  subtitle,
  pages = [],
  projectFiles = [],
}: {
  report: ImprovementReport;
  selection: ImprovementSelectionController;
  title?: string;
  subtitle?: string | null;
  pages?: MasterPromptPage[];
  projectFiles?: string[];
}) {
  const identity = reportKey(report);
  const [prompt, setPrompt] = useState<ImprovementPrompt | null>(null);
  const [generatedFor, setGeneratedFor] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setPrompt(null);
    setGeneratedFor(null);
    setError(null);
    setCopied(false);
  }, [identity]);

  const signature = `${selection.mode}:${selection.selectedIds.join(",")}`;
  const outdated = prompt !== null && generatedFor !== signature;
  const tooMany = selectionError(selection.selectedIds);
  const empty = selection.selectedIds.length === 0;
  const disabled = loading || empty || Boolean(tooMany);

  const modeLabel = MODE_LABELS[selection.mode];
  const selectedPreview = useMemo(
    () =>
      report.action_plan.tasks.filter((task) =>
        selection.selectedIds.includes(task.id),
      ),
    [report.action_plan.tasks, selection.selectedIds],
  );

  async function generate() {
    if (disabled) return;
    setLoading(true);
    setError(null);
    setCopied(false);
    const requestedFor = signature;
    try {
      const generated = await getImprovementPrompt({
        source: report.source,
        action_plan: report.action_plan,
        mode: selection.mode,
        selected_task_ids: selection.selectedIds,
        intelligence: report.intelligence,
        page_labels: pages.slice(0, 5).map((page) => page.url),
        inspected_files: projectFiles.slice(0, 30),
        // Only a rendered URL or a source project has a real page title.
        // A screenshot's filename or a multi-page label is not website data.
        page_title:
          title &&
          (report.source.input_type === "url" ||
            report.source.input_type === "project")
            ? title.slice(0, 300)
            : null,
        page_description:
          subtitle &&
          (report.source.input_type === "url" ||
            report.source.input_type === "project")
            ? subtitle.slice(0, 1000)
            : null,
      });
      setPrompt(generated);
      setGeneratedFor(requestedFor);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? errorMessage(caught.code, caught.message)
          : "The master prompt could not be generated. Try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function copy() {
    if (!prompt) return;
    setError(null);
    try {
      await copyText(prompt.markdown);
      setCopied(true);
    } catch {
      setCopied(false);
      setError("The prompt could not be copied. Select the text and copy it manually.");
    }
  }

  return (
    <section className="mt-10 border-t border-line pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="font-serif text-2xl leading-tight text-ink">Master prompt</h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Generate, then copy to a coding agent
        </p>
      </div>
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
        Generate one coordinated implementation prompt from the selected tasks. Degeneric does
        not edit your website; the external coding agent must inspect the repository and verify
        the result.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 border border-line px-4 py-3">
        <p className="text-sm leading-relaxed text-ink-soft">
          Mode <strong className="font-mono text-ink">{modeLabel}</strong> ·{" "}
          <strong className="font-mono text-ink">{selection.selectedIds.length}</strong> task
          {selection.selectedIds.length === 1 ? "" : "s"} selected
        </p>
        <Button type="button" size="sm" onClick={generate} disabled={disabled}>
          {loading
            ? "Generating…"
            : prompt
              ? "Regenerate master prompt"
              : "Generate master prompt"}
        </Button>
      </div>

      {empty ? (
        <p className="mt-3 text-sm leading-relaxed text-muted">
          Select at least one improvement before generating a master prompt.
        </p>
      ) : null}
      {tooMany ? (
        <p role="alert" className="mt-3 border border-accent/40 bg-accent/5 px-3 py-2 text-sm text-accent">
          {tooMany}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-3 border border-accent/40 bg-accent/5 px-3 py-2 text-sm text-accent">
          {error}
        </p>
      ) : null}

      {selectedPreview.length > 0 ? (
        <details className="mt-3">
          <summary className="cursor-pointer font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink">
            Selected tasks in this prompt
          </summary>
          <ul className="mt-2 space-y-1">
            {selectedPreview.map((task) => (
              <li key={task.id} className="text-sm leading-relaxed text-ink-soft">
                — {task.title}
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      {outdated ? (
        <p
          role="status"
          className="mt-4 border border-line bg-paper-deep/40 px-3 py-2 text-sm leading-relaxed text-ink-soft"
        >
          The selection or mode changed after this prompt was generated. Regenerate it before
          copying so the prompt matches the latest choice.
        </p>
      ) : null}

      {prompt ? (
        <div className="mt-5 border border-line">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <p className="font-mono text-[0.62rem] uppercase tracking-[0.14em] text-muted">
                {prompt.character_count.toLocaleString("en-US")} characters
              </p>
              <span
                className={cn(
                  "border px-2 py-0.5 font-mono text-[0.58rem] uppercase tracking-[0.14em]",
                  prompt.truncated ? "border-accent text-accent" : "border-line text-muted",
                )}
              >
                {prompt.truncated ? "Supporting evidence shortened" : "Full evidence included"}
              </span>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={copy}>
              {copied ? "Copied" : "Copy prompt"}
            </Button>
          </div>
          {prompt.truncated ? (
            <p className="border-b border-line px-4 py-2 text-xs leading-relaxed text-muted">
              The prompt was shortened to fit the 40,000-character limit. Every selected task,
              its acceptance criteria and the mode are still included.
            </p>
          ) : null}
          <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap break-words px-4 py-4 font-mono text-[0.72rem] leading-relaxed text-ink-soft">
            {prompt.markdown}
          </pre>
        </div>
      ) : (
        <p className="mt-5 border border-dashed border-line px-4 py-5 text-sm leading-relaxed text-muted">
          No master prompt has been generated for this selection yet.
        </p>
      )}
    </section>
  );
}
