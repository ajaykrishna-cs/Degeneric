"""Research-informed design knowledge used by the Phase 4 reasoning layer.

Two tables live here:

- :data:`PRINCIPLES`: the documented principles, each with a real source, what
  the evidence supports, how Degeneric applies it and its limitations. The
  full reference document is ``docs/DESIGN_KNOWLEDGE.md``.
- :data:`PLAYBOOK`: the deterministic interpretation for each finding theme.
  It is the fallback when no model is configured, and it supplies the
  priority floor, effort and expected impact that a model cannot lower.

Nothing here is invented research. Where the support is design practice rather
than a controlled study, ``strength`` says ``practice``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Principle:
    """One documented design principle."""

    id: str
    name: str
    source: str
    supports: str
    application: str
    limitations: str
    strength: str = "moderate"


PRINCIPLES: dict[str, Principle] = {
    principle.id: principle
    for principle in (
        Principle(
            id="visual-hierarchy",
            name="Visual hierarchy",
            source="Wertheimer (1923), Gestalt theory; Nielsen Norman Group, visual hierarchy guidance",
            supports="Readers locate important content faster when size, weight and position mark its importance.",
            application="Checks that heading size steps are visible and that heading order matches document order.",
            limitations="Hierarchy is relative to the page. No single step size fits every layout.",
        ),
        Principle(
            id="similarity",
            name="Similarity",
            source="Wertheimer (1923), Gestalt principle of similarity",
            supports="Elements that share a treatment are read as one group, so mixed treatments suggest different roles.",
            application="Checks repeated type styles, button styles, radii and shadows for one shared system.",
            limitations="Deliberate variety can carry meaning. A count alone cannot show intent.",
        ),
        Principle(
            id="proximity",
            name="Proximity",
            source="Wertheimer (1923), Gestalt principle of proximity",
            supports="Spacing is read as grouping: close items belong together and wide gaps separate sections.",
            application="Checks whether repeated spacing values form a small, consistent set.",
            limitations="Spacing evidence does not show the reading task or the content grouping the author intended.",
        ),
        Principle(
            id="cognitive-load",
            name="Cognitive load",
            source="Sweller (1988), Cognitive Science, 12(2), 257-285",
            supports="Working memory is limited, so unnecessary variation in a visual system costs attention.",
            application="Raises the value of a small type scale, one button style and a consolidated palette.",
            limitations="Measured mostly in learning tasks. The size of the cost on a marketing page is not known.",
        ),
        Principle(
            id="consistency",
            name="Consistency and standards",
            source="Nielsen (1994), Usability Heuristics, heuristic 4",
            supports="Users learn a page faster when the same element looks and behaves the same way.",
            application="Groups component findings and keeps their priority at or above the measured severity.",
            limitations="Consistency can preserve a weak pattern. It is not a reason to keep a bad component.",
        ),
        Principle(
            id="prototypicality",
            name="Familiarity and prototypicality",
            source="Nielsen Norman Group, Jakob's Law of Internet User Experience",
            supports="Users bring expectations from other sites, so a familiar pattern needs no new learning.",
            application="Context classification keeps category norms in view without treating a trend as a defect.",
            limitations="Familiarity is not a rule against originality. Degeneric never asks a page to copy a trend.",
        ),
        Principle(
            id="aesthetic-usability",
            name="Aesthetic-usability effect",
            source="Kurosu and Kashimura (1995), CHI; Tractinsky (1997), Interacting with Computers, 9(1)",
            supports="Users rate attractive interfaces as easier to use, and tolerate small problems more readily.",
            application="Explains why visual coherence matters, without presenting taste as a measurable defect.",
            limitations="Measured on short exposure and self-report. It does not excuse a usability or accessibility failure.",
        ),
        Principle(
            id="visual-complexity",
            name="Visual complexity",
            source="Tuch, Bargas-Avila, Opwis and Roth (2009), International Journal of Human-Computer Studies, 67(9), 703-715",
            supports="Higher visual complexity can slow performance and reduce a positive first impression.",
            application="Supports palette, type-scale and component-variety findings as possible complexity costs.",
            limitations="Complexity is partly subjective. A rich page is not automatically worse, and a sparse page is not automatically better.",
        ),
        Principle(
            id="credibility",
            name="Perceived credibility",
            source="Fogg et al. (2003), CHI, What makes web sites credible? A report on a large quantitative study",
            supports="Users judge credibility partly from visual design, including layout and typography.",
            application="Raises the importance of broken layout, poor contrast and visible inconsistency on trust-sensitive pages.",
            limitations="Self-reported judgements. Content and accuracy still dominate credibility.",
        ),
        Principle(
            id="readability-size",
            name="Text size and line spacing",
            source="Rello, Pielot and Marcos (2016), CHI, Make It Big! The Effect of Font Size and Line Spacing on Online Readability",
            supports="Larger text and wider line spacing improved reading performance in online reading tasks.",
            application="Supports findings about small body text, tight line height and negative tracking.",
            limitations="Short tasks and specific samples. Degeneric's 14px and 1.35 thresholds are heuristics, not WCAG minimums.",
        ),
        Principle(
            id="line-length",
            name="Line length",
            source="Bringhurst (2004), The Elements of Typographic Style, 3rd edition (45-75 characters)",
            supports="A moderate measure helps the eye return to the start of the next line.",
            application="Supports long-line findings, always with the estimate and its error stated.",
            limitations="Practice-based guidance. Degeneric estimates characters from width and font size, not from a text sample.",
        ),
        Principle(
            id="contrast",
            name="Text contrast",
            source="W3C (2023), WCAG 2.2, success criterion 1.4.3 Contrast (Minimum)",
            supports="Normal text needs a contrast ratio of at least 4.5:1 and large text at least 3:1.",
            application="Contrast findings are accessibility findings. A failure below 3:1 is raised to critical.",
            limitations="Degeneric infers one dominant background and does not measure text over images or gradients.",
        ),
        Principle(
            id="reflow",
            name="Reflow and responsive layout",
            source="W3C (2023), WCAG 2.2, success criterion 1.4.10 Reflow",
            supports="Content should reflow to a 320 CSS pixel width without two-dimensional scrolling.",
            application="Mobile horizontal overflow is treated as a serious usability and accessibility problem.",
            limitations="Degeneric measures at 390px, not the 320px reference width.",
        ),
        Principle(
            id="target-size",
            name="Target size",
            source="W3C (2023), WCAG 2.2, success criterion 2.5.8 Target Size (Minimum); Apple HIG 44pt; Material Design 48dp",
            supports="Small controls are harder to hit, especially on touch screens.",
            application="Supports small tap-target findings at mobile width.",
            limitations="Degeneric's 36px threshold is its own heuristic: above the WCAG minimum, below the platform guidance.",
        ),
        Principle(
            id="alt-text",
            name="Alternative text",
            source="W3C (2023), WCAG 2.2, success criterion 1.1.1 Non-text Content",
            supports="Images that carry meaning need a text alternative for screen-reader users.",
            application='A missing alt attribute is reported. alt="" is treated as a deliberate decorative image.',
            limitations="Degeneric cannot judge whether a present alt text is accurate or useful.",
        ),
        Principle(
            id="semantics",
            name="Structural semantics",
            source="W3C (2023), WCAG 2.2, success criterion 1.3.1 Info and Relationships",
            supports="Programmatic structure lets assistive technology present the page outline correctly.",
            application="Supports findings about heading order, landmarks and the page language.",
            limitations="Checks read captured DOM facts only. No full accessibility audit runs.",
        ),
        Principle(
            id="bypass-blocks",
            name="Bypass blocks",
            source="W3C (2023), WCAG 2.2, success criterion 2.4.1 Bypass Blocks",
            supports="Landmarks and a main region let keyboard and screen-reader users skip repeated content.",
            application="Supports missing main and navigation landmark findings.",
            limitations="Only visible, captured landmarks are known.",
        ),
        Principle(
            id="language",
            name="Page language",
            source="W3C (2023), WCAG 2.2, success criterion 3.1.1 Language of Page",
            supports="A declared language lets screen readers choose the right pronunciation.",
            application="Supports the missing page-language finding.",
            limitations="The declared value is not checked against the visible text.",
        ),
        Principle(
            id="scanning",
            name="Scanning and scannability",
            source="Nielsen (1997), Nielsen Norman Group, How Users Read on the Web",
            supports="Users scan rather than read word by word, so headings and short blocks help them find content.",
            application="Supports findings about long paragraphs and too few headings for the page length.",
            limitations="Behaviour varies by task and content type. Long prose can be correct on an editorial page.",
        ),
        Principle(
            id="minimalism",
            name="Aesthetic and minimalist design",
            source="Nielsen (1994), Usability Heuristics, heuristic 8",
            supports="Every extra element competes with the content that matters.",
            application="Lets the rules lower optional findings on a deliberately sparse page instead of treating sparse as a defect.",
            limitations="Minimalism does not excuse missing content or missing accessibility structure.",
        ),
        Principle(
            id="spacing-system",
            name="Spacing scale",
            source="Design-system practice, for example Material Design 3 layout guidance",
            supports="A small set of repeated spacing steps makes rhythm and grouping easier to read.",
            application="Supports spacing consolidation findings at low priority.",
            limitations="Practice-based. No controlled study shows that 4px or 8px steps are better than another scale.",
        ),
        Principle(
            id="image-resolution",
            name="Image resolution",
            source="Design and front-end practice for raster images",
            supports="A raster image shown wider than its source loses detail, and an oversized source wastes bandwidth.",
            application="Supports upscaling, distortion and oversized-image findings.",
            limitations="Practice-based. High-density sources and responsive image sets can defeat the measurement.",
        ),
        Principle(
            id="product-usability",
            name="Commerce usability",
            source="Baymard Institute, large-scale usability research on product lists and product pages",
            supports="Shoppers depend on consistent product cards, clear prices and controls that are easy to tap.",
            application="Raises the priority of component and tap-target findings on commerce pages, when the context is confident.",
            limitations="Observational usability research. It applies only to commerce pages and never to another category.",
        ),
    )
}


@dataclass(frozen=True)
class PlaybookEntry:
    """Deterministic interpretation and advice for one finding theme."""

    theme: str
    title: str
    interpretation: str
    why_it_matters: str
    improvement: str
    impact: str
    impact_level: str
    effort: str
    priority_floor: str
    principles: tuple[str, ...]
    context_categories: tuple[str, ...] = ()
    aesthetic: bool = False


_A11Y = ("accessibility",)

PLAYBOOK: dict[str, PlaybookEntry] = {
    entry.theme: entry
    for entry in (
        # Typography
        PlaybookEntry(
            theme="typography:hierarchy",
            title="Make the heading levels read as a clear order",
            interpretation=(
                "The measured size steps between heading levels are small, so the headings may read "
                "as one level of emphasis instead of a hierarchy."
            ),
            why_it_matters=(
                "A reader uses heading size to judge what a section is and how it relates to the next one. "
                "When the steps are close, scanning for a section takes longer."
            ),
            improvement=(
                "Widen the size difference between the main heading and each subordinate level, and keep "
                "the existing typefaces, weights and colour. A change to one or two steps is enough; the "
                "whole scale does not need a new style."
            ),
            impact="Headings become easier to tell apart, so the page outline is visible while scrolling.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("visual-hierarchy", "cognitive-load"),
        ),
        PlaybookEntry(
            theme="typography:readability",
            title="Improve the reading conditions of body text",
            interpretation=(
                "The measured body text is set in a way that makes continuous reading harder: small size, "
                "tight line spacing, tight tracking or a very wide measure."
            ),
            why_it_matters=(
                "Body text carries the argument of the page. Small or tightly set text raises the effort "
                "for every paragraph, and the effect is strongest on a laptop or phone."
            ),
            improvement=(
                "Adjust the body text treatment as measured: raise the size toward the common 16px body "
                "size, give the line height more room, and shorten very wide paragraphs with a content "
                "width limit. Keep the font family and colour."
            ),
            impact="Readers can follow paragraphs with less effort, especially at smaller viewports.",
            impact_level="high",
            effort="small",
            priority_floor="medium",
            principles=("readability-size", "line-length", "cognitive-load"),
            context_categories=("documentation", "editorial", "blog"),
        ),
        PlaybookEntry(
            theme="typography:system",
            title="Reduce the number of type styles",
            interpretation=(
                "The page uses more font families or font sizes than the content needs, which suggests the "
                "type system grew by addition rather than by a plan."
            ),
            why_it_matters=(
                "Each extra family or size is a new decision for the reader and a new rule to maintain. "
                "A smaller scale makes the existing emphasis easier to read."
            ),
            improvement=(
                "Choose the few families and sizes that carry the page, map every remaining style to one of "
                "them, and remove the rest. Start with styles that appear on only a few elements."
            ),
            impact="A smaller type system is easier to scan and much easier to keep consistent as the site grows.",
            impact_level="medium",
            effort="medium",
            priority_floor="low",
            principles=("similarity", "consistency", "cognitive-load"),
            aesthetic=True,
        ),
        # Layout
        PlaybookEntry(
            theme="layout:spacing",
            title="Consolidate spacing into one scale",
            interpretation=(
                "Many different spacing values are in use, so vertical rhythm and grouping are probably "
                "decided case by case rather than by a shared scale."
            ),
            why_it_matters=(
                "Spacing is read as grouping. Uneven gaps make related blocks look unrelated and unrelated "
                "blocks look connected."
            ),
            improvement=(
                "Pick a small set of spacing steps, map the measured values to the nearest step, and use "
                "those steps for section and component spacing. Keep the current page rhythm where a gap "
                "carries meaning."
            ),
            impact="Sections and components read as deliberate groups, and future pages are faster to build.",
            impact_level="medium",
            effort="medium",
            priority_floor="low",
            principles=("proximity", "consistency", "spacing-system"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="layout:width",
            title="Limit the content width on wide screens",
            interpretation=(
                "The widest container grows with the window and no maximum width was found, so paragraphs "
                "and cards can stretch on a large display."
            ),
            why_it_matters=(
                "Very wide text lines make it harder to find the next line, and very wide blocks weaken the "
                "sense of a composed page."
            ),
            improvement=(
                "Add a maximum content width around the main text column, and let full-bleed sections stay "
                "full width. Keep the current grid and alignment."
            ),
            impact="Text remains comfortable to read on large screens without changing the narrow layout.",
            impact_level="medium",
            effort="small",
            priority_floor="low",
            principles=("line-length", "readability-size"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="layout:alignment",
            title="Align content blocks to a shared edge",
            interpretation=(
                "Measured content blocks start at several different horizontal positions, so the page "
                "may not read as one column."
            ),
            why_it_matters=(
                "A shared edge is a quiet cue that blocks belong to the same layout. When every block starts "
                "at its own offset, the page takes longer to scan."
            ),
            improvement=(
                "Choose one left edge for the main content, place the measured blocks on it, and keep "
                "intentional indentation only where it marks a real group."
            ),
            impact="The page reads as one composed column instead of separate pieces.",
            impact_level="low",
            effort="small",
            priority_floor="low",
            principles=("proximity", "consistency"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="layout:balance",
            title="Check whether one side of the page is empty by intent",
            interpretation=(
                "Most content pixels sit on one side of the centre line. The other side holds little "
                "or nothing."
            ),
            why_it_matters=(
                "An asymmetric layout can be deliberate and strong. It can also leave a large area that "
                "reads as unfinished, especially on a wide screen."
            ),
            improvement=(
                "Decide whether the empty side is part of the composition. If it is not, move one element "
                "or widen the content column so both sides carry weight. Keep deliberate asymmetry."
            ),
            impact="The page looks intentional at both narrow and wide widths.",
            impact_level="low",
            effort="medium",
            priority_floor="low",
            principles=("proximity", "aesthetic-usability"),
            aesthetic=True,
        ),
        # Colour
        PlaybookEntry(
            theme="colour:palette",
            title="Simplify the colour palette",
            interpretation=(
                "The page uses many colours, including values that are almost the same. The palette may be "
                "larger than the roles it serves."
            ),
            why_it_matters=(
                "When similar colours carry different meanings, the reader cannot tell whether a shade "
                "change is deliberate. A smaller palette makes emphasis clearer."
            ),
            improvement=(
                "Group the measured colours by role (text, background, border, accent), choose one value per "
                "role, and merge near-identical values. Keep any colour that marks a real state."
            ),
            impact="Colour reads as a system, and emphasis is easier to spot.",
            impact_level="low",
            effort="medium",
            priority_floor="low",
            principles=("similarity", "consistency", "visual-complexity"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="responsiveness:edge",
            title="Give content room at the viewport edge",
            interpretation=(
                "Content blocks end within a couple of pixels of the image edge, so the page may be "
                "framed too tightly or partly cut off."
            ),
            why_it_matters=(
                "Content that touches the edge looks cropped and leaves no room for a focus ring, a "
                "shadow or a narrower screen. A small margin keeps the layout readable when the "
                "window shrinks."
            ),
            improvement=(
                "Add a side margin to the outermost container and check the page at a narrower "
                "width. Keep full-bleed images if the edge is deliberate."
            ),
            impact="The page reads as framed, and content still fits when the viewport is narrower.",
            impact_level="medium",
            effort="small",
            priority_floor="low",
            principles=("reflow", "proximity"),
            context_categories=("saas", "documentation", "corporate"),
        ),
        # Components
        PlaybookEntry(
            theme="components:consistency",
            title="Give repeated elements one shared size",
            interpretation=(
                "Blocks that look like the same kind of element differ in width or in the gaps between "
                "them, so the repeated set may have been built piece by piece."
            ),
            why_it_matters=(
                "Repeated elements are read as one group. When their size or spacing drifts, the group "
                "looks less orderly and is slower to compare."
            ),
            improvement=(
                "Choose one width and one gap for the repeated elements, set them from the same layout "
                "value, and let content wrap or truncate instead of changing the size."
            ),
            impact="A repeated set reads as one component and is easier to extend.",
            impact_level="low",
            effort="small",
            priority_floor="low",
            principles=("similarity", "consistency"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="components:buttons",
            title="Give buttons one shared treatment",
            interpretation=(
                "Buttons differ in text style or height, so similar actions may look like different kinds of "
                "control."
            ),
            why_it_matters=(
                "A button is the main call to action. When its treatment drifts, users must re-read each "
                "control to know what it does."
            ),
            improvement=(
                "Define one button style for each real role (primary, secondary, quiet), set one text style "
                "and one height per role, and map the measured buttons to those roles."
            ),
            impact="Actions become predictable, and the hierarchy between primary and secondary actions is clear.",
            impact_level="medium",
            effort="medium",
            priority_floor="medium",
            principles=("similarity", "consistency", "prototypicality"),
            context_categories=("ecommerce", "saas"),
        ),
        PlaybookEntry(
            theme="components:surfaces",
            title="Use one set of corner radii and shadows",
            interpretation=(
                "Several corner radii or shadow styles appear on structural elements. Similar surfaces are "
                "styled differently."
            ),
            why_it_matters=(
                "Radii and shadows signal surface level: a card, a panel, a menu. Mixed values blur that "
                "signal and make the page look less resolved."
            ),
            improvement=(
                "Choose one radius for cards and one for controls, and one shadow for raised surfaces. "
                "Apply them to the measured elements and remove the leftover values."
            ),
            impact="Surfaces read as a small, consistent set instead of one-off styles.",
            impact_level="low",
            effort="small",
            priority_floor="low",
            principles=("similarity", "consistency"),
            aesthetic=True,
        ),
        # Imagery
        PlaybookEntry(
            theme="imagery:resolution",
            title="Match image sources to their display size",
            interpretation=(
                "Some images are rendered larger than their source, stretched, or much larger than they are "
                "shown. The image set does not fit the layout."
            ),
            why_it_matters=(
                "An enlarged image looks soft, a stretched image looks wrong, and an oversized source costs "
                "download time for no visible gain."
            ),
            improvement=(
                "Supply a source at the rendered size, keep each aspect ratio, and add a responsive source "
                "set for high-density screens. Keep the current art direction."
            ),
            impact="Images stay sharp, and the page sends fewer bytes.",
            impact_level="medium",
            effort="medium",
            priority_floor="medium",
            principles=("image-resolution",),
        ),
        PlaybookEntry(
            theme="imagery:art-direction",
            title="Decide the image ratios on purpose",
            interpretation=(
                "The captured images use many different aspect ratios, so image size is probably set per "
                "image rather than by a shared frame."
            ),
            why_it_matters=(
                "Mixed ratios make a gallery or grid harder to align. They can also be a deliberate editorial "
                "choice, so this is an opportunity rather than a defect."
            ),
            improvement=(
                "Choose a small set of image frames per content type, for example one ratio for cards and one "
                "for hero images, and crop with object-fit. Keep any image whose ratio carries meaning."
            ),
            impact="Image groups align more easily and the page keeps a stable rhythm while images load.",
            impact_level="low",
            effort="medium",
            priority_floor="low",
            principles=("similarity", "proximity"),
            aesthetic=True,
        ),
        # Content
        PlaybookEntry(
            theme="content:scannability",
            title="Make long content easier to scan",
            interpretation=(
                "The page holds long paragraphs or few headings for its length, so a reader has few places "
                "to stop and find a section."
            ),
            why_it_matters=(
                "People scan before they read. Headings and shorter blocks let them decide where to start "
                "without reading everything."
            ),
            improvement=(
                "Add a heading at the start of each major section, break the longest paragraphs at a change "
                "of topic, and keep the existing voice and content."
            ),
            impact="Readers find the section they need faster and read more of the page.",
            impact_level="medium",
            effort="medium",
            priority_floor="low",
            principles=("scanning", "visual-hierarchy"),
            context_categories=("documentation", "editorial", "blog", "corporate"),
        ),
        # Responsiveness
        PlaybookEntry(
            theme="responsiveness:overflow",
            title="Remove horizontal overflow",
            interpretation=(
                "Some content is wider than the viewport, so the page needs sideways scrolling or loses part "
                "of its content."
            ),
            why_it_matters=(
                "Horizontal scrolling on a narrow screen hides content and makes every action slower. It is a "
                "functional problem, not a matter of taste."
            ),
            improvement=(
                "Find the measured elements that extend past the viewport, make their width fluid, and wrap "
                "or stack their content. Keep the desktop layout."
            ),
            impact="All content fits the screen, with no sideways scrolling.",
            impact_level="high",
            effort="medium",
            priority_floor="high",
            principles=("reflow",),
        ),
        PlaybookEntry(
            theme="responsiveness:navigation",
            title="Keep navigation reachable at every width",
            interpretation=(
                "A navigation landmark exists at desktop size but was not found at mobile size, so the menu "
                "may be hidden or placed outside the captured region."
            ),
            why_it_matters=(
                "Navigation is how a visitor reaches the rest of the site. If it cannot be found at mobile "
                "width, the page becomes a dead end."
            ),
            improvement=(
                "Keep a visible menu control at mobile width that opens the existing navigation. Reuse the "
                "desktop links and order."
            ),
            impact="Mobile visitors can reach every section of the site.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("reflow", "prototypicality"),
        ),
        PlaybookEntry(
            theme="responsiveness:tap-targets",
            title="Make touch targets large enough",
            interpretation=(
                "The measured mobile buttons are shorter than the usual touch target, so some controls may be "
                "hard to hit."
            ),
            why_it_matters=(
                "A small target causes mistaps, and the problem is worse for users with limited dexterity."
            ),
            improvement=(
                "Give each interactive control at least the height of the guideline in use, with padding "
                "rather than a larger font. Keep the current visual weight."
            ),
            impact="Controls are easier to hit on a phone, with fewer mistaps.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("target-size", "product-usability"),
            context_categories=("ecommerce", "saas"),
        ),
        PlaybookEntry(
            theme="responsiveness:text-scaling",
            title="Keep body text readable on mobile",
            interpretation=(
                "Body text is smaller at mobile width than at desktop width, so the page reduces reading size "
                "exactly where the screen is smallest."
            ),
            why_it_matters=("Small text on a phone is harder to read and often forces zooming."),
            improvement=(
                "Keep the body size at or above the desktop value on mobile, and let the line length shorten "
                "instead. Keep the type family."
            ),
            impact="Mobile reading matches the desktop reading experience.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("readability-size", "reflow"),
            context_categories=("documentation", "editorial", "blog"),
        ),
        # Accessibility
        PlaybookEntry(
            theme="accessibility:contrast",
            title="Raise text contrast to the WCAG AA level",
            interpretation=(
                "One or more measured text colours do not reach the WCAG AA contrast ratio against the "
                "dominant background."
            ),
            why_it_matters=(
                "Low contrast makes text unreadable for people with low vision and difficult for everyone in "
                "bright light. This is an accessibility requirement, not a style preference."
            ),
            improvement=(
                "Darken the text colour or lighten the background until the pair reaches at least 4.5:1. Keep "
                "the hue and the brand colour where possible, and re-measure the new pair."
            ),
            impact="Text is legible for more people and the page meets the contrast requirement for normal text.",
            impact_level="high",
            effort="small",
            priority_floor="critical",
            principles=("contrast",),
        ),
        PlaybookEntry(
            theme="accessibility:alt-text",
            title="Add alternative text to informative images",
            interpretation=(
                "Images were captured without an alt attribute, so assistive technology has nothing to "
                "announce for them."
            ),
            why_it_matters=(
                "A screen-reader user loses the content of the image. This is a WCAG A requirement."
            ),
            improvement=(
                'Add alt text that states the purpose of each informative image, and use alt="" for images '
                "that are purely decorative. Keep the image files."
            ),
            impact="Screen-reader users receive the same information as sighted users.",
            impact_level="high",
            effort="small",
            priority_floor="high",
            principles=("alt-text",),
        ),
        PlaybookEntry(
            theme="accessibility:landmarks",
            title="Name the page regions with landmarks",
            interpretation=(
                "A main or navigation landmark is missing, so the page regions are not named in the "
                "accessibility tree."
            ),
            why_it_matters=(
                "Landmarks let keyboard and screen-reader users jump to the main content or the menu instead "
                "of tabbing through the whole page."
            ),
            improvement=(
                "Wrap the primary content in a main element and the navigation in a nav element. Keep the "
                "existing markup and visual layout."
            ),
            impact="Assistive technology can list and reach the main regions of the page.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("semantics", "bypass-blocks"),
        ),
        PlaybookEntry(
            theme="accessibility:headings",
            title="Repair the heading outline",
            interpretation=(
                "The heading structure has a gap: no heading, no first-level heading, more than one first-level "
                "heading, or a skipped level."
            ),
            why_it_matters=(
                "The heading outline is the page's table of contents for assistive technology and for readers "
                "who scan."
            ),
            improvement=(
                "Use one first-level heading for the page topic, keep levels in order without skipping, and "
                "style with classes rather than by choosing a level for its size."
            ),
            impact="The page has a navigable outline that matches its visual hierarchy.",
            impact_level="medium",
            effort="small",
            priority_floor="medium",
            principles=("semantics", "visual-hierarchy"),
        ),
        PlaybookEntry(
            theme="accessibility:language",
            title="Declare the page language",
            interpretation=(
                "The html element has no language value, so a screen reader cannot choose the correct "
                "pronunciation."
            ),
            why_it_matters=(
                "Without a language, speech output may use the wrong pronunciation rules for the whole page."
            ),
            improvement=(
                'Set the lang attribute on the html element to the page language, for example lang="en".'
            ),
            impact="Screen readers pronounce the page in the intended language.",
            impact_level="low",
            effort="small",
            priority_floor="medium",
            principles=("language", "semantics"),
        ),
        # Visual identity
        PlaybookEntry(
            theme="visual_identity:type-system",
            title="Unify the typographic system",
            interpretation=(
                "Type styles are fragmented or one heading level uses different typefaces, so the page may "
                "not read as one designed system."
            ),
            why_it_matters=(
                "A shared type system makes the page easier to learn and gives the site a recognisable voice."
            ),
            improvement=(
                "Choose the styles that carry the page and map the remaining text to them. Keep one family "
                "per heading level, and remove styles that appear only once."
            ),
            impact="The page reads as one coherent typographic system.",
            impact_level="medium",
            effort="medium",
            priority_floor="low",
            principles=("similarity", "consistency", "aesthetic-usability"),
            aesthetic=True,
        ),
        PlaybookEntry(
            theme="visual_identity:accent-system",
            title="Use one accent colour for emphasis",
            interpretation=(
                "Several accent colours are used on links and buttons, so emphasis may not point to one "
                "intended action."
            ),
            why_it_matters=(
                "An accent colour is a signal. When many colours act as accents, the reader cannot tell which "
                "one marks the main action."
            ),
            improvement=(
                "Choose one accent for interactive emphasis and keep other colours for real states such as "
                "errors or success. Keep the current hue."
            ),
            impact="The primary action stands out and secondary actions stay quiet.",
            impact_level="medium",
            effort="small",
            priority_floor="low",
            principles=("similarity", "visual-hierarchy", "consistency"),
            aesthetic=True,
        ),
    )
}

#: Themes whose advice is a matter of visual preference unless the page is
#: broken elsewhere. The rules use this set to avoid penalising minimalism.
AESTHETIC_THEMES = {entry.theme for entry in PLAYBOOK.values() if entry.aesthetic}

#: Only these themes may reach ``critical`` and only with high severity
#: evidence. A design preference is never critical.
CRITICAL_THEMES = {"accessibility:contrast", "responsiveness:overflow"}

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
PRIORITY_LADDER = ("critical", "high", "medium", "low")


def principle_refs(ids: tuple[str, ...] | list[str]) -> list[dict[str, str]]:
    """Return the contract fields for a list of principle ids."""
    refs: list[dict[str, str]] = []
    for principle_id in ids:
        principle = PRINCIPLES.get(principle_id)
        if principle is None:
            continue
        refs.append(
            {
                "id": principle.id,
                "name": principle.name,
                "source": principle.source,
                "strength": principle.strength,
            }
        )
    return refs
