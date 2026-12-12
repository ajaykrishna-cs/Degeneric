"use client";

import { useState } from "react";

import type {
  DesignAnalysis,
  DesignIntelligence,
  DesignRecommendation,
  RecommendationPriority,
  ValidationIssue,
} from "@/lib/api";
import { confidencePercent, dimensionLabel } from "@/lib/analysis";
import {
  categoryLabel,
  costLabel,
  EFFORT_LABELS,
  IMPACT_LABELS,
  PRIORITY_LABELS,
  priorityLabel,
  reasoningLabel,
  recommendationsByDimension,
  relatedFindings,
  sortRecommendations,
} from "@/lib/intelligence";
import { cn } from "@/lib/utils";

const PANEL_INDEX = "03";

const PRIORITY_STYLES: Record<RecommendationPriority, string> = {
  critical: "border-accent bg-accent text-paper",
  high: "border-accent text-accent",
  medium: "border-ink-soft text-ink-soft",
  low: "border-line text-muted",
};

function PriorityChip({ priority }: { priority: RecommendationPriority }) {
  return (
    <span
      className={cn(
        "shrink-0 border px-2 py-0.5 font-mono text-[0.6rem] uppercase tracking-[0.16em]",
        PRIORITY_STYLES[priority],
      )}
    >
      {priorityLabel(priority)}
    </span>
  );
}

function Heading({ intelligence }: { intelligence: DesignIntelligence | null }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-3">
      <div className="flex items-baseline gap-4">
        <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">
          {PANEL_INDEX}
        </span>
        <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">
          Design intelligence &amp; recommendations
        </h2>
      </div>
      {intelligence ? (
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Engine {intelligence.engine.version} ·{" "}
          {intelligence.summary.total === 1
            ? "1 recommendation"
            : `${intelligence.summary.total} recommendations`}
        </p>
      ) : null}
    </div>
  );
}

