# Guide conventions

The pattern this guide follows, taken from the FORA subscriptions guide — the best engineering
guide this team has produced. Read this before writing or editing a page.

## The shape

One page per top-level section, numbered. Every page opens with breadcrumb navigation and a
table of contents, then its sections in order.

```
← [2 The approach](./2-the-approach.mdx) · [Home](./index.mdx) · [4 What we emit](./4-what-we-emit.mdx) →

# 3 Reading a document

[[_TOC_]]
```

The chain, in order, with Home reachable from every page:

| # | page | section number |
|---:|---|---|
| 1 | `index.mdx` | Home — no number; carries `H.n` tables and figures |
| 2 | `1-key-ideas.mdx` | **0** — the primers come before the task, because a reader cannot evaluate a decision without them |
| 3 | `1-the-task.mdx` | 1 |
| 4 | `2-the-approach.mdx` | 2 |
| 5 | `3-reading-a-document.mdx` | 3 |
| 6 | `4-what-we-emit.mdx` | 4 |
| 7 | `5-faithfulness.mdx` | 5 |
| 8 | `6-the-package.mdx` | 6 |
| 9 | `7-how-we-know.mdx` | 7 |
| 10 | `appendix-keywords.mdx` | **A** — `A.1` the normative table, `A.2` admitted, `A.3` refused |

Key ideas is numbered **0** and not 1: it is a prerequisite rather than a chapter, and the task
page keeps the 1 it is cited by.

`index.mdx` is the Home page and carries three things and nothing else: a one-paragraph statement
of who the guide is for, the **full contents** with links down to third-level anchors, and a
**Summary** section whose single figure is *the whole idea*. A reader who stops after Home should
have the thesis.

## Numbered sections, and why they are numbered

Sections carry stable numbers — `3.6.2`, not "the part about dispatch" — so a ticket, a commit or
a code comment can cite one and the citation stays true. Cite as *(guide §3.6.2)*.

## Every table has a `#` column

```
*Table 4: What changes the outcome, and which check fails.*

| # | What happens | Check that fails | Result |
|---:|---|---|---|
| 1 | … | … | … |
```

The `#` column numbers the rows so a ticket can cite *(guide §3.6.2 row 4)*. Where a section has
two tables, the numbering continues across both. Every table carries a caption above it, in
italics, numbered across the whole guide, and the caption says what the table is *for* — not just
what it contains.

## Every figure has a numbered caption

```
*Figure 7: A union compiles to a parent and one subclass per branch; the dispatch key decides
which subclass a payload becomes.*
```

Figures are `mermaid` fenced blocks, because this repository has no docs site and a Mermaid block
renders on GitHub today and in any MDX pipeline later. A figure that only restates the paragraph
above it is noise — each one must carry weight the prose cannot.

## A worked example comes first, then the rule

This is the single most important convention and the one that makes the FORA guide work. §1 opens
with **1.1 A worked example**: named concrete actors, walked step by step, with the general rule
introduced only as the example needs it.

Then immediately: **a table of perturbations.** Change one thing, say which check fails and what
the reader sees.

| # | What happens | Check that fails | Result |
|---:|---|---|---|
| 1 | two branches pin the same `const` on the dispatch key | the distinctness condition | the key does not apply; dispatch falls to key sets |
| 2 | a branch declares no field for a key its own target requires | `admits` | the class accepts a payload the document refuses |

**Teaching the model by showing what breaks it works better than stating the model.** A reader who
has seen five ways a rule fails understands it; a reader who has seen the rule stated once does
not.

## Explain the underlying mechanic before you use it

FORA's §1.4 is *Anatomy of a JWT* — a primer on the format before any rule relies on it. This
guide owes the same for its own primitives, and they go in [0 Key ideas](./1-key-ideas.mdx):

- **Pydantic mechanics** — what a model, a field, an annotation, a validator and a discriminated
  union *are*, and which of them the compiler produces.
- **The tri-state** — absent, `None`, and JSON `null` are three states, not two. Everything about
  requiredness and dumping follows from that.
- **The JSON Schema keywords that matter here** — not all of draft-07, the ones this bundle
  actually states and what each one admits.
- **What a union is, and why ours is discriminated** — and what developer experience that buys.

A reader who does not know these cannot evaluate a single decision in the rest of the guide — which
is why Key ideas is numbered **0** and sits ahead of the task.

## Callouts for a prerequisite

```
> **Requiredness.** This section shows one node's own `required`. A property's real requiredness
> is a conjunction with every ancestor's — read [Requiredness is a
> conjunction](./3-reading-a-document.mdx#31-requiredness-is-a-conjunction) before you rely on
> this.
```

Used where a reader could otherwise take a local rule as the whole rule.

## Cross-link down to the anchor

`[Hiding (§3.6.4)](./6-the-package.mdx#364-hiding)` — the section number in the link text, so the
citation survives being copied into a ticket. Never "see above", never "see below", never "here".

## What never appears

- **History.** No dates, no commit hashes, no bead ids, no "this used to be", no "the owner
  decided". A measurement appears only when it *is* the reason for a rule, and then as one clause.
- **A rule stated twice.** One page owns it; the others link.
- **An invented example.** Every schema fragment comes from the bundle or from
  `src/adcp/types/_schemas/`, and the page says which document. A reader will trust an example, so
  a wrong one is worse than none.

## Two paths through the guide

- **Introductory** — Home, then [0 Key ideas](./1-key-ideas.mdx), then [1 The
  task](./1-the-task.mdx), then [2 The approach](./2-the-approach.mdx). A competent engineer who
  knows JSON Schema but not this project reads those four and understands what is happening and
  why.
- **Detailed** — everything after, in any order, reached from the contents or from a cross-link.

Every page states which path its sections belong to by putting the high-level material first,
under its own heading, before the detail.
