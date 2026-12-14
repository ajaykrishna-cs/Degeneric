"use client";

import { useEffect, useId, useRef, useState } from "react";

import { ImprovementReportView } from "@/components/improvement-report";
import { Report } from "@/components/report";
import { MultiPageReport } from "@/components/multi-page-report";
import { ReportShell } from "@/components/report-shell";
import { ScreenshotReportView } from "@/components/screenshot-report";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  ActionPlan,
  DesignAnalysis,
  DesignIntelligence,
  ImprovementReport,
  ImprovementReportRequest,
  IngestionResult,
  IngestionStatusResponse,
  MultiPageResult,
  ScreenshotReport,
  ScreenshotStatusResponse,
} from "@/lib/api";
import {
  ApiError,
  errorMessage,
  getActionPlan,
  getAnalysis,
  getImprovementReport,
  getIngestionResult,
  getIngestionStatus,
  getIntelligence,
  getScreenshotReport,
  getScreenshotStatus,
  startIngestion,
  startMultiAnalysis,
  startProject,
  startScreenshot,
} from "@/lib/api";
import { useImprovementSelection } from "@/lib/improvement-selection";
import { checkScreenshotFile, screenshotErrorMessage, fileSizeLabel } from "@/lib/screenshot";
import { checkUrl, urlErrorMessage } from "@/lib/url";

