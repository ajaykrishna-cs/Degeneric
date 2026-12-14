import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AnalysisForm } from "@/components/analysis-form";
import type { ImprovementPrompt, IngestionResult } from "@/lib/api";
import { makeImprovementReport } from "@/lib/improvement-test-fixture";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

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

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function apiError(code: string, status: number): Response {
  return json({ error: { code, message: "Unavailable for this test." } }, status);
}

function setup() {
  const report = makeImprovementReport();
  const plan = report.action_plan;
  const markdown = "# Master implementation prompt\n\nSelected task details.";
  const prompt: ImprovementPrompt = {
    id: "prompt-1",
    mode: "conservative",
    source: report.source,
    selected_task_ids:
      report.selection?.selected_task_ids ?? plan.tasks.map((task) => task.id),
    included_tasks: plan.tasks.map((task) => ({
      task_id: task.id,
      title: task.title,
      priority: task.priority,
      dimension: task.dimension,
      theme: task.theme ?? null,
      depends_on: [],
    })),
    fingerprint: "a".repeat(64),
    markdown,
    character_count: markdown.length,
    sections: {
      context: "Context.",
      objective: "Objective.",
      repository_inspection: "Inspect.",
      improvements: "Improvements.",
      evidence: "Evidence.",
      coordination: "Coordination.",
      constraints: "Constraints.",
      verification: "Verification.",
      final_report: "Report.",
    },
    verified_references: [],
    limitations: [],
    truncated: false,
    engine: { name: "test", version: "1", prompt_versions: {} },
    generated_at: "2026-12-13T00:00:00Z",
  };

  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method ?? "GET").toUpperCase();
    if (method === "POST" && url.endsWith("/api/v1/ingestions")) {
      return json({
        id: "job-1",
        status: "completed",
        progress: 100,
        message: "Complete",
        original_url: "https://example.com/",
        created_at: "2026-12-13T00:00:00Z",
        updated_at: "2026-12-13T00:00:02Z",
        completed_at: "2026-12-13T00:00:02Z",
        error: null,
        result_url: "/api/v1/ingestions/job-1/result",
      });
    }
    if (url.endsWith("/api/v1/ingestions/job-1/result")) {
      return json(ingestion);
    }
    if (url.endsWith("/api/v1/ingestions/job-1/analysis")) {
      return apiError("ANALYSIS_UNAVAILABLE", 500);
    }
    if (url.endsWith("/api/v1/ingestions/job-1/intelligence")) {
      return apiError("INTELLIGENCE_UNAVAILABLE", 500);
    }
    if (url.endsWith("/api/v1/ingestions/job-1/action-plan")) {
      return json(plan);
    }
    if (url.endsWith("/api/v1/improvement-report")) {
      return json(report);
    }
    if (url.endsWith("/api/v1/improvement-prompt")) {
      return json(prompt);
    }
    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);

  return { fetchMock, report, plan, prompt, markdown };
}

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  (Element.prototype as { scrollIntoView?: () => void }).scrollIntoView =
    () => undefined;
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
  vi.restoreAllMocks();
});

function render() {
  act(() => root.render(<AnalysisForm />));
}

async function flush() {
  await act(async () => {
    for (let index = 0; index < 20; index += 1) {
      await Promise.resolve();
    }
  });
}

function setUrl(value: string) {
  const input = container.querySelector<HTMLInputElement>('input[name="url"]');
  if (!input) throw new Error("url input not found");
  const setter = Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype,
    "value",
  )?.set;
  setter?.call(input, value);
  act(() => {
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

function submit() {
  const form = container.querySelector("form");
  if (!form) throw new Error("form not found");
  act(() => {
    form.dispatchEvent(
      new Event("submit", { bubbles: true, cancelable: true }),
    );
  });
}

function button(label: string): HTMLButtonElement {
  const found = Array.from(
    container.querySelectorAll<HTMLButtonElement>("button"),
  ).find((element) => element.textContent?.trim() === label);
  if (!found) throw new Error(`button not found: ${label}`);
  return found;
}

function tab(label: string): HTMLElement {
  const found = Array.from(
    container.querySelectorAll<HTMLElement>('[role="tab"]'),
  ).find((element) => element.textContent?.trim() === label);
  if (!found) throw new Error(`tab not found: ${label}`);
  return found;
}

function input(value: string): HTMLInputElement {
  const found = container.querySelector<HTMLInputElement>(
    `input[value="${value}"]`,
  );
  if (!found) throw new Error(`input not found: ${value}`);
  return found;
}

function click(element: HTMLElement) {
  act(() => {
    element.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  });
}

describe("AnalysisForm Phase 10 workflow", () => {
  it("shows the improvement report by default and keeps the technical report accessible", async () => {
    const { fetchMock } = setup();
    render();
    setUrl("https://example.com/");
    submit();
    await flush();

    expect(container.textContent).toContain("Improvement report");
    expect(container.textContent).toContain("Make the reading rhythm consistent");
    expect(container.textContent).toContain("Technical report");

    const reportCall = fetchMock.mock.calls.find(([request]) =>
      String(request).endsWith("/api/v1/improvement-report"),
    );
    expect(reportCall).toBeTruthy();
    const body = JSON.parse(String(reportCall?.[1]?.body));
    expect(body.source.input_type).toBe("url");
    expect(body.action_plan.tasks.map((task: { id: string }) => task.id)).toEqual(
      ["task-typography-body", "task-layout-spacing"],
    );
    expect(body.analysis).toBeNull();
    expect(body.intelligence).toBeNull();

    click(tab("Technical report"));
    expect(container.textContent).toContain("Capture complete");
    expect(container.textContent).toContain("Technical evidence");
    expect(container.textContent).not.toContain(
      "Make the reading rhythm consistent",
    );

    click(tab("Improvement report"));
    expect(container.textContent).toContain("Make the reading rhythm consistent");
  });

  it("generates and regenerates a master prompt from the actual form selection", async () => {
    const { fetchMock, report, markdown } = setup();
    render();
    setUrl("https://example.com/");
    submit();
    await flush();

    click(button("Generate master prompt"));
    await flush();

    const firstPromptCall = fetchMock.mock.calls.find(([request]) =>
      String(request).endsWith("/api/v1/improvement-prompt"),
    );
    expect(firstPromptCall).toBeTruthy();
    const firstBody = JSON.parse(String(firstPromptCall?.[1]?.body));
    expect(firstBody.mode).toBe("conservative");
    expect(firstBody.selected_task_ids).toEqual(
      report.selection?.selected_task_ids,
    );
    expect(container.textContent).toContain(markdown);
    expect(container.textContent).toContain("characters");
    expect(container.textContent).toContain("Full evidence included");

    click(input("ambitious"));
    expect(container.textContent).toContain("The selection or mode changed");

    click(button("Regenerate master prompt"));
    await flush();

    const promptCalls = fetchMock.mock.calls.filter(([request]) =>
      String(request).endsWith("/api/v1/improvement-prompt"),
    );
    expect(promptCalls).toHaveLength(2);
    const secondBody = JSON.parse(String(promptCalls[1][1]?.body));
    expect(secondBody.mode).toBe("ambitious");
    expect(secondBody.selected_task_ids).toEqual(
      report.selection?.ambitious_default_ids,
    );
  });
});
