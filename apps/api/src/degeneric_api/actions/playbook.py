"""Deterministic task templates for the Phase 9 action plan.

Each template is written for one measured theme. The templates explain a
practical change, the steps to make it, the observable result and how to check
it. They never invent a selector, a file name, a colour value or a size that
the analysis did not measure.

The planner adapts these templates to the input type: a screenshot has no
source, a ZIP has inspected files but no runtime, and a multi-page plan applies
one shared change across the affected pages.
"""

from __future__ import annotations

from dataclasses import dataclass

from degeneric_schemas.action_plan import ActionEffort, ActionPriority, VerificationMethod


@dataclass(frozen=True)
class TaskTemplate:
    """One deterministic task template."""

    title: str
    why_it_matters: str
    implementation_steps: tuple[str, ...]
    expected_outcome: str
    acceptance_criteria: tuple[str, ...]
    effort: ActionEffort = "small"
    priority: ActionPriority = "medium"
    verification: VerificationMethod = "reanalysis"
    limitations: tuple[str, ...] = ()


TEMPLATES: dict[str, TaskTemplate] = {
    # -- Typography ------------------------------------------------------
    "typography:hierarchy": TaskTemplate(
        title="Make the heading levels read as a clear order",
        why_it_matters=(
            "Readers use heading size to judge what a section is and how it relates to the "
            "next one. When the steps are close, scanning for a section takes longer."
        ),
        implementation_steps=(
            "Compare the measured heading sizes in Evidence and note which levels are close.",
            "Choose a visible size step for each heading level, keeping the current typeface.",
            "Apply the step to the heading styles only; leave body text and captions unchanged.",
            "Check the outline at desktop and mobile widths, and keep the document order.",
        ),
        expected_outcome=(
            "Each heading level is visibly distinct, so the page outline is easy to scan."
        ),
        acceptance_criteria=(
            "Consecutive heading levels differ clearly in size.",
            "Heading order still matches the visible page structure.",
            "Re-analysis no longer reports the same heading-size finding, where the measurement "
            "is available.",
        ),
        limitations=(
            "A larger step is not always better. Very large headings can crowd small screens.",
        ),
    ),
    "typography:readability": TaskTemplate(
        title="Improve the reading conditions of body text",
        why_it_matters=(
            "Body text carries the argument of the page. Small or tightly set text raises the "
            "effort for every paragraph, and the effect is strongest on a laptop or phone."
        ),
        implementation_steps=(
            "Read the measured body size, line height and line length in Evidence.",
            "Raise the body size toward the common 16px reading size where the measurement is "
            "below it.",
            "Give the body line height more room and shorten very wide paragraphs with a content "
            "width limit.",
            "Keep the current font family and colour.",
        ),
        expected_outcome=(
            "Paragraphs are easier to follow, especially at smaller viewports."
        ),
        acceptance_criteria=(
            "Body text is at least as large as the measured value that triggered the finding.",
            "Line spacing is visibly looser and long lines are shortened.",
            "Re-analysis no longer reports the same readability finding, where the measurement "
            "is available.",
        ),
        limitations=(
            "The measurement is an estimate from computed or pixel values, not a reading test.",
        ),
    ),
    "typography:system": TaskTemplate(
        title="Reduce the number of type styles",
        why_it_matters=(
            "Each extra family or size is a new decision for the reader and a rule to maintain. "
            "A smaller scale makes the existing emphasis easier to read."
        ),
        implementation_steps=(
            "List the measured families and sizes, and mark the styles that appear repeatedly.",
            "Choose the few families and sizes that carry the page.",
            "Map every remaining style to one of them, starting with styles used on only a few "
            "elements.",
            "Remove the leftover declarations and recheck headings, body text and labels.",
        ),
        expected_outcome="The page uses a small, repeatable type system.",
        acceptance_criteria=(
            "Every visible text style maps to one of the chosen styles.",
            "Headings, body text, captions and labels remain distinguishable.",
            "Re-analysis reports fewer distinct families or sizes.",
        ),
        limitations=(
            "Some variation can be deliberate, for example a display face for one campaign.",
        ),
    ),
    # -- Layout ----------------------------------------------------------
    "layout:spacing": TaskTemplate(
        title="Consolidate spacing into one scale",
        why_it_matters=(
            "Spacing is read as grouping. Uneven gaps make related blocks look unrelated and "
            "unrelated blocks look connected."
        ),
        implementation_steps=(
            "List the measured spacing values and count how often each one repeats.",
            "Choose a small set of spacing steps that keeps the current page rhythm.",
            "Map the measured values to the nearest step, starting with section spacing.",
            "Reuse the same steps for component padding and gaps.",
        ),
        expected_outcome="Sections and components read as deliberate groups.",
        acceptance_criteria=(
            "Repeated spacing uses a small, documented set of steps.",
            "Related items stay closer than unrelated groups.",
            "Re-analysis reports fewer off-scale spacing values.",
        ),
        effort="medium",
        priority="low",
        limitations=(
            "Practice-based guidance. No single spacing scale fits every design.",
        ),
    ),
    "layout:width": TaskTemplate(
        title="Limit the content width on wide screens",
        why_it_matters=(
            "Very wide text lines make it harder to find the next line, and very wide blocks "
            "weaken the sense of a composed page."
        ),
        implementation_steps=(
            "Find the measured container width and check how it grows on a wide screen.",
            "Add a maximum width around the main text column.",
            "Keep full-bleed images and intentional edge-to-edge sections full width.",
            "Keep the current grid and alignment.",
        ),
        expected_outcome="Text stays comfortable to read on large screens.",
        acceptance_criteria=(
            "The main text column stops growing at a chosen maximum width.",
            "Full-bleed sections still reach the viewport edge.",
            "The narrow layout is unchanged.",
        ),
        limitations=(
            "Different content types may need different maximum widths.",
        ),
    ),
    "layout:alignment": TaskTemplate(
        title="Align content blocks to a shared edge",
        why_it_matters=(
            "A shared edge is a quiet cue that blocks belong to the same layout. When every block "
            "starts at its own offset, the page takes longer to scan."
        ),
        implementation_steps=(
            "Compare the measured left edges in Evidence.",
            "Choose one left edge for the main content column.",
            "Place the measured blocks on that edge.",
            "Keep intentional indentation only where it marks a real group.",
        ),
        expected_outcome="The page reads as one composed column instead of separate pieces.",
        acceptance_criteria=(
            "The main content blocks share one left edge.",
            "Intentional indentation is still visible where it carries meaning.",
            "Re-analysis reports fewer distinct left edges.",
        ),
        limitations=("Deliberate asymmetry or an editorial grid can justify different edges."),
    ),
    "layout:balance": TaskTemplate(
        title="Check whether one side of the page is empty by intent",
        why_it_matters=(
            "An asymmetric layout can be deliberate and strong. It can also leave a large area "
            "that reads as unfinished, especially on a wide screen."
        ),
        implementation_steps=(
            "Look at the screenshot or capture and identify the side that carries little content.",
            "Decide whether the empty side is part of the composition.",
            "If it is not, move one element or widen the content column so both sides "
            "carry weight.",
            "Keep deliberate asymmetry.",
        ),
        expected_outcome="The page looks intentional at both narrow and wide widths.",
        acceptance_criteria=(
            "The empty side is either used or clearly intentional.",
            "The page still reads as balanced at the tested widths.",
            "The layout remains stable when the window shrinks.",
        ),
        effort="medium",
        priority="low",
        verification="manual",
        limitations=(
            "Visual balance is partly subjective. The measurement cannot prove intent.",
        ),
    ),
    # -- Colour ----------------------------------------------------------
    "colour:palette": TaskTemplate(
        title="Simplify the colour palette",
        why_it_matters=(
            "When similar colours carry different meanings, the reader cannot tell whether a "
            "shade change is deliberate. A smaller palette makes emphasis clearer."
        ),
        implementation_steps=(
            "Group the measured colours by role: text, background, border and accent.",
            "Choose one value per role and merge near-identical values.",
            "Keep any colour that marks a real state, such as an error or success.",
            "Apply the chosen values to the measured elements.",
        ),
        expected_outcome="Colour reads as a system, and emphasis is easier to spot.",
        acceptance_criteria=(
            "Each colour role has one chosen value.",
            "State colours remain distinguishable.",
            "Re-analysis reports fewer distinct colours.",
        ),
        effort="medium",
        priority="low",
        limitations=("A large palette can be a deliberate brand or illustration choice."),
    ),
    "visual_identity:accent-system": TaskTemplate(
        title="Use one accent colour for emphasis",
        why_it_matters=(
            "An accent colour is a signal. When many colours act as accents, the reader cannot "
            "tell which one marks the main action."
        ),
        implementation_steps=(
            "List the measured accent colours and the elements that use them.",
            "Choose one accent for interactive emphasis.",
            "Keep other colours only for real states such as errors or success.",
            "Apply the accent to links and primary actions first.",
        ),
        expected_outcome="The primary action stands out and secondary actions stay quiet.",
        acceptance_criteria=(
            "Interactive emphasis uses one accent colour.",
            "State colours remain distinct from the accent.",
            "Re-analysis reports fewer accent colours.",
        ),
        limitations=("Multi-brand or themed pages may need more than one accent."),
    ),
    # -- Components ------------------------------------------------------
    "components:buttons": TaskTemplate(
        title="Give buttons one shared treatment",
        why_it_matters=(
            "A button is the main call to action. When its treatment drifts, users must re-read "
            "each control to know what it does."
        ),
        implementation_steps=(
            "List the measured button heights and text styles in Evidence.",
            "Define one button style for each real role: primary, secondary and quiet.",
            "Set one text style and one height per role.",
            "Map the measured buttons to those roles and remove leftover one-off styles.",
        ),
        expected_outcome="Actions are predictable and the hierarchy between them is clear.",
        acceptance_criteria=(
            "Every button maps to a defined role.",
            "Buttons in the same role share height and text style.",
            "Primary and secondary actions remain distinguishable.",
            "Re-analysis reports no inconsistent button height or text style.",
        ),
        effort="medium",
        limitations=("Icon-only and text-only controls can need separate rules."),
    ),
    "components:surfaces": TaskTemplate(
        title="Use one set of corner radii and shadows",
        why_it_matters=(
            "Radii and shadows signal surface level: a card, a panel, a menu. Mixed values blur "
            "that signal and make the page look less resolved."
        ),
        implementation_steps=(
            "List the measured radii and shadow styles.",
            "Choose one radius for cards and one for controls.",
            "Choose one shadow for raised surfaces.",
            "Apply them to the measured elements and remove the leftover values.",
        ),
        expected_outcome="Surfaces read as a small, consistent set.",
        acceptance_criteria=(
            "Cards and controls each use one chosen radius.",
            "Raised surfaces use one shadow style.",
            "Re-analysis reports fewer distinct radii or shadows.",
        ),
        priority="low",
        limitations=("Pill-shaped controls and circular avatars can be intentional exceptions."),
    ),
    "components:consistency": TaskTemplate(
        title="Give repeated elements one shared size",
        why_it_matters=(
            "Repeated elements are read as one group. When their size or spacing drifts, the "
            "group looks less orderly and is slower to compare."
        ),
        implementation_steps=(
            "Compare the measured widths and gaps of the repeated elements.",
            "Choose one width and one gap for the set.",
            "Set both from the same layout value.",
            "Let content wrap or truncate instead of changing the element size.",
        ),
        expected_outcome="A repeated set reads as one component.",
        acceptance_criteria=(
            "Repeated elements share one width and one gap.",
            "Long content wraps or truncates without changing the element size.",
            "Re-analysis reports no inconsistent repeated widths or gaps.",
        ),
        priority="low",
        limitations=("Some repeated elements may intentionally vary, for example featured cards."),
    ),
    # -- Imagery ---------------------------------------------------------
    "imagery:resolution": TaskTemplate(
        title="Match image sources to their display size",
        why_it_matters=(
            "An enlarged image looks soft, a stretched image looks wrong, and an oversized source "
            "costs download time for no visible gain."
        ),
        implementation_steps=(
            "Identify the measured images that are enlarged, stretched or oversized.",
            "Supply a source at the rendered size and keep each aspect ratio.",
            "Add a responsive source set for high-density screens.",
            "Keep the current art direction.",
        ),
        expected_outcome="Images stay sharp and the page sends fewer bytes.",
        acceptance_criteria=(
            "Enlarged images have a source at least as large as their display size.",
            "No image is stretched out of proportion.",
            "Oversized sources are replaced with a suitable size.",
        ),
        effort="medium",
        limitations=("High-density sources and responsive image sets can defeat the measurement."),
    ),
    "imagery:art-direction": TaskTemplate(
        title="Decide the image ratios on purpose",
        why_it_matters=(
            "Mixed ratios make a gallery or grid harder to align. They can also be a deliberate "
            "editorial choice, so this is an opportunity rather than a defect."
        ),
        implementation_steps=(
            "List the measured image aspect ratios.",
            "Choose a small set of frames per content type, for example one for cards and one "
            "for hero images.",
            "Crop with a consistent fit rule.",
            "Keep any image whose ratio carries meaning.",
        ),
        expected_outcome="Image groups align more easily and keep a stable rhythm while loading.",
        acceptance_criteria=(
            "Images in the same group share an aspect ratio.",
            "Cropping does not cut off important content.",
            "Re-analysis reports fewer distinct ratios.",
        ),
        effort="medium",
        priority="low",
        verification="manual",
        limitations=("Mixed ratios are often intentional in editorial and portfolio work."),
    ),
    # -- Content ---------------------------------------------------------
    "content:scannability": TaskTemplate(
        title="Make long content easier to scan",
        why_it_matters=(
            "People scan before they read. Headings and shorter blocks let them decide where to "
            "start without reading everything."
        ),
        implementation_steps=(
            "Find the long paragraphs or the sections without a heading.",
            "Add a heading at the start of each major section.",
            "Break the longest paragraphs at a change of topic.",
            "Keep the existing voice and content.",
        ),
        expected_outcome="Readers find the section they need faster.",
        acceptance_criteria=(
            "Each major section starts with a heading.",
            "No paragraph is substantially longer than the measured median.",
            "Re-analysis reports fewer long paragraphs or more headings.",
        ),
        effort="medium",
        priority="low",
        limitations=("Long prose can be correct on an editorial page."),
    ),
    # -- Responsiveness --------------------------------------------------
    "responsiveness:overflow": TaskTemplate(
        title="Remove horizontal overflow",
        why_it_matters=(
            "Horizontal scrolling on a narrow screen hides content and makes every action slower. "
            "It is a functional problem, not a matter of taste."
        ),
        implementation_steps=(
            "Find the measured elements that extend past the viewport.",
            "Make their width fluid and allow their content to wrap or stack.",
            "Check images, tables, long words and fixed-width containers.",
            "Keep the desktop layout.",
        ),
        expected_outcome="All content fits the screen, with no sideways scrolling.",
        acceptance_criteria=(
            "The identified element no longer extends outside the viewport.",
            "Horizontal overflow is absent at the tested viewport.",
            "Important content remains accessible.",
            "Re-analysis no longer reports horizontal overflow.",
        ),
        effort="medium",
        priority="high",
        limitations=("The analysis measures at 390px, not every possible narrow width."),
    ),
    "responsiveness:edge": TaskTemplate(
        title="Give content room at the viewport edge",
        why_it_matters=(
            "Content that touches the edge looks cropped and leaves no room for a focus ring, a "
            "shadow or a narrower screen. A small margin keeps the layout readable when the "
            "window shrinks."
        ),
        implementation_steps=(
            "Find the measured blocks that end at the image edge.",
            "Add a side margin to the outermost container.",
            "Keep full-bleed images if the edge is deliberate.",
            "Check the page at a narrower width.",
        ),
        expected_outcome="The page reads as framed and still fits a narrower viewport.",
        acceptance_criteria=(
            "Main content keeps a visible margin from the viewport edge.",
            "Intentional full-bleed sections still reach the edge.",
            "No content is cut off at the tested widths.",
        ),
        limitations=("A full-bleed design can make this measurement intentional."),
    ),
    "responsiveness:navigation": TaskTemplate(
        title="Keep navigation reachable at every width",
        why_it_matters=(
            "Navigation is how a visitor reaches the rest of the site. If it cannot be found at "
            "mobile width, the page becomes a dead end."
        ),
        implementation_steps=(
            "Confirm that the desktop navigation exists and where it is placed.",
            "Add a visible menu control at mobile width.",
            "Open the existing navigation from that control and reuse the desktop links and order.",
            "Check keyboard access to the control and the menu.",
        ),
        expected_outcome="Mobile visitors can reach every section of the site.",
        acceptance_criteria=(
            "A navigation control is visible at mobile width.",
            "The control opens the same links in the same order as desktop.",
            "Re-analysis finds a navigation landmark at mobile width.",
        ),
        limitations=("The capture may miss a menu placed outside the captured region."),
    ),
    "responsiveness:tap-targets": TaskTemplate(
        title="Make touch targets large enough",
        why_it_matters=(
            "A small target causes mistaps, and the problem is worse for users with limited "
            "dexterity."
        ),
        implementation_steps=(
            "Find the measured controls that are shorter than the guideline.",
            "Add padding rather than a larger font to reach the target height.",
            "Keep the current visual weight and spacing rhythm.",
            "Check the controls on a narrow screen.",
        ),
        expected_outcome="Controls are easier to hit on a phone, with fewer mistaps.",
        acceptance_criteria=(
            "Interactive controls reach the chosen minimum target size.",
            "Adjacent targets do not overlap.",
            "The visual hierarchy is unchanged.",
            "Re-analysis no longer reports small tap targets.",
        ),
        limitations=("The 36px threshold is a heuristic, not the WCAG minimum."),
    ),
    "responsiveness:text-scaling": TaskTemplate(
        title="Keep body text readable on mobile",
        why_it_matters="Small text on a phone is harder to read and often forces zooming.",
        implementation_steps=(
            "Compare the measured mobile and desktop body sizes.",
            "Keep the body size at or above the desktop value on mobile.",
            "Let the line length shorten instead of the text.",
            "Keep the type family.",
        ),
        expected_outcome="Mobile reading matches the desktop reading experience.",
        acceptance_criteria=(
            "Mobile body text is at least the desktop size.",
            "Lines still fit the mobile viewport.",
            "Re-analysis reports no mobile text shrink.",
        ),
        limitations=("A deliberate compact mobile style can explain a smaller size."),
    ),
    # -- Accessibility ---------------------------------------------------
    "accessibility:contrast": TaskTemplate(
        title="Raise text contrast to the WCAG AA level",
        why_it_matters=(
            "Low contrast makes text unreadable for people with low vision and difficult for "
            "everyone in bright light. This is an accessibility requirement, not a style "
            "preference."
        ),
        implementation_steps=(
            "Identify the measured text and background pair that fails the ratio.",
            "Darken the text or lighten the background until the pair reaches 4.5:1.",
            "Keep the hue and the brand colour where possible.",
            "Measure the new pair again, including hover and disabled states.",
        ),
        expected_outcome="Text is legible for more people and meets the normal-text contrast rule.",
        acceptance_criteria=(
            "The measured text and background pair reaches at least 4.5:1.",
            "The new colours keep the intended brand hue.",
            "Re-analysis no longer reports the same contrast failure.",
        ),
        priority="high",
        limitations=(
            "Degeneric infers one dominant background and does not measure text over images or "
            "gradients.",
        ),
    ),
    "accessibility:alt-text": TaskTemplate(
        title="Add alternative text to informative images",
        why_it_matters=(
            "A screen-reader user loses the content of the image. This is a WCAG A requirement."
        ),
        implementation_steps=(
            "List the measured images without an alt attribute.",
            "Write alt text that states the purpose of each informative image.",
            'Use alt="" for images that are purely decorative.',
            "Keep the image files.",
        ),
        expected_outcome="Screen-reader users receive the same information as sighted users.",
        acceptance_criteria=(
            "Every informative image has descriptive alt text.",
            "Decorative images use an empty alt attribute.",
            "Re-analysis reports no missing alt attributes.",
        ),
        priority="high",
        limitations=("Degeneric cannot judge whether a present alt text is accurate."),
    ),
    "accessibility:landmarks": TaskTemplate(
        title="Name the page regions with landmarks",
        why_it_matters=(
            "Landmarks let keyboard and screen-reader users jump to the main content or the menu "
            "instead of tabbing through the whole page."
        ),
        implementation_steps=(
            "Find the primary content region and the navigation region.",
            "Wrap the primary content in a main element.",
            "Wrap the navigation in a nav element.",
            "Keep the existing markup and visual layout.",
        ),
        expected_outcome="Assistive technology can list and reach the main regions.",
        acceptance_criteria=(
            "The page contains an appropriate main landmark.",
            "The navigation is exposed as a navigation landmark.",
            "Re-analysis confirms that the landmarks are detected.",
        ),
        limitations=("Only visible, captured landmarks are known."),
    ),
    "accessibility:headings": TaskTemplate(
        title="Repair the heading outline",
        why_it_matters=(
            "The heading outline is the page's table of contents for assistive technology and "
            "for readers who scan."
        ),
        implementation_steps=(
            "Read the measured heading outline in Evidence.",
            "Use one first-level heading for the page topic.",
            "Keep levels in order without skipping.",
            "Style with classes rather than by choosing a level for its size.",
        ),
        expected_outcome="The page has a navigable outline that matches its visual hierarchy.",
        acceptance_criteria=(
            "The page has exactly one first-level heading.",
            "Heading levels do not skip.",
            "Re-analysis reports a valid heading outline.",
        ),
        limitations=("The check reads captured headings only."),
    ),
    "accessibility:language": TaskTemplate(
        title="Declare the page language",
        why_it_matters=(
            "Without a language, speech output may use the wrong pronunciation rules for the "
            "whole page."
        ),
        implementation_steps=(
            "Find the root html element.",
            'Set its lang attribute to the page language, for example lang="en".',
            "Check that the value matches the visible text.",
        ),
        expected_outcome="Screen readers pronounce the page in the intended language.",
        acceptance_criteria=(
            "The root element declares the page language.",
            "The declared value matches the content.",
            "Re-analysis reports no missing page language.",
        ),
        limitations=("The declared value is not checked against every paragraph."),
    ),
    "visual_identity:type-system": TaskTemplate(
        title="Unify the typographic system",
        why_it_matters=(
            "A shared type system makes the page easier to learn and gives the site a "
            "recognisable voice."
        ),
        implementation_steps=(
            "Review the measured type styles and the heading-level families.",
            "Choose the styles that carry the page.",
            "Map the remaining text to them and keep one family per heading level.",
            "Remove styles that appear only once.",
        ),
        expected_outcome="The page reads as one coherent typographic system.",
        acceptance_criteria=(
            "Each heading level uses one family.",
            "Visible text uses a small set of shared styles.",
            "Re-analysis reports fewer fragmented or mixed-family styles.",
        ),
        effort="medium",
        priority="low",
        limitations=("Deliberate display typography can justify a second family."),
    ),
    # -- Multi-page ------------------------------------------------------
    "multi:typography": TaskTemplate(
        title="Use one main heading style across the submitted pages",
        why_it_matters=(
            "A shared main heading style keeps the page hierarchy recognisable as a visitor moves "
            "between pages."
        ),
        implementation_steps=(
            "Compare the measured main-heading sizes and families for each page.",
            "Choose one shared treatment for the main heading.",
            "Apply it to the affected pages, keeping any deliberate template difference.",
            "Check each page at desktop and mobile widths.",
        ),
        expected_outcome="Main headings read as one system across the site.",
        acceptance_criteria=(
            "Affected pages use the same main-heading family and size within the chosen "
            "tolerance.",
            "Each page still has exactly one first-level heading.",
            "A new multi-page analysis reports no main-heading difference.",
        ),
        limitations=(
            "Different page templates can justify a different main heading.",
        ),
    ),
    "multi:colour": TaskTemplate(
        title="Use one primary accent colour across the submitted pages",
        why_it_matters=(
            "A shared accent helps visitors recognise the same action from page to page."
        ),
        implementation_steps=(
            "Compare the measured primary accent colour for each page.",
            "Choose one accent for shared actions.",
            "Apply it to the affected pages and keep state colours separate.",
            "Check the accent against the page background.",
        ),
        expected_outcome="Shared actions look the same across pages.",
        acceptance_criteria=(
            "Affected pages use the chosen accent for shared actions.",
            "Error, success and warning colours stay distinct.",
            "A new multi-page analysis reports no accent difference.",
        ),
        priority="low",
        limitations=("A deliberate page theme can justify a different accent."),
    ),
    "multi:navigation": TaskTemplate(
        title="Keep repeated navigation consistent across pages",
        why_it_matters=(
            "Visitors expect the same links in the same order on every page. A change makes them "
            "re-learn the menu."
        ),
        implementation_steps=(
            "Compare the measured navigation labels and order for each page.",
            "Choose one shared set of links and one order.",
            "Apply it to every affected page.",
            "Check the menu at desktop and mobile widths.",
        ),
        expected_outcome="The same navigation is reachable in the same order on every page.",
        acceptance_criteria=(
            "Affected pages show the same navigation labels in the same order.",
            "Every link still points to the intended page.",
            "A new multi-page analysis reports no navigation difference.",
        ),
        limitations=(
            "The comparison assumes the pages share one navigation set. WCAG 2.2 SC 3.2.3 "
            "covers the relative order of repeated navigation.",
        ),
    ),
    "multi:layout": TaskTemplate(
        title="Use one main content width across the submitted pages",
        why_it_matters=(
            "A shared content width keeps the page grid stable as a visitor moves between pages."
        ),
        implementation_steps=(
            "Compare the measured container widths for each page.",
            "Choose one maximum content width for the shared grid.",
            "Apply it to the affected pages and keep intentional full-bleed sections.",
            "Check the narrow layout on each page.",
        ),
        expected_outcome="The page grid stays consistent across the site.",
        acceptance_criteria=(
            "Affected pages share one main content width.",
            "Full-bleed sections remain intentional.",
            "A new multi-page analysis reports no width difference.",
        ),
        priority="low",
        limitations=("Different content templates may need different widths."),
    ),
    "multi:spacing": TaskTemplate(
        title="Use one spacing rhythm across the submitted pages",
        why_it_matters=(
            "A shared spacing rhythm keeps sections and groups readable in the same way on "
            "every page."
        ),
        implementation_steps=(
            "Compare the measured repeated spacing values for each page.",
            "Choose one small spacing scale.",
            "Apply it to the affected pages.",
            "Check section and component gaps on each page.",
        ),
        expected_outcome="Spacing reads consistently across the site.",
        acceptance_criteria=(
            "Affected pages use the chosen spacing scale.",
            "Related groups stay closer than unrelated sections.",
            "A new multi-page analysis reports no spacing difference.",
        ),
        priority="low",
        limitations=("Content templates may intentionally use different spacing."),
    ),
    "multi:radii": TaskTemplate(
        title="Use one corner radius across the submitted pages",
        why_it_matters=(
            "Similar controls should not look like different components from one page to the next."
        ),
        implementation_steps=(
            "Compare the measured corner radii for each page.",
            "Choose one radius for cards and one for controls.",
            "Apply them to the affected pages.",
            "Keep circular avatars and pill controls as intentional exceptions.",
        ),
        expected_outcome="Surfaces read as one component system across the site.",
        acceptance_criteria=(
            "Affected pages use the chosen radii.",
            "Intentional exceptions remain visible.",
            "A new multi-page analysis reports no radius difference.",
        ),
        priority="low",
        limitations=("Different component families can use distinct radii intentionally."),
    ),
}

