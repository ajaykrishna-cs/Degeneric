import type {
  ActionEvidence,
  ActionInputType,
  ActionPlan,
  ActionTask,
  VerificationMethod,
} from "@/lib/api";

export const ACTION_PRIORITY_LABELS = {
  high: "High",
  medium: "Medium",
  low: "Low",
} as const;

export const ACTION_EFFORT_LABELS = {
  small: "Small",
  medium: "Medium",
  large: "Large",
} as const;

export const ACTION_INPUT_LABELS: Record<ActionInputType, string> = {
  url: "Website URL",
  screenshot: "Screenshot",
  project: "ZIP project",
  multi_page: "Multi-page URLs",
};

export const VERIFICATION_LABELS: Record<VerificationMethod, string> = {
  reanalysis: "Verify by re-analysis",
  manual: "Verify by hand",
};

export function findingAnchorId(findingId: string): string {
  return `finding-${findingId}`;
}

export function taskAnchorId(taskId: string): string {
  return `action-${taskId}`;
}

export function taskNumber(plan: ActionPlan, taskId: string): number {
  const index = plan.summary.recommended_order.indexOf(taskId);
  if (index >= 0) return index + 1;
  const fallback = plan.tasks.findIndex((task) => task.id === taskId);
  return fallback >= 0 ? fallback + 1 : 0;
}

export function startHereTasks(plan: ActionPlan): ActionTask[] {
  const byId = new Map(plan.tasks.map((task) => [task.id, task]));
  return plan.summary.start_here
    .map((taskId) => byId.get(taskId))
    .filter((task): task is ActionTask => task !== undefined);
}

function observedText(source: ActionEvidence): string {
  if (!source.observed || Object.keys(source.observed).length === 0) {
    return "No numeric observation recorded.";
  }
  try {
    return JSON.stringify(source.observed);
  } catch {
    return String(source.observed);
  }
}

export function taskToMarkdown(task: ActionTask, index?: number): string {
  const heading = index === undefined ? `### ${task.title}` : `### ${index}. ${task.title}`;
  const lines = [
    heading,
    "",
    `**Priority:** ${ACTION_PRIORITY_LABELS[task.priority]} · **Effort:** ${ACTION_EFFORT_LABELS[task.effort]} · **Dimension:** ${task.dimension.replace(/_/g, " ")}`,
    `**Verification:** ${VERIFICATION_LABELS[task.verification]}`,
    "",
    `**Why it matters:** ${task.why_it_matters}`,
    "",
    "**Evidence**",
  ];
  for (const source of task.evidence) {
    const page = source.page_url ? ` — ${source.page_url}` : "";
    lines.push(
      `- \`${source.finding_id}\` ${source.title}${page}  \n  ${observedText(source)}`,
    );
  }
  if (task.affected_pages.length > 0) {
    lines.push("", `**Affected pages:** ${task.affected_pages.join(", ")}`);
  }
  lines.push("", "**Implementation steps**");
  task.implementation_steps.forEach((step, number) => {
    lines.push(`${number + 1}. ${step}`);
  });
  lines.push(
    "",
    `**Expected outcome:** ${task.expected_outcome}`,
    "",
    "**Acceptance criteria**",
  );
  task.acceptance_criteria.forEach((criterion) => lines.push(`- [ ] ${criterion}`));
  if (task.dependencies.length > 0) {
    lines.push("", `**Do after:** ${task.dependencies.join(", ")}`);
  }
  if (task.limitations.length > 0) {
    lines.push("", "**Limitations**");
    task.limitations.forEach((note) => lines.push(`- ${note}`));
  }
  return lines.join("\n");
}

export function planToMarkdown(plan: ActionPlan, title = "Degeneric action plan"): string {
  const summary = plan.summary;
  const lines = [
    `# ${title}`,
    "",
    `**Input:** ${ACTION_INPUT_LABELS[plan.input_type]}`,
    `**Tasks:** ${summary.total} · High ${summary.by_priority.high ?? 0} · Medium ${summary.by_priority.medium ?? 0} · Low ${summary.by_priority.low ?? 0}`,
    `**Effort:** Small ${summary.by_effort.small ?? 0} · Medium ${summary.by_effort.medium ?? 0} · Large ${summary.by_effort.large ?? 0}`,
    "",
    "The plan translates measured findings into tasks. It adds no measurement and does not guarantee that a change meets the design goal.",
  ];

  if (plan.tasks.length > 0) {
    lines.push("", "## Start here");
    startHereTasks(plan).forEach((task, index) => {
      const count = task.evidence.length;
      lines.push(
        `${index + 1}. **${task.title}** — ${ACTION_PRIORITY_LABELS[task.priority]}, ${ACTION_EFFORT_LABELS[task.effort].toLowerCase()} effort, ${count} supporting finding${count === 1 ? "" : "s"}`,
      );
    });
    lines.push("", "## Full plan");
    plan.tasks.forEach((task, index) => {
      lines.push("", taskToMarkdown(task, index + 1));
    });
  } else {
    lines.push(
      "",
      "## No actionable tasks",
      "No measured finding produced an actionable task. This is not a statement that the design is complete.",
    );
  }

  if (plan.limitations.length > 0) {
    lines.push("", "## Plan limitations");
    plan.limitations.forEach((note) => lines.push(`- ${note}`));
  }
  return `${lines.join("\n").replace(/\n+$/, "")}\n`;
}

export function planFileName(plan: ActionPlan): string {
  return `degeneric-action-plan-${plan.input_type}.json`;
}
