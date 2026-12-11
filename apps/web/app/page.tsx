import { AnalysisForm } from "@/components/analysis-form";
import { DimensionList, StageList } from "@/components/sections";
import { Button } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";

const REPO_URL = "https://github.com/ajaykrishna-cs/Degeneric";

export default function HomePage() {
  return (
    <div className="mx-auto flex min-h-screen max-w-[1180px] flex-col px-6 md:px-10">
      <header className="flex items-center justify-between gap-4 py-6">
        <p className="font-mono text-xs uppercase tracking-[0.32em] text-ink">Degeneric</p>
        <div className="flex items-center gap-5">
          <p className="hidden font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted sm:block">
            Phase 1 · Foundation
          </p>
          <Button asChild variant="ghost" size="sm" className="px-0">
            <a href={REPO_URL} rel="noreferrer noopener" target="_blank">
              GitHub
            </a>
          </Button>
        </div>
      </header>

      <div className="h-px w-full bg-line" aria-hidden="true" />

      <main className="flex-1">
        <section className="pt-16 md:pt-24">
          <Eyebrow tone="accent">Website design intelligence</Eyebrow>
          <h1 className="mt-6 max-w-4xl font-serif text-[clamp(2.6rem,6.5vw,5.2rem)] leading-[0.94] tracking-[-0.015em] text-ink">
            Most sites look finished.
            <br />
            Few look <em className="text-accent">considered</em>.
          </h1>
          <p className="mt-8 max-w-xl text-lg leading-relaxed text-ink-soft">
            Degeneric reads a website&rsquo;s typography, layout, colour and composition, then
            reports what makes it feel generic — with the evidence behind every judgement. No
            scores without reasons. No rewriting your code.
          </p>
        </section>

        <section className="mt-16 max-w-3xl md:mt-20">
          <AnalysisForm />
        </section>

        <StageList />
        <DimensionList />

        <section className="mt-24 max-w-3xl border-t border-line pt-8">
          <h2 className="font-serif text-3xl leading-tight text-ink">
            Analysis, not opinion
          </h2>
          <p className="mt-4 text-ink-soft">
            Every finding names a location, cites a measurement or a DOM fact, explains why it
            matters for this kind of site, and gives a suggested change with a priority and an
            effort estimate. Findings that cannot be supported are dropped before the report is
            built.
          </p>
          <p className="mt-4 text-ink-soft">
            Measurable problems and design opportunities stay separate. A minimal page is not a
            defect. A popular pattern is not a fault.
          </p>
        </section>
      </main>

      <footer className="mt-24 flex flex-col gap-4 border-t border-line py-8 text-sm text-muted sm:flex-row sm:items-center sm:justify-between">
        <p>Degeneric — beyond generic design.</p>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em]">
          MIT licensed · Phase 1 foundation
        </p>
      </footer>
    </div>
  );
}
