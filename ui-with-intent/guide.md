# Guide

Details Claude reads only when needed, or when `tool.py` can't run.

Contents: 1 Review checks · 2 Directions · 3 Plan · 4 States · 5 Wording · 6 Accessibility · 7 Sources

## 1. Review checks

**Every screen:** one main job and one main action; content in the order people need it; a title saying where you are; reading order follows the layout; a phone layout (or it plainly stacks); clickable things look clickable without colour, targets at least 24px; buttons and links say what happens; same action, same name everywhere; real content or labelled placeholders like [PRICE], no lorem ipsum, no invented reviews; where messages and errors appear is drawn.

**Forms:** visible label on every field (placeholder text isn't a label); only needed fields, optional ones marked; error design drawn (summary at top plus a message by each field with the fix); nothing asked twice; login without memory tests; sending, success and server-error states, keeping what was typed.

**Multi-step flows:** progress shown; back keeps answers; check-your-answers before paying or anything permanent; confirmation says what happens next; save-and-return or timeout warning.

**Data views:** loading, empty, no-results and error states; visible, clearable filters; table headers and units; delete asks or can be undone.

**Landing pages:** headline says what it is and who it's for; specific main button after enough information; price or how to find it, and what happens next; real proof or none.

**Severity:** High blocks the job or shuts people out. Medium slows or confuses. Low is polish.

**Reply:** what you understood it's for · table Severity | Screen | Problem | Fix (top first, max 10) · missing screens or states · what works · offer 2 to 3 alternative layouts for the weakest screen, differing in structure, not style.

## 2. Directions

Show three that differ clearly. Mixing: one main direction plus up to two traits from others; the main one wins conflicts. Never describe a direction by a real brand or site.

| Direction | Type | Colour | Density | Layout | Motion | Words |
|---|---|---|---|---|---|---|
| Swiss grid | one grotesque sans | neutrals + one signal colour | regular | visible grid, asymmetric, left-aligned | almost none | factual |
| Public-service plain | very legible sans, large | black/white + action + error colour | airy | single column, one task per screen | none | plain verbs |
| Book page | serif body | paper, ink, muted links | airy | one column under 75 characters | none | full sentences |
| Tonal system | one sans, set scale | tones of one subject colour | regular | layered surfaces | short transitions | friendly |
| Dense tool | compact sans | greys, colour for status only | compact | tables and filters first | loading only | terse, units |
| Type-led poster | one huge headline | two colours | sparse | one big statement | one moment at most | short, specific |
| Subject vernacular | echoes the subject's labels/signs | the subject's materials | follows the artefact | borrows a real artefact's layout | only if the subject moves | the subject's words |
| Geometric modernist | geometric sans | a few flat colours | regular | circles, squares, bars | on interaction | upbeat |

Default by content: forms → Public-service plain · reading → Book page · data → Dense tool · craft, food, places → Subject vernacular · events, launches → Type-led poster · products, pricing → Swiss grid · kids, community → Geometric modernist · unclear → Swiss grid. In an existing project, reuse its direction.

## 3. Plan (if tool.py can't run)

Write `design-plan.md` with: what and who; the page's job; the direction and why; 4 to 6 colours with roles (ink, ground, surface, accent, error); body font with licence; a text sketch of desktop and phone layouts; the states to build; the accessibility list from section 6; content rules. Before building, change any choice you'd make for any similar page.

## 4. States

- **Data views:** loading, empty (say what will appear and how to start), no results (offer to clear filters), error with retry.
- **Forms:** error per field naming the fix, summary at top, sending, success, server error keeping input.
- **Flows:** progress, back, check answers, confirmation with next steps.
- **Buttons:** hover, focus, disabled (with reason nearby), busy.

## 5. Wording

Use real content. Name things as users would. Buttons say what happens ("Book a class", not "Submit"). Links make sense alone (not "click here"). Errors say what happened and how to fix it, without apologising. Empty states say what goes here and how to start. Skip buzzwords ("seamless", "supercharge", "unlock"). Never invent numbers, ratings, reviews, logos or names; use [N], [PRICE], [DATE].

## 6. Accessibility floor (WCAG 2.2)

Text contrast 4.5:1, large text and UI edges 3:1 (1.4.3, 1.4.11) · works at 320px and 200% zoom (1.4.10, 1.4.4) · page language, landmarks, one h1, headings in order (3.1.1, 1.3.1) · labels on fields, errors with fixes (3.3.1 to 3.3.3) · keyboard works, focus visible and not hidden (2.1.1, 2.4.7, 2.4.11) · targets 24px (2.5.8) · status messages announced (4.1.3) · reduced motion respected (2.3.3) · alt text says what the image is for (1.1.1) · nothing asked twice (3.3.7) · login without memory tests (3.3.8).

## 7. Sources

All free to read. Linked, not copied.
- WCAG 2.2, W3C (standard): https://www.w3.org/TR/WCAG22/
- GOV.UK Design System patterns (institutional): https://design-system.service.gov.uk/patterns/
- Guriță and Vatavu 2025, naming accessibility needs in prompts cut expert-rated violations (research): https://mintviz.usv.ro/publications/2025.W4A.3.pdf
- Calò et al. 2026, semantic issues automated checkers miss (research): https://tommasocalo.github.io/papers/26-semacces-chiea.pdf
- Dow et al. 2010, parallel prototyping (research): https://hci.stanford.edu/publications/2010/parallel-prototyping/ParallelPrototyping2010-submitted.pdf
- Tohidi et al. 2006, testing several designs gives more honest feedback (research): https://www.microsoft.com/en-us/research/?p=151922
- Imteyaz et al. 2026, generated UIs often don't do what their stated design reasons claim (research): https://arxiv.org/abs/2607.22928
- 18F, style tiles (institutional): https://methods.18f.gov/decide/style-tiles

The directions' specific choices are taste, not evidence. Showing three directions helps human designers; whether it helps AI output is what testing will show.
