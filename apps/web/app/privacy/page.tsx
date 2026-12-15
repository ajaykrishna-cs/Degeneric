import type { Metadata } from "next";

import { ContentPage, Section, ToConfirm } from "@/components/content-page";

export const metadata: Metadata = {
  title: "Privacy Policy — Degeneric",
  description:
    "How Degeneric handles submitted URLs, screenshots and ZIP archives, where data is stored, and when it is removed.",
};

const linkClass = "underline decoration-line underline-offset-4 hover:text-ink";

export default function PrivacyPage() {
  return (
    <ContentPage
      title="Privacy Policy"
      lede="This policy describes what the Degeneric code does with the data you submit. It is based on the repository, not on a specific hosted service."
    >
      <Section title="Who is responsible">
        <p>
          This repository contains the application code. The person or organisation that runs a
          public copy of it is the data controller for that copy, and their own policy also
          applies.
        </p>
        <ToConfirm>
          the operator, contact address, hosting region, and whether a public instance exists.
          This page does not name a company or a contact because the repository does not contain
          one.
        </ToConfirm>
      </Section>

      <Section title="Data you submit">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            A public page URL, or two to five URLs in multi-page mode. The browser may also send
            the page title and the analysis options you choose.
          </li>
          <li>
            A screenshot file in PNG, JPEG or WebP format, with its display filename and size.
          </li>
          <li>A ZIP archive of website source, with its display filename and size.</li>
        </ul>
        <p>
          There is no account, sign-in, profile or payment step, so the application does not ask
          for your name, email address or other identity details. The API receives the request
          address of the client that submits the job, as any web server does.
        </p>
      </Section>

      <Section title="URL analysis">
        <p>
          The API resolves the host name, rejects private, loopback, link-local and metadata
          addresses, and then loads the page in Chromium on the server. Your browser does not
          contact the analysed site for the capture.
        </p>
        <p>
          The analysed site and its subresources see requests from the server that runs the
          capture, including its IP address and user agent. The API stores the page metadata,
          structure, computed styles, summary DOM data and PNG screenshots of the desktop and
          mobile views for the life of the job.
        </p>
      </Section>

      <Section title="Screenshot handling">
        <p>
          The browser checks the file type and size before upload, and the API checks them again
          with Pillow. Limits are 5 MB, 2560 by 6000 pixels and 10 million pixels by default. The
          image is decoded, verified, rotated by its EXIF orientation and converted to RGB.
        </p>
        <p>
          Only the re-encoded PNG is stored. The uploaded bytes are not served back or kept, and
          measurements run on a smaller copy whose longest side is at most 900 pixels. The display
          filename is cleaned and is never used as a file path.
        </p>
      </Section>

      <Section title="ZIP handling">
        <p>
          A ZIP archive is read in memory and inspected as static text. It is never extracted to
          disk and its code is never run. Default limits reject unsafe paths and links, nested
          archives, more than 500 files, more than 100 MB of expansion, oversized members and
          unusual compression ratios.
        </p>
      </Section>

      <Section title="Reports and exports">
        <p>
          Findings, recommendations, plans and generated prompts are held with the job while it
          exists. JSON and Markdown exports are built in your browser from data already loaded,
          and the files are saved by your browser. The application code does not set cookies, use
          browser storage or send analytics events.
        </p>
      </Section>

      <Section title="Storage and retention">
        <p>
          Jobs live in the API process memory. Screenshots and other artifacts live in a temporary
          directory on the API host, under the system temporary folder or the configured storage
          directory. There is no database and no report history.
        </p>
        <p>
          Jobs and their files expire after the configured time to live, one hour by default.
          Expired entries are removed when a new job is submitted. Restarting the API loses the
          job records, but stored files can remain in the temporary directory until the operator
          clears them. Do not treat a report as a permanent record.
        </p>
        <ToConfirm>
          the log retention of the host and the cleanup schedule for the temporary directory.
          The API logs a request id, method, path, status and job ids; it does not log the
          submitted URL or image contents by default.
        </ToConfirm>
      </Section>

      <Section title="External services">
        <p>
          The application calls no analytics, advertising or tracking service. Typefaces are
          fetched at build time and served by the app.
        </p>
        <p>
          AI interpretation is off by default, and the deterministic rules build the report
          without it. If the operator enables an OpenAI-compatible provider, the request can
          include the page title, description, final URL, page context, finding text and measured
          evidence, which may contain short text samples from the page. Screenshot jobs do not
          call a model. The operator chooses that provider, and its own privacy terms apply.
        </p>
        <ToConfirm>
          whether AI interpretation is enabled on the deployment you use, and if so, which
          provider and model.
        </ToConfirm>
      </Section>

      <Section title="Security">
        <p>
          URL captures block private and internal destinations, recheck every browser request and
          redirect, and pin the primary host after DNS validation. Uploads are size-limited.
          Screenshots are re-encoded. ZIP files are inspected without execution.
        </p>
        <p>
          The code has no authentication, rate limiting or per-user access control, so the
          operator must add a deployment boundary and abuse controls before public use. The
          security of data in transit depends on how the operator serves the app.
        </p>
        <ToConfirm>
          whether the deployed site uses HTTPS, who can reach the API, and what network and
          process isolation the host applies.
        </ToConfirm>
      </Section>

      <Section title="Your choices">
        <p>
          Submit only pages, images and archives that you have the right to analyse, and avoid
          confidential material. Because jobs expire and there is no account, the application
          itself has no stored profile to delete or export. Contact the operator for any request
          about a specific submission.
        </p>
        <ToConfirm>
          the contact address, the applicable legal jurisdiction and the response process for
          data requests.
        </ToConfirm>
      </Section>

      <Section title="Changes">
        <p>
          This page describes the current code. If the data flow changes, this page must change
          with it. The date of the last review is not recorded here; the repository history shows
          when the page changed.
        </p>
        <p>
          The application code is open source under the MIT License. See the{" "}
          <a href="/terms" className={linkClass}>
            Terms of Use
          </a>{" "}
          for the conditions of use.
        </p>
      </Section>
    </ContentPage>
  );
}