FALLBACK_TEMPLATE = TaskTemplate(
    title="Review the measured pattern",
    why_it_matters=(
        "The measurement shows a pattern this version of the action planner does not interpret "
        "in depth. It is reported so it is not lost."
    ),
    implementation_steps=(
        "Read the measured evidence for this finding.",
        "Decide whether the measured pattern is intentional.",
        "If it is not, change the measured elements and keep the values that carry meaning.",
    ),
    expected_outcome="The pattern is reviewed with its evidence instead of by assumption.",
    acceptance_criteria=(
        "The measured pattern has been reviewed against the page intent.",
        "Any change preserves the values that carry meaning.",
        "Re-analysis reports the same finding only if the pattern is still present.",
    ),
    priority="low",
    verification="manual",
    limitations=("The available evidence was not enough to write a more specific task."),
)

#: Tasks that should follow another task. The planner only keeps a dependency
#: when both tasks exist in the same plan.
DEPENDS_ON: dict[str, tuple[str, ...]] = {
    "typography:hierarchy": ("typography:system",),
    "visual_identity:type-system": ("typography:system", "typography:hierarchy"),
    "visual_identity:accent-system": ("colour:palette",),
}

#: Titles produced by the multi-page comparison, mapped to task themes.
MULTI_THEME_BY_TITLE: dict[str, str] = {
    "Main heading styles differ across pages": "multi:typography",
    "Primary accent colours differ across pages": "multi:colour",
    "Repeated navigation differs across pages": "multi:navigation",
    "Main content widths vary across pages": "multi:layout",
    "Repeated spacing differs across pages": "multi:spacing",
    "Component corner radii differ across pages": "multi:radii",
}


def template_for(theme: str) -> TaskTemplate:
    """Return the template for a theme, or the conservative fallback."""
    return TEMPLATES.get(theme, FALLBACK_TEMPLATE)
