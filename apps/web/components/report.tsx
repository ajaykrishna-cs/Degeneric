"use client";

import { ActionPlanPanel } from "@/components/action-plan";
import { DesignAnalysisPanel } from "@/components/design-analysis";
import { DesignIntelligencePanel } from "@/components/design-intelligence";
import { Button } from "@/components/ui/button";
import type {
  ActionPlan,
  CaptureInfo,
  DesignAnalysis,
  DesignIntelligence,
  IngestionResult,
  SiteStyles,
} from "@/lib/api";
import { artifactUrl } from "@/lib/api";
import { familyName, host, label, ms, px, readableOn, timestamp } from "@/lib/format";
import { serializeReportExport } from "@/lib/report-export";
import { cn } from "@/lib/utils";

const MAX_PALETTE = 12;
const MAX_IMAGES = 12;

function Panel({
  index,
  title,
  note,
  children,
  className,
}: {
  index: string;
  title: string;
  note?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("mt-16 border-t border-line pt-5", className)}>
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex items-baseline gap-4">
          <span className="font-mono text-[0.65rem] tracking-[0.18em] text-accent">{index}</span>
          <h2 className="font-serif text-2xl leading-tight text-ink md:text-3xl">{title}</h2>
        </div>
        {note ? (
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">{note}</p>
        ) : null}
      </div>
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Row({ term, value }: { term: string; value: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-2.5">
      <dt className="text-sm text-muted">{term}</dt>
      <dd className="text-right font-mono text-xs text-ink-soft">{value}</dd>
    </div>
  );
}

export function Report({
  result,
  analysis,
  intelligence,
  actionPlan = null,
  onReset,
  showReset = true,
  showActionPlan = true,
}: {
  result: IngestionResult;
  analysis: DesignAnalysis | null;
  intelligence: DesignIntelligence | null;
  actionPlan?: ActionPlan | null;
  onReset: () => void;
  showReset?: boolean;
  showActionPlan?: boolean;
}) {
  const viewportNames = Object.keys(result.captures);
  const primaryName =
    (viewportNames.includes("desktop") ? "desktop" : viewportNames[0]) ??
    Object.keys(result.structure)[0] ??
    "";
  const isProject = analysis?.input_type === "project" || result.rendering.engine === "static-source";
  const primaryStyles: SiteStyles | undefined = result.styles[primaryName];
  const primaryStructure = result.structure[primaryName];
  const primaryDom = result.dom[primaryName];
  const website = result.website;

  function downloadJson() {
    const blob = new Blob([serializeReportExport(result, analysis, intelligence, actionPlan)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `degeneric-${host(website.final_url).replace(/[^a-z0-9.-]/gi, "-")}-full-report.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <header className="mt-12 border-y border-line py-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="min-w-0">
            <p className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-accent">
            {isProject ? "Project analysis complete" : "Capture complete"}
            </p>
            <h2 className="mt-3 max-w-2xl break-words font-serif text-3xl leading-tight text-ink md:text-4xl">
              {website.title ?? host(website.final_url)}
            </h2>
            {isProject ? (
              <p className="mt-2 font-mono text-xs text-ink-soft">
                {analysis?.project_type ?? "website project"} · {analysis?.project_pages?.length ?? 0} files inspected
              </p>
            ) : (
              <a
                href={website.final_url}
                target="_blank"
                rel="noreferrer noopener"
                className="mt-2 inline-block break-all font-mono text-xs text-ink-soft underline decoration-line underline-offset-4 hover:decoration-ink"
              >
                {website.final_url}
              </a>
            )}
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
              Download full report JSON
            </Button>
            {showReset ? (
              <Button type="button" variant="outline" size="sm" onClick={onReset}>
                New analysis
              </Button>
            ) : null}
          </div>
        </div>
        {website.description ? (
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-ink-soft">
            {website.description}
          </p>
        ) : null}
        <p className="mt-4 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          {analysis?.input_type === "project" ? "Analysed" : "Captured"} {timestamp(website.captured_at)} · {result.rendering.engine}
          {result.rendering.engine_version ? ` ${result.rendering.engine_version}` : ""} ·{" "}
          {ms(result.rendering.duration_ms)}
        </p>
      </header>

      {viewportNames.length > 0 ? (
        <Panel index="01" title="Captures" note={`${viewportNames.length} viewports`}>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            {viewportNames.map((name) => (
              <CaptureCard
                key={name}
                name={name}
                capture={result.captures[name]}
                title={website.title ?? host(website.final_url)}
              />
            ))}
          </div>
          {result.captures[primaryName]?.truncated ? (
            <p className="mt-4 text-sm text-muted">
              Full-page image is capped at 8000 px height. The measured page is{" "}
              {px(result.captures[primaryName].document.height)} tall.
            </p>
          ) : null}
        </Panel>
      ) : null}

      {isProject ? (
        <Panel index="01" title="Project analysis" note="Static source inspection">
          <p className="text-sm leading-relaxed text-muted">
            Source files were inspected without executing the project. Responsive layout,
            computed styles, and runtime behavior are unavailable.
          </p>
          <ul className="mt-4 list-disc pl-5 text-sm text-ink-soft">
            {(analysis?.project_pages ?? []).map((page) => <li key={page}>{page}</li>)}
          </ul>
          {analysis?.action_prompts?.length ? (
            <div className="mt-6">
              <h3 className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
                Actionable prompts
              </h3>
              <ul className="mt-2 space-y-3">
                {analysis.action_prompts.map((prompt, index) => (
                  <li key={index} className="border border-line p-3 text-sm text-ink-soft">
                    {prompt}
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="mt-4 text-sm text-muted">
              No actionable prompts were generated from the available source evidence.
            </p>
          )}
        </Panel>
      ) : null}

      <DesignAnalysisPanel analysis={analysis} />

      <DesignIntelligencePanel intelligence={intelligence} analysis={analysis} />

      {showActionPlan ? <ActionPlanPanel plan={actionPlan} /> : null}

      <div className="mt-16 flex flex-wrap items-baseline justify-between gap-3 border-b border-line pb-2">
        <h2 className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink">
          Technical evidence
        </h2>
        <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
          Raw measurements behind the findings
        </p>
      </div>

      <Panel index="05" title="Page facts" note={isProject ? "Read from source" : `Read at ${primaryName} size`}>
        <dl className="grid gap-x-10 md:grid-cols-2">
          <div>
            <Row term="HTTP status" value={website.http_status ?? "—"} />
            <Row term="Redirects" value={website.redirect_count} />
            <Row term="Language" value={website.language ?? "not declared"} />
            <Row term="Charset" value={website.charset ?? "not declared"} />
          </div>
          <div>
            <Row
              term="Page size"
              value={isProject ? "Unavailable in source" : `${Math.round(website.document.width)} × ${Math.round(website.document.height)}`}
            />
            <Row
              term="Elements"
              value={primaryDom ? `${primaryDom.element_count} · depth ${primaryDom.max_depth}` : "—"}
            />
            <Row
              term="Text length"
              value={primaryDom ? `${primaryDom.text_length.toLocaleString()} chars` : "—"}
            />
            <Row term="Viewport meta" value={website.viewport_meta ?? "not declared"} />
          </div>
        </dl>
        {primaryDom?.has_horizontal_overflow ? (
          <p className="mt-4 border-l-2 border-accent pl-4 text-sm text-ink-soft">
            The page is wider than the {primaryName} viewport. Some content needs horizontal
            scrolling.
          </p>
        ) : null}
      </Panel>

      {primaryStyles ? <TypographyPanel styles={primaryStyles} index="06" /> : null}
      {primaryStyles ? <ColorPanel styles={primaryStyles} index="07" /> : null}
      {primaryStructure ? <StructurePanel structure={primaryStructure} index="08" /> : null}
      {primaryStyles ? <LayoutPanel styles={primaryStyles} index="09" /> : null}
      {primaryStyles ? <ImageryPanel styles={primaryStyles} index="10" /> : null}

      <section className="mt-16 border-t border-line pt-5">
        <p className="max-w-2xl text-sm leading-relaxed text-muted">
          Every finding above cites the measurement it came from. There is no overall design
          score: a common pattern is not by itself a fault. Recommendations connect measured
          findings to practical, context-aware changes and cite the evidence behind them.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="button" variant="outline" size="sm" onClick={downloadJson}>
            Download full report JSON
          </Button>
          {showReset ? (
            <Button type="button" variant="ghost" size="sm" onClick={onReset}>
              Clear
            </Button>
          ) : null}
        </div>
      </section>
    </div>
  );
}

function CaptureCard({
  name,
  capture,
  title,
}: {
  name: string;
  capture: CaptureInfo;
  title: string;
}) {
  const src = artifactUrl(capture.screenshot_url);
  return (
    <figure className="flex flex-col border border-line bg-paper-deep/50">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-4 py-3">
        <span className="font-mono text-[0.65rem] uppercase tracking-[0.22em] text-ink">
          {label(name)}
        </span>
        <span className="font-mono text-[0.65rem] text-muted">
          {capture.image_width} × {capture.image_height}
          {capture.truncated ? " · truncated" : ""}
        </span>
      </figcaption>
      {src ? (
        <div className={cn("overflow-auto bg-paper-deep/60", name === "mobile" ? "max-h-[520px]" : "max-h-[620px]")}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={src}
            alt={`Full-page ${name} capture of ${title}`}
            width={capture.image_width}
            height={capture.image_height}
            className="block h-auto w-full"
            decoding="async"
          />
        </div>
      ) : (
        <div className="px-4 py-10 text-sm text-muted">No screenshot was stored.</div>
      )}
      <div className="mt-auto flex flex-wrap items-baseline justify-between gap-2 border-t border-line px-4 py-3">
        <span className="font-mono text-[0.65rem] text-muted">
          {capture.viewport.width} × {capture.viewport.height} viewport
        </span>
        {src ? (
          <a
            href={src}
            target="_blank"
            rel="noreferrer noopener"
            className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-ink-soft underline decoration-line underline-offset-4 hover:text-ink"
          >
            Open full image
          </a>
        ) : null}
      </div>
    </figure>
  );
}

function TypographyPanel({ styles, index }: { styles: SiteStyles; index: string }) {
  const type = styles.typography;
  return (
    <Panel index={index} title="Typography" note={`${type.families.length} families`}>
      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Families
          </p>
          <ul className="mt-2 border-t border-line">
            {type.families.length > 0 ? (
              type.families.map((item) => (
                <li
                  key={item.family}
                  className="flex items-baseline justify-between gap-4 border-b border-line py-2.5"
                >
                  <span className="truncate text-sm text-ink">{familyName(item.family)}</span>
                  <span className="shrink-0 font-mono text-xs text-muted">
                    {item.element_count}
                  </span>
                </li>
              ))
            ) : (
              <li className="border-b border-line py-2.5 text-sm text-muted">
                No font family data.
              </li>
            )}
          </ul>

          <p className="mt-6 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Type scale
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {type.sizes_px.length > 0 ? (
              type.sizes_px.map((size) => (
                <span
                  key={size}
                  className="border border-line px-2 py-1 font-mono text-[0.65rem] text-ink-soft"
                >
                  {px(size)}
                </span>
              ))
            ) : (
              <span className="text-sm text-muted">No sizes recorded.</span>
            )}
          </div>

          <dl className="mt-6 border-t border-line">
            <Row term="Body text" value={px(type.body_text_px)} />
            <Row term="Body line height" value={px(type.body_line_height_px)} />
          </dl>
        </div>

        <div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Heading styles
          </p>
          <table className="mt-2 w-full border-t border-line text-left">
            <thead>
              <tr className="border-b border-line">
                <th className="py-2 font-mono text-[0.65rem] font-normal uppercase tracking-[0.14em] text-muted">
                  Level
                </th>
                <th className="py-2 font-mono text-[0.65rem] font-normal uppercase tracking-[0.14em] text-muted">
                  Family
                </th>
                <th className="py-2 text-right font-mono text-[0.65rem] font-normal uppercase tracking-[0.14em] text-muted">
                  Size
                </th>
                <th className="py-2 text-right font-mono text-[0.65rem] font-normal uppercase tracking-[0.14em] text-muted">
                  Weight
                </th>
              </tr>
            </thead>
            <tbody>
              {type.headings.length > 0 ? (
                type.headings.map((heading) => (
                  <tr key={heading.level} className="border-b border-line">
                    <td className="py-2.5 font-mono text-xs text-ink">H{heading.level}</td>
                    <td className="max-w-[12rem] truncate py-2.5 text-sm text-ink-soft">
                      {familyName(heading.font_family)}
                    </td>
                    <td className="py-2.5 text-right font-mono text-xs text-ink-soft">
                      {px(heading.font_size_px)}
                    </td>
                    <td className="py-2.5 text-right font-mono text-xs text-ink-soft">
                      {heading.font_weight}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={4} className="border-b border-line py-2.5 text-sm text-muted">
                    No headings found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>

          {type.styles.length > 0 ? (
            <>
              <p className="mt-6 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
                Repeated styles
              </p>
              <ul className="mt-2 border-t border-line">
                {type.styles.slice(0, 6).map((style, index) => (
                  <li
                    key={`${style.role}-${style.font_size_px}-${index}`}
                    className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line py-2.5"
                  >
                    <span className="text-sm text-ink-soft">
                      {label(style.role)} · {familyName(style.font_family)}
                    </span>
                    <span className="font-mono text-[0.65rem] text-muted">
                      {px(style.font_size_px)} / {px(style.line_height_px)} · {style.element_count}{" "}
                      uses
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </div>
      </div>
    </Panel>
  );
}

function ColorPanel({ styles, index }: { styles: SiteStyles; index: string }) {
  const colors = styles.colors;
  const palette = colors.palette.slice(0, MAX_PALETTE);
  return (
    <Panel index={index} title="Colour" note={`${colors.palette.length} in use`}>
      {palette.length > 0 ? (
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {palette.map((color) => (
            <li key={`${color.value}-${color.role}`} className="border border-line">
              <div
                className="flex h-20 items-end p-2"
                style={{ backgroundColor: color.value, color: readableOn(color.value) }}
              >
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.12em]">
                  {color.value}
                </span>
              </div>
              <div className="flex items-baseline justify-between gap-2 px-2 py-2">
                <span className="font-mono text-[0.6rem] uppercase tracking-[0.14em] text-muted">
                  {color.role}
                </span>
                <span className="font-mono text-[0.6rem] text-ink-soft">{color.element_count}</span>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">No colour data was extracted.</p>
      )}

      <dl className="mt-6 grid gap-x-10 md:grid-cols-2">
        <Row term="Text colours" value={colors.text.length} />
        <Row term="Background colours" value={colors.background.length} />
        <Row term="Border colours" value={colors.border.length} />
        <Row term="Accent colours" value={colors.accent.length} />
      </dl>
    </Panel>
  );
}

function StructurePanel({
  structure,
  index,
}: {
  structure: IngestionResult["structure"][string];
  index: string;
}) {
  const counts = Object.entries(structure.counts).sort((a, b) => b[1] - a[1]);
  return (
    <Panel index={index} title="Structure" note={`${counts.length} measures`}>
      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Element counts
          </p>
          <dl className="mt-2 grid grid-cols-2 gap-x-6 border-t border-line">
            {counts.length > 0 ? (
              counts.map(([key, value]) => (
                <div
                  key={key}
                  className="flex items-baseline justify-between gap-3 border-b border-line py-2.5"
                >
                  <dt className="text-sm text-muted">{label(key)}</dt>
                  <dd className="font-mono text-xs text-ink-soft">{value}</dd>
                </div>
              ))
            ) : (
              <p className="border-b border-line py-2.5 text-sm text-muted">No counts.</p>
            )}
          </dl>
        </div>

        <div>
          <p className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Heading outline
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5 border-t border-line pt-3">
            {structure.heading_outline.length > 0 ? (
              structure.heading_outline.map((level, index) => (
                <span
                  key={`${level}-${index}`}
                  className="border border-line px-2 py-1 font-mono text-[0.6rem] text-ink-soft"
                >
                  H{level}
                </span>
              ))
            ) : (
              <span className="text-sm text-muted">No headings were found.</span>
            )}
          </div>

          <p className="mt-6 font-mono text-[0.65rem] uppercase tracking-[0.18em] text-muted">
            Repeated groups
          </p>
          <ul className="mt-2 border-t border-line">
            {structure.repeated_groups.length > 0 ? (
              structure.repeated_groups.map((group) => (
                <li
                  key={`${group.selector}-${group.signature}`}
                  className="border-b border-line py-2.5"
                >
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="truncate text-sm text-ink-soft">{group.signature}</span>
                    <span className="shrink-0 font-mono text-[0.65rem] text-muted">
                      ×{group.count}
                    </span>
                  </div>
                  {group.sample_text ? (
                    <p className="mt-1 truncate text-xs text-muted">“{group.sample_text}”</p>
                  ) : null}
                </li>
              ))
            ) : (
              <li className="border-b border-line py-2.5 text-sm text-muted">
                No repeated groups found.
              </li>
            )}
          </ul>
        </div>
      </div>
    </Panel>
  );
}

function LayoutPanel({ styles, index }: { styles: SiteStyles; index: string }) {
  const layout = styles.layout;
  return (
    <Panel index={index} title="Layout and spacing" note={`${layout.samples.length} samples`}>
      <dl className="grid gap-x-10 md:grid-cols-2">
        <div>
          <Row
            term="Content widths"
            value={
              layout.container_widths_px.length > 0
                ? layout.container_widths_px.slice(0, 5).map(px).join(" · ")
                : "—"
            }
          />
          <Row term="Max content width" value={px(layout.max_content_width_px)} />
          <Row
            term="Corner radii"
            value={layout.radii_px.length > 0 ? layout.radii_px.slice(0, 6).map(px).join(" · ") : "—"}
          />
        </div>
        <div>
          <Row
            term="Spacing values"
            value={
              layout.spacing_values.length > 0
                ? layout.spacing_values
                    .slice(0, 6)
                    .map((item) => px(item.value_px))
                    .join(" · ")
                : "—"
            }
          />
          <Row
            term="Section height"
            value={
              layout.samples.length > 0
                ? `${Math.round(Math.min(...layout.samples.map((sample) => sample.height_px)))}–${Math.round(
                    Math.max(...layout.samples.map((sample) => sample.height_px)),
                  )}px`
                : "—"
            }
          />
          <Row term="Samples" value={layout.samples.length} />
        </div>
      </dl>
    </Panel>
  );
}

function ImageryPanel({ styles, index }: { styles: SiteStyles; index: string }) {
  const images = styles.assets.images.slice(0, MAX_IMAGES);
  const backgrounds = styles.assets.background_images;
  return (
    <Panel
      index={index}
      title="Imagery"
      note={`${styles.assets.images.length} images · ${backgrounds.length} backgrounds`}
    >
      {images.length > 0 ? (
        <ul className="border-t border-line">
          {images.map((image, index) => (
            <li
              key={`${image.url}-${index}`}
              className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line py-3"
            >
              <div className="min-w-0 flex-1">
                <a
                  href={image.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="block truncate text-sm text-ink-soft underline decoration-transparent underline-offset-4 hover:decoration-line"
                >
                  {image.alt && image.alt.trim().length > 0 ? image.alt : image.url.split("/").pop()}
                </a>
                <p className="mt-0.5 truncate font-mono text-[0.6rem] text-muted">
                  {image.format ? image.format.toUpperCase() : "unknown format"} ·{" "}
                  {image.natural_width && image.natural_height
                    ? `${image.natural_width}×${image.natural_height} natural`
                    : "size unknown"}
                </p>
              </div>
              <span className="font-mono text-[0.65rem] text-muted">
                {Math.round(image.rendered_width)}×{Math.round(image.rendered_height)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">No images were found on the page.</p>
      )}
      {images.some((image) => !image.alt) ? (
        <p className="mt-4 text-sm text-muted">
          Some images have no alt text. This is recorded as a fact, not a finding.
        </p>
      ) : null}
    </Panel>
  );
}
