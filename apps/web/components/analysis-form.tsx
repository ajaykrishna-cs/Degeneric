"use client";

import { useEffect, useId, useRef, useState } from "react";

import { Report } from "@/components/report";
import { ScreenshotReportView } from "@/components/screenshot-report";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  DesignAnalysis,
  DesignIntelligence,
  IngestionResult,
  IngestionStatusResponse,
  ScreenshotReport,
  ScreenshotStatusResponse,
} from "@/lib/api";
import {
  ApiError,
  errorMessage,
  getAnalysis,
  getIngestionResult,
  getIngestionStatus,
  getIntelligence,
  getScreenshotReport,
  getScreenshotStatus,
  startIngestion,
  startProject,
  startScreenshot,
} from "@/lib/api";
import { checkScreenshotFile, screenshotErrorMessage, fileSizeLabel } from "@/lib/screenshot";
import { checkUrl, urlErrorMessage } from "@/lib/url";

type Phase = "idle" | "starting" | "running" | "done" | "error";
type Mode = "url" | "screenshot" | "project";

const POLL_INTERVAL_MS = 1200;
const CLIENT_TIMEOUT_MS = 120_000;

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export function AnalysisForm() {
  const inputId = useId();
  const fileId = useId();
  const [mode, setMode] = useState<Mode>("url");
  const [value, setValue] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [status, setStatus] = useState<IngestionStatusResponse | ScreenshotStatusResponse | null>(
    null,
  );
  const [result, setResult] = useState<IngestionResult | null>(null);
  const [analysis, setAnalysis] = useState<DesignAnalysis | null>(null);
  const [intelligence, setIntelligence] = useState<DesignIntelligence | null>(null);
  const [shotReport, setShotReport] = useState<ScreenshotReport | null>(null);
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

  // The preview points at a local object URL, revoked when the file changes.
  useEffect(() => {
    if (!file) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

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

  function clearResults() {
    setStatus(null);
    setResult(null);
    setAnalysis(null);
    setIntelligence(null);
    setShotReport(null);
    setError(null);
  }

  async function runAnalysis(url: string) {
    const token = tokenRef.current + 1;
    tokenRef.current = token;
    setPhase("starting");
    clearResults();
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

  async function runScreenshot(selected: File) {
    const token = tokenRef.current + 1;
    tokenRef.current = token;
    setPhase("starting");
    clearResults();
    setElapsed(0);
    setStartedAt(Date.now());

    try {
      let current = await startScreenshot(selected);
      if (tokenRef.current !== token) return;
      setStatus(current);
      setPhase("running");

      const deadline = Date.now() + CLIENT_TIMEOUT_MS;
      while (current.status === "queued" || current.status === "processing") {
        if (Date.now() > deadline) {
          throw new ApiError(
            "CLIENT_TIMEOUT",
            0,
            "The image is taking longer than expected. Try again.",
          );
        }
        await delay(POLL_INTERVAL_MS);
        if (tokenRef.current !== token) return;
        current = await getScreenshotStatus(current.id);
        if (tokenRef.current !== token) return;
        setStatus(current);
      }

      if (current.status === "failed") {
        setError(errorMessage(current.error?.code ?? "INTERNAL_ERROR", current.error?.message));
        setPhase("error");
        return;
      }

      const report = await getScreenshotReport(current.id);
      if (tokenRef.current !== token) return;
      setShotReport(report);
      setAnalysis(report.analysis);
      setIntelligence(report.intelligence);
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

  async function runProject(selected: File) {
    const token = tokenRef.current + 1;
    tokenRef.current = token;
    setPhase("starting");
    clearResults();
    setElapsed(0);
    setStartedAt(Date.now());
    try {
      let current = await startProject(selected);
      if (tokenRef.current !== token) return;
      setStatus(current);
      setPhase("running");
      const deadline = Date.now() + CLIENT_TIMEOUT_MS;
      while (current.status === "queued" || current.status === "processing") {
        if (Date.now() > deadline) {
          throw new ApiError(
            "CLIENT_TIMEOUT",
            0,
            "The analysis is taking longer than expected. Try again.",
          );
        }
        await delay(POLL_INTERVAL_MS);
        if (tokenRef.current !== token) return;
        current = await getIngestionStatus(current.id);
        setStatus(current);
      }
      if (current.status === "failed") {
        setError(
          errorMessage(current.error?.code ?? "ANALYSIS_UNAVAILABLE", current.error?.message),
        );
        setPhase("error");
        return;
      }
      setResult(await getIngestionResult(current.id));
      try { setAnalysis(await getAnalysis(current.id)); } catch { setAnalysis(null); }
      try { setIntelligence(await getIntelligence(current.id)); } catch { setIntelligence(null); }
      setPhase("done");
    } catch (caught) {
      if (tokenRef.current !== token) return;
      setError(
        caught instanceof ApiError
          ? errorMessage(caught.code, caught.message)
          : "The project could not be analysed.",
      );
      setPhase("error");
    }
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (mode === "screenshot" || mode === "project") {
      if (!file) {
        setError(mode === "screenshot" ? screenshotErrorMessage("empty") : "Choose a ZIP project first.");
        setPhase("error");
        return;
      }
      if (mode === "screenshot") {
        const checked = checkScreenshotFile(file);
        if (!checked.ok) {
          setError(screenshotErrorMessage(checked.reason));
          setPhase("error");
          return;
        }
        void runScreenshot(file);
      } else void runProject(file);
      return;
    }
    const checked = checkUrl(value);
    if (!checked.ok) {
      setError(urlErrorMessage(checked.reason));
      setPhase("error");
      return;
    }
    setValue(checked.url);
    void runAnalysis(checked.url);
  }

  async function chooseFile(next: File | null) {
    if (busy) return;
    setError(null);
    if (!next) {
      setFile(null);
      setPhase("idle");
      return;
    }
    if (mode === "screenshot") {
      const checked = checkScreenshotFile(next);
      if (!checked.ok) {
        setFile(null);
        setError(screenshotErrorMessage(checked.reason));
        setPhase("error");
        return;
      }
    } else if (!next.name.toLowerCase().endsWith(".zip") || next.size > 20 * 1024 * 1024) {
      setFile(null);
      setError("Choose a ZIP archive up to 20 MB.");
      setPhase("error");
      return;
    } else {
      const signature = new Uint8Array(await next.slice(0, 4).arrayBuffer());
      const validZip =
        signature[0] === 0x50 &&
        signature[1] === 0x4b &&
        ((signature[2] === 0x03 && signature[3] === 0x04) ||
          (signature[2] === 0x05 && signature[3] === 0x06) ||
          (signature[2] === 0x07 && signature[3] === 0x08));
      if (!validZip) {
        setFile(null);
        setError("The selected file is not a valid ZIP archive.");
        setPhase("error");
        return;
      }
    }
    setFile(next);
    setPhase("idle");
  }

  function switchMode(next: Mode) {
    if (busy || next === mode) return;
    tokenRef.current += 1;
    setMode(next);
    setFile(null);
    clearResults();
    setPhase("idle");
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
    clearResults();
    setValue("");
    setFile(null);
    setElapsed(0);
  }

  const progressTitle =
    mode === "screenshot" ? "Reading the image" : mode === "project" ? "Inspecting project" : status ? "Capturing" : "Connecting";
  const progressDetail =
    status && "message" in status && status.message
      ? status.message
      : mode === "screenshot"
        ? (file?.name ?? "")
        : (status && "original_url" in status ? status.original_url : "");

  return (
    <div>
      <div role="tablist" aria-label="Input type" className="flex gap-6 border-b border-line">
        {(
          [
            ["url", "Analyse URL"],
            ["screenshot", "Analyse screenshot"],
            ["project", "Analyse project"],
          ] as [Mode, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={mode === key}
            onClick={() => switchMode(key)}
            disabled={busy}
            className={
              mode === key
                ? "-mb-px border-b-2 border-accent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink"
                : "-mb-px border-b-2 border-transparent pb-2 font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted hover:text-ink"
            }
          >
            {label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} noValidate className="border-t border-line pt-5">
        {mode === "url" ? (
          <>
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
          </>
        ) : (
          <>
            <label
              htmlFor={fileId}
              className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted"
            >
              {mode === "project" ? "Website project ZIP" : "Screenshot"}
            </label>
            <div
              onDragOver={(event) => {
                event.preventDefault();
                if (!busy) setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                const dropped = event.dataTransfer.files?.[0];
                if (dropped) chooseFile(dropped);
              }}
              className={
                dragging
                  ? "mt-3 border border-dashed border-accent bg-accent/5 px-4 py-6"
                  : "mt-3 border border-dashed border-line px-4 py-6"
              }
            >
              <input
                id={fileId}
                name="screenshot"
                type="file"
                accept={mode === "screenshot" ? "image/png,image/jpeg,image/webp" : ".zip,application/zip"}
                className="sr-only"
                disabled={busy}
                onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
              />
              {file ? (
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
                  {mode === "screenshot" && preview ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={preview}
                      alt={`Preview of ${file.name}`}
                      className="max-h-40 w-auto max-w-full border border-line bg-paper-deep/60 object-contain"
                    />
                  ) : null}
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm text-ink">{file.name}</p>
                    <p className="mt-1 font-mono text-[0.65rem] uppercase tracking-[0.14em] text-muted">
                      {fileSizeLabel(file.size)}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <Button asChild type="button" variant="outline" size="sm">
                        <label htmlFor={fileId} className="cursor-pointer">
                          Replace
                        </label>
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => chooseFile(null)}
                        disabled={busy}
                      >
                        Clear
                      </Button>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="text-center">
                  <p className="text-sm text-ink-soft">Drop {mode === "project" ? "a ZIP project" : "an image"} here, or choose a file.</p>
                  <p className="mt-1 text-xs text-muted">{mode === "project" ? "ZIP · up to 20 MB" : "PNG, JPEG or WebP · up to 5 MB"}</p>
                  <div className="mt-4 flex justify-center">
                    <Button asChild type="button" variant="outline" size="sm">
                      <label htmlFor={fileId} className="cursor-pointer">
                        {mode === "project" ? "Choose ZIP" : "Choose image"}
                      </label>
                    </Button>
                  </div>
                </div>
              )}
            </div>
            <div className="mt-3 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <p
                className={error ? "text-sm text-accent" : "text-sm text-muted"}
                role={error ? "alert" : undefined}
              >
                {error ?? (mode === "project"
                    ? "Source files are inspected without running project code. Runtime and responsive checks are unavailable."
                    : "Only the image is analysed. Markup, alt text and behaviour cannot be read.")}
              </p>
              <Button type="submit" className="shrink-0" disabled={busy || !file}>
                {busy ? "Analysing…" : mode === "project" ? "Analyse project" : "Analyse image"}
              </Button>
            </div>
          </>
        )}
      </form>

      <div aria-live="polite" className="min-h-1">
        {busy ? (
          <ProcessingPanel
            title={progressTitle}
            detail={progressDetail}
            status={status}
            elapsed={elapsed}
            onCancel={cancel}
          />
        ) : null}
      </div>

      {phase === "done" ? (
        <div ref={reportRef} className="scroll-mt-6">
          {shotReport ? (
            <ScreenshotReportView report={shotReport} onReset={reset} />
          ) : result ? (
            <Report
              result={result}
              analysis={analysis}
              intelligence={intelligence}
              onReset={reset}
            />
          ) : null}
        </div>
      ) : null}

      {phase === "error" && !busy ? (
        <div className="mt-8 border border-accent/40 bg-accent/5 px-5 py-4">
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
            {mode === "screenshot" ? "Image stopped" : "Capture stopped"}
          </p>
          <p className="mt-2 max-w-xl text-sm text-ink-soft">
            {mode === "screenshot"
              ? "Nothing was analysed. Check the image and try again."
              : "Nothing was analysed. Check the address or try another site."}
          </p>
        </div>
      ) : null}
    </div>
  );
}

function ProcessingPanel({
  title,
  detail,
  status,
  elapsed,
  onCancel,
}: {
  title: string;
  detail: string;
  status: IngestionStatusResponse | ScreenshotStatusResponse | null;
  elapsed: number;
  onCancel: () => void;
}) {
  const progress = status?.progress ?? 0;
  return (
    <section className="mt-8 border border-line bg-paper-deep/50">
      <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line px-5 py-4">
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink">{title}</p>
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
          aria-label="Analysis progress"
        >
          <div
            className="h-full bg-accent transition-[width] duration-500 ease-out"
            style={{ width: `${Math.max(progress, 2)}%` }}
          />
        </div>
        <p className="mt-4 text-sm text-ink-soft">
          {status?.message ?? "Checking the input and starting the analysis."}
        </p>
        <p className="mt-1 break-all font-mono text-[0.65rem] text-muted">{detail}</p>
        <div className="mt-5">
          <Button type="button" variant="outline" size="sm" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </div>
    </section>
  );
}
