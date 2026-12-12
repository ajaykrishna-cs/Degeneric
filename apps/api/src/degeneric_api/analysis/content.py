"""Content presentation checks: heading distribution and text density."""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

MIN_SECTIONS_FOR_HEADING_CHECK = 5
FEW_HEADINGS = 3
LONG_PARAGRAPH_CHARS = 320
LONG_PARAGRAPH_MIN_SAMPLE = 2


def analyse_content(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("content")
    views = context.with_structure()
    if not views:
        out.missing("Page structure was not captured.")
        return out.result()

    out.check(
        "Heading distribution against page sections",
        "Paragraph length",
        "Text volume",
        "Section count",
    )

    for view in views:
        structure = view.structure
        if structure is None:
            continue
        _check_heading_distribution(out, view)
        _check_paragraph_length(out, view)

    return out.result()


def _check_heading_distribution(out: FindingCollector, view) -> None:
    structure = view.structure
    sections = len(structure.sections)
    headings = len(structure.headings)
    if sections < MIN_SECTIONS_FOR_HEADING_CHECK:
        return
    if headings >= FEW_HEADINGS:
        return
    out.add(
        title="Few headings for the page length",
        description=(
            f"The page has {sections} sections but only {headings} heading(s). "
            "Long pages without headings are hard to scan."
        ),
        severity="low",
        confidence=0.65,
        observed={"sections": sections, "headings": headings, "threshold": FEW_HEADINGS},
        viewports=[view.name],
        limitations="Only headings inside visible sections were captured.",
    )


def _check_paragraph_length(out: FindingCollector, view) -> None:
    structure = view.structure
    lengths = sorted(
        len(paragraph.text)
        for paragraph in structure.paragraphs
        if paragraph.text and len(paragraph.text) >= 120
    )
    if len(lengths) < LONG_PARAGRAPH_MIN_SAMPLE:
        return
    median = lengths[len(lengths) // 2]
    if median <= LONG_PARAGRAPH_CHARS:
        return
    out.add(
        title="Long paragraphs",
        description=(
            f"The median measured paragraph is {median} characters. "
            "Long blocks of text are harder to scan than short ones."
        ),
        severity="low",
        confidence=0.7,
        observed={
            "median_characters": median,
            "longest_characters": lengths[-1],
            "paragraphs_measured": len(lengths),
            "threshold_characters": LONG_PARAGRAPH_CHARS,
        },
        elements=[paragraph.selector for paragraph in structure.paragraphs[:5]],
        viewports=[view.name],
        limitations=(
            "Paragraph text is capped at 400 characters during capture, so a longer "
            "paragraph is measured as at least this length."
        ),
    )
