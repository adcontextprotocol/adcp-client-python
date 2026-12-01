# The rules of emission

One page, complete. Every rule here is binding; nothing here is background. Where this
page and another document disagree, **this page is wrong and must be corrected** — it is a
condensation, not a new authority.

---

## 0. What the SDK is for

A developer must be able to **parse, read, construct and dump** the protocol's JSON
payloads. That is the whole purpose.

Three consequences, and they settle most arguments before they start:

1. **Validation is `strict_validate`'s job, not the class's.** Where being faithful to a
   keyword would make the class awkward — a field that cannot be omitted, a default that
   is not a default, a type that is two types — the class takes the **ergonomic** shape
   and `strict_validate` carries the rule.
2. **What must not move is the accepted set over DOCUMENTS.** The Python surface is free
   to be pleasant.
3. **A test that grades wire behaviour goes through `strict_validate`.** Asking a bare
   constructor or a bare `model_dump` is asking the wrong object.

---

## 1. Input

The **core schema bundle** and nothing else. Never the OpenAPI projection, never the MCP
projection — those are derived and may disagree with the core; where they do, the core
wins and the projection is a separate subject.

The bundle is **patchable**. Where it is internally inconsistent, `patches/` makes the
documents consistent; carrying an inconsistency into the types is the worse option. A
missing `title` is patched, not argued about — *unless* the machinery around it is
silently wrong, in which case fix the machinery and patch second.

**A field no document states is not the SDK's to carry.**

---

## 2. What each node becomes

| the node | becomes |
|---|---|
| admits an object | a **class**, one field per declared property |
| admits a scalar | an **annotated alias** (`Annotated[str, MinLen(1)]`), never a class |
| admits a closed value set | an **enumeration** |
| a combinator (`oneOf`/`anyOf`) | a **union** — see §3 |
| `allOf` | one class; the conjuncts **intersect** |
| a `$ref` | an **import** of the target's symbol; it mints nothing |

**One class per SUBJECT, not per position.** Two nodes of identical content are one class,
and `isinstance` holds across every name that reaches it.

**A constraint binds to the TYPE, not the field** — it appears as a named annotation,
reused at every node that states it.

---

## 3. Unions

**A union is a PARENT class and its branches are SUBCLASSES. At every union, not most.**

Four obligations, all of them, at every union:

1. hand a payload to the **parent** and get the right **branch** back;
2. `isinstance(x, Branch)` holds;
3. `isinstance(x, Parent)` holds;
4. the branch is **constructible on its own**.

**The dispatch key, in order of preference:**

1. a property on which every branch pins a **distinct** `const` → discriminate on that key;
2. the branches' **key sets** differ → a presence callable over those sets;
3. neither → structural, all branches tried.

`discriminator` in the document **confirms** a key the branches already state; it never
establishes one. Two branches pinning the same value are **not** distinct — the key does
not apply there, and the answer falls to the next source.

**A branch's own discriminator field defaults to that branch's value.** A default is
correct exactly when the node admits **one** value (`const`, or a single-member `enum`).
A default where the node admits several is a defect — the class would choose for the
caller.

**A `$ref` arm onto a union root RESTATES that union**: the arm takes the target's branches
as its own children. It is never a sibling of them.

---

## 4. Names

* The **leaf word** the document gives — its `title`, or its key.
* An **untitled inner node** is exported under its **whole chain** (`<Parent><Key>`),
  always — not only when the key collides.
* A **collision** lengthens the loser's chain; a document **root** keeps its word.
* **No public name that no document states.** A word the documents do not say is served by
  the alias layer, never minted into the tree.
* **No positional index in a public name.** `Branch3` is a placeholder, not a name.

---

## 5. Where a thing lives

**The narrowest namespace containing every position that references it.**

| referenced from | lives in |
|---|---|
| one document | that document's module |
| one domain | that domain |
| **more than one domain** | **`adcp.types.common`** |

A document **root is not an exception** — a cross-domain entry is promoted like any other.
This is safe because the emitted surface is self-contained: every import inside the tree is
written from the home the walk computed, so a declaration can move between modules without
breaking anything in the tree. Only **public** spellings move, and §7 serves those.

**One name on the whole surface, not one per domain.** A domain surface exports a subject
once. `buyer` and `seller` are **not** domain surfaces — they are compatibility modules at
upstream's own paths, and §7 governs them.

---

## 6. Faithfulness: two verdicts and one repair

Compare the **accepted set** of the document against the accepted set of the class.

* **NARROWER than the document** — the class refuses a value the document admits. Forbidden
  unless **DECLARED** as `NARROWED`.
* **WIDER than the document** — the class admits a value the document refuses. Permitted
  only when **DECLARED** as `WIDENED`; `strict_validate` still refuses it.
* **A difference the WALK created is REPAIRED, never declared.** The test is whether the
  walk gives two answers to one document. If it does, the emitter is wrong and no
  declaration excuses it.

An undeclared narrowing is indistinguishable from a defect, which is why the declaration
is the rule and not the courtesy.

**A cell the harness could not ask is `absent`, never `fail`.** Reporting "I could not
pose the question" as "the answer is no" is its own defect.

**`deprecated` is metadata, not absence.** A document that states a deprecated field states
the field.

---

## 7. The public surface and compatibility

* **Every name that ever existed maps somewhere.** Four outcomes and no fifth: it maps to
  one target; it maps to **many** (and the row names each, and says which is which); it is
  a gap in the emitter (fix the emitter); or it is **closed, with the document that dropped
  it named**. *"It does not map"* means nobody has looked.
* **A rename BREAKS, it does not redirect.** A public word that changes meaning while
  staying importable is the worst available outcome. A one-to-many split therefore has no
  single target to alias to, and the old word correctly raises.
* **Compatibility is CONFINED to the alias layer.** It is generated from the join, in the
  same run as the emission, so it cannot drift.
* The gate on the surface is not a count. It is: **does any live `__all__` name a word
  that raises?**

---

## 8. Forbidden

* Emitting from the OpenAPI or MCP projection.
* A value no keyword states — a default, a format, a bound, a member.
* A declaration standing in for a repair (§6).
* A public name no document states (§4).
* `python -m codegen --package` on a run that names fewer than every document: it leaves a
  short `_flat` and writes a short `__all__` from it. Use `scripts/regenerate_facade.py`.
* Measuring any of this with an ad-hoc script. Call an instrument, then read its artifact.

---

## 9. How you know it is right

Six checks per **(document node, emitted class)** pair — the pair is the unit, and all six
must hold:

| check | asks |
|---|---|
| `accepts` | the class admits every value the document admits |
| `refuses` | the class refuses every value the document refuses |
| `dump` | a round trip returns the payload |
| `admits` | the class is not narrower than its document |
| `widening` | every widening is demonstrated by a value |
| `undeclared` | every widening and narrowing is declared |

And over the package as a whole:

* `adcp.__all__` and `adcp.types.__all__` both import, **0 raising**;
* a changed test file passes **by node id**, including `tests/`;
* a regenerated snapshot or table is **diffed** — leavers and arrivals named — never
  stamped;
* a generated table is compared by **verdict transitions**, never by totals: a count holds
  still while one row leaves and another arrives.
