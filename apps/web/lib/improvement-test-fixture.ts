/**
 * Typed fixtures for the Phase 10 report components.
 *
 * These mirror the API contracts in `lib/api.ts`. Tests override only the
 * fields they exercise; the defaults stay a complete, valid report.
 */

import type {
  ActionPlan,
  ActionTask,
  ImprovementOpportunity,
  ImprovementReport,
  ResearchReference,
} from "@/lib/api";

export function makeTask(
  overrides: Partial<ActionTask> & Pick<ActionTask, "id" | "title">,
): ActionTask {
  return {
    dimension: "typography",
    priority: "medium",
    effort: "small",
    priority_reason: "Measured severity medium.",
    why_it_matters: "Readable body text supports scanning.",
    evidence: [
      {
        finding_id: `finding-${overrides.id}`,
        dimension: "typography",
        title: "Body text is smaller than the recommended minimum",
        observed: { size_px: 12 },
        elements: ["p"],
        viewports: ["desktop"],
        analysis_method: "heuristic",
        page_url: "https://example.com/",
      },
    ],
    recommendation_ids: [`rec-${overrides.id}`],
    affected_pages: ["https://example.com/"],
    implementation_steps: ["Raise body text to the measured minimum."],
    expected_outcome: "Body text stays readable without zooming.",
    acceptance_criteria: ["Body text measures at least 14px on desktop."],
    dependencies: [],
    limitations: ["Text over images is not measured."],
    verification: "reanalysis",
    ...overrides,
  };
}

export function makeActionPlan(overrides: Partial<ActionPlan> = {}): ActionPlan {
  const tasks = [
    makeTask({
      id: "task-typography-body",
      title: "Raise body text to the recommended minimum",
      priority: "high",
    }),
    makeTask({
      id: "task-layout-spacing",
      title: "Consolidate spacing into one scale",
      dimension: "layout",
      priority: "low",
      verification: "manual",
    }),
  ];
  return {
    id: "plan-1",
    status: "completed",
    input_type: "url",
    tasks,
    summary: {
      total: tasks.length,
      by_priority: { high: 1, medium: 0, low: 1 },
      by_effort: { small: 2, medium: 0, large: 0 },
      start_here: tasks.map((task) => task.id),
      recommended_order: tasks.map((task) => task.id),
    },
    limitations: ["The plan adds no measurement."],
    engine: { name: "degeneric-action-plan", version: "0.9.0", prompt_versions: {} },
    generated_at: "2026-12-13T00:00:00Z",
    ...overrides,
  };
}

export function makeResearchReference(
  overrides: Partial<ResearchReference> = {},
): ResearchReference {
  return {
    source_id: "study-1",
    claim_id: "study-1#spotlight",
    title: "The effects of visual hierarchy on reading",
    authors: ["A. Researcher"],
    publisher: "Journal of Reading",
    published: { year: 2021, full_date: null, precision: "year" },
    url: "https://example.org/study",
    doi: null,
    citation: "Researcher, A. (2021). The effects of visual hierarchy on reading.",
    source_type: "peer_reviewed",
    study_design: "experiment",
    evidence_strength: "moderate",
    claim: "Readers find the primary heading faster when hierarchy is consistent.",
    claim_kind: "causal",
    locator: {
      page: null,
      section: "Results",
      figure: null,
      table: null,
      criterion: null,
    },
    methodology: null,
    context: null,
    limitations: ["The sample was small."],
    stance: "supports",
    relevance: "The captured page has an inconsistent heading scale.",
    verification_state: "verified",
    ...overrides,
  };
}

export function makeStandardReference(
  overrides: Partial<ResearchReference> = {},
): ResearchReference {
  return makeResearchReference({
    source_id: "wcag22",
    claim_id: "wcag22#contrast-minimum",
    title: "Web Content Accessibility Guidelines (WCAG) 2.2",
    authors: ["W3C"],
    publisher: "W3C",
    published: { year: 2024, full_date: "2024-12-12", precision: "full_date" },
    url: "https://www.w3.org/TR/WCAG22/",
    citation: "W3C (2024). Web Content Accessibility Guidelines (WCAG) 2.2.",
    source_type: "standard",
    study_design: "standard",
    claim: "Text needs a contrast ratio of at least 4.5:1.",
    claim_kind: "normative",
    locator: {
      page: null,
      section: null,
      figure: null,
      table: null,
      criterion: "1.4.3 Contrast (Minimum)",
    },
    limitations: ["The criterion applies to the actual text and background pair."],
    relevance: null,
    ...overrides,
  });
}

