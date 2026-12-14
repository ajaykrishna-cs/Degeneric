import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ImprovementReportView } from "@/components/improvement-report";
import { makeEmptyReport, makeImprovementReport, makeOpportunity } from "@/lib/improvement-test-fixture";

function render(report = makeImprovementReport(), props: Record<string, unknown> = {}) {
  return renderToStaticMarkup(
    createElement(ImprovementReportView, { report, onReset: () => undefined, ...props }),
  );
}

describe("ImprovementReportView", () => {
  it("renders the opportunity data in the action plan's order", () => {
    const html = render();

    expect(html).toContain("Make the reading rhythm consistent");
    expect(html).toContain("High priority · 2 related tasks");
    expect(html).toContain("Change to make");
    expect(html).toContain(
      "Raise body text to 16px and align line height to the spacing scale.",
    );
    expect(html).toContain("Why it matters");
    expect(html).toContain("Small body text makes long passages harder to read.");
    expect(html).toContain("Expected outcome");
    expect(html).toContain("Readers scan the page without zooming.");
    expect(html).toContain("Verify by re-analysis");
    expect(html).toContain("https://example.com/about");
    expect(html).toContain("finding-typography-body");
    expect(html).toContain("Body text measures at least 16px on desktop.");
  });

  it("labels verified research evidence", () => {
    const html = render();

    expect(html).toContain(">Research<");
    expect(html).toContain("Verified research");
    expect(html).toContain("The effects of visual hierarchy on reading");
    expect(html).toContain("Section: Results");
  });

  it("labels normative standard evidence", () => {
    const html = render();

    expect(html).toContain(">Standard<");
    expect(html).toContain("Normative standard");
    expect(html).toContain("Web Content Accessibility Guidelines (WCAG) 2.2");
    expect(html).toContain("Criterion 1.4.3 Contrast (Minimum)");
  });

  it("labels established practice evidence", () => {
    const html = render();

    expect(html).toContain(">Practice<");
    expect(html).toContain("Established practice");
    expect(html).toContain("Use a readable type scale");
    expect(html).toContain("This is design practice, not a controlled study.");
  });

  it("labels direct measurement evidence and separates it from the other bases", () => {
    const html = render();

    expect(html).toContain(">Measured<");
    expect(html).toContain("What was observed");
    expect(html).toContain("Body text measured 12px; spacing values were not on one scale.");
    expect(html).toContain("2 measured findings · desktop + mobile · heuristic");
  });

  it("keeps unverified references separate and clearly unsupported", () => {
    const html = render();

    expect(html).toContain("Unverified references");
    expect(html).toContain("not used as support");
    expect(html).toContain("Partial source with no locator");
    expect(html).toContain("partial · The claim has not been located in the source.");
  });

  it("keeps every action plan task accessible", () => {
    const html = render();

    expect(html).toContain("All tasks");
    expect(html).toContain("Show all 2 tasks");
    expect(html).toContain("Raise body text to the recommended minimum");
    expect(html).toContain("Consolidate spacing into one scale");
    expect(html).toContain('id="action-task-typography-body"');
    expect(html).toContain('id="action-task-layout-spacing"');
  });

  it("renders a valid empty report as a result, not a missing check", () => {
    const html = render(makeEmptyReport());

    expect(html).toContain("did not produce an actionable improvement");
    expect(html).toContain("Nothing crossed a measured threshold");
    expect(html).toContain("not a clean bill of health");
    expect(html).toContain("Show all 0 tasks");
  });

  it("shows a no-image state for a ZIP project", () => {
    const report = makeImprovementReport({
      input_type: "project",
      source: {
        input_type: "project",
        job_id: "project-1",
        job_ids: [],
        label: "site.zip",
      },
    });
    const html = render(report, {
      projectFiles: [
        "index.html",
        "styles.css",
        "about.html",
        "contact.html",
        "pricing.html",
        "blog.html",
        "docs.html",
        "app.js",
        "theme.css",
        "readme.md",
      ],
    });

    expect(html).toContain("ZIP project");
    expect(html).toContain("Static files inspected");
    expect(html).toContain("No runtime screenshot exists for this input.");
    expect(html).toContain("index.html");
    expect(html).toContain("+2 more");
    expect(html).not.toContain("<img");
  });

  it("shows the uploaded screenshot for a screenshot input", () => {
    const report = makeImprovementReport({
      input_type: "screenshot",
      source: {
        input_type: "screenshot",
        job_id: "shot-1",
        job_ids: [],
        label: "page.png",
      },
    });
    const html = render(report, {
      visuals: [
        {
          label: "Uploaded screenshot",
          url: "/api/v1/screenshots/shot-1/image",
          width: 1280,
          height: 720,
        },
      ],
    });

    expect(html).toContain("Screenshot");
    expect(html).toContain("<img");
    expect(html).toContain('alt="Uploaded screenshot"');
    expect(html).toContain('src="/api/v1/screenshots/shot-1/image"');
    expect(html).not.toContain("Static files inspected");
  });

  it("preserves page context for multi-page input", () => {
    const report = makeImprovementReport({
      input_type: "multi_page",
      source: {
        input_type: "multi_page",
        job_id: null,
        job_ids: ["job-1", "job-2"],
        label: "2 pages",
      },
    });
    const html = render(report, {
      pages: [
        { label: "Home page", url: "https://example.com/" },
        { label: "About page", url: "https://example.com/about" },
      ],
    });

    expect(html).toContain("Multi-page URLs");
    expect(html).toContain("Pages in this analysis");
    expect(html).toContain("Home page");
    expect(html).toContain("About page");
    expect(html).toContain('href="https://example.com/about"');
  });

  it("displays input-specific limitations", () => {
    const html = render();

    expect(html).toContain("Input limits and report notes");
    expect(html).toContain(
      "Degeneric rendered https://example.com/ in a browser. It did not read the source repository.",
    );
    expect(html).toContain("Only the captured page was analysed. Other pages may differ.");
    expect(html).toContain("Limits of this report");
  });

  it("does not crash when optional data is missing", () => {
    const opportunity = makeOpportunity({
      recommended_change: null,
      acceptance_criteria: [],
      affected_pages: [],
      limitations: [],
      evidence_bases: [
        {
          kind: "direct_measurement",
          finding_ids: ["finding-1"],
          summary: "One measurable difference.",
          viewports: [],
          analysis_method: "deterministic",
        },
      ],
    });
    const report = makeImprovementReport({
      opportunities: [opportunity],
      verified_references: [],
      unverified_references: [],
      limitations: [],
      context: null,
      intelligence: null,
    });
    const html = render(report);

    expect(html).toContain("Make the reading rhythm consistent");
    expect(html).toContain("See the full task below for the specific change.");
    expect(html).toContain("The analysed input.");
    expect(html).not.toContain("Unverified references");
  });

  it("does not invent visual evidence when none was supplied", () => {
    const html = render();

    expect(html).not.toContain("<img");
    expect(html).not.toContain("What was inspected");
  });
});
