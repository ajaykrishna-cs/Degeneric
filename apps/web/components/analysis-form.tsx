"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Report } from "@/components/report";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  DesignAnalysis,
  DesignIntelligence,
  IngestionResult,
  IngestionStatusResponse,
} from "@/lib/api";
import {
  ApiError,
  errorMessage,
  getAnalysis,
  getIngestionResult,
  getIngestionStatus,
  getIntelligence,
  startIngestion,
} from "@/lib/api";
import { checkUrl, urlErrorMessage } from "@/lib/url";

type Phase = "idle" | "starting" | "running" | "done" | "error";

const POLL_INTERVAL_MS = 1200;
const CLIENT_TIMEOUT_MS = 120_000;

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export function AnalysisForm() {
  const inputId = useId();
  const [value, setValue] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [status, setStatus] = useState<IngestionStatusResponse | null>(null);
  const [result, setResult] = useState<IngestionResult | null>(null);
  const [analysis, setAnalysis] = useState<DesignAnalysis | null>(null);
  const [intelligence, setIntelligence] = useState<DesignIntelligence | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [startedAt, setStartedAt] = useState(0);

  const tokenRef = useRef(0);
  const reportRef = useRef<HTMLDivElement | null>(null);
  const busy = phase === "starting" || phase === "running";

  useEffect(() => {
    return () => {
      tokenRef.current += 1;
    };
  }, []);

  useEffect(() => {
    if (!busy) return;
    const id = window.setInterval(() => {
      setElapsed(Math.floor((Date.now() - startedAt) / 1000));
    }, 500);
    return () => window.clearInterval(id);
  }, [busy, startedAt]);

  useEffect(() => {
    if (phase === "done" && reportRef.current) {
      reportRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [phase]);

  async function runAnalysis(url: string) {
    const token = tokenRef.current + 1;
    tokenRef.current = token;
    setPhase("starting");
    setStatus(null);
    setResult(null);
    setAnalysis(null);
    setIntelligence(null);
    setError(null);
    setElapsed(0);
    setStartedAt(Date.now());

    try {
      let current = await startIngestion(url);
      if (tokenRef.current !== token) return;
      setStatus(current);
      setPhase("running");

      const deadline = Date.now() + CLIENT_TIMEOUT_MS;
      while (current.status === "queued" || current.status === "processing") {
        if (Date.now() > deadline) {
          throw new ApiError(
            "CLIENT_TIMEOUT",
            0,
            "The capture is taking longer than expected. Try again.",
          );
        }
        await delay(POLL_INTERVAL_MS);
        if (tokenRef.current !== token) return;
        current = await getIngestionStatus(current.id);
        if (tokenRef.current !== token) return;
        setStatus(current);
      }

      if (current.status === "failed") {
        setError(errorMessage(current.error?.code ?? "INTERNAL_ERROR", current.error?.message));
        setPhase("error");
        return;
      }

      const data = await getIngestionResult(current.id);
      if (tokenRef.current !== token) return;
      setResult(data);

      // The analysis is built when the capture completes. A failure here must
      // not hide the captured evidence, so it is reported separately.
      try {
        const findings = await getAnalysis(current.id);
        if (tokenRef.current !== token) return;
        setAnalysis(findings);
      } catch {
        if (tokenRef.current !== token) return;
        setAnalysis(null);
      }

      // Recommendations are separate again: a failure here leaves the
      // measured findings and the captured evidence in place.
      try {
        const report = await getIntelligence(current.id);
        if (tokenRef.current !== token) return;
        setIntelligence(report);
      } catch {
        if (tokenRef.current !== token) return;
        setIntelligence(null);
      }
      setPhase("done");
    } catch (caught) {
      if (tokenRef.current !== token) return;
      setError(
        caught instanceof ApiError
          ? errorMessage(caught.code, caught.message)
          : "Something went wrong. Try again.",
      );
      setPhase("error");
    }
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const checked = checkUrl(value);
    if (!checked.ok) {
      setError(urlErrorMessage(checked.reason));
      setPhase("error");
      return;
    }
    setValue(checked.url);
    void runAnalysis(checked.url);
  }

  function cancel() {
    tokenRef.current += 1;
    setPhase("idle");
    setStatus(null);
    setError(null);
  }

  function reset() {
    tokenRef.current += 1;
    setPhase("idle");
    setStatus(null);
    setResult(null);
    setAnalysis(null);
    setIntelligence(null);
    setError(null);
    setValue("");
    setElapsed(0);
  }

  return (
    <div>
      <form onSubmit={handleSubmit} noValidate className="border-t border-line pt-5">
        <label
          htmlFor={inputId}
          className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted"
        >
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
            inputMode="url"
            disabled={busy}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? `${inputId}-error` : `${inputId}-hint`}
          />
          <Button type="submit" className="shrink-0 sm:mb-1" disabled={busy}>
            {busy ? "Analysing…" : "Analyse"}
          </Button>
        </div>
        <div className="mt-3 min-h-6">
          {error ? (
            <p id={`${inputId}-error`} className="text-sm text-accent" role="alert">
              {error}
            </p>
          ) : (
            <p id={`${inputId}-hint`} className="text-sm text-muted">
              A public page is rendered in a real browser at desktop and mobile sizes. Captures
              expire after one hour.
            </p>
          )}
        </div>
      </form>

      <div aria-live="polite" className="min-h-1">
        {busy ? (
          <ProcessingPanel status={status} elapsed={elapsed} onCancel={cancel} />
        ) : null}
      </div>

      {result && phase === "done" ? (
        <div ref={reportRef} className="scroll-mt-6">
          <Report
            result={result}
            analysis={analysis}
            intelligence={intelligence}
            onReset={reset}
          />
        </div>
      ) : null}

      {phase === "error" && !busy ? (
        <div className="mt-8 border border-accent/40 bg-accent/5 px-5 py-4">
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
            Capture stopped
          </p>
          <p className="mt-2 max-w-xl text-sm text-ink-soft">
            Nothing was analysed. Check the address or try another site.
          </p>
        </div>
      ) : null}
    </div>
  );
}

function ProcessingPanel({
  status,
  elapsed,
  onCancel,
}: {
  status: IngestionStatusResponse | null;
  elapsed: number;
  onCancel: () => void;
}) {
  const progress = status?.progress ?? 0;
  return (
    <section className="mt-8 border border-line bg-paper-deep/50">
      <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line px-5 py-4">
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink">
          {status ? "Capturing" : "Connecting"}
        </p>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          {String(Math.round(progress)).padStart(2, "0")}% · {elapsed}s
        </p>
      </div>
      <div className="px-5 py-5">
        <div
          className="h-0.5 w-full bg-line"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(progress)}
          aria-label="Capture progress"
        >
          <div
            className="h-full bg-accent transition-[width] duration-500 ease-out"
            style={{ width: `${Math.max(progress, 2)}%` }}
          />
        </div>
        <p className="mt-4 text-sm text-ink-soft">
          {status?.message ?? "Checking the address and starting the browser."}
        </p>
        <p className="mt-1 break-all font-mono text-[0.65rem] text-muted">
          {status?.original_url ?? ""}
        </p>
        <div className="mt-5">
          <Button type="button" variant="outline" size="sm" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </div>
    </section>
  );
}
