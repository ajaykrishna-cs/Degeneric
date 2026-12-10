# Degeneric

### Make the web feel thoughtfully designed again.

Degeneric is an open-source website design intelligence platform that analyses websites and identifies what makes their interfaces feel generic, inconsistent or poorly designed.

It evaluates visual identity, typography, layout, colour, components, imagery and more to generate actionable design recommendations.

The goal isn't to make every website look the same. It's to help every website develop a more intentional and distinctive visual identity.

---

## The Problem

Modern website development has become increasingly accessible. AI-powered website builders and development tools can generate functional websites in minutes.

However, generated websites frequently share predictable design patterns

- Repetitive layouts and component structures.
- Generic typography and colour combinations.
- Uninspired visual hierarchies.
- Excessive use of familiar design patterns.
- Inconsistent visual identities.
- Interfaces that lack personality and intentionality.

Degeneric aims to address this problem by evaluating the actual design decisions behind a website and identifying opportunities for improvement.

## What Degeneric Does

Users can provide a website URL, screenshot or source-code project.

Degeneric analyses the available design information and generates a structured report containing

- Design quality observations.
- Identification of generic visual patterns.
- Typography and layout analysis.
- Colour and visual identity evaluation.
- Component consistency analysis.
- Evidence-backed design recommendations.
- Prioritised improvement suggestions.

Degeneric provides design intelligence and recommendations. It does not automatically modify website source code.

## Core Evaluation Dimensions

 Dimension  Evaluation 
------
 Visual Identity  Uniqueness, personality and consistency 
 Typography  Hierarchy, readability and font choices 
 Layout  Composition, spacing and visual balance 
 Colour  Palette, contrast and colour relationships 
 Components  Repetition and consistency 
 Imagery  Relevance and visual direction 
 Content Presentation  Information hierarchy and readability 
 Responsiveness  Adaptability across screen sizes 
 Accessibility  Contrast, semantics and usability 

## How It Works

The planned analysis pipeline consists of six major stages

1. Input Processing — Accept and validate website URLs, screenshots and source-code projects.
2. Visual Analysis — Examine screenshots, typography, spacing, colours and composition.
3. Structural Analysis — Inspect DOM structure, CSS, components and responsive behaviour.
4. Design Intelligence — Combine visual observations, structural evidence and contextual reasoning.
5. Recommendation Engine — Generate and validate relevant design recommendations.
6. Report Generation — Present findings, evidence, priorities and improvement suggestions.

## Technology Stack

 Component  Technology 
------
 Frontend  React, TypeScript 
 Styling  Tailwind CSS 
 Backend  Python, FastAPI 
 Validation  Pydantic 
 Browser Rendering  Playwright 
 Visual Processing  OpenCV 
 Testing  Pytest, Vitest 
 Database  PostgreSQL (planned) 

The architecture is designed to support interchangeable AI and vision-model providers rather than depending on a single provider.

## Project Architecture

```text
Degeneric
├── apps
│   ├── web                 # Frontend application
│   └── api                 # Backend API
│
├── packages
│   └── schemas             # Shared data contracts
│
├── docs
│   ├── ARCHITECTURE.md
│   ├── PRODUCT_SPEC.md
│   ├── DESIGN_FRAMEWORK.md
│   └── DATA_MODELS.md
│
├── tests
│
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Development Roadmap

- [ ] Phase 1 — Project foundation and architecture.
- [ ] Phase 2 — Website ingestion and rendering.
- [ ] Phase 3 — Design analysis engine.
- [ ] Phase 4 — Design intelligence and recommendations.
- [ ] Phase 5 — Screenshot and source-code analysis.
- [ ] Phase 6 — Evaluation, testing and reliability.
- [ ] Phase 7 — Public release.

## Project Philosophy

Degeneric is built around a few principles

- Intentionality over trends Good design isn't simply following popular design trends.
- Evidence over assumptions Recommendations should be supported by actual observations.
- Distinctiveness over uniformity Different websites should be allowed to have different visual identities.
- Useful criticism over arbitrary scoring Explain what can improve and why.
- Accessibility matters A distinctive design should remain usable and accessible.

## Contributing

Degeneric is intended to become an open-source project.

Contributions, discussions, design research, testing and technical improvements will be welcome as the project develops.

## Current Status

Early development — Phase 1 Foundation.

The architecture and initial development roadmap are being established. The complete analysis engine is not yet implemented.

---

Degeneric — Beyond generic design.
