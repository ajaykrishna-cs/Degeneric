import { AnalysisForm } from "@/components/analysis-form";
import { DimensionList, StageList } from "@/components/sections";
import { Button } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";

const REPO_URL = "https://github.com/ajaykrishna-cs/Degeneric";

export default function HomePage() {
  return (
    <div className="mx-auto flex w-full max-w-[1180px] flex-1 flex-col px-6 md:px-10">
      <header className="flex items-center justify-between gap-4 py-6">
        <p className="font-mono text-xs uppercase tracking-[0.32em] text-ink">Degeneric</p>
        <div className="flex items-center gap-5">
          <p className="hidden font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted sm:block">
            Design analysis · Four input modes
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
            Degeneric renders a website in a real browser, or reads a screenshot you upload. It
            measures typography, layout, colour and structure, then reports design findings that
            cite the measurement behind them. It also explains what those findings mean and what
            to change. No rewriting your code.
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
            Every capture records where each value came from: a viewport, an element and a
            computed style. Every finding shows the numbers it used, so you can check the
            claim.
          </p>
          <p className="mt-4 text-ink-soft">
            Measurable problems and design opportunities stay separate. A minimal page is not a
            defect. A popular pattern is not a fault. There is no overall design score.
          </p>
          <p className="mt-4 text-ink-soft">
            Recommendations keep the measured finding, the interpretation and the suggested change
            apart. Each one cites the findings behind it and the research it applies.
          </p>
        </section>

        <section className="mt-24 max-w-3xl border-t border-line pt-8">
          <h2 className="font-serif text-3xl leading-tight text-ink">Run locally</h2>
          <p className="mt-4 text-ink-soft">
            Degeneric runs on Windows with one setup command. Bun, uv and Playwright
            Chromium are checked, dependencies are installed, and the app starts locally.
          </p>
          <pre className="mt-5 overflow-x-auto border border-line bg-paper-deep/50 px-4 py-4 font-mono text-xs leading-relaxed text-ink-soft">
            <code>{`powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\launcher\\install.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\launcher\\start.ps1`}</code>
          </pre>
          <p className="mt-4 text-ink-soft">
            The app runs at <span className="font-mono text-sm">http://127.0.0.1:3000</span>. See
            the{" "}
            <a
              href="https://github.com/ajaykrishna-cs/Degeneric/blob/main/docs/LOCAL_SETUP.md"
              target="_blank"
              rel="noreferrer noopener"
              className="text-ink underline decoration-line underline-offset-4 transition-colors hover:text-accent"
            >
              local setup guide
            </a>{" "}
            for requirements, stop commands and troubleshooting.
          </p>
        </section>
      </main>
    </div>
  );
}