function ContextBlock({ intelligence }: { intelligence: DesignIntelligence }) {
  const { context } = intelligence;
  return (
    <div className="mt-6 border border-line">
      <div className="grid gap-6 border-b border-line p-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Website context
          </p>
          <p className="mt-2 font-serif text-2xl leading-tight text-ink">
            {categoryLabel(context.primary_category)}
          </p>
          <p className="mt-1 font-mono text-[0.65rem] uppercase tracking-[0.14em] text-muted">
            {confidencePercent(context.primary_confidence)} confidence ·{" "}
            {context.ambiguous ? "uncertain" : "consistent signals"}
          </p>
          <p className="mt-3 max-w-lg text-sm leading-relaxed text-ink-soft">{context.summary}</p>
          {context.alternatives.length > 0 ? (
            <p className="mt-2 text-xs leading-relaxed text-muted">
              Also possible:{" "}
              {context.alternatives
                .map((alt) => `${categoryLabel(alt.category)} (${confidencePercent(alt.confidence)})`)
                .join(", ")}
              .
            </p>
          ) : null}
        </div>
        <div>
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Signals used
          </p>
          {context.signals.length > 0 ? (
            <ul className="mt-2 space-y-1.5">
              {context.signals.slice(0, 6).map((signal) => (
                <li key={`${signal.kind}-${signal.value}`} className="text-xs leading-relaxed text-ink-soft">
                  <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
                    {signal.kind}
                  </span>{" "}
                  {signal.explanation}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs leading-relaxed text-muted">
              No strong signal was found. Advice that only fits one kind of site is withheld.
            </p>
          )}
        </div>
      </div>
      <p className="px-5 py-3 text-xs leading-relaxed text-muted">
        Context is inferred from one page. It guides the advice and never changes a measured finding.
      </p>
    </div>
  );
}

function PrioritySummary({ intelligence }: { intelligence: DesignIntelligence }) {
  const priorities: RecommendationPriority[] = ["critical", "high", "medium", "low"];
  return (
    <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
      {priorities.map((priority) => (
        <div key={priority} className="border border-line px-3 py-2">
          <dt className="font-mono text-[0.6rem] uppercase tracking-[0.16em] text-muted">
            {PRIORITY_LABELS[priority]}
          </dt>
          <dd className="mt-1 font-mono text-xl text-ink">
            {intelligence.summary.by_priority[priority] ?? 0}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function TopOpportunities({ intelligence }: { intelligence: DesignIntelligence }) {
  const top = sortRecommendations(intelligence.recommendations).slice(0, 3);
  if (top.length === 0) return null;
  return (
    <div className="mt-8">
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
        Most important opportunities
      </p>
      <ol className="mt-3 border-t border-line">
        {top.map((recommendation, index) => (
          <li key={recommendation.id} className="border-b border-line py-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <div className="flex min-w-0 items-baseline gap-3">
                <span className="font-mono text-[0.65rem] text-muted">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <p className="text-base leading-snug text-ink">{recommendation.title}</p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
                  {dimensionLabel(recommendation.dimension)}
                </span>
                <PriorityChip priority={recommendation.priority} />
              </div>
            </div>
            <p className="mt-1 pl-8 text-sm leading-relaxed text-ink-soft">
              {recommendation.expected_impact}
            </p>
          </li>
        ))}
      </ol>
    </div>
  );
}

function FindingEvidenceList({
  analysis,
  recommendation,
}: {
  analysis: DesignAnalysis | null;
  recommendation: DesignRecommendation;
}) {
  const findings = relatedFindings(analysis, recommendation);
  return (
    <div>
      <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
        Measured finding · Phase 3
      </p>
      {findings.length > 0 ? (
        <ul className="mt-2 space-y-2">
          {findings.map((finding) => (
            <li key={finding.id} className="border-l-2 border-line pl-3">
              <p className="text-sm leading-snug text-ink">
                {finding.title}{" "}
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
                  {finding.severity} · {confidencePercent(finding.confidence)} confidence
                </span>
              </p>
              <p className="mt-0.5 text-xs leading-relaxed text-ink-soft">{finding.description}</p>
            </li>
          ))}
        </ul>
      ) : (
        <ul className="mt-2 space-y-1">
          {recommendation.measured_observations.map((observation) => (
            <li key={observation} className="text-xs leading-relaxed text-ink-soft">
              {observation}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
        {recommendation.finding_ids.join(" · ")}
      </p>
    </div>
  );
}

function RecommendationCard({
  recommendation,
  analysis,
  issues,
}: {
  recommendation: DesignRecommendation;
  analysis: DesignAnalysis | null;
  issues: ValidationIssue[];
}) {
  return (
    <details className="group border-t border-line py-3">
      <summary className="flex cursor-pointer flex-wrap items-baseline justify-between gap-2">
        <span className="flex min-w-0 items-baseline gap-3">
          <span className="text-base leading-snug text-ink">{recommendation.title}</span>
          <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
            {recommendation.authored_by === "model" ? "model wording" : "rule wording"}
          </span>
        </span>
        <span className="flex shrink-0 items-center gap-2">
          <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
            {EFFORT_LABELS[recommendation.effort]}
          </span>
          <PriorityChip priority={recommendation.priority} />
        </span>
      </summary>

      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <FindingEvidenceList analysis={analysis} recommendation={recommendation} />
          <div className="border-l-2 border-accent/60 pl-3">
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Interpretation · {recommendation.authored_by === "model" ? "model" : "rules"}
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">
              {recommendation.interpretation}
            </p>
          </div>
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Why it matters
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">
              {recommendation.why_it_matters}
            </p>
          </div>
        </div>
        <div className="space-y-4">
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
              Suggested improvement
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink">
              {recommendation.suggested_improvement}
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-3 border border-line p-3">
            <div>
              <dt className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                Expected impact
              </dt>
              <dd className="mt-0.5 text-xs leading-relaxed text-ink-soft">
                {IMPACT_LABELS[recommendation.impact]}
              </dd>
            </div>
            <div>
              <dt className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                Effort
              </dt>
              <dd className="mt-0.5 text-xs leading-relaxed text-ink-soft">
                {EFFORT_LABELS[recommendation.effort]}
              </dd>
            </div>
            <div>
              <dt className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                Confidence
              </dt>
              <dd className="mt-0.5 font-mono text-xs text-ink-soft">
                {confidencePercent(recommendation.confidence)}
              </dd>
            </div>
            <div>
              <dt className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                Priority reason
              </dt>
              <dd className="mt-0.5 text-xs leading-relaxed text-ink-soft">
                {recommendation.priority_reason}
              </dd>
            </div>
          </dl>
          <p className="text-sm leading-relaxed text-ink-soft">{recommendation.expected_impact}</p>
        </div>
      </div>

      {recommendation.context_note ? (
        <p className="mt-3 border-l-2 border-line pl-3 text-xs leading-relaxed text-muted">
          {recommendation.context_note}
        </p>
      ) : null}

      {recommendation.affected_elements.length > 0 ? (
        <p className="mt-3 break-all font-mono text-[0.6rem] leading-relaxed text-muted">
          Elements: {recommendation.affected_elements.slice(0, 6).join("  ·  ")}
        </p>
      ) : null}

      <div className="mt-3">
        <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
          Supporting principles
        </p>
        <ul className="mt-1.5 space-y-1">
          {recommendation.principles.map((principle) => (
            <li key={principle.id} className="text-xs leading-relaxed text-ink-soft">
              <span className="text-ink">{principle.name}</span> · {principle.source}
              <span className="font-mono text-[0.6rem] uppercase tracking-[0.1em] text-muted">
                {" "}
                · {principle.strength}
              </span>
            </li>
          ))}
        </ul>
      </div>

      {issues.length > 0 ? (
        <ul className="mt-3 space-y-1">
          {issues.map((issue) => (
            <li key={`${issue.code}-${issue.message}`} className="text-xs leading-relaxed text-accent">
              Validation · {issue.message}
            </li>
          ))}
        </ul>
      ) : null}
    </details>
  );
}

function ProductionNotes({ intelligence }: { intelligence: DesignIntelligence }) {
  const [open, setOpen] = useState(false);
  const { validation, reasoning } = intelligence;
  return (
    <div className="mt-6 border-t border-line pt-4">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted hover:text-ink"
      >
        {open ? "Hide" : "Show"} how these recommendations were produced
      </button>
      {open ? (
        <div className="mt-3 grid gap-6 md:grid-cols-2">
          <div>
            <p className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
              Reasoning
            </p>
            <p className="mt-1 text-xs leading-relaxed text-ink-soft">{reasoningLabel(reasoning)}</p>
            <p className="mt-1 font-mono text-[0.6rem] leading-relaxed text-muted">
              {costLabel(reasoning)}
            </p>
            {reasoning.error ? (
              <p className="mt-1 text-xs leading-relaxed text-accent">{reasoning.error}</p>
            ) : null}
            <p className="mt-3 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
              Checks run
            </p>
            <p className="mt-1 text-xs leading-relaxed text-muted">{validation.checked.join(" · ")}</p>
          </div>
          <div>
            {validation.issues.length > 0 ? (
              <>
                <p className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
                  Validation record
                </p>
                <ul className="mt-1 space-y-1">
                  {validation.issues.map((issue) => (
                    <li key={`${issue.code}-${issue.message}`} className="text-xs leading-relaxed text-muted">
                      — {issue.action}: {issue.message}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="text-xs leading-relaxed text-muted">
                Every recommendation passed every check. No model text was rejected.
              </p>
            )}
            <p className="mt-3 font-mono text-[0.6rem] uppercase tracking-[0.14em] text-ink-soft">
              Limits
            </p>
            <ul className="mt-1 space-y-1">
              {intelligence.limitations.map((note) => (
                <li key={note} className="text-xs leading-relaxed text-muted">
                  — {note}
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function DesignIntelligencePanel({
  intelligence,
  analysis,
}: {
  intelligence: DesignIntelligence | null;
  analysis: DesignAnalysis | null;
}) {
  if (!intelligence) {
    return (
      <section className="mt-16 border-t border-line pt-5">
        <Heading intelligence={null} />
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-muted">
          Recommendations are not available for this capture. The measured findings and the technical
          evidence below are unaffected.
        </p>
      </section>
    );
  }

  const groups = recommendationsByDimension(intelligence);
  return (
    <section className="mt-16 border-t border-line pt-5">
      <Heading intelligence={intelligence} />
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-ink-soft">
        Findings describe what was measured. The interpretation explains what the pattern may mean.
        The suggestion says what to change. Each part stays separate, and every recommendation cites
        the findings behind it.
      </p>

      <ContextBlock intelligence={intelligence} />
      <PrioritySummary intelligence={intelligence} />
      <TopOpportunities intelligence={intelligence} />

      {intelligence.key_observations.length > 0 ? (
        <div className="mt-8">
          <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
            Key design observations
          </p>
          <ul className="mt-2 space-y-1.5">
            {intelligence.key_observations.map((observation) => (
              <li key={observation.text} className="text-sm leading-relaxed text-ink-soft">
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em] text-muted">
                  {observation.kind}
                </span>{" "}
                {observation.text}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="mt-8">
        <p className="font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted">
          Recommendations by dimension
        </p>
        {groups.length > 0 ? (
          <div className="mt-3">
            {groups.map((group) => (
              <div key={group.dimension} className="mb-6">
                <h3 className="border-b border-line pb-1 text-lg leading-tight text-ink">
                  {dimensionLabel(group.dimension)}
                </h3>
                {group.recommendations.map((recommendation) => (
                  <RecommendationCard
                    key={recommendation.id}
                    recommendation={recommendation}
                    analysis={analysis}
                    issues={intelligence.validation.issues.filter(
                      (issue) => issue.recommendation_id === recommendation.id,
                    )}
                  />
                ))}
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-sm leading-relaxed text-muted">
            No recommendation is supported by the measured findings for this page. That is a result,
            not a missing check.
          </p>
        )}
      </div>

      <ProductionNotes intelligence={intelligence} />
    </section>
  );
}
