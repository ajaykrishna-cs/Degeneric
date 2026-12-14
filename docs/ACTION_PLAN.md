# Action Plan Engine (Phase 9)

Status: Phase 9 complete. The engine is deterministic and adds no external
service, no model call and no database.

## 1. What it does

Degeneric already measures findings and writes recommendations. The action
plan answers the next questions:

- What should I change first?
- What exactly should I do?
- Why does it matter?
- How do I know the change worked?

The engine reads a completed `DesignAnalysis` and its optional
`DesignIntelligence`. It returns an `ActionPlan` with ordered `ActionTask`
items. It never adds a finding, changes a measured value or presents a
recommendation as a proven defect.

```text
Findings ──▶ Recommendations ──▶ Action plan
   │              │                  │
 measured       interpreted        ordered work
 evidence       advice             with checks
```

## 2. Where it sits

```text
POST /api/v1/ingestions                       URL capture
GET  /api/v1/ingestions/{id}/action-plan      plan JSON
GET  /api/v1/ingestions/{id}/action-plan/markdown

POST /api/v1/screenshots                      image upload
GET  /api/v1/screenshots/{id}/action-plan     plan JSON
GET  /api/v1/screenshots/{id}/action-plan/markdown

POST /api/v1/multi-analysis                   multi-page result, includes action_plan
```

The URL and project flows build the plan on request from the stored analysis
and recommendations. The screenshot report includes the plan in its `report`
response. The multi-page response includes one cross-page plan.

The engine lives in
`apps/api/src/degeneric_api/actions/`:

- `planner.py`: grouping, priority, order, task assembly.
- `playbook.py`: one deterministic template per finding theme.
- `markdown.py`: Markdown export.

Contracts live in `packages/schemas/src/degeneric_schemas/action_plan.py`.

## 3. Grouping

One task answers one theme. The Phase 4 rules already group related findings
by theme, so their recommendations are the preferred grouping source. When
recommendations are absent, the planner calls the same `group_findings`
function directly.

Examples:

- body size, line height and line length findings become one reading task;
- button height and button text style findings become one button task;
- a repeated difference across pages becomes one task with several affected
  pages, not one task per page.

If a recommendation cites a finding that is not in the analysis, the task is
omitted and the plan records why. If a finding has no recommendation, no task
is manufactured for it.

## 4. Prioritisation

The plan uses three levels: `high`, `medium` and `low`.

The starting point is the recommendation priority. `critical` and `high` map to
`high`; the other values keep their level. When no recommendation exists, the
worst measured severity sets the starting level.

Three transparent adjustments follow:

| Condition | Effect | Reason |
| --- | --- | --- |
| Evidence includes the mobile viewport, and the dimension is responsiveness or accessibility | Raise to high | A mobile reflow or accessibility problem is a functional problem |
| The same difference repeats on two or more pages | Raise to at least medium | Repeated inconsistency affects more than one page, but can still be intentional |
| The lowest evidence confidence is below 0.45 | Keep at medium or below | Weak evidence must not become urgent work |

Accessibility failures with high-severity evidence keep their high level.
The task stores `priority_reason`, so a reader can check the decision.

## 5. Task contents

Each task contains:

| Field | Meaning |
| --- | --- |
| `title` | The proposed improvement |
| `dimension` | One of the nine design dimensions |
| `priority` | High, medium or low |
| `effort` | Small, medium or large |
| `priority_reason` | Why this level was chosen |
| `why_it_matters` | The practical significance |
| `evidence` | Finding ids, measured values, elements, viewports and page |
| `recommendation_ids` | The recommendations that produced the task |
| `affected_pages` | Pages or inspected source files |
| `implementation_steps` | Concrete actions, adapted to the input type |
| `expected_outcome` | What should be different afterwards |
| `acceptance_criteria` | Observable conditions for completion |
| `dependencies` | Tasks that should come first |
| `limitations` | What the analysis cannot know |
| `verification` | `reanalysis` or `manual` |