export function makeOpportunity(
  overrides: Partial<ImprovementOpportunity> = {},
): ImprovementOpportunity {
  return {
    task_id: "task-typography-body",
    task_ids: ["task-typography-body", "task-layout-spacing"],
    title: "Make the reading rhythm consistent",
    dimension: "typography",
    priority: "high",
    why_it_matters: "Small body text makes long passages harder to read.",
    recommended_change: "Raise body text to 16px and align line height to the spacing scale.",
    evidence_bases: [
      {
        kind: "direct_measurement",
        finding_ids: ["finding-typography-body", "finding-layout-spacing"],
        summary: "Body text measured 12px; spacing values were not on one scale.",
        viewports: ["desktop", "mobile"],
        analysis_method: "heuristic",
      },
      {
        kind: "research_finding",
        reference: makeResearchReference(),
        note: null,
      },
      {
        kind: "normative_standard",
        reference: makeStandardReference(),
        note: null,
      },
      {
        kind: "established_practice",
        practice_type: "design_principle",
        name: "Use a readable type scale",
        note: "Body text below 14px is hard to read for many people.",
        principle_id: "principle-type-scale",
        limitations: ["This is design practice, not a controlled study."],
      },
    ],
    recommendation_ids: ["rec-typography-body", "rec-layout-spacing"],
    expected_outcome: "Readers scan the page without zooming.",
    acceptance_criteria: ["Body text measures at least 16px on desktop."],
    verification: "reanalysis",
    affected_pages: ["https://example.com/", "https://example.com/about"],
    limitations: ["Text over images is not measured."],
    visual_evidence: [],
    anchor: "action-task-typography-body",
    ...overrides,
  };
}

export function makeImprovementReport(
  overrides: Partial<ImprovementReport> = {},
): ImprovementReport {
  const actionPlan = overrides.action_plan ?? makeActionPlan();
  const opportunities = overrides.opportunities ?? [makeOpportunity()];
  const available = actionPlan.summary.recommended_order;
  const startHere = new Set(actionPlan.summary.start_here);
  const byId = new Map(actionPlan.tasks.map((task) => [task.id, task]));
  const conservative = available
    .filter((taskId) => {
      const task = byId.get(taskId);
      return task ? task.priority === "high" || startHere.has(taskId) : false;
    })
    .slice(0, 12);
  const ambitious = available
    .filter((taskId) => {
      const task = byId.get(taskId);
      return task ? task.priority === "high" || task.priority === "medium" : false;
    })
    .slice(0, 12);
  return {
    id: "plan-1-improvement",
    status: "completed",
    input_type: "url",
    mode: "conservative",
    source: {
      input_type: "url",
      job_id: "job-1",
      job_ids: [],
      label: "https://example.com/",
    },
    summary: {
      headline: "1 measured issue is ready to address.",
      task_count: actionPlan.tasks.length,
      opportunity_count: opportunities.length,
      remaining_task_count: 0,
      verified_reference_count: 2,
      unverified_reference_count: 1,
      default_selected_ids: conservative,
    },
    selection: {
      mode: "conservative",
      selected_task_ids: conservative,
      conservative_default_ids: conservative,
      ambitious_default_ids: ambitious,
      available_task_ids: available,
      selected_task_count: conservative.length,
      total_task_count: available.length,
    },
    opportunities,
    verified_references: [makeResearchReference(), makeStandardReference()],
    unverified_references: [
      {
        source_id: "study-2",
        claim_id: "study-2#partial",
        title: "Partial source with no locator",
        citation: "Example (2020). A partial source.",
        verification_state: "partial",
        reason: "The claim has not been located in the source.",
      },
    ],
    action_plan: actionPlan,
    intelligence: null,
    context: null,
    visual_evidence: [],
    limitations: [
      "Degeneric rendered https://example.com/ in a browser. It did not read the source repository.",
      "Only the captured page was analysed. Other pages may differ.",
    ],
    engine: {
      name: "degeneric-improvement",
      version: "1.0.0",
      prompt_versions: { research_registry: "1" },
    },
    generated_at: "2026-12-13T00:00:00Z",
    ...overrides,
  };
}

export function makeEmptyReport(): ImprovementReport {
  const actionPlan = makeActionPlan({ tasks: [], summary: {
    total: 0,
    by_priority: { high: 0, medium: 0, low: 0 },
    by_effort: { small: 0, medium: 0, large: 0 },
    start_here: [],
    recommended_order: [],
  } });
  return makeImprovementReport({
    action_plan: actionPlan,
    opportunities: [],
    verified_references: [],
    unverified_references: [],
    summary: {
      headline: "No measured finding produced an actionable improvement.",
      task_count: 0,
      opportunity_count: 0,
      remaining_task_count: 0,
      verified_reference_count: 0,
      unverified_reference_count: 0,
      default_selected_ids: [],
    },
  });
}
