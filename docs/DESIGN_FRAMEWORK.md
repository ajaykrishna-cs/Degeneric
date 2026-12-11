# Design Evaluation Framework

Status: draft for Phase 1 review.

## 1. Principles

1. **Distinctiveness over uniformity.** Do not push every site to one system.
2. **Intentionality over trends.** A common pattern is not a defect. An unexplained pattern is a question.
3. **Evidence over assumption.** Every finding cites a measurement, a DOM fact or an image region.
4. **Useful criticism over scores.** Say what is wrong, why it matters and how to improve it.
5. **Context first.** Judge a site against its purpose and audience.
6. **Accessibility is a hard floor.** Distinctiveness never excuses an unusable site.

## 2. The nine dimensions

| # | Dimension | Measures | Example signals |
| --- | --- | --- | --- |
| 1 | Visual identity | Uniqueness, personality, consistency | Distinctive asset use, one coherent visual idea, repeated weak clichés |
| 2 | Typography | Hierarchy, readability, fit | Type scale steps, line length, font count, pairing logic |
| 3 | Layout | Composition, spacing, balance | Spacing scale consistency, alignment, whitespace distribution |
| 4 | Colour | Palette, contrast, relationships | Palette size, contrast ratios, semantic colour use |
| 5 | Components | Consistency, repetition | Variant drift, repeated identical blocks, state coverage |
| 6 | Imagery | Relevance, quality, direction | Resolution, aspect ratios, art direction, stock-like repetition |
| 7 | Content presentation | Hierarchy, scannability | Heading order, paragraph density, CTA clarity |
| 8 | Responsiveness | Adaptation across widths | Breakpoints, overflow, touch targets, reflow |
| 9 | Accessibility | Contrast, semantics, usability | Contrast, alt text, labels, focus states, landmarks |

## 3. Finding model

```text
Finding
├── dimension        one of the nine
├── kind             measurable | subjective
├── issue            short statement
├── location         page / section / selector / image region
├── evidence[]       typed evidence items (see below)
├── rationale        why it matters for this site
├── suggestion       concrete improvement
├── priority         high | medium | low
└── effort           small | medium | large
```

Evidence types: `dom` (selector + property + value), `css` (rule + computed value), `metric` (name + value + threshold), `pixels` (image id + bounding box), `model` (claim + cited evidence ids).

## 4. Validation before a finding reaches the report

A candidate finding is dropped or downgraded when:

- It has no evidence item.
- Its evidence contradicts its claim.
- Its contradiction with another kept finding is unresolved.
- It duplicates a kept finding (merge instead).
- It penalises intentional minimalism without proof of harm.
- It treats a popular pattern as a defect.
- It fails an accessibility check that should be a hard error.

## 5. Context profiles

The same evidence means different things per site type.

| Profile | Weights up | Tolerates |
| --- | --- | --- |
| Portfolio | Identity, imagery | Unusual layout, sparse text |
| SaaS product | Layout, components, responsiveness | Dense UI, restrained colour |
| E-commerce | Content presentation, imagery, accessibility | Repetition in product cards |
| Editorial | Typography, content presentation | Long text, low image count |
| Marketing site | Visual identity, layout, colour | Bold hero treatment |

## 6. Open questions

- How is a profile chosen when the site fits more than one?
- What is the minimum evidence bar for a subjective finding?
- How do we measure "distinctiveness" without comparing sites in a central corpus?
