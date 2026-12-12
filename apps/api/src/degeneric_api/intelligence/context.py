"""Website context classification.

The layer reads page metadata, visible text and measured structure to estimate
what kind of page this is. It is deterministic and it always keeps its
uncertainty: a thin page gets ``other``, and a close call keeps the other
candidate.

Context never changes a measured finding. It only guides which advice is worth
giving, and the rules lower optional findings on a deliberately sparse page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from degeneric_schemas import IngestionResult
from degeneric_schemas.intelligence import (
    CategoryEstimate,
    ContextSignal,
    WebsiteCategory,
    WebsiteContext,
)

CONFIDENT_CATEGORY = 0.32
CONFIDENT_SIGNAL = 0.5
MAX_SCORE = 2.0
SIGNAL_CAP = 16
AMBIGUITY_GAP = 0.12

CATEGORY_LABELS: dict[WebsiteCategory, str] = {
    "saas": "a software product or SaaS site",
    "portfolio": "a personal portfolio",
    "ecommerce": "an online shop",
    "editorial": "an editorial publication",
    "corporate": "a corporate site",
    "creative_studio": "a creative studio or agency",
    "blog": "a blog",
    "documentation": "technical documentation",
    "landing_page": "a single landing page",
    "other": "an unclear page type",
}


@dataclass(frozen=True)
class Lexicon:
    """Keyword evidence for one category."""

    category: WebsiteCategory
    metadata: tuple[str, ...] = ()
    page_text: tuple[str, ...] = ()
    url_paths: tuple[str, ...] = ()


LEXICONS: tuple[Lexicon, ...] = (
    Lexicon(
        category="saas",
        metadata=(
            "platform",
            "software",
            "workflow",
            "automation",
            "analytics",
            "integrations",
            "cloud",
        ),
        page_text=(
            "pricing",
            "start free",
            "free trial",
            "book a demo",
            "dashboard",
            "for teams",
            "sign up",
        ),
        url_paths=("/pricing", "/features", "/product"),
    ),
    Lexicon(
        category="portfolio",
        metadata=("portfolio", "designer", "developer", "photographer", "illustrator", "freelance"),
        page_text=(
            "my work",
            "selected work",
            "projects",
            "about me",
            "get in touch",
            "case study",
        ),
        url_paths=("/work", "/projects", "/portfolio"),
    ),
    Lexicon(
        category="ecommerce",
        metadata=("shop", "store", "products", "buy", "checkout", "collection", "shipping"),
        page_text=("add to cart", "buy now", "shop now", "free shipping", "out of stock", "sale"),
        url_paths=("/shop", "/product", "/products", "/cart", "/collections"),
    ),
    Lexicon(
        category="editorial",
        metadata=(
            "magazine",
            "journal",
            "review",
            "story",
            "stories",
            "issue",
            "archive",
            "essays",
        ),
        page_text=("issue", "volume", "editor", "archive", "read the story", "features"),
        url_paths=("/issue", "/stories", "/magazine"),
    ),
    Lexicon(
        category="corporate",
        metadata=(
            "solutions",
            "enterprise",
            "clients",
            "company",
            "investors",
            "careers",
            "leadership",
        ),
        page_text=(
            "about us",
            "our services",
            "case studies",
            "contact us",
            "careers",
            "investor relations",
        ),
        url_paths=("/about", "/solutions", "/careers", "/investors"),
    ),
    Lexicon(
        category="creative_studio",
        metadata=("studio", "agency", "branding", "creative", "campaign", "we design"),
        page_text=(
            "our work",
            "selected projects",
            "what we do",
            "clients",
            "let's talk",
            "branding",
        ),
        url_paths=("/work", "/studio", "/projects"),
    ),
    Lexicon(
        category="blog",
        metadata=("blog", "posts", "newsletter", "author", "written by"),
        page_text=("blog", "read more", "posted on", "subscribe", "latest posts", "min read"),
        url_paths=("/blog", "/posts", "/news"),
    ),
    Lexicon(
        category="documentation",
        metadata=("documentation", "docs", "reference", "installation", "quickstart", "cli"),
        page_text=(
            "getting started",
            "installation",
            "api reference",
            "guide",
            "command",
            "configuration",
        ),
        url_paths=("/docs", "/documentation", "/reference", "/guide"),
    ),
    Lexicon(
        category="landing_page",
        metadata=("waitlist", "launch", "get early access"),
        page_text=(
            "get started",
            "sign up",
            "book a demo",
            "join the waitlist",
            "start free",
            "request a demo",
        ),
        url_paths=("/", "/start"),
    ),
)


@dataclass
class _Score:
    """Aggregate evidence for one category."""

    category: WebsiteCategory
    total: float = 0.0
    signals: list[ContextSignal] = field(default_factory=list)
    seen: set[str] = field(default_factory=set)

    def add(self, signal: ContextSignal) -> None:
        key = f"{signal.kind}:{signal.value.lower()}"
        if key in self.seen:
            return
        self.seen.add(key)
        self.signals.append(signal)
        self.total = min(MAX_SCORE, self.total + signal.weight)


def _visible_text(result: IngestionResult) -> str:
    parts: list[str] = []
    for structure in result.structure.values():
        for group in (structure.headings, structure.buttons, structure.links):
            for element in group:
                if element.text:
                    parts.append(element.text)
        if structure.hero is not None and structure.hero.text:
            parts.append(structure.hero.text)
        for paragraph in structure.paragraphs[:6]:
            if paragraph.text:
                parts.append(paragraph.text[:200])
    return " \n ".join(parts).lower()


def _has_phrase(text: str, phrase: str) -> bool:
    """Word-aware match, so ``shop`` does not match ``workshop`` twice."""
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text) is not None


def _structure_signals(result: IngestionResult, scores: dict[str, _Score]) -> None:
    structure = next(iter(result.structure.values()), None)
    if structure is None:
        return
    button_text = " ".join(
        (button.text or "").lower() for button in structure.buttons if button.text
    )
    link_text = " ".join((link.text or "").lower() for link in structure.links if link.text)
    forms = len(structure.forms)
    repeated = len(structure.repeated_groups)
    headings = len(structure.headings)
    sections = len(structure.sections)
    images = len(structure.images)
    text_length = next(iter(result.dom.values())).text_length if result.dom else 0

    def add(category: WebsiteCategory, value: str, weight: float, explanation: str) -> None:
        scores[category].add(
            ContextSignal(
                kind="structure",
                category=category,
                value=value,
                weight=weight,
                explanation=explanation,
            )
        )

    if "add to cart" in button_text or "buy now" in button_text:
        add("ecommerce", "cart actions", 0.6, "The page has cart or buy actions.")
    if forms >= 2 and repeated >= 2:
        add(
            "ecommerce",
            "repeated product groups",
            0.3,
            "Several forms and repeated groups look like a product list.",
        )
    if "pricing" in link_text or "pricing" in button_text:
        add("saas", "pricing link", 0.45, "The page links to pricing, common on product sites.")
    if "docs" in link_text or "documentation" in link_text:
        add("documentation", "docs link", 0.35, "The page links to documentation.")
    if headings >= 10 and text_length >= 12_000 and forms == 0 and repeated <= 1:
        add(
            "documentation",
            "long structured page",
            0.3,
            "Many headings and a long text body suggest reference content.",
        )
    if repeated >= 3 and images >= 4 and sections >= 3 and forms == 0:
        add(
            "blog",
            "repeated article blocks",
            0.25,
            "Repeated groups with images suggest an article list.",
        )
    if sections <= 3 and headings <= 4 and forms >= 1 and images <= 2:
        add(
            "landing_page",
            "short page with one form",
            0.3,
            "A short page with one form suits a single campaign page.",
        )
    if len(structure.landmarks) >= 4 and sections >= 5 and repeated == 0:
        add(
            "corporate",
            "many named sections",
            0.2,
            "A long page with named regions suits a corporate site.",
        )


def _url_signals(result: IngestionResult, scores: dict[str, _Score]) -> None:
    path = urlparse(result.website.final_url).path.lower()
    if path in {"", "/"}:
        return
    for lexicon in LEXICONS:
        for prefix in lexicon.url_paths:
            if prefix != "/" and path.startswith(prefix):
                scores[lexicon.category].add(
                    ContextSignal(
                        kind="url",
                        category=lexicon.category,
                        value=path[:60],
                        weight=0.3,
                        explanation=f"The address path starts with '{prefix}'.",
                    )
                )
                break


def _confidence(score: float) -> float:
    """Map a raw score to a bounded confidence. Never above 0.9."""
    return round(min(0.9, score / (score + 0.8)), 2)


def screenshot_context() -> WebsiteContext:
    """The context for an image-only analysis.

    A screenshot has no metadata, URL or visible text, so the category cannot
    be estimated. Reporting ``other`` with zero confidence keeps the advice
    free of category assumptions instead of guessing from a picture.
    """
    return WebsiteContext(
        primary_category="other",
        primary_confidence=0.0,
        summary=(
            "The page type cannot be estimated from an image alone, so recommendations "
            "avoid advice that only fits one kind of site."
        ),
        ambiguous=True,
        limitations=[
            "Identity signals come from metadata, URL and text, none of which an image holds.",
            "The type of page is unknown, so category-specific advice is withheld.",
        ],
    )


def classify_website(result: IngestionResult) -> WebsiteContext:
    """Estimate the page category from metadata, text, structure and URL."""
    scores = {lexicon.category: _Score(lexicon.category) for lexicon in LEXICONS}
    metadata_text = " ".join(
        part for part in (result.website.title, result.website.description) if part
    ).lower()
    page_text = _visible_text(result)

    for lexicon in LEXICONS:
        for phrase in lexicon.metadata:
            if metadata_text and _has_phrase(metadata_text, phrase):
                scores[lexicon.category].add(
                    ContextSignal(
                        kind="metadata",
                        category=lexicon.category,
                        value=phrase,
                        weight=0.25,
                        explanation=f"The page title or description contains '{phrase}'.",
                    )
                )
        for phrase in lexicon.page_text:
            if page_text and _has_phrase(page_text, phrase):
                scores[lexicon.category].add(
                    ContextSignal(
                        kind="page_text",
                        category=lexicon.category,
                        value=phrase,
                        weight=0.2,
                        explanation=f"Visible page text contains '{phrase}'.",
                    )
                )

    _url_signals(result, scores)
    _structure_signals(result, scores)

    estimates = sorted(
        (
            CategoryEstimate(
                category=category,
                confidence=_confidence(score.total),
                signals=sorted(score.signals, key=lambda signal: -signal.weight)[:8],
            )
            for category, score in scores.items()
            if score.total > 0
        ),
        key=lambda estimate: (-estimate.confidence, estimate.category),
    )
    best = estimates[0] if estimates else None
    limitations = [
        "Classification reads one page only, so a mixed site may show one page type.",
        "Only observable signals are used. The business goal and audience are not known.",
    ]

    if best is None or best.confidence < CONFIDENT_CATEGORY:
        used = [signal for estimate in estimates[:2] for signal in estimate.signals][:SIGNAL_CAP]
        confidence = round(min(0.5, best.confidence if best else 0.0), 2)
        return WebsiteContext(
            primary_category="other",
            primary_confidence=confidence,
            summary=(
                "The page does not show enough signals to classify its purpose. Recommendations "
                "avoid advice that only fits one kind of site."
            ),
            ambiguous=True,
            alternatives=estimates[:3],
            signals=used,
            limitations=limitations,
        )

    alternatives = [estimate for estimate in estimates[1:] if estimate.confidence >= 0.15][:3]
    ambiguous = (
        best.confidence < 0.5
        or (bool(alternatives) and best.confidence - alternatives[0].confidence < AMBIGUITY_GAP)
        or (
            bool(best.signals)
            and best.signals[0].weight < CONFIDENT_SIGNAL
            and len(best.signals) < 3
        )
    )
    label = CATEGORY_LABELS[best.category]
    summary = f"The page reads most like {label} ({round(best.confidence * 100)}% confidence)."
    if alternatives:
        other = CATEGORY_LABELS[alternatives[0].category]
        summary += f" {other.capitalize()} is also plausible."
    if ambiguous:
        summary += " The classification is uncertain, so context-specific advice is limited."
    return WebsiteContext(
        primary_category=best.category,
        primary_confidence=best.confidence,
        summary=summary,
        ambiguous=ambiguous,
        alternatives=alternatives,
        signals=best.signals[:SIGNAL_CAP],
        limitations=limitations,
    )
