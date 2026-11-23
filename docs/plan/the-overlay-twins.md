# The overlay twins: six duplicate classes, and the three repairs

Six emitted classes are duplicates of six others. They are the longest names in the tree —
91 to 101 characters — and each has a shorter twin, 75 to 85 characters, with an identical
15-field set. This records which repair is right and why the two obvious ones are not,
because that analysis lived only in a commit body and a message-only commit is invisible to
anyone reading the code.

## What is duplicated

`adagents.json` states its authorized-agent entries once, at

    #/oneOf/1/properties/authorized_agents/items          the real definition: items, a
                                                          discriminator and a 6-branch oneOf

and constrains them again, in a guard, at

    #/oneOf/1/allOf/0                                     {"$comment": ..., "anyOf": [...]}
    #/oneOf/1/allOf/0/anyOf/0/properties/authorized_agents   {"minItems": 1}

The guard's own `$comment` says what it is: *"A file MUST carry either sales authorization or
catalog content … Each arm asserts non-emptiness directly so the guard does not depend on the
per-field minItems of the catalog arrays."* It states no `type`, no `items` and no properties
of its own. §2's intersection merges the base's declaration into the narrowing restatement,
so the walk reaches `…/allOf/0/anyOf/0/properties/authorized_agents/items/oneOf/N` — a
pointer the raw document does **not** hold — carrying the real definition's `items` and
`oneOf` in from the sibling path, and declares a class per branch.

The overlay constrains the **array**, not the item, so the twin is not a narrower type. It is
the same subject twice.

## The doubled name, and why option D does not reach it

The 101-character name decomposes into two segments the speller received:

    seg[0] (62) AdCPAgentsAuthorization + CommunityFormatRegistry + AuthorizedAgents
    seg[1] (39) AuthorizedAgents + Item + PublisherProperties

`authorized_agents` appears **twice**, once on each path, which is the fingerprint. The
speller spent depth 2 of 2 — and the collision that forced it is the twin itself:
`AuthorizedAgentsItemPublisherProperties` is claimed at depth 1 by exactly two positions, the
real address and the overlay. So deleting the duplicate takes the legitimate name from 85
characters to 39 with no naming rule changed.

## Why the duplicate gate cannot see it

`tests_emit/test_one_node_is_one_declaration.py` is red and names a different seven.
`restated_within_one_document` groups on `(document_of, key_of)`, and the twins' five-part
keys differ at two parts:

| part | real class | overlay twin |
|---|---|---|
| 2 | lists its sibling branches | `()` |
| 3 | `authorization_type` | `None` |

The twin has no siblings and no discriminator **because `d68c283e4` screened the BASE** at
the unstated pointer. With no base to register with, a key that asks "what does this type
admit and do" answers "different things" about two classes with identical field sets. The
screen that closed one defect is what hides these six from the gate.

## The three repairs, and why only one is right

**Widen the `mod.stated` screen to the branches — does not reach them.** That screen is in
`union.dispatches` (`codegen/lower/union.py:3163`); it suppresses the *base* by returning
`False`. The branches are declared by `declare_object` through the walk, independent of it.

**Widen the clause reader so the `anyOf` lowers to a rule — WIDENS THE ACCEPTED SET.** The
arms fail `schema/parse.py`'s `presence_clause` because `declared` holds `properties` beside
`required`, and `required_groups` admits only `required`, an `anyOf` of groups and an `allOf`
of single-group conjuncts. Folding `{"properties": {"formats": {"minItems": 1}}}` into the
required half states "formats present" and **drops "non-empty"** — and no rule kind carries
non-emptiness, so `RequiredGroups` would accept `formats: []` where the document refuses it.
That needs a new rule kind, which is wire-affecting and a decision for the owner. It is the
fallback, not the repair.

**Route the overlay positions through `same_node`/`adopt` — the repair.** This is what
`d68c283e4`'s own message prescribed: *"`compiler.lower_node` must not DECLARE at a pointer
`mod.stated` does not hold — it must decide a type and bind the stated twin's class. That
needs §4's dedup to prefer a STATED pointer as the declaring one."*

The measurement supports it. Instrumented over a real emit, every position `same_node` was
asked about under `authorized_agents/items/oneOf/3` is under `/oneOf/1/properties/`; **not
one position under `/oneOf/1/allOf/0/anyOf/0/properties/` appears.** The dedup works — it
collapsed `delegation_type` across sibling branches — and it is simply never asked about the
overlay path. So the twins are not two classes because the nodes compare unequal; they are
two classes because the second is declared by a path that does not consult the dedup.

The accepted set does not move under this repair: `strict_validate` reads the document either
way, and the guard's `minItems` stays where the document states it.

## The cost, and why it is a whole-bundle change

§4's dedup is keyed on declaration **order** — whichever position the walk reaches first
declares, and the rest adopt under their own derived names. Making it prefer the *stated*
pointer changes which position declares at every adopting position in the bundle, not only
these six. So the gate is the two-way name diff and the `BOUND` and published-name counts,
not the six.

## Where the screen goes, measured — and where it does NOT

An attempt placed the screen at `codegen/lower/union.py:2297` and it never fired. The
predicate was right and the location was wrong, which a stack trace settles:

```
pointer in mod.stated   False   /oneOf/1/allOf/0/anyOf/0/properties/authorized_agents/items/oneOf/3
pointer in mod.stated   True    /oneOf/1/properties/authorized_agents/items/oneOf/3
```

So `mod.stated` separates the twins exactly as needed. But the branches that reach
`declare_object` for this document come from

    codegen/lower/union.py:2437   in lower_union
    codegen/lower/union.py:3354   in _arms

and **not** from the call at 2297, which is a different branch shape. A screen at 2297 is
dead code for these six: the registry it reads stayed empty at both calls (`registry=0`),
which is how the mis-placement showed itself rather than by changing the output.

**Three facts for whoever writes it:**

1. The predicate is `mod.stated and pointer not in mod.stated`, the same reading
   `dispatches` uses at `union.py:3163`, including its empty-means-not-asked guard.
2. **Declaration order is favourable and does not need changing**: measured, all six stated
   branches are declared (0–5) before all six overlay ones (6–11), so an unstated position
   always has its twin available by the time it is reached. This is why the repair needs no
   change to §4's dedup order and has no whole-bundle cost.
3. The registry must be SEPARATE from `compiler.Module.collapsed`. Putting branch nodes in
   that list would let every other position collapse onto a branch class and would move
   names across the whole bundle — the cost the narrow screen exists to avoid.

A verification note that cost three wrong readings: `emit.emit(...).emitted` is keyed by
DOCUMENT and its values are the JSON sidecars, not the module source. To count emitted
classes, write the output with `emit.write` into a temporary tree and read
`_schemas/<module>.py`, which is what
`tests_emit/test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits` does.

