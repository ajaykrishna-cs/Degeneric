const STAGES = [
  {
    label: "Capture",
    body: "Render the page in a real browser, or take an uploaded screenshot.",
    live: true,
  },
  {
    label: "Measure",
    body: "Read the DOM and CSS: type scale, spacing, colour, layout.",
    live: true,
  },
  {
    label: "Judge",
    body: "Measure hierarchy, spacing, contrast and consistency against fixed thresholds.",
    live: true,
  },
  {
    label: "Interpret",
    body: "Name the likely page context, explain what the findings mean and what to change.",
    live: true,
  },
];

const DIMENSIONS = [
  ["Visual identity", "Uniqueness, personality, consistency"],
  ["Typography", "Hierarchy, readability, font choices"],
  ["Layout", "Composition, spacing, balance"],
  ["Colour", "Palette, contrast, relationships"],
  ["Components", "Consistency and repetition"],
  ["Imagery", "Relevance, quality, direction"],
  ["Content presentation", "Hierarchy and readability"],
  ["Responsiveness", "Behaviour across screen sizes"],
  ["Accessibility", "Contrast, semantics, usability"],
];

function Rule() {
  return <div className="h-px w-full bg-line" aria-hidden="true" />;
}

export function StageList() {
  return (
    <section className="mt-24">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          How it works
        </h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          All four stages are live
        </p>
      </div>
      <Rule />
      <ol className="grid gap-x-10 sm:grid-cols-2 lg:grid-cols-4">
        {STAGES.map((stage, index) => (
          <li key={stage.label} className="border-b border-line py-5">
            <p className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">
              {String(index + 1).padStart(2, "0")}
            </p>
            <div className="mt-2 flex items-baseline justify-between gap-3">
              <h3 className="text-lg text-ink">{stage.label}</h3>
              <span
                className={
                  stage.live
                    ? "font-mono text-[0.6rem] uppercase tracking-[0.18em] text-accent"
                    : "font-mono text-[0.6rem] uppercase tracking-[0.18em] text-muted"
                }
              >
                {stage.live ? "Live" : "Next"}
              </span>
            </div>
            <p className="mt-1 text-sm leading-relaxed text-ink-soft">{stage.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function DimensionList() {
  return (
    <section className="mt-24">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          What gets evaluated
        </h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-muted">
          Nine dimensions
        </p>
      </div>
      <Rule />
      <dl className="grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
        {DIMENSIONS.map(([name, description], index) => (
          <div key={name} className="flex items-baseline gap-4 border-b border-line py-4">
            <dt className="w-6 shrink-0 font-mono text-[0.65rem] text-muted">
              {String(index + 1).padStart(2, "0")}
            </dt>
            <div>
              <dt className="text-base text-ink">{name}</dt>
              <dd className="text-sm text-muted">{description}</dd>
            </div>
          </div>
        ))}
      </dl>
    </section>
  );
}
