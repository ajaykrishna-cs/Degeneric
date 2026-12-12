# Design Knowledge Reference (Phase 4)

This document is the research base for the interpretation layer. Every
recommendation in a Degeneric report cites at least one principle from this
table, and the report shows the source next to the recommendation.

The code table is `apps/api/src/degeneric_api/intelligence/knowledge.py`.
Keep this document and that file in step.

## How to read the strength label

| Label | Meaning |
| --- | --- |
| `strong` | A standard or a well-replicated body of evidence. Accessibility criteria are here. |
| `moderate` | Published research with real limits: a small sample, one task, or a self-report measure. |
| `practice` | Established design practice, not a controlled study. Degeneric says so in the report. |

The labels matter. Degeneric does not present taste as science, and it does not
call a practice-based suggestion a measured defect.

## Principles

### 1. Visual hierarchy (`visual-hierarchy`)

- **Source:** Wertheimer (1923), Gestalt theory; Nielsen Norman Group, visual hierarchy guidance.
- **What the evidence supports:** readers find important content faster when size, weight and position mark its importance.
- **How Degeneric applies it:** checks that heading size steps are visible and that heading order matches document order.
- **Limitations:** hierarchy is relative to the page; no single step size fits every layout.
- **Strength:** moderate.

### 2. Similarity (`similarity`)

- **Source:** Wertheimer (1923), Gestalt principle of similarity.
- **What the evidence supports:** elements that share a treatment are read as one group, so mixed treatments suggest different roles.
- **How Degeneric applies it:** groups repeated type styles, button styles, radii and shadows and asks whether they form one system.
- **Limitations:** deliberate variety can carry meaning; a count cannot show intent.
- **Strength:** moderate.

### 3. Proximity (`proximity`)

- **Source:** Wertheimer (1923), Gestalt principle of proximity.
- **What the evidence supports:** spacing is read as grouping; close items belong together and wide gaps separate sections.
- **How Degeneric applies it:** checks whether repeated spacing values form a small, consistent set.
- **Limitations:** spacing evidence does not show the reading task or the grouping the author intended.
- **Strength:** moderate.

### 4. Cognitive load (`cognitive-load`)

- **Source:** Sweller (1988), *Cognitive Science*, 12(2), 257-285.
- **What the evidence supports:** working memory is limited, so unnecessary variation in a visual system costs attention.
- **How Degeneric applies it:** raises the value of a small type scale, one button style and a consolidated palette.
- **Limitations:** measured mostly in learning tasks; the size of the cost on a marketing page is not known.
- **Strength:** moderate.

### 5. Consistency and standards (`consistency`)

- **Source:** Nielsen (1994), *Usability Heuristics*, heuristic 4.
- **What the evidence supports:** users learn a page faster when the same element looks and behaves the same way.
- **How Degeneric applies it:** groups component findings and keeps their priority at or above the measured severity.
- **Limitations:** consistency can preserve a weak pattern; it is not a reason to keep a bad component.
- **Strength:** moderate.

### 6. Familiarity and prototypicality (`prototypicality`)

- **Source:** Nielsen Norman Group, Jakob's Law of Internet User Experience.
- **What the evidence supports:** users bring expectations from other sites, so a familiar pattern needs no new learning.
- **How Degeneric applies it:** keeps category norms in view during classification, without treating a trend as a defect.
- **Limitations:** familiarity is not a rule against originality; Degeneric never asks a page to copy a trend.
- **Strength:** practice.

### 7. Aesthetic-usability effect (`aesthetic-usability`)

- **Source:** Kurosu and Kashimura (1995), CHI; Tractinsky (1997), *Interacting with Computers*, 9(1).
- **What the evidence supports:** users rate attractive interfaces as easier to use and tolerate small problems more readily.
- **How Degeneric applies it:** explains why visual coherence matters, without presenting taste as a measured defect.
- **Limitations:** measured on short exposure and self-report; it does not excuse a usability or accessibility failure.
- **Strength:** moderate.

### 8. Visual complexity (`visual-complexity`)

- **Source:** Tuch, Bargas-Avila, Opwis and Roth (2009), *International Journal of Human-Computer Studies*, 67(9), 703-715.
- **What the evidence supports:** higher visual complexity can slow performance and reduce a positive first impression.
- **How Degeneric applies it:** supports palette, type-scale and component-variety findings as possible complexity costs.
- **Limitations:** complexity is partly subjective; a rich page is not automatically worse, and a sparse page is not automatically better.
- **Strength:** moderate.

### 9. Perceived credibility (`credibility`)

- **Source:** Fogg et al. (2003), CHI, *What makes web sites credible? A report on a large quantitative study*.
- **What the evidence supports:** users judge credibility partly from visual design, including layout and typography.
- **How Degeneric applies it:** raises the importance of broken layout, poor contrast and visible inconsistency on trust-sensitive pages.
- **Limitations:** self-reported judgements; content and accuracy still dominate credibility.
- **Strength:** moderate.

### 10. Text size and line spacing (`readability-size`)

- **Source:** Rello, Pielot and Marcos (2016), CHI, *Make It Big! The Effect of Font Size and Line Spacing on Online Readability*.
- **What the evidence supports:** larger text and wider line spacing improved reading performance in online reading tasks.
- **How Degeneric applies it:** supports findings about small body text, tight line height and negative tracking.
- **Limitations:** short tasks and specific samples; the 14px and 1.35 thresholds are Degeneric heuristics, not WCAG minimums.
- **Strength:** moderate.

### 11. Line length (`line-length`)

