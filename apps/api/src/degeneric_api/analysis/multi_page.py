"""Evidence-based comparisons across a small set of captured pages."""

from __future__ import annotations

import re
from collections import Counter
from statistics import median

from degeneric_schemas import (
    AnalysisSummary,
    DesignAnalysis,
    DesignIntelligence,
    FindingEvidence,
    IngestionResult,
    MultiPageComparison,
    MultiPageFinding,
)

SIZE_TOLERANCE = 0.15
WIDTH_TOLERANCE = 0.20
RADIUS_TOLERANCE_PX = 8


def compare_pages(
    pages: list[IngestionResult],
    analyses: list[DesignAnalysis] | None = None,
    intelligence: list[DesignIntelligence | None] | None = None,
) -> MultiPageComparison:
    """Compare measured page evidence; absent measurements never become findings."""
    findings: list[MultiPageFinding] = []
    _compare_heading_styles(pages, findings, analyses or [])
    _compare_accents(pages, findings)
    _compare_navigation(pages, findings)
    distinct_categories = (
        len({item.context.primary_category for item in (intelligence or []) if item}) > 1
    )
    _compare_layout(pages, findings, distinct_categories)
    _compare_spacing(pages, findings, distinct_categories)
    _compare_radii(pages, findings, distinct_categories)
    prompts = [
        f"Review {', '.join(item.pages_affected)}: {item.description} "
        f"Align the shared design pattern while preserving any intentional page theme."
        for item in findings
    ]
    by_severity = Counter(item.severity for item in findings)
    by_dimension = Counter(item.dimension for item in findings)
    return MultiPageComparison(
        findings=findings,
        summary=AnalysisSummary(
            total=len(findings),
            by_severity={key: by_severity.get(key, 0) for key in ("high", "medium", "low")},
            by_dimension=dict(by_dimension),
        ),
        limitations=[
            "Pages are assumed to belong to one site and share navigation. Separate products or "
            "templates may explain differences.",
            "Comparisons use captured measurements and DOM text. Dynamic interactions, hover "
            "states, and icon semantics are not assessed.",
            "Responsive measurements can vary by viewport. Typography and container checks use "
            "desktop evidence and tolerances.",
            "Large layout differences are not reported when individual page categories differ; "
            "that can reflect distinct content templates.",
        ],
        action_prompts=prompts[:30],
    )


def _label(page: IngestionResult) -> str:
    return page.website.final_url


def _style(page: IngestionResult):
    return page.styles.get("desktop") or next(iter(page.styles.values()), None)


def _structure(page: IngestionResult):
    return page.structure.get("desktop") or next(iter(page.structure.values()), None)


def _theme_tokens(page: IngestionResult) -> set[str]:
    hint = (page.website.theme_hint or "").lower()
    return set(re.findall(r"(?:^|\s)(?:dark|light|theme-[a-z0-9_-]+)(?=\s|$)", hint))


def _cross_theme(pages: list[IngestionResult]) -> bool:
    themes = {tuple(sorted(_theme_tokens(page))) for page in pages}
    return len(themes) > 1


def _finding(
    *,
    dimension: str,
    title: str,
    description: str,
    pages: list[IngestionResult],
    observed: dict[str, object],
    elements: list[str],
    confidence: float = 0.85,
    severity: str = "medium",
    limitations: str | None = None,
    related: list[str] | None = None,
    existing: list[MultiPageFinding] | None = None,
) -> MultiPageFinding:
    index = sum(item.dimension == dimension for item in (existing or [])) + 1
    return MultiPageFinding(
        id=f"multi-{dimension}-{index:03d}",
        dimension=dimension,  # type: ignore[arg-type]
        title=title,
        description=description,
        severity=severity,  # type: ignore[arg-type]
        confidence=confidence,
        evidence=FindingEvidence(
            observed=observed,
            elements=elements[:20],
            viewports=["desktop"],
        ),
        limitations=limitations,
        pages_affected=[_label(page) for page in pages],
        related_finding_ids=related or [],
    )


def _compare_heading_styles(pages, findings, analyses) -> None:
    values = {}
    included = []
    for page in pages:
        style = _style(page)
        h1 = (
            next((heading for heading in style.typography.headings if heading.level == 1), None)
            if style
            else None
        )
        if h1:
            values[_label(page)] = {
                "font_size_px": round(h1.font_size_px, 1),
                "font_family": h1.font_family.strip().lower(),
            }
            included.append(page)
    sizes = [entry["font_size_px"] for entry in values.values()]
    size_varies = (
        len(sizes) >= 2 and (max(sizes) - min(sizes)) / max(median(sizes), 1) > SIZE_TOLERANCE
    )
    families = {entry["font_family"] for entry in values.values()}
    if len(included) >= 2 and (size_varies or len(families) > 1):
        related = [
            finding.id
            for page, analysis in zip(pages, analyses, strict=False)
            if page in included
            for finding in analysis.findings
            if finding.dimension == "typography"
        ]
        findings.append(
            _finding(
                dimension="typography",
                title="Main heading styles differ across pages",
                description=(
                    "Page H1 typography varies beyond the comparison tolerance, which can "
                    "weaken a shared hierarchy."
                ),
                pages=included,
                observed={"h1_by_page": values, "size_tolerance": SIZE_TOLERANCE},
                elements=["h1"],
                severity="medium",
                limitations=(
                    "Typography differences may be intentional for distinct page templates."
                ),
                related=related,
                existing=findings,
            )
        )