The implementation steps come from a per-theme template. The planner changes
the wording for the input type instead of inventing a selector, component name
or file path.

## 6. Order and dependencies

The recommended order is a topological sort with priority as the tie-breaker:

1. A task is ready only when its dependencies are done.
2. Ready tasks are ordered by priority, then dimension, then id.
3. `summary.recommended_order` lists every task once.
4. `summary.start_here` holds the first three.

Dependencies are deliberately small:

- `typography:hierarchy` follows `typography:system`;
- `visual_identity:type-system` follows the typography consolidation tasks;
- `visual_identity:accent-system` follows `colour:palette`.

The schema rejects a dependency on an unknown task, a self-dependency and a
cycle.

## 7. Input modes

| Input | How the plan adapts |
| --- | --- |
| URL | Uses captured evidence. Steps may refer to the measured elements. Only the captured page is known. |
| Screenshot | Steps stay conceptual. No selector, component name, source file or CSS rule is claimed. The element must be found by its appearance. |
| ZIP project | The inspected files are listed under affected pages. The plan states that the analysis does not map an element to one file. |
| Multi-page | Shared themes are grouped once. Evidence keeps page-specific ids and URLs. Cross-page comparison findings become their own tasks. |

If an analysis has no findings, the plan is valid and empty. The UI shows an
empty state. No task is created to fill the report.

## 8. Verification and acceptance

Acceptance criteria describe observable conditions. Examples:

- a measured contrast pair reaches 4.5:1;
- horizontal overflow is absent at the tested viewport;
- the page contains a main landmark;
- re-analysis no longer reports the same measured finding, where the
  measurement is available.

`verification` separates two ideas:

- `reanalysis`: run Degeneric again on the same input or a new screenshot.
- `manual`: confirm by eye or with another tool, because the measurement does
  not prove the design intent.

A task can be implemented and still unverified. The task text says so; an
implemented task is not automatically a successful design change.

## 9. Exports

- The report UI can copy one task as Markdown.
- It can copy the complete plan as Markdown.
- It can download the plan as JSON.
- The full report JSON export includes `action_plan`.
- The API returns Markdown at `/action-plan/markdown`.

The Markdown is plain enough for a GitHub issue, a project tracker or an AI
coding assistant. Phase 9 does not generate a detailed AI coding prompt.

## 10. Validation

The plan is rejected by the shared contract when:

- task ids repeat;
- a dependency names a missing task;
- a task depends on itself;
- the dependency graph has a cycle;
- the summary counts do not match the tasks;
- the recommended order does not list every task once.

The planner additionally checks that:

- every evidence reference comes from the analysis;
- every recommendation id exists in the supplied intelligence;
- priorities and efforts use the allowed values;
- grouping does not drop a finding id from the task it belongs to.

## 11. Limitations

- The plan does not estimate time, cost, conversion or business impact.
- It cannot verify a change by itself. Verification needs a new analysis.
- Intent is unknown. A repeated difference or a large palette can be
  deliberate.
- Screenshot tasks cannot name source code, selectors or files.
- Project tasks list inspected files, not the exact file for each element.
- The templates cover the current finding themes. An unknown theme gets a
  conservative review task.
- The plan is not a replacement for a full accessibility audit or a design
  review.

## 12. Tests

`apps/api/tests/test_action_plan.py` covers:

- basic generation and evidence traceability;
- priority ordering and effort;
- related-finding grouping and duplicate prevention;
- dependency order and circular rejection;
- unknown recommendation omission;
- empty findings and low confidence;
- screenshot and project wording;
- multi-page grouping and comparison findings;
- Markdown and JSON export.

Frontend tests in `apps/web/lib/action-plan.test.ts` and
`apps/web/lib/action-plan-panel.test.tsx` cover rendering, the summary,
expandable details, evidence anchors, copy text, the empty state and the
unavailable state.