- **Source:** Bringhurst (2004), *The Elements of Typographic Style*, 3rd edition (45-75 characters).
- **What the evidence supports:** a moderate measure helps the eye return to the start of the next line.
- **How Degeneric applies it:** supports long-line findings, always with the estimate and its error stated.
- **Limitations:** practice-based guidance; Degeneric estimates characters from width and font size, not from a text sample.
- **Strength:** practice.

### 12. Text contrast (`contrast`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 1.4.3 Contrast (Minimum).
- **What the evidence supports:** normal text needs a contrast ratio of at least 4.5:1 and large text at least 3:1.
- **How Degeneric applies it:** contrast findings are accessibility findings; a failure below 3:1 is raised to critical.
- **Limitations:** Degeneric infers one dominant background and does not measure text over images or gradients.
- **Strength:** strong.

### 13. Reflow and responsive layout (`reflow`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 1.4.10 Reflow.
- **What the evidence supports:** content should reflow to a 320 CSS pixel width without two-dimensional scrolling.
- **How Degeneric applies it:** mobile horizontal overflow is treated as a serious usability and accessibility problem.
- **Limitations:** Degeneric measures at 390px, not the 320px reference width.
- **Strength:** strong.

### 14. Target size (`target-size`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 2.5.8 Target Size (Minimum); Apple HIG 44pt; Material Design 48dp.
- **What the evidence supports:** small controls are harder to hit, especially on touch screens.
- **How Degeneric applies it:** supports small tap-target findings at mobile width.
- **Limitations:** the 36px threshold is Degeneric's heuristic: above the WCAG minimum, below the platform guidance.
- **Strength:** strong for the criterion, practice for the exact threshold.

### 15. Alternative text (`alt-text`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 1.1.1 Non-text Content.
- **What the evidence supports:** images that carry meaning need a text alternative for screen-reader users.
- **How Degeneric applies it:** a missing alt attribute is reported; `alt=""` counts as a deliberate decorative image.
- **Limitations:** Degeneric cannot judge whether a present alt text is accurate or useful.
- **Strength:** strong.

### 16. Structural semantics (`semantics`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 1.3.1 Info and Relationships.
- **What the evidence supports:** programmatic structure lets assistive technology present the page outline correctly.
- **How Degeneric applies it:** supports findings about heading order, landmarks and the page language.
- **Limitations:** checks read captured DOM facts only; no full accessibility audit runs.
- **Strength:** strong.

### 17. Bypass blocks (`bypass-blocks`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 2.4.1 Bypass Blocks.
- **What the evidence supports:** landmarks and a main region let keyboard and screen-reader users skip repeated content.
- **How Degeneric applies it:** supports missing main and navigation landmark findings.
- **Limitations:** only visible, captured landmarks are known.
- **Strength:** strong.

### 18. Page language (`language`)

- **Source:** W3C (2023), WCAG 2.2, success criterion 3.1.1 Language of Page.
- **What the evidence supports:** a declared language lets screen readers choose the right pronunciation.
- **How Degeneric applies it:** supports the missing page-language finding.
- **Limitations:** the declared value is not checked against the visible text.
- **Strength:** strong.

### 19. Scanning and scannability (`scanning`)

- **Source:** Nielsen (1997), Nielsen Norman Group, *How Users Read on the Web*.
- **What the evidence supports:** users scan rather than read word by word, so headings and short blocks help them find content.
- **How Degeneric applies it:** supports findings about long paragraphs and too few headings for the page length.
- **Limitations:** behaviour varies by task and content type; long prose can be correct on an editorial page.
- **Strength:** moderate.

### 20. Aesthetic and minimalist design (`minimalism`)

- **Source:** Nielsen (1994), *Usability Heuristics*, heuristic 8.
- **What the evidence supports:** every extra element competes with the content that matters.
- **How Degeneric applies it:** lets the rules keep optional findings at low priority on a deliberately sparse page.
- **Limitations:** minimalism does not excuse missing content or missing accessibility structure.
- **Strength:** moderate.

### 21. Spacing scale (`spacing-system`)

- **Source:** design-system practice, for example Material Design 3 layout guidance.
- **What the evidence supports:** a small set of repeated spacing steps makes rhythm and grouping easier to read.
- **How Degeneric applies it:** supports spacing consolidation findings at low priority.
- **Limitations:** practice-based; no controlled study shows that 4px or 8px steps are better than another scale.
- **Strength:** practice.

### 22. Image resolution (`image-resolution`)

- **Source:** design and front-end practice for raster images.
- **What the evidence supports:** a raster image shown wider than its source loses detail, and an oversized source wastes bandwidth.
- **How Degeneric applies it:** supports upscaling, distortion and oversized-image findings.
- **Limitations:** practice-based; high-density sources and responsive image sets can defeat the measurement.
- **Strength:** practice.

### 23. Commerce usability (`product-usability`)

- **Source:** Baymard Institute, large-scale usability research on product lists and product pages.
- **What the evidence supports:** shoppers depend on consistent product cards, clear prices and controls that are easy to tap.
- **How Degeneric applies it:** raises the priority of component and tap-target findings on commerce pages, when the context is confident.
- **Limitations:** observational usability research; it applies only to commerce pages.
- **Strength:** moderate.

## What is deliberately absent

- No claim that one typeface, colour or layout is better than another.
- No research treated as a rule when the source is a design trend article.
- No overall design score: the research supports specific improvements, not a single number.
- No claim that a sparse, unusual or minimal page is a defect. Distinctiveness
  is a goal of the product, and the rules keep aesthetic findings optional on
  page types where variety is expected.

## Adding a principle

1. Find a primary source or an established standards document. Read it.
2. Add the entry to `PRINCIPLES` in `knowledge.py` with a real citation.
3. Use it from a playbook theme, or from the model prompt.
4. Add the entry here with the same wording.
5. If the support is practice rather than research, set `strength="practice"`.
