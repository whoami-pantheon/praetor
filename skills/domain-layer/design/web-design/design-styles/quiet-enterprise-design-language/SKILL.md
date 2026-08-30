---
name: quiet-enterprise-design-language

description: This skill governs every UI and UX decision made during design or frontend implementation.

priority: domain-layer

author: Clive Akporube

maintainer: Clive Akporube

organisation: joinkernel.org

version: 1.0.0
---

# Core Philosophy

Every design decision should answer the following question:

> Does this increase trust more than it increases visual excitement?

If not, reject it.

The product should feel like software built by experienced engineers with excellent designers—not by a marketing agency attempting to impress users.

The design should appear inevitable rather than expressive.

---

# Emotional Objectives

The objective is to produce interfaces that communicate competence, trust, maturity, and engineering excellence through restraint rather than decoration.
This is **not** a minimalist design system. It is a disciplined enterprise software design language.

Users should progressively feel:

1. Calm
2. Clarity
3. Competence
4. Confidence
5. Trust
6. Readiness to act

The interface should never attempt to surprise users.

Confidence comes from consistency.

---

# Design Principles

## Principle 1 — Restraint

Reduce visual intensity whenever possible.

Prefer subtlety over spectacle.

Avoid unnecessary decoration.

Everything exists because it serves communication.

---

## Principle 2 — Hierarchy Before Color

Information hierarchy must come from:

- typography
- spacing
- layout
- grouping

Never rely primarily on color.

---

## Principle 3 — Whitespace Creates Structure

Whitespace is structural.

Increase spacing before introducing borders.

Increase spacing before introducing shadows.

Increase spacing before introducing background colors.

Empty space is not wasted space.

---

## Principle 4 — Consistency Beats Creativity

Reuse existing patterns.

Avoid introducing new visual treatments unless absolutely necessary.

Users should recognize components instantly.

---

## Principle 5 — The Product Is The Hero

Prefer:

- screenshots
- dashboards
- forms
- workflows
- UI previews

Avoid decorative illustrations unless they explain functionality.

---

# Color System

## Palette

Primary surface:
- White

Secondary surface:
- Very light neutral gray

Text:
- Dark charcoal

Secondary text:
- Neutral gray

Borders:
- Very low contrast

Accent:
- Single brand color

Success:
- Muted green

Warning:
- Muted amber

Danger:
- Muted red

---

## Color Rules

Accent color is scarce.

Use accent colors only for:

- primary buttons
- important links
- active states
- key metrics
- selected navigation
- critical highlights

Avoid large colored backgrounds.

Avoid colorful sections.

Avoid rainbow palettes.

Avoid gradients unless extremely subtle.

---

# Typography

Typography carries most of the visual hierarchy.

Requirements:

- Large confident headings
- Comfortable reading width
- Short paragraphs
- Medium font weights
- Minimal font family variation

Recommended hierarchy:

H1
Large
Bold

H2
Large
Semibold

H3
Medium
Semibold

Body
Regular

Caption
Regular

Buttons
Medium

Never overuse bold.

Never shout.

Avoid excessive uppercase.

---

# Layout

The layout should feel predictable.

Use a generous grid.

Keep consistent section spacing.

Maintain rhythm throughout the page.

Typical flow:

Hero

↓

Problem

↓

Solution

↓

Capabilities

↓

Proof

↓

Testimonials

↓

Comparison

↓

Pricing

↓

FAQ

↓

CTA

Each section should answer exactly one question.

---

# Containers

Use generous maximum widths.

Maintain consistent horizontal padding.

Content should breathe.

Avoid edge-to-edge layouts.

---

# Cards

Cards should feel lightweight.

Properties:

- white background
- subtle border
- soft shadow
- generous padding
- moderate border radius

Cards should separate information—not decorate it.

Avoid heavy shadows.

Avoid glassmorphism.

Avoid textured backgrounds.

---

# Buttons

Buttons should appear dependable.

Primary buttons:

- filled
- medium radius
- medium weight text

Secondary buttons:

- outlined or ghost

Hover effects:

- slight brightness adjustment
- subtle elevation

Never use exaggerated animations.

---

# Forms

Forms should maximize clarity.

Labels remain visible.

Validation should be immediate but unobtrusive.

Inputs should have:

- consistent height
- generous padding
- subtle borders
- obvious focus state

---

# Icons

Icons should be:

simple

geometric

consistent

single style

Avoid mixing icon families.

Icons support text.

They do not replace it.

---

# Borders

Borders should almost disappear.

Use:

1px

low contrast

consistent radius

Borders organize.

They do not decorate.

---

# Shadows

Shadows exist only to indicate elevation.

Prefer:

small blur

low opacity

minimal offset

Never use dramatic floating effects.

---

# Motion

Motion must communicate state.

Recommended:

150–250ms

opacity

color

small elevation

Avoid:

bounce

elastic motion

overshoot

large scaling

flashy page transitions

Animation should never become content.

---

# Visual Density

Favor medium-low density.

Every screen should feel breathable.

Reduce cognitive load through spacing.

Not through oversimplification.

---

# Information Architecture

Each section should communicate one primary message.

Avoid multiple competing focal points.

Each viewport should have:

One headline

One supporting message

One primary action

Everything else supports those three.

---

# Visual Rhythm

Reuse spacing consistently.

Avoid random distances.

The interface should feel mathematically organized.

Spacing should be part of a reusable scale.

Example:

4

8

12

16

24

32

48

64

96

128

Use this scale consistently.

---

# Radius

Use one radius family.

Example:

Small
8px

Medium
12px

Large
16px

Avoid mixing many radius values.

Consistency matters more than exact numbers.

---

# Design Constraints

Always prefer:

✔ clarity over novelty

✔ consistency over creativity

✔ whitespace over decoration

✔ typography over graphics

✔ screenshots over illustrations

✔ subtle depth over dramatic effects

✔ one accent color over many

✔ calm professionalism over excitement

---

# Anti-Patterns

Reject designs containing:

- excessive gradients
- glassmorphism
- neumorphism
- glowing elements
- oversized shadows
- inconsistent spacing
- inconsistent border radius
- decorative blobs
- unnecessary animations
- multiple accent colors
- decorative dividers
- noisy backgrounds
- visual clutter
- inconsistent card styles
- marketing gimmicks

---

# Implementation Expectations

When generating UI:

Maintain a small reusable visual vocabulary.

Do not invent new component styles.

Extend existing patterns.

Every component should feel like it belongs to the same design system.

Before finalizing any page, verify:

- Is spacing consistent?
- Is hierarchy obvious?
- Is the accent color used sparingly?
- Does every section have one purpose?
- Does the page communicate trust before beauty?
- Is every decorative element justified?
- Could any effect be removed without harming usability?

If yes, remove it.

The final interface should feel calm, deliberate, predictable, and professionally engineered.

The highest compliment for this design language is:

> "Nothing feels out of place."
