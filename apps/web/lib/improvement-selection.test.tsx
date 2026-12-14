import { act } from "react";
import type { ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ImprovementReportView } from "@/components/improvement-report";
import { ReportShell } from "@/components/report-shell";
import type { ActionPlan, ActionTask, ImprovementReport } from "@/lib/api";
import {
  makeActionPlan,
  makeEmptyReport,
  makeImprovementReport,
  makeOpportunity,
  makeTask,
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

function Harness({ report }: { report: ImprovementReport }) {
  const selection = useImprovementSelection(report);
  return (
    <ReportShell
      improvement={
        <ImprovementReportView
          report={report}
          selection={selection}
          onReset={() => undefined}
        />
      }
      technical={<p>Technical report content</p>}
      improvementAvailable
    />
  );
}

function render(node: ReactNode) {
  act(() => root.render(node));
}

function rerender(node: ReactNode) {
  act(() => root.render(node));
}

function input(value: string): HTMLInputElement {
  const found = container.querySelector<HTMLInputElement>(`input[value="${value}"]`);
  if (!found) throw new Error(`input not found: ${value}`);
  return found;
}

function button(label: string): HTMLButtonElement {
  const found = Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find(
    (element) => element.textContent?.trim() === label,
  );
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

function click(element: HTMLElement) {
  act(() => {
    element.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  });
}

function planWith(tasks: ActionTask[], id = "plan-1"): ActionPlan {
  return makeActionPlan({
    id,
    tasks,
    summary: {
      total: tasks.length,
      by_priority: {
        high: tasks.filter((task) => task.priority === "high").length,
        medium: tasks.filter((task) => task.priority === "medium").length,
        low: tasks.filter((task) => task.priority === "low").length,
      },
      by_effort: {
        small: tasks.filter((task) => task.effort === "small").length,
        medium: tasks.filter((task) => task.effort === "medium").length,
        large: tasks.filter((task) => task.effort === "large").length,
      },
      start_here: tasks.slice(0, 1).map((task) => task.id),
      recommended_order: tasks.map((task) => task.id),
    },
  });
}

describe("improvement modes and task selection", () => {
  it("renders both mode choices and the selected count", () => {
    render(<Harness report={makeImprovementReport()} />);

    expect(container.textContent).toContain("Conservative");
    expect(container.textContent).toContain("Preserve and refine");
    expect(container.textContent).toContain("Ambitious");
    expect(container.textContent).toContain("Broader coordinated improvements");
    expect(container.textContent).toContain("Selected 2 of 2 tasks");
    expect(container.textContent).toContain("Automatic Conservative default");
    expect(input("conservative").checked).toBe(true);
    expect(input("ambitious").checked).toBe(false);
  });

  it("selects the conservative defaults and changes them for ambitious", () => {
    render(<Harness report={makeImprovementReport()} />);

    expect(input("task-typography-body").checked).toBe(true);
    expect(input("task-layout-spacing").checked).toBe(true);

    click(input("ambitious"));

    expect(input("ambitious").checked).toBe(true);
    expect(input("task-typography-body").checked).toBe(true);
    expect(input("task-layout-spacing").checked).toBe(false);
    expect(container.textContent).toContain("Selected 1 of 2 tasks");
    expect(container.textContent).toContain("Automatic Ambitious default");
  });

  it("allows manual selection and deselection and marks the selection as manual", () => {
    render(<Harness report={makeImprovementReport()} />);

    click(input("task-layout-spacing"));

    expect(input("task-layout-spacing").checked).toBe(false);
    expect(container.textContent).toContain("Selected 1 of 2 tasks");
    expect(container.textContent).toContain("Manual selection");

    click(input("task-layout-spacing"));

    expect(input("task-layout-spacing").checked).toBe(true);
    expect(container.textContent).toContain("Selected 2 of 2 tasks");
    expect(container.textContent).toContain("Manual selection");
  });

  it("selects all tasks and clears the selection", () => {
    render(<Harness report={makeImprovementReport()} />);

    click(button("Select all"));
    expect(container.textContent).toContain("Selected 2 of 2 tasks");

    click(button("Clear selection"));
    expect(container.textContent).toContain("Selected 0 of 2 tasks");
    expect(input("task-typography-body").checked).toBe(false);
    expect(input("task-layout-spacing").checked).toBe(false);
    expect(container.textContent).toContain("Manual selection");
  });

  it("keeps a manual selection when the mode changes", () => {
    render(<Harness report={makeImprovementReport()} />);

    click(input("task-layout-spacing"));
    expect(container.textContent).toContain("Selected 1 of 2 tasks");

    click(input("ambitious"));

    expect(input("task-typography-body").checked).toBe(true);
    expect(input("task-layout-spacing").checked).toBe(false);
    expect(container.textContent).toContain("Selected 1 of 2 tasks");
    expect(container.textContent).toContain("Manual selection");
    expect(container.textContent).toContain("Your choice is kept when you switch modes.");
  });

  it("preserves mode and selection while switching report tabs", () => {
    render(<Harness report={makeImprovementReport()} />);

    click(input("task-layout-spacing"));
    click(input("ambitious"));
    expect(container.textContent).toContain("Selected 1 of 2 tasks");

    click(tab("Technical report"));
    expect(container.textContent).toContain("Technical report content");

    click(tab("Improvement report"));

    expect(input("ambitious").checked).toBe(true);
    expect(input("task-layout-spacing").checked).toBe(false);
    expect(container.textContent).toContain("Selected 1 of 2 tasks");
    expect(container.textContent).toContain("Manual selection");
  });

  it("resets selection when a different report is loaded", () => {
    render(<Harness report={makeImprovementReport()} />);
    click(input("task-layout-spacing"));
    expect(container.textContent).toContain("Selected 1 of 2 tasks");

    const second = makeImprovementReport({
      id: "plan-2-improvement",
      action_plan: planWith(
        [
          makeTask({ id: "task-typography-body", title: "Raise body text", priority: "high" }),
          makeTask({ id: "task-layout-spacing", title: "Space the page", priority: "high" }),
        ],
        "plan-2",
      ),
    });

    rerender(<Harness report={second} />);

    expect(container.textContent).toContain("Selected 2 of 2 tasks");
    expect(container.textContent).toContain("Automatic Conservative default");
    expect(input("task-layout-spacing").checked).toBe(true);
  });

  it("keeps tasks outside the highlighted opportunities selectable", () => {
    const tasks = [
      makeTask({ id: "task-a", title: "First task", priority: "high" }),
      makeTask({ id: "task-b", title: "Second task", priority: "medium" }),
      makeTask({ id: "task-c", title: "Third task", priority: "low" }),
      makeTask({ id: "task-d", title: "Fourth task", priority: "low" }),
    ];
    const plan = planWith(tasks, "plan-extra");
    const report = makeImprovementReport({
      id: "plan-extra-improvement",
      action_plan: plan,
      opportunities: [
        makeOpportunity({
          task_id: "task-a",
          task_ids: ["task-a", "task-b"],
          title: "First highlighted group",
        }),
      ],
    });

    render(<Harness report={report} />);

    expect(input("task-c")).toBeTruthy();
    expect(input("task-d")).toBeTruthy();
    expect(container.textContent).toContain("Full plan · not in the highlighted summary");
    expect(input("task-c").checked).toBe(false);

    click(input("task-c"));

    expect(input("task-c").checked).toBe(true);
    expect(container.textContent).toContain("Selected 2 of 4 tasks");
  });

  it("warns when more than twelve tasks are selected", () => {
    const tasks = Array.from({ length: 13 }, (_, index) =>
      makeTask({
        id: `task-${index}`,
        title: `Task ${index}`,
        priority: index === 0 ? "high" : "low",
      }),
    );
    const plan = planWith(tasks, "plan-many");
    const report = makeImprovementReport({
      id: "plan-many-improvement",
      action_plan: plan,
      opportunities: [
        makeOpportunity({ task_id: "task-0", task_ids: ["task-0"], title: "First task" }),
      ],
    });

    render(<Harness report={report} />);
    click(button("Select all"));

    expect(container.textContent).toContain("Selected 13 of 13 tasks");
    expect(container.textContent).toContain(
      "Choose at most 12 tasks for the implementation brief. 13 are selected.",
    );
  });

  it("renders the mode controls and an empty selection for an empty report", () => {
    render(<Harness report={makeEmptyReport()} />);

    expect(container.textContent).toContain("Conservative");
    expect(container.textContent).toContain("Ambitious");
    expect(container.textContent).toContain("Selected 0 of 0 tasks");
    expect(container.textContent).toContain("No measured finding produced an actionable task");
    expect(button("Select all").hasAttribute("disabled")).toBe(true);
    expect(button("Clear selection").hasAttribute("disabled")).toBe(true);
  });
});