def _compare_accents(pages, findings) -> None:
    by_page = {}
    included = []
    for page in pages:
        style = _style(page)
        accents = style.colors.accent if style else []
        if accents:
            top = max(accents, key=lambda color: color.element_count)
            by_page[_label(page)] = top.value.lower()
            included.append(page)
    values = set(by_page.values())
    if len(included) < 2 or len(values) < 2:
        return
    themed = _cross_theme(included)
    if themed:
        return
    findings.append(
        _finding(
            dimension="colour",
            title="Primary accent colours differ across pages",
            description=(
                "The most-used accent color is not the same on every page, which may make "
                "shared actions harder to recognize."
            ),
            pages=included,
            observed={"primary_accent_by_page": by_page},
            elements=["accent color"],
            severity="low"
            if len({page.website.theme_hint for page in included if page.website.theme_hint}) > 1
            else "medium",
            confidence=0.65
            if len({page.website.theme_hint for page in included if page.website.theme_hint}) > 1
            else 0.82,
            limitations=(
                "No contrasting theme token was found. Page templates may still explain "
                "the palette."
            ),
            existing=findings,
        )
    )


def _compare_navigation(pages, findings) -> None:
    menus = {}
    included = []
    for page in pages:
        structure = _structure(page)
        nav = [
            link.text.strip()
            for link in (structure.links if structure else [])
            if link.parent_role == "nav" and link.text and link.text.strip()
        ]
        has_nav = bool(
            structure and any(landmark.role == "nav" for landmark in structure.landmarks)
        )
        if nav or has_nav:
            menus[_label(page)] = nav
            included.append(page)
    if menus:
        for page in pages:
            menus.setdefault(_label(page), [])
        included = pages
    signatures = {tuple(items) for items in menus.values()}
    if len(included) < 2 or len(signatures) < 2:
        return
    findings.append(
        _finding(
            dimension="accessibility",
            title="Repeated navigation differs across pages",
            description=(
                "Navigation links are missing or appear in a different order across "
                "the submitted pages."
            ),
            pages=included,
            observed={"navigation_by_page": menus},
            elements=["nav a"],
            severity="medium",
            limitations=(
                "Assumes pages share one repeated navigation set. WCAG 2.2 SC 3.2.3 covers "
                "the relative order of repeated navigation."
            ),
            existing=findings,
        )
    )


def _compare_layout(pages, findings, distinct_categories: bool = False) -> None:
    if distinct_categories:
        return
    widths = {}
    included = []
    for page in pages:
        style = _style(page)
        candidates = style.layout.container_widths_px if style else []
        if candidates:
            widths[_label(page)] = round(median(candidates), 1)
            included.append(page)
    values = list(widths.values())
    if (
        len(included) >= 2
        and (max(values) - min(values)) / max(median(values), 1) > WIDTH_TOLERANCE
    ):
        findings.append(
            _finding(
                dimension="layout",
                title="Main content widths vary across pages",
                description=(
                    "Measured container widths differ by more than 20%, which may disrupt "
                    "a shared page grid."
                ),
                pages=included,
                observed={
                    "median_container_width_px_by_page": widths,
                    "tolerance": WIDTH_TOLERANCE,
                },
                elements=["main containers"],
                severity="low",
                confidence=0.7,
                limitations=(
                    "Different content templates may need different widths. Measurements "
                    "use the desktop viewport."
                ),
                existing=findings,
            )
        )


def _compare_radii(pages, findings, distinct_categories: bool = False) -> None:
    if distinct_categories:
        return
    radii = {}
    included = []
    for page in pages:
        style = _style(page)
        values = style.layout.radii_px if style else []
        if values:
            radii[_label(page)] = round(median(values), 1)
            included.append(page)
    values = list(radii.values())
    if len(included) >= 2 and max(values) - min(values) >= RADIUS_TOLERANCE_PX:
        findings.append(
            _finding(
                dimension="components",
                title="Component corner radii differ across pages",
                description=(
                    "Median corner radii vary by at least 8px, so similar controls may look "
                    "like different components."
                ),
                pages=included,
                observed={"median_radius_px_by_page": radii, "tolerance_px": RADIUS_TOLERANCE_PX},
                elements=["border-radius"],
                severity="low",
                confidence=0.72,
                limitations=(
                    "Different component families or page themes may use distinct radii "
                    "intentionally."
                ),
                existing=findings,
            )
        )


def _compare_spacing(pages, findings, distinct_categories: bool = False) -> None:
    if distinct_categories:
        return
    spacing = {}
    included = []
    for page in pages:
        style = _style(page)
        values = [
            item.value_px
            for item in (style.layout.spacing_values if style else [])
            if item.count >= 2 and item.value_px > 0
        ]
        if values:
            spacing[_label(page)] = round(median(values), 1)
            included.append(page)
    values = list(spacing.values())
    if len(included) < 2:
        return
    spread = max(values) - min(values)
    if spread < 4 or spread / max(median(values), 1) <= WIDTH_TOLERANCE:
        return
    findings.append(
        _finding(
            dimension="layout",
            title="Repeated spacing differs across pages",
            description=(
                "Median repeated spacing values differ by more than 20%, which may disrupt "
                "a shared spacing rhythm."
            ),
            pages=included,
            observed={"median_repeated_spacing_px_by_page": spacing, "tolerance": WIDTH_TOLERANCE},
            elements=["repeated spacing"],
            severity="low",
            confidence=0.68,
            limitations="Content templates may intentionally use different spacing scales.",
            existing=findings,
        )
    )
