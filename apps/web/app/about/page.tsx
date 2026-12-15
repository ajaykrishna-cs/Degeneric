import type { Metadata } from "next";

import { ContentPage, Section } from "@/components/content-page";

export const metadata: Metadata = {
  title: "About — Degeneric",
  description:
    "What Degeneric does, who created it, the technology it uses and the licence it is released under.",
};

const PROFILE_URL = "https://github.com/ajaykrishna-cs";

const linkClass = "underline decoration-line underline-offset-4 hover:text-ink";

export default function AboutPage() {
  return (
    <ContentPage
      title="About Degeneric"
      lede="Degeneric analyses website design and reports measured findings with the evidence behind them. It does not score a design, and it does not rewrite your code."
    >
      <Section title="Purpose">
        <p>
          Most design reviews mix observation with opinion. Degeneric keeps them apart. It
          captures a page or reads an image, measures the design, and reports what the
          measurements show. Each finding cites the values it used, so you can check the claim.
          Measurable problems and design opportunities stay separate, and a minimal page is not
          treated as a defect.
        </p>
      </Section>

      <Section title="What it can do">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            Accept four input modes: a public URL, a screenshot, a ZIP of website source, or two
            to five related page URLs for comparison.
          </li>
          <li>
            Capture a URL in a real browser at desktop and mobile sizes, and read the DOM,
            computed styles, structure and screenshots.
          </li>
          <li>
            Inspect a screenshot from its pixels, or a ZIP project as static source, and state the
            limits of each method.
          </li>
          <li>
            Report on nine dimensions: visual identity, typography, layout, colour, components,
            imagery, content presentation, responsiveness and accessibility.
          </li>
          <li>
            Explain each finding, suggest a change, and build an ordered action plan with
            evidence, dependencies and acceptance criteria.
          </li>
          <li>
            Generate an implementation prompt from the plan, and export reports as JSON or
            Markdown.
          </li>
        </ul>
        <p>
          Findings are heuristic. Accessibility checks are not a WCAG audit, and a screenshot or
          ZIP cannot show runtime behaviour. Each report states what its input method could not
          measure.
        </p>
      </Section>

      <Section title="Creator">
        <p>
          Degeneric is designed and built by <strong className="font-medium text-ink">Ajay
          Krishna</strong>.
        </p>
        <p>
          GitHub profile:{" "}
          <a href={PROFILE_URL} target="_blank" rel="noreferrer noopener" className={linkClass}>
            github.com/ajaykrishna-cs
          </a>
        </p>
      </Section>

      <Section title="Technology">
        <p>This stack is taken from the repository at the time of writing:</p>
        <ul className="list-disc space-y-2 pl-5">
          <li>
            <strong className="font-medium text-ink">Web app:</strong> Next.js 15 with the App
            Router, React 19, TypeScript and Tailwind CSS 4. UI primitives use Radix UI Slot,
            class-variance-authority, clsx and tailwind-merge. Tests use Vitest.
          </li>
          <li>
            <strong className="font-medium text-ink">API:</strong> Python 3.11 or later, FastAPI,
            Uvicorn, Pydantic 2 and pydantic-settings.
          </li>
          <li>
            <strong className="font-medium text-ink">URL capture:</strong> Playwright with
            Chromium, rendered on the API host.
          </li>
          <li>
            <strong className="font-medium text-ink">Images:</strong> Pillow for decoding,
            validation and re-encoding. Tesseract OCR is optional and is not installed by default.
          </li>
          <li>
            <strong className="font-medium text-ink">Shared contracts:</strong> Pydantic models in
            a shared package, used by the API and its tests.
          </li>
          <li>
            <strong className="font-medium text-ink">Tooling:</strong> Bun for the web workspace
            and uv for the Python workspace.
          </li>
          <li>
            <strong className="font-medium text-ink">Typefaces:</strong> Instrument Serif, Inter
            Tight and JetBrains Mono, loaded through next/font.
          </li>
        </ul>
      </Section>

      <Section title="Licence">
        <p>
          Degeneric is released under the MIT License. Copyright (c) 2026 Ajay Krishna K. The full
          text is in the <code className="font-mono text-[0.85em] text-ink">LICENSE</code> file in
          the repository.
        </p>
      </Section>

      <Section title="Acknowledgements">
        <p>
          Degeneric is built with open-source software, including Next.js and React, Tailwind CSS,
          Radix UI, FastAPI, Uvicorn, Pydantic, Playwright, Pillow and Vitest. Tesseract is an
          optional OCR dependency. The typefaces are used under their respective open font
          licences. Thanks to the maintainers and contributors of these projects.
        </p>
      </Section>
    </ContentPage>
  );
}
