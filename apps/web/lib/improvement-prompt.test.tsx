import { act } from "react";
import type { ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ImprovementReportView } from "@/components/improvement-report";
import type { ImprovementPrompt, ImprovementReport } from "@/lib/api";
import {
  makeActionPlan,
  makeImprovementReport,
} from "@/lib/improvement-test-fixture";
import { useImprovementSelection } from "@/lib/improvement-selection";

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

function Harness({
  report,
  title,
  subtitle,
}: {
  report: ImprovementReport;
  title?: string;
  subtitle?: string;
}) {
  const selection = useImprovementSelection(report);
  return (
    <ImprovementReportView
      report={report}
      selection={selection}
      title={title}
      subtitle={subtitle}
      onReset={() => undefined}
    />
  );
}

function render(node: ReactNode) {
  act(() => root.render(node));
}

function button(label: string): HTMLButtonElement {
  const found = Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find(
    (element) => element.textContent?.trim() === label,
  );
  if (!found) throw new Error(`button not found: ${label}`);
  return found;
}

function input(value: string): HTMLInputElement {
  const found = container.querySelector<HTMLInputElement>(`input[value="${value}"]`);
  if (!found) throw new Error(`input not found: ${value}`);
  return found;
}

function click(element: HTMLElement) {
  act(() => {
    element.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  });
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

function makePrompt(overrides: Partial<ImprovementPrompt> = {}): ImprovementPrompt {
  const markdown = "# Master implementation prompt\n\nSelected task details.";
  return {
    id: "prompt-1",
    mode: "conservative",
    source: {
      input_type: "url",
      job_id: "job-1",
      job_ids: [],
      label: "https://example.com/",
    },
    selected_task_ids: ["task-typography-body"],
    included_tasks: [
      {
        task_id: "task-typography-body",
        title: "Raise body text to the recommended minimum",
        priority: "high",
        dimension: "typography",
        theme: "typography:readability",
        depends_on: [],
      },
    ],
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
    ...overrides,
  };
}

function respond(body: ImprovementPrompt | object, status = 200): ReturnType<typeof vi.fn> {
  return vi.fn(async () => {
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
}

describe("master prompt panel", () => {
  it("shows the mode, selected count and an empty state before generation", () => {
    render(<Harness report={makeImprovementReport()} />);

    expect(container.textContent).toContain("Master prompt");
    expect(container.textContent).toContain("Mode Conservative");
    expect(container.textContent).toContain("2 tasks selected");
    expect(container.textContent).toContain("No master prompt has been generated");
  });

  it("generates a prompt for the current mode and selection and shows the markdown", async () => {
    const prompt = makePrompt();
    const fetchMock = respond(prompt);
    vi.stubGlobal("fetch", fetchMock);

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/v1/improvement-prompt");
    const body = JSON.parse(String(init.body));
    expect(body.mode).toBe("conservative");
    expect(body.selected_task_ids).toEqual([
      "task-typography-body",
      "task-layout-spacing",
    ]);

    expect(container.textContent).toContain(prompt.markdown);
    expect(container.textContent).toContain(
      `${prompt.character_count.toLocaleString("en-US")} characters`,
    );
    expect(container.textContent).toContain("Full evidence included");
    expect(button("Regenerate master prompt")).toBeTruthy();
  });

  it("copies the generated markdown", async () => {
    const writeText = vi.fn(async () => undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    vi.stubGlobal("fetch", respond(makePrompt()));

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();
    click(button("Copy prompt"));
    await flush();

    expect(writeText).toHaveBeenCalledWith(makePrompt().markdown);
    expect(container.textContent).toContain("Copied");
  });

  it("indicates that supporting evidence was shortened", async () => {
    vi.stubGlobal(
      "fetch",
      respond(makePrompt({ truncated: true })),
    );

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();

    expect(container.textContent).toContain("Supporting evidence shortened");
    expect(container.textContent).toContain("40,000-character limit");
  });

  it("does not present a screenshot filename as a page title", async () => {
    const fetchMock = respond(makePrompt());
    vi.stubGlobal("fetch", fetchMock);
    const report = makeImprovementReport({
      input_type: "screenshot",
      source: {
        input_type: "screenshot",
        job_id: "job-1",
        job_ids: [],
        label: "page.png",
      },
      action_plan: makeActionPlan({ input_type: "screenshot" }),
    });

    render(
      <Harness report={report} title="page.png" subtitle="Uploaded screenshot" />,
    );
    click(button("Generate master prompt"));
    await flush();

    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(body.page_title).toBeNull();
    expect(body.page_description).toBeNull();
    expect(body.source.label).toBe("page.png");
  });

  it("sends a real page title for a URL report", async () => {
    const fetchMock = respond(makePrompt());
    vi.stubGlobal("fetch", fetchMock);

    render(
      <Harness
        report={makeImprovementReport()}
        title="Example site"
        subtitle="A test page."
      />,
    );
    click(button("Generate master prompt"));
    await flush();

    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(body.page_title).toBe("Example site");
    expect(body.page_description).toBe("A test page.");
  });

  it("marks a prompt outdated when the mode or selection changes", async () => {
    vi.stubGlobal("fetch", respond(makePrompt()));

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();
    expect(container.textContent).not.toContain("The selection or mode changed");

    click(input("ambitious"));

    expect(container.textContent).toContain("The selection or mode changed");
  });

  it("regenerates the prompt after a change", async () => {
    const fetchMock = respond(makePrompt());
    vi.stubGlobal("fetch", fetchMock);

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();
    click(input("ambitious"));
    click(button("Regenerate master prompt"));
    await flush();

    expect(fetchMock).toHaveBeenCalledTimes(2);
    const body = JSON.parse(String(fetchMock.mock.calls[1][1]?.body));
    expect(body.mode).toBe("ambitious");
  });

  it("shows a clear error when the prompt is too large", async () => {
    vi.stubGlobal(
      "fetch",
      respond(
        {
          error: {
            code: "PROMPT_TOO_LARGE",
            message: "The selected tasks cannot fit.",
          },
        },
        422,
      ),
    );

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));
    await flush();

    expect(container.textContent).toContain("40,000-character prompt limit");
    expect(container.textContent).toContain("No master prompt has been generated");
  });

  it("shows loading while the request is in flight", async () => {
    let resolve!: (value: Response) => void;
    const pending = new Promise<Response>((done) => {
      resolve = done;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(() => pending) as unknown as typeof fetch,
    );

    render(<Harness report={makeImprovementReport()} />);
    click(button("Generate master prompt"));

    expect(container.textContent).toContain("Generating…");
    expect(button("Generating…").disabled).toBe(true);

    resolve(
      new Response(JSON.stringify(makePrompt()), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    await flush();

    expect(container.textContent).toContain("Regenerate master prompt");
  });

  it("disables generation when the selection is empty", () => {
    render(<Harness report={makeImprovementReport()} />);

    click(input("task-typography-body"));
    click(input("task-layout-spacing"));

    expect(container.textContent).toContain(
      "Select at least one improvement before generating a master prompt",
    );
    expect(button("Generate master prompt").disabled).toBe(true);
  });
});
