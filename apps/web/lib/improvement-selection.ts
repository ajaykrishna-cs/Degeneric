"use client";

import { useEffect, useMemo, useState } from "react";

import type { ActionPlan, ImprovementMode, ImprovementReport } from "@/lib/api";

export const MAX_SELECTED_TASKS = 12;

export type ImprovementSelectionSource = "default" | "manual";

export interface ImprovementSelectionState {
  mode: ImprovementMode;
  selectedIds: string[];
  source: ImprovementSelectionSource;
}

export interface ImprovementSelectionController extends ImprovementSelectionState {
  availableIds: string[];
  setMode: (mode: ImprovementMode) => void;
  toggleTask: (taskId: string) => void;
  selectAll: () => void;
  clear: () => void;
}

export function availableTaskIds(plan: ActionPlan): string[] {
  const known = new Set(plan.tasks.map((task) => task.id));
  const ordered = plan.summary.recommended_order.filter((taskId) => known.has(taskId));
  if (ordered.length === plan.tasks.length) return ordered;
  return plan.tasks.map((task) => task.id);
}

export function defaultTaskIds(
  plan: ActionPlan,
  mode: ImprovementMode,
): string[] {
  const byId = new Map(plan.tasks.map((task) => [task.id, task]));
  const startHere = new Set(plan.summary.start_here);
  return availableTaskIds(plan)
    .filter((taskId) => {
      const task = byId.get(taskId);
      if (!task) return false;
      if (mode === "conservative") {
        return task.priority === "high" || startHere.has(taskId);
      }
      return task.priority === "high" || task.priority === "medium";
    })
    .slice(0, MAX_SELECTED_TASKS);
}

export function modeDefaultIds(
  report: ImprovementReport,
  mode: ImprovementMode,
): string[] {
  if (report.selection) {
    return mode === "conservative"
      ? report.selection.conservative_default_ids
      : report.selection.ambitious_default_ids;
  }
  return defaultTaskIds(report.action_plan, mode);
}

export function normalizeSelectedIds(
  selectedIds: string[],
  availableIds: string[],
): string[] {
  const chosen = new Set(selectedIds);
  return availableIds.filter((taskId) => chosen.has(taskId));
}

export function toggleTaskId(
  selectedIds: string[],
  taskId: string,
  availableIds: string[],
): string[] {
  if (!availableIds.includes(taskId)) return selectedIds;
  const chosen = new Set(selectedIds);
  if (chosen.has(taskId)) {
    chosen.delete(taskId);
  } else {
    chosen.add(taskId);
  }
  return availableIds.filter((item) => chosen.has(item));
}

export function selectionError(selectedIds: string[]): string | null {
  if (selectedIds.length <= MAX_SELECTED_TASKS) return null;
  return (
    `Choose at most ${MAX_SELECTED_TASKS} tasks for the implementation brief. ` +
    `${selectedIds.length} are selected.`
  );
}

function createState(report: ImprovementReport | null): ImprovementSelectionState {
  if (!report) {
    return { mode: "conservative", selectedIds: [], source: "default" };
  }
  const mode = report.mode;
  const available = availableTaskIds(report.action_plan);
  const selectedIds =
    report.selection && report.selection.mode === mode
      ? normalizeSelectedIds(report.selection.selected_task_ids, available)
      : modeDefaultIds(report, mode);
  return { mode, selectedIds, source: "default" };
}

export function useImprovementSelection(
  report: ImprovementReport | null,
): ImprovementSelectionController {
  const [state, setState] = useState<ImprovementSelectionState>(() =>
    createState(report),
  );
  const reportKey = report
    ? [
        report.id,
        report.source.job_id ?? "",
        report.source.job_ids.join(","),
        report.source.label,
      ].join("|")
    : null;

  useEffect(() => {
    setState(createState(report));
  }, [reportKey]);

  const availableIds = useMemo(
    () => (report ? availableTaskIds(report.action_plan) : []),
    [report],
  );

  function setMode(mode: ImprovementMode) {
    setState((previous) => {
      if (previous.mode === mode) return previous;
      if (report && previous.source === "default") {
        return {
          mode,
          selectedIds: normalizeSelectedIds(modeDefaultIds(report, mode), availableIds),
          source: "default",
        };
      }
      return { ...previous, mode };
    });
  }

  function toggleTask(taskId: string) {
    setState((previous) => {
      const selectedIds = toggleTaskId(
        previous.selectedIds,
        taskId,
        availableIds,
      );
      if (selectedIds === previous.selectedIds) return previous;
      return { ...previous, selectedIds, source: "manual" };
    });
  }

  function selectAll() {
    setState((previous) => ({
      ...previous,
      selectedIds: [...availableIds],
      source: "manual",
    }));
  }

  function clear() {
    setState((previous) => ({
      ...previous,
      selectedIds: [],
      source: "manual",
    }));
  }

  return {
    ...state,
    availableIds,
    setMode,
    toggleTask,
    selectAll,
    clear,
  };
}
