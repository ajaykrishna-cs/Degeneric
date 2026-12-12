# Design Evaluation Framework

Status: Phase 4. The measurable checks are implemented in
`apps/api/src/degeneric_api/analysis/`; see [ANALYSIS.md](ANALYSIS.md) for the
exact thresholds. The interpretation and recommendation layer is in
`apps/api/src/degeneric_api/intelligence/`; see [INTELLIGENCE.md](INTELLIGENCE.md)
and [DESIGN_KNOWLEDGE.md](DESIGN_KNOWLEDGE.md).

## 1. Principles

1. **Distinctiveness over uniformity.** Never push every site to one system.
2. **Intentionality over trends.** A common pattern is not a defect. An unexplained pattern is a question.
3. **Evidence over assumption.** Every finding cites a measurement, a DOM fact or an image region.
4. **Useful criticism over scores.** Say what is wrong, why it matters and how to improve it.
5. **Context first.** Judge a site against its purpose and audience.
6. **Accessibility is a hard floor.** Distinctiveness never excuses an unusable page.

## 2. The nine dimensions

| # | Dimension | Measures | Example signals |
| --- | --- | --- | --- |
| 1 | Visual identity | Uniqueness, personality, consistency | One coherent visual idea; repeated clichés |
| 2 | Typography | Hierarchy, readability, fit | Scale steps, line length, font count, pairing logic |
| 3 | Layout | Composition, spacing, balance | Spacing scale, alignment, whitespace distribution |
| 4 | Colour | Palette, contrast, relationships | Palette size, contrast ratios, semantic use |
| 5 | Components | Consistency, repetition | Variant drift, repeated identical blocks, state coverage |
| 6 | Imagery | Relevance, quality, direction | Resolution, aspect ratios, art direction |
| 7 | Content presentation | Hierarchy, scannability | Heading order, paragraph density, CTA clarity |
| 8 | Responsiveness | Adaptation across widths | Breakpoints, overflow, touch targets, reflow |
| 9 | Accessibility | Contrast, semantics, usability | Contrast, alt text, labels, focus, landmarks |

## 3. Objective versus subjective observations

| | `measurable` | `subjective` |
| --- | --- | --- |
| Basis | Threshold or DOM fact | Design judgement |
| Example | Body text 13px at desktop | Hero feels like a template |
| Presented as | A defect | An opportunity |
| Must cite | A metric, CSS value or DOM fact | Visual evidence plus reasoning |
| Can block release | Accessibility cases only | Never |

A report must never present a subjective view as a required fix.

## 4. Findings and recommendations

Every finding has: dimension, kind, title, location, at least one evidence item, rationale, suggestion, priority, effort and confidence.

Every recommendation cites the findings it answers. It is separate because one fix can answer several findings.

## 5. Recommendation quality requirements

A candidate finding is dropped or downgraded before the report is built when:

1. It has no evidence.
2. Its evidence contradicts its claim.
3. It contradicts a kept finding and the conflict is unresolved.
4. It duplicates a kept finding (merge instead).
5. It penalises intentional minimalism without proof of harm.
6. It treats a popular pattern as a defect.
7. It fails an accessibility check that should be a hard error.

Quality bar for wording:

- Specific: names the element and the value.
- Actionable: states one change.
- Honest: gives confidence, and never inflates it.
- Context-aware: refers to the site's purpose.

## 6. Context profiles

| Profile | Weights up | Tolerates |
| --- | --- | --- |
| Portfolio | Identity, imagery | Unusual layout, sparse text |
| SaaS product | Layout, components, responsiveness | Dense UI, restrained colour |
| E-commerce | Content presentation, imagery, accessibility | Repetition in product cards |
| Editorial | Typography, content presentation | Long text, low image count |
| Marketing site | Visual identity, layout, colour | Bold hero treatment |

## 7. Open questions

- How is a profile chosen when the site fits more than one?
- What is the minimum evidence bar for a subjective finding?
- How is "distinctiveness" measured without comparing against a central corpus?
