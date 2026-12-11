"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { checkUrl, urlErrorMessage } from "@/lib/url";

const PREVIEW_ROWS = [
  "Visual identity",
  "Typography",
  "Layout",
  "Colour",
  "Components",
  "Imagery",
  "Content presentation",
  "Responsiveness",
  "Accessibility",
];

export function AnalysisForm() {
  const inputId = useId();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submittedUrl, setSubmittedUrl] = useState<string | null>(null);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = checkUrl(value);
    if (!result.ok) {
      setSubmittedUrl(null);
      setError(urlErrorMessage(result.reason));
      return;
    }
    setError(null);
    setSubmittedUrl(result.url);
  }

  function reset() {
    setValue("");
    setError(null);
    setSubmittedUrl(null);
  }

  return (
    <div>
      <form onSubmit={handleSubmit} noValidate className="border-t border-line pt-5">
        <label htmlFor={inputId} className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          Website address
        </label>
        <div className="mt-3 flex flex-col gap-4 sm:flex-row sm:items-end sm:gap-6">
          <Input
            id={inputId}
            name="url"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="your-site.com"
            autoComplete="url"
            spellCheck={false}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? `${inputId}-error` : undefined}
          />
          <Button type="submit" className="shrink-0 sm:mb-1">
            Analyse
          </Button>
        </div>
        <div className="mt-3 min-h-6">
          {error ? (
            <p id={`${inputId}-error`} className="text-sm text-accent" role="alert">
              {error}
            </p>
          ) : (
            <p className="text-sm text-muted">
              Analysis is not connected yet. This page shows the report shape it will return.
            </p>
          )}
        </div>
      </form>

      {submittedUrl ? <ReportPreview url={submittedUrl} onReset={reset} /> : null}
    </div>
  );
}

function ReportPreview({ url, onReset }: { url: string; onReset: () => void }) {
  return (
    <section aria-live="polite" className="mt-12 border border-line bg-paper-deep/60">
      <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line px-5 py-4">
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          Report preview
        </p>
        <p className="break-all font-mono text-xs text-ink-soft">{url}</p>
      </div>

      <div className="px-5 py-6">
        <p className="max-w-xl text-lg leading-snug text-ink">
          No analysis has run. The engine arrives in later phases, so this preview is empty by
          design.
        </p>
        <p className="mt-2 max-w-xl text-sm text-muted">
          Each row below becomes a dimension with findings, evidence, priority and effort.
        </p>

        <ul className="mt-6 border-t border-line">
          {PREVIEW_ROWS.map((row, index) => (
            <li
              key={row}
              className="flex items-baseline justify-between gap-4 border-b border-line py-2.5"
            >
              <span className="text-sm text-ink-soft">
                <span className="mr-3 font-mono text-[0.65rem] text-muted">
                  {String(index + 1).padStart(2, "0")}
                </span>
                {row}
              </span>
              <span className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
                Pending
              </span>
            </li>
          ))}
        </ul>

        <div className="mt-6">
          <Button type="button" variant="outline" size="sm" onClick={onReset}>
            Clear
          </Button>
        </div>
      </div>
    </section>
  );
}