type Phase = "idle" | "starting" | "running" | "done" | "error";
type Mode = "url" | "screenshot" | "project" | "multi";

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
  const [multiResult, setMultiResult] = useState<MultiPageResult | null>(null);
  const [multiUrls, setMultiUrls] = useState("");
  const [analysis, setAnalysis] = useState<DesignAnalysis | null>(null);
  const [intelligence, setIntelligence] = useState<DesignIntelligence | null>(null);
  const [actionPlan, setActionPlan] = useState<ActionPlan | null>(null);
  const [improvementReport, setImprovementReport] = useState<ImprovementReport | null>(null);
  const [improvementError, setImprovementError] = useState<string | null>(null);
  const [shotReport, setShotReport] = useState<ScreenshotReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [startedAt, setStartedAt] = useState(0);

  const tokenRef = useRef(0);
  const multiAbortRef = useRef<AbortController | null>(null);
  const reportRef = useRef<HTMLDivElement | null>(null);
  const busy = phase === "starting" || phase === "running";
  const improvementSelection = useImprovementSelection(improvementReport);

  useEffect(() => {
    return () => {
      tokenRef.current += 1;
      multiAbortRef.current?.abort();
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
    setMultiResult(null);
    setAnalysis(null);
    setIntelligence(null);
    setActionPlan(null);
    setImprovementReport(null);
    setImprovementError(null);
    setShotReport(null);
    setError(null);
  }

  async function loadImprovementReport(
    payload: ImprovementReportRequest,
    token: number,
  ) {
    try {
      const report = await getImprovementReport(payload);
      if (tokenRef.current !== token) return;
      setImprovementReport(report);
      setImprovementError(null);
    } catch (caught) {
      if (tokenRef.current !== token) return;
      setImprovementReport(null);
      setImprovementError(
        caught instanceof ApiError
          ? caught.message
          : "The concise improvement report could not be built from this analysis.",
      );
    }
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
      let findings: DesignAnalysis | null = null;
      try {
        findings = await getAnalysis(current.id);
        if (tokenRef.current !== token) return;
        setAnalysis(findings);
      } catch {
        if (tokenRef.current !== token) return;
        setAnalysis(null);
      }

      // Recommendations are separate again: a failure here leaves the
      // measured findings and the captured evidence in place.
      let reasoning: DesignIntelligence | null = null;
      try {
        reasoning = await getIntelligence(current.id);
        if (tokenRef.current !== token) return;
        setIntelligence(reasoning);
      } catch {
        if (tokenRef.current !== token) return;
        setIntelligence(null);
      }

      // The action plan is separate again: a failure leaves the findings and
      // recommendations in place. The concise report is optional too.
      let plan: ActionPlan | null = null;
      try {
        plan = await getActionPlan(current.id);
        if (tokenRef.current !== token) return;
        setActionPlan(plan);
      } catch {
        if (tokenRef.current !== token) return;
        setActionPlan(null);
      }
      if (plan) {
        await loadImprovementReport(
          {
            source: {
              input_type: "url",
              job_id: current.id,
              job_ids: [],
              label: data.website.final_url,
            },
            action_plan: plan,
            analysis: findings,
            intelligence: reasoning,
          },
          token,
        );
      } else {
        setImprovementReport(null);
        setImprovementError(
          "The action plan is not available, so the concise report could not be built.",
        );
      }
      if (tokenRef.current !== token) return;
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
      setActionPlan(report.action_plan);
      if (report.action_plan) {
        await loadImprovementReport(
          {
            source: {
              input_type: "screenshot",
              job_id: report.id,
              job_ids: [],
              label: report.asset.filename,
            },
            action_plan: report.action_plan,
            analysis: report.analysis,
            intelligence: report.intelligence,
          },
          token,
        );
      } else {
        setImprovementReport(null);
        setImprovementError(
          "The action plan is not available, so the concise report could not be built.",
        );
      }
      if (tokenRef.current !== token) return;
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
      const data = await getIngestionResult(current.id);
      if (tokenRef.current !== token) return;
      setResult(data);
      let findings: DesignAnalysis | null = null;
      try {
        findings = await getAnalysis(current.id);
        if (tokenRef.current !== token) return;
        setAnalysis(findings);
      } catch {
        if (tokenRef.current !== token) return;
        setAnalysis(null);
      }
      let reasoning: DesignIntelligence | null = null;
      try {
        reasoning = await getIntelligence(current.id);
        if (tokenRef.current !== token) return;
        setIntelligence(reasoning);
      } catch {
        if (tokenRef.current !== token) return;
        setIntelligence(null);
      }
      let plan: ActionPlan | null = null;
      try {
        plan = await getActionPlan(current.id);
        if (tokenRef.current !== token) return;
        setActionPlan(plan);
      } catch {
        if (tokenRef.current !== token) return;
        setActionPlan(null);
      }
      if (plan) {
        await loadImprovementReport(
          {
            source: {
              input_type: "project",
              job_id: current.id,
              job_ids: [],
              label: selected.name,
            },
            action_plan: plan,
            analysis: findings,
            intelligence: reasoning,
            inspected_files: findings?.project_pages ?? [],
          },
          token,
        );
      } else {
        setImprovementReport(null);
        setImprovementError(
          "The action plan is not available, so the concise report could not be built.",
        );
      }
      if (tokenRef.current !== token) return;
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

  async function runMultiAnalysis(urls: string[]) {
    const token = tokenRef.current + 1;
    tokenRef.current = token;
    setPhase("starting");
    clearResults();
    setElapsed(0);
    setStartedAt(Date.now());
    const controller = new AbortController();
    multiAbortRef.current = controller;
    try {
      setPhase("running");
      const report = await startMultiAnalysis(urls, controller.signal);
      if (tokenRef.current !== token) return;
      setMultiResult(report);
      setActionPlan(report.action_plan);
      if (report.action_plan) {
        await loadImprovementReport(
          {
            source: {
              input_type: "multi_page",
              job_id: null,
              job_ids: report.pages.map((page) => page.result.id),
              label: `${report.pages.length} pages`,
            },
            action_plan: report.action_plan,
            analysis: null,
            intelligence: null,
            page_labels: report.pages.map(
              (page) => page.result.website.final_url,
            ),
          },
          token,
        );
      } else {
        setImprovementReport(null);
        setImprovementError(
          "The action plan is not available, so the concise report could not be built.",
        );
      }
      if (tokenRef.current !== token) return;
      setPhase("done");
    } catch (caught) {
      if (tokenRef.current !== token) return;
      setError(
        caught instanceof ApiError
          ? caught.code === "NETWORK_ERROR" ? "The multi-page request was interrupted or the API could not be reached." : caught.message
          : "The pages could not be compared. Try again.",
      );
      setPhase("error");
    } finally {
      if (multiAbortRef.current === controller) multiAbortRef.current = null;
    }
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (mode === "multi") {
      const urls = multiUrls.split(/\r?\n/).map((url) => url.trim()).filter(Boolean);
      if (urls.length < 2 || urls.length > 5) {
        setError("Enter between 2 and 5 page URLs, one per line.");
        setPhase("error");
        return;
      }
      void runMultiAnalysis(urls);
      return;
    }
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
    multiAbortRef.current?.abort();
    setMode(next);
    setFile(null);
    clearResults();
    setPhase("idle");
  }

  function cancel() {
    tokenRef.current += 1;
    multiAbortRef.current?.abort();
    setPhase("idle");
    setStatus(null);
    setError(null);
  }

  function reset() {
    tokenRef.current += 1;
    multiAbortRef.current?.abort();
    setPhase("idle");
    clearResults();
    setValue("");
    setFile(null);
    setElapsed(0);
  }

  const progressTitle =
    mode === "multi"
      ? "Comparing pages"
      : mode === "screenshot"
        ? "Reading the image"
        : mode === "project"
          ? "Inspecting project"
          : status
            ? "Capturing"
            : "Connecting";
  const progressDetail =
    status && "message" in status && status.message
      ? status.message
      : mode === "multi"
        ? `${multiUrls.split(/\r?\n/).filter((url) => url.trim()).length} pages submitted`
        : mode === "screenshot"
        ? (file?.name ?? "")
        : (status && "original_url" in status ? status.original_url : "");

  return (
    <div>
      <div role="tablist" aria-label="Input type" className="flex flex-wrap gap-x-6 border-b border-line">
        {(
          [
            ["url", "Analyse URL"],
            ["screenshot", "Analyse screenshot"],
            ["project", "Analyse project"],
            ["multi", "Multi-page URLs"],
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
        ) : mode === "multi" ? (
          <>
            <label htmlFor={`${inputId}-multi`} className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
              Multi-page URL analysis
            </label>
            <textarea
              id={`${inputId}-multi`}
              value={multiUrls}
              onChange={(event) => setMultiUrls(event.target.value)}
              placeholder={"https://example.com/\nhttps://example.com/pricing"}
              rows={5}
              disabled={busy}
              aria-invalid={Boolean(error)}
              className="mt-3 w-full resize-y border border-line bg-paper px-3 py-3 font-mono text-sm text-ink outline-none placeholder:text-muted focus:border-accent"
            />
            <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p className={error ? "text-sm text-accent" : "text-sm text-muted"} role={error ? "alert" : undefined}>
                {error ?? "Enter 2–5 pages from the same site, one URL per line. Each page is captured and analyzed separately before comparison."}
              </p>
              <Button type="submit" className="shrink-0" disabled={busy}>
                {busy ? "Comparing…" : "Compare pages"}
              </Button>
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
            indeterminate={mode === "multi"}
            showCancel={mode !== "multi"}
            elapsed={elapsed}
            onCancel={cancel}
          />
        ) : null}
      </div>

      {phase === "done" ? (
        <div ref={reportRef} className="scroll-mt-6">
          {shotReport ? (
            <ReportShell
              improvementAvailable={Boolean(improvementReport)}
              improvementError={improvementError}
              improvement={
                improvementReport ? (
                  <ImprovementReportView
                    report={improvementReport}
                    selection={improvementSelection}
                    title={shotReport.asset.filename}
                    visuals={[
                      {
                        label: "Uploaded screenshot",
                        url: shotReport.asset.image_url,
                        width: shotReport.asset.width,
                        height: shotReport.asset.height,
                      },
                    ]}
                    onReset={reset}
                  />
                ) : null
              }
              technical={<ScreenshotReportView report={shotReport} onReset={reset} />}
            />
          ) : multiResult ? (
            <ReportShell
              improvementAvailable={Boolean(improvementReport)}
              improvementError={improvementError}
              improvement={
                improvementReport ? (
                  <ImprovementReportView
                    report={improvementReport}
                    selection={improvementSelection}
                    title="Cross-page consistency"
                    subtitle="Cross-page comparison"
                    pages={multiResult.pages.map(({ result: page }) => ({
                      label: page.website.title || page.website.final_url,
                      url: page.website.final_url,
                    }))}
                    visuals={multiResult.pages
                      .flatMap(({ result: page }) =>
                        Object.entries(page.captures)
                          .filter(([, capture]) => capture.screenshot_url)
                          .slice(0, 1)
                          .map(([viewport, capture]) => ({
                            label: `${page.website.final_url} · ${viewport}`,
                            url: capture.screenshot_url,
                            viewport,
                            width: capture.image_width,
                            height: capture.image_height,
                          })),
                      )
                      .slice(0, 3)}
                    onReset={reset}
                  />
                ) : null
              }
              technical={<MultiPageReport report={multiResult} onReset={reset} />}
            />
          ) : result ? (
            <ReportShell
              improvementAvailable={Boolean(improvementReport)}
              improvementError={improvementError}
              improvement={
                improvementReport ? (
                  <ImprovementReportView
                    report={improvementReport}
                    selection={improvementSelection}
                    title={result.website.title ?? result.website.final_url}
                    subtitle={result.website.description}
                    visuals={Object.entries(result.captures)
                      .filter(([, capture]) => capture.screenshot_url)
                      .map(([viewport, capture]) => ({
                        label: `${viewport} capture`,
                        url: capture.screenshot_url,
                        viewport,
                        width: capture.image_width,
                        height: capture.image_height,
                      }))
                      .slice(0, 2)}
                    projectFiles={
                      analysis?.input_type === "project" ? (analysis.project_pages ?? []) : []
                    }
                    onReset={reset}
                  />
                ) : null
              }
              technical={
                <Report
                  result={result}
                  analysis={analysis}
                  intelligence={intelligence}
                  actionPlan={actionPlan}
                  onReset={reset}
                />
              }
            />
          ) : null}
        </div>
      ) : null}

      {phase === "error" && !busy ? (
        <div role="alert" className="mt-8 border border-accent/40 bg-accent/5 px-5 py-4">
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
            {mode === "screenshot" ? "Image stopped" : mode === "multi" ? "Comparison stopped" : "Capture stopped"}
          </p>
          <p className="mt-2 max-w-xl text-sm text-ink-soft">
            {error ??
              (mode === "screenshot"
                ? "The image could not be analysed. Check it and try again."
                : mode === "multi"
                  ? "The page set could not be compared. Review the URLs and try again."
                  : "The input could not be analysed. Check it and try again.")}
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
  indeterminate,
  showCancel = true,
  elapsed,
  onCancel,
}: {
  title: string;
  detail: string;
  status: IngestionStatusResponse | ScreenshotStatusResponse | null;
  indeterminate?: boolean;
  showCancel?: boolean;
  elapsed: number;
  onCancel: () => void;
}) {
  const progress = status?.progress ?? 0;
  return (
    <section className="mt-8 border border-line bg-paper-deep/50">
      <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line px-5 py-4">
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink">{title}</p>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          {indeterminate ? `Working · ${elapsed}s` : `${String(Math.round(progress)).padStart(2, "0")}% · ${elapsed}s`}
        </p>
      </div>
      <div className="px-5 py-5">
        <div
          className="h-0.5 w-full bg-line"
          role="progressbar"
          aria-valuemin={indeterminate ? undefined : 0}
          aria-valuemax={indeterminate ? undefined : 100}
          aria-valuenow={indeterminate ? undefined : Math.round(progress)}
          aria-label="Analysis progress"
        >
          <div
            className={indeterminate ? "h-full w-2/5 animate-pulse bg-accent" : "h-full bg-accent transition-[width] duration-500 ease-out"}
            style={indeterminate ? undefined : { width: `${Math.max(progress, 2)}%` }}
          />
        </div>
        <p className="mt-4 text-sm text-ink-soft">
          {status?.message ?? (indeterminate ? "Rendering each page, running individual analyses, and comparing shared patterns." : "Checking the input and starting the analysis.")}
        </p>
        <p className="mt-1 break-all font-mono text-[0.65rem] text-muted">{detail}</p>
        {showCancel ? (
          <div className="mt-5">
            <Button type="button" variant="outline" size="sm" onClick={onCancel}>
              Cancel
            </Button>
          </div>
        ) : null}
      </div>
    </section>
  );
}
