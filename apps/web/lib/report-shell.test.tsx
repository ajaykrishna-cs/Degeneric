import { act } from "react";
import type { ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ImprovementReportView } from "@/components/improvement-report";
import { Report } from "@/components/report";
import { ReportShell } from "@/components/report-shell";
import type { IngestionResult } from "@/lib/api";
import { makeImprovementReport } from "@/lib/improvement-test-fixture";

const ingestion: IngestionResult = {
  id: "job-1",
  status: "completed",
  website: {
    original_url: "https://example.com/",
    final_url: "https://example.com/",
    canonical_url: null,
    title: "Example site",
    description: null,
    language: "en",
    charset: "utf-8",
    favicon_url: null,
    viewport_meta: "width=device-width",
    http_status: 200,
    redirect_count: 0,
    document: { width: 1280, height: 900 },
    captured_at: "2026-12-13T00:00:00Z",
  },
  captures: {
    desktop: {
      viewport: { name: "desktop", width: 1280, height: 900 },
      screenshot_url: "/api/v1/ingestions/job-1/artifacts/desktop.png",
      image_width: 1280,
      image_height: 900,
      full_page: true,
      truncated: false,
      document: { width: 1280, height: 900 },
      http_status: 200,
      final_url: "https://example.com/",
      captured_at: "2026-12-13T00:00:00Z",
    },
  },
  structure: {},
  styles: {},
  dom: {},
  rendering: {
    engine: "chromium",
    engine_version: "1.0",
    user_agent: null,
    redirect_count: 0,
    duration_ms: 1200,
    requested_at: "2026-12-13T00:00:00Z",
    completed_at: "2026-12-13T00:00:02Z",
  },
  completed_at: "2026-12-13T00:00:02Z",
};

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
  vi.restoreAllMocks();
});

function render(node: ReactNode) {
  act(() => root.render(node));
}

function tab(label: string): HTMLElement {
  const found = Array.from(
    container.querySelectorAll<HTMLElement>('[role="tab"]'),
  ).find((element) => element.textContent?.trim() === label);
  if (!found) throw new Error(`tab not found: ${label}`);
  return found;
}

function click(element: HTMLElement) {
  act(() => {
    element.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  });
}

describe("ReportShell", () => {
  it("opens the improvement report by default when it is available", () => {
    render(
      <ReportShell
        improvement={<p>Concise improvement content</p>}
        technical={<p>Technical report content</p>}
        improvementAvailable
      />,
    );

    expect(container.textContent).toContain("Concise improvement content");
    expect(container.textContent).not.toContain("Technical report content");
    expect(tab("Improvement report").getAttribute("aria-selected")).toBe("true");
    expect(tab("Technical report").getAttribute("aria-selected")).toBe("false");
  });

  it("switches to the technical report and back without losing report data", () => {
    const report = makeImprovementReport();
    render(
      <ReportShell
        improvement={<ImprovementReportView report={report} onReset={() => undefined} />}
        technical={<p>Technical report content</p>}
        improvementAvailable
      />,
    );

    expect(container.textContent).toContain("Make the reading rhythm consistent");

    click(tab("Technical report"));
    expect(container.textContent).toContain("Technical report content");
    expect(container.textContent).not.toContain("Make the reading rhythm consistent");
    expect(tab("Technical report").getAttribute("aria-selected")).toBe("true");

    click(tab("Improvement report"));
    expect(container.textContent).toContain("Make the reading rhythm consistent");
    expect(container.textContent).not.toContain("Technical report content");
    expect(tab("Improvement report").getAttribute("aria-selected")).toBe("true");
  });

  it("falls back to the technical report when the improvement report is unavailable", () => {
    render(
      <ReportShell
        improvement={null}
        technical={<p>Technical report content</p>}
        improvementAvailable={false}
        improvementError="The concise report could not be built."
      />,
    );

    expect(container.textContent).toContain("Technical report content");
    expect(container.textContent).toContain("The concise report could not be built.");
    expect(tab("Improvement report").hasAttribute("disabled")).toBe(true);
    expect(tab("Technical report").getAttribute("aria-selected")).toBe("true");
  });

  it("keeps the technical report available even when switching repeatedly", () => {
    const report = makeImprovementReport();
    render(
      <ReportShell
        improvement={<ImprovementReportView report={report} onReset={() => undefined} />}
        technical={<p>Technical report content</p>}
        improvementAvailable
      />,
    );

    click(tab("Technical report"));
    click(tab("Improvement report"));
    click(tab("Technical report"));

    expect(container.textContent).toContain("Technical report content");
    expect(container.textContent).not.toContain("Make the reading rhythm consistent");
  });

  it("keeps the existing technical report functional", () => {
    render(
      <ReportShell
        improvement={<p>Concise improvement content</p>}
        technical={
          <Report
            result={ingestion}
            analysis={null}
            intelligence={null}
            actionPlan={null}
            onReset={() => undefined}
          />
        }
        improvementAvailable
      />,
    );

    expect(container.textContent).toContain("Concise improvement content");

    click(tab("Technical report"));

    expect(container.textContent).toContain("Capture complete");
    expect(container.textContent).toContain("Technical evidence");
    expect(container.textContent).toContain("Page facts");
    expect(container.textContent).toContain("Download full report JSON");
  });

  it("does not log duplicate React key warnings while switching views", () => {
    const messages: string[] = [];
    vi.spyOn(console, "error").mockImplementation((...args: unknown[]) => {
      messages.push(args.map((value) => String(value)).join(" "));
    });
    const report = makeImprovementReport();

    render(
      <ReportShell
        improvement={<ImprovementReportView report={report} onReset={() => undefined} />}
        technical={<p>Technical report content</p>}
        improvementAvailable
      />,
    );
    click(tab("Technical report"));
    click(tab("Improvement report"));
    click(tab("Technical report"));
    click(tab("Improvement report"));

    expect(messages.filter((message) => message.includes("same key"))).toEqual([]);
  });
});
