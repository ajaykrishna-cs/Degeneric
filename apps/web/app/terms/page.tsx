import type { Metadata } from "next";

import { ContentPage, Section, ToConfirm } from "@/components/content-page";

export const metadata: Metadata = {
  title: "Terms of Use — Degeneric",
  description:
    "The conditions for using the Degeneric analysis service, including acceptable use, output and liability.",
};

const linkClass = "underline decoration-line underline-offset-4 hover:text-ink";

export default function TermsPage() {
  return (
    <ContentPage
      title="Terms of Use"
      lede="These terms cover the use of the Degeneric analysis service. They describe the code as it exists in this repository."
    >
      <Section title="Agreement">
        <p>
          By using this service, you agree to these terms. If you do not agree, do not use the
          service. The operator of a hosted copy may add their own terms, and those terms apply
          to that copy.
        </p>
      </Section>

      <Section title="The service">
        <p>
          Degeneric analyses website design. It captures a page, reads a screenshot or inspects a
          ZIP archive, measures design properties, and reports findings, recommendations and an
          action plan.
        </p>
        <p>
          Results are heuristic guidance. They can be incomplete or wrong, and they depend on the
          input method. The accessibility review is not a WCAG audit, and no result is an overall
          score or a guarantee of quality. The service does not rewrite code, and it is not
          professional, legal or accessibility certification advice.
        </p>
      </Section>

      <Section title="Acceptable use">
        <ul className="list-disc space-y-2 pl-5">
          <li>Submit only pages, images and archives that you own or have permission to analyse.</li>
          <li>
            Do not use the service to attack, overload or scan a system, or to bypass the checks
            that block private and internal addresses.
          </li>
          <li>Do not upload malware, unlawful content or material you have no right to share.</li>
          <li>
            Do not attempt to break the service, reach another user&apos;s job, or use it in a way
            that breaks the law.
          </li>
          <li>
            Do not present a generated report as a certification, an audit or a guarantee from
            Degeneric or its creator.
          </li>
        </ul>
      </Section>

      <Section title="Your content">
        <p>
          You keep ownership of the URLs, images, archives and code you submit. You give the
          operator permission to process that content only to produce and show the report, and to
          keep it for the life of the job. The service does not claim ownership of your content.
        </p>
        <p>
          A report can quote page text, measurements and colours. You are responsible for the
          content you submit and for how you use the result.
        </p>
      </Section>

      <Section title="Reports and licence">
        <p>
          Reports are yours to use. The Degeneric source code is released under the MIT License,
          copyright (c) 2026 Ajay Krishna K. The full text is in the{" "}
          <code className="font-mono text-[0.85em] text-ink">LICENSE</code> file in the
          repository. The licence covers the software, not the content you analyse.
        </p>
      </Section>

      <Section title="Availability">
        <p>
          The service runs jobs in process memory and keeps artifacts in temporary storage. Jobs
          expire after the configured time to live, one hour by default, and are lost when the API
          restarts. There is no report history, backup or service level agreement. The service may
          change, pause or stop at any time.
        </p>
      </Section>

      <Section title="Third-party services">
        <p>
          URL analysis loads the page you submit and its subresources from the network. Those
          third-party sites handle that request under their own terms. If the operator enables an
          optional AI provider, that provider also handles the analysis data under its own terms.
        </p>
        <ToConfirm>
          whether AI interpretation and any other third-party service are enabled on the
          deployment you use.
        </ToConfirm>
      </Section>

      <Section title="No warranty">
        <p>
          The service is provided &ldquo;as is&rdquo; and &ldquo;as available&rdquo;, without
          warranties of any kind, to the extent the law allows. This matches the disclaimer in the
          MIT License for the code. The operator does not promise that a capture will succeed,
          that a finding is correct, or that the service will be uninterrupted.
        </p>
      </Section>

      <Section title="Limitation of liability">
        <p>
          To the extent the law allows, the operator and the creator are not liable for indirect,
          incidental or consequential loss, or for loss of data, profit or business, that results
          from use of the service or reliance on a report.
        </p>
        <ToConfirm>
          the liability wording and any consumer rights that apply in the operator&apos;s
          jurisdiction. This text is a plain description, not reviewed legal advice.
        </ToConfirm>
      </Section>

      <Section title="Governing law and contact">
        <p>
          These terms do not name a governing law, a court or a contact address, because the
          repository does not contain them.
        </p>
        <ToConfirm>
          the legal entity, contact address, governing law and dispute process for the deployment
          you use.
        </ToConfirm>
      </Section>

      <Section title="Changes">
        <p>
          These terms describe the current code. If the service changes, the terms must change
          with it. The repository history shows when this page changed. The{" "}
          <a href="/privacy" className={linkClass}>
            Privacy Policy
          </a>{" "}
          explains how submitted data is handled.
        </p>
      </Section>
    </ContentPage>
  );
}
