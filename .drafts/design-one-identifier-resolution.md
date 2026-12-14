# One place decides what a public identifier means

Design for closing the compat-layer leak, written on branch `claude/integrate-33`,
2026-12-14. Every figure below was measured on this worktree through its own environment
(`eval "$(scripts/worktree_env.sh --export)"`), and each one names the instrument, artifact
or file that produced it. The owner's requirement this answers: *"the decision of which
class a public identifier means must be made in exactly ONE place."*

**The design in one paragraph.** A new pipeline step — THE RESOLUTION — runs after the
joins and before every module writer. It reads the four claim sources that already exist as
committed or dumped artifacts, applies the owner's already-ruled precedence (2026-11-23,
`survey/name_conflicts.py`: *"an alias we must emit wins the word and an EMITTED name
yields"*), and writes ONE committed table, `survey/identifier-resolution.tsv`: one row per
`(namespace, identifier)`, one `(module, attribute)` value, one verdict, evidence that
names a document. Every writer of a compatibility identifier — the facade generator, the
adapter writer, `emit_legacy_names`, the stub mirror — becomes a renderer of rows and is
forbidden from computing an answer of its own. The runtime lookup chain stops being an
arbiter: chain order decides nothing for any advertised word, because the table is total
over them. The gate is per-row object identity plus verdict transitions, never a count, and
it runs both at generation time (a writer refuses an identifier with no row) and in CI.

---

## 1. Where the single decision lives

### 1.1 The premise check first: both halves of the stated premise are false

The brief asks to account for "the compiler cannot see upstream's dumps and the join cannot
see the full emitted class set" — or show the premise false. It is false, in both halves,
and that is what makes a single decider feasible at all:

* **The compiler already sees upstream's dump.** `codegen/published.json` is upstream's
  published structures, statements and nodes, committed — `codegen/structure.py:139`: "A
  COMMITTED ARTIFACT OF THE REPOSITORY, and the run is a reader of it." The 710 in-tree
  alias assignments (`ir.Module.recased` / `.restructured` / `.stated`, rendered at the end
  of each `_schemas` module) are the compiler consuming exactly that dump.
* **The join already sees the full emitted class set.** Phase 2 of the runbook
  (`docs/adapter-surface-pipeline.md`) dumps "the whole DECLARED tree, not only the public
  surface" into `test-results/join/our.json`, and the join runs over that.

The real constraint is only INTERPRETER SEPARATION — the two upstream trees and ours cannot
share one process — and the dump-then-commit pattern already solves it. So nothing prevents
a step that sees *everything*; what is missing is that no step *is* that step. Today five
components each decide some identifiers and no two consult each other:

| decider | decides | from |
|---|---|---|
| the compiler | 710 in-tree alias words, per document module | `codegen/published.json` |
| `emit`'s `_flat` consolidation | which domain's binding gets a cross-domain flat word, or `__adcp_ambiguous__` | the walk |
| `survey/adapter_surface.py --write` | `_adapter.py` (1,138), `aliases.py` (441), `legacy.py` (98), `experimental_identity.py` (27) | its own join tables, screened per row at write time |
| `survey/emit_legacy_names.py` | `legacy_names.py` (3,441) | `survey/name-table-9.6.1.json` |
| `codegen/facade.py` + the chain order | `_OWNED` (5,568 words over 1,152 modules, measured today by `ast` over `src/adcp/types/__init__.py`), `_SPELLED` (2,791 today; 2,735 at the brief's measurement) | `_lookup.CONSULTED = (ADAPTER, FLAT, LEGACY_NAMES, ALIASES)` — i.e. the *order* is the arbiter |

And the facade's one arbitration point cannot see a contest: `codegen/facade.py:629` keys
`offers` on `id(value)`, so the selection key at `:642-651` only ever ranks several bindings
of the SAME object. Two different classes claiming one identifier are never offers of each
other — the winner was fixed by whichever layer the chain consults first, which is the
ADAPTER (`src/adcp/types/_lookup.py:188`). That is why the proposed one-term fix to the
selection key was "not a complete one": the key never sees the fight it would need to judge.

### 1.2 The step: THE RESOLUTION, between the joins and every writer

* **Module:** `survey/resolution.py`, a new instrument with the house shape — a common
  entry point (`python -m survey resolution`), a report under `test-results/resolution/`,
  and a committed artifact it writes with `--write`.
* **Artifact:** `survey/identifier-resolution.tsv`, committed beside the two adapter
  tables, carrying in its header the upstream revisions it consumed AND the digest of the
  emitted tree it was decided against (the staleness gate in §4 reads that).
* **Pipeline position** (`make regenerate`, Makefile:545): emit tree →
  `codegen.mirror.compositions` → the joins (phases 1–4, now producing TABLES only) →
  **`python -m survey resolution --write`** → the renderers (`adapter_surface`'s module
  writer, `emit_legacy_names`, `scripts/regenerate_facade.py`, `mirror.stubs`) → the suites.

### 1.3 Why that step and not the others

* **Not the compiler.** The compat surface is a function of the committed package plus
  upstream's claims, not of the bundle. `codegen/facade.py`'s own module docstring already
  rules this: writing the facade out of `emit` "would put a committed artifact on the
  emission's input side, which §9 forbids and which the emit gate would then be comparing
  against itself." The same sentence covers the resolution. (`published.json` is a
  permitted committed input to emission, but it feeds only document-scoped bindings; the
  resolution governs the *compat* namespaces and must stay off the emission's input side so
  `tests_emit/test_emit.py::test_the_committed_tree_is_what_a_fresh_run_emits` keeps
  ranging over a pure function of bundle + `published.json`.)
* **Not the join.** There are two joins (9.6.1 and 10.2.1, kept separate deliberately —
  `survey/adapter_surface.SECOND_KEY_RULE`), and claims also come from sources no join
  sees: `published.json`'s binds, the SDK's hand-written words (`adcp.core`), the vendored
  registry words, and the compiler's own `_flat` exports. A join sees one release.
* **Not the facade step.** The facade is one renderer of one namespace. Deciding there
  leaves the adapter modules and `legacy_names.py` deciding for themselves — today's bug —
  and worse, the facade reads the COMMITTED PACKAGE, i.e. the *output* of the other
  writers, which is the circular-verdict hazard CLAUDE.md records as a deferred failure
  (`BOUND-WITHOUT-A-KEY -> NO-DOCUMENT-NO-SUBJECT`, the `VerifyBrandClaimsResponse` row).
* **The resolution slot is the unique point** where every claim source exists as an
  artifact and no rendering has happened yet. Everything before it lacks a claimant;
  everything after it has already written a binding.

---

## 2. The table

### 2.1 Key, value, columns

One row per **(namespace, identifier)**. The namespaces are exactly the compat surfaces:

* `adcp.types` — the flat root (the facade + the chain's four layers). The contested one.
* `adcp.types.aliases`, `adcp.types.legacy`, `adcp.types.experimental_identity`,
  `adcp.types._adapter`, `adcp.types.legacy_names` — upstream's module paths and the two
  consult-only layers. Within each, the identifier means what that upstream module meant,
  so rows here are rarely contested; they are in the table so the writers render rows and
  nothing else. (The adapter tables are already keyed `(module, name)` — e.g.
  `adcp.types.domains.trust.v1.trust	Scope` — so this key is the join's own key, widened.)

**NOT in the table: the domain namespaces** `adcp.types.<domain>.<document>`. Those are the
compiler's own §4 output, reproducible from the bundle, rendered by `mirror.compositions`.
The resolution may not touch them — that boundary is what keeps the emitted tree a function
of the bundle and the byte-compare honest.

Columns:

| column | holds |
|---|---|
| `namespace`, `identifier` | the key |
| `module`, `attribute` | the ONE object the identifier delivers — the defining module and the name it binds there (the facade's `_OWNED`/`_SPELLED` shape, so rendering is mechanical) |
| `claims` | every claimant, each tagged with its kind (below) and its source artifact |
| `verdict` | which rule fired: `UNCONTESTED`, `OWED-WINS-EMITTED-YIELDS`, `MINTED-DROPPED`, `NEXT-NEAREST-WORD`, `INNER-COINCIDENCE`, `AMBIGUOUS-REFUSED`, `ESCALATED` |
| `evidence` | a document and pointer a later reader can re-derive from the bundle — never "the previous run's output". This is CLAUDE.md's circular-verdict rule made a column: *"the repair is evidence that outlives the layer — an `ASSERTED` row naming the DOCUMENT."* |
| `pending` | for an `OWED-WINS-EMITTED-YIELDS` row whose rename has not landed: the patch directory or upstream issue that discharges it |

### 2.2 The claim kinds and the precedence — the owner has already ruled it

The claim kinds, each machine-enumerable from a committed or dumped artifact:

1. **MODULE** — the identifier names a submodule of the package (never routed; the
   existing `NOT_ROUTED`/dunder screen).
2. **SDK** — `adcp.core`'s hand-written words (owner, 2026-11-18: "blend it in").
3. **EMITTED-EXPORT** — a word the compiler's own export surface binds: a document root, a
   union branch, or a document-stated type alias (`_flat.__all__`, from the tree dump).
4. **OWED** — upstream publishes the word for a subject we emit (a `BOUND*` row of either
   adapter table, or a `published.json` bind).
5. **MINTED** — an alias we invented that nobody published (measured population:
   `test-results/name-conflicts/conflicts.json`, 1,458 minted vs 1,107 owed over the flat
   alias set).
6. **VENDORED** — `adcp.types.registry`'s OpenAPI words (owner, 2026-11-18: loses every
   contested spelling, keeps its own module path; `RENAMED_COUNTERPARTS` rows stay the
   mechanism for the spelled-differently residue).
7. **INNER** — an emitted class's `__name__` where the class is NOT on the export surface
   (an inner shape; §1's export policy already excludes it from the flat word). An INNER
   name is *not a claim* — it is recorded so the gate can tell a coincidence from a theft.

The precedence for one flat word, with each rule's authority:

| rank | rule | authority |
|---|---|---|
| 1 | MODULE is never routed | existing screen, `_lookup.NOT_ROUTED` |
| 2 | SDK words stay | owner 2026-11-18, quoted in the facade TEMPLATE |
| 3 | **OWED beats EMITTED-EXPORT; the emitted name yields and is RENAMED at its document** | **the owner, 2026-11-23** (`survey/name_conflicts.py`): *"1. you emit all the names like they are now 2. you find all the aliases we need to emit 3. you check conflicts and rename the originals so that there is no overlap."* And its reasoning: *"an alias serves a word someone else published and we cannot change it, while an emitted name is ours to choose."* |
| 4 | EMITTED-EXPORT beats MINTED: **a minted alias on an emitted name is DROPPED** | same ruling, bucket (iii) — "nobody published the word, so nothing is owed and the cheapest repair is to stop emitting it" |
| 5 | two EMITTED-EXPORTs on one word: the document's **next-nearest word** (the speller's lengthening on a real collision), else the word is `AMBIGUOUS-REFUSED` with the domain-path error | same ruling, bucket (ii); `_flat.__adcp_ambiguous__` is today's refusal and it is the right default |
| 6 | VENDORED loses any contest, keeps uncontested words | owner 2026-11-18 |
| 7 | two OWED claims (9.6.1 vs 10.2.1) for DIFFERENT subjects | **ESCALATED** — §7, with a recommendation |

Note what rank 3 does to the "shadow" framing: the gate test's docstring offers "the
emitted class keeps its name and the upstream identifier takes a lengthened spelling, or
the reverse" as an open per-row choice. The 2026-11-23 ruling closes it: the OWED word
keeps the flat binding, and the repair is a title at the emitted class's own document —
which §2 of CLAUDE.md already blesses ("A MISSING TITLE IS PATCHED, NOT ARGUED ABOUT") and
which keeps §4 intact, because the patch makes the longer name the *document's own word*.

### 2.3 What makes a row decidable without a human

A row is decidable iff its claim set falls under ranks 1–6 — and every input to those ranks
is an artifact, not a judgment: membership in `_flat.__all__` (the tree dump), a `BOUND*`
verdict in a join table, presence in `published.json`, the `adcp.core` export block, the
registry module. The arbiter REFUSES the residue into `ESCALATED` rows rather than
defaulting — the same posture as `facade.owners()`' "refused and reported, never guessed".
Measured residue today: the 35 subject conflicts between the two join tables
(`docs/adapter-surface-pipeline.md`, "Unioned: 10,758 rows, BOUND* 9,525, 35 subject
conflicts"), plus zero known SDK-vs-OWED contests.

---

## 3. How each import path renders from the table

### 3.1 Flat `adcp.types.X` — the facade renders; the chain stops arbitrating

`codegen/facade.py` keeps its template, its four sentinels, its parse gates and its
identifier checks — the parts that are FORMAT. It loses the parts that are DECISION:

* `owners()` no longer asks the chain and no longer ranks offers. It reads the table's
  `namespace == adcp.types` rows and emits `_OWNED`/`_SPELLED`/`_NAMES_A_MODULE`/
  `_PUBLISHER_ROUTED` from them. The `min(offers, key=...)` at `facade.py:642-651`, the
  `_reverse` index, the `_rank` cost model and the size tie-break are deleted as deciders
  (they may survive as a verification pass — §4's cross-check — but their answer binds
  nothing).
* `__all__` stays `published(package)` — concatenating producer literals is advertisement,
  not decision — but gains the gate that every advertised word has a row.
* **The runtime chain is demoted from arbiter to loader.** `_lookup.resolve()` already
  reads the rendered literals first; the change is that the table is TOTAL over advertised
  words, so `searched()`'s layer order never decides a public word's meaning again. The
  chain stays for diagnostics and for the deliberate `_PUBLISHER_ROUTED`-style routes, and
  `tests/test_one_name_one_module.py` keeps grading rendered rows against the chain — with
  the rows where they *intentionally* differ named in the table (verdict column), exactly
  as `_PUBLISHER_ROUTED` already names its own carve-out "BY DESIGN".

Forbidden to the facade: tie-breaks of any kind, consulting the live package to pick an
owner, and writing a word the table does not carry.

### 3.2 Domain `adcp.types.<domain>.<document>.X` — the compiler's, untouched

Rendered by the emission and `codegen.mirror.compositions`, a function of bundle +
`published.json`, byte-compared. The resolution is forbidden from writing into it, and it
is forbidden from claiming flat words directly — its export list is a CLAIM (kind 3), and
the table is where the claim wins or yields. The 710 in-tree alias assignments **stay**
here (see §5, step 6): they are document-scoped second spellings sitting beside the class
they name, reproducible, and unambiguous inside their own module.

### 3.3 Upstream module paths — the adapter writer and `emit_legacy_names` render rows

`survey/adapter_surface.py --write` and `survey/emit_legacy_names.py` keep producing their
JOIN artifacts (the tables, the name-table) — those become claim inputs — and their MODULE
writing becomes a projection of resolution rows for their namespaces. Forbidden to both:

* choosing a target (targets come from rows);
* the write-time screen deciding anything silently. The screen's question ("does the
  target's module bind the word") moves into the resolution, where a refusal is a ROW with
  a verdict. This is the repair for the measured 2026-12-13 incident: the screen refused 85
  rows against a stale `adagents.py` and **31 `AuthorizedAgents<N>` words left
  `adcp.types.__all__` with nothing reporting it** (`docs/adapter-surface-pipeline.md`). A
  dropped line is invisible; a row whose verdict flips is a transition the gate fails on.
* any precedence between the two upstream releases (the resolution's rank 7).

`mirror.stubs` renders the typed projection from the same rows, so the checker and the
runtime agree by construction, as `literal_stub_imports` already arranges.

---

## 4. The gate

CLAUDE.md's record is explicit that a count is not a gate (`BOUND` 8,203 → 8,203 across a
break) and that a verdict justified by a generated artifact dies at the next regeneration.
So the gate is three mechanisms, none of them a total:

1. **Generation-time refusal (makes the regression unwritable).** Every renderer takes the
   table as its only input and refuses — nothing written, the `facade.module()` posture —
   an identifier with no row, a row whose target its module does not bind, or a table whose
   recorded tree digest is not the committed tree's. After this, there is no code path that
   can put a binding on any compat surface except through a table row: the decision cannot
   be re-made elsewhere because nothing else computes decisions. That is the sense in which
   a regression becomes impossible rather than visible — the five writers stop being able
   to disagree, because four of them stop being able to decide.
2. **CI, per-row identity and transitions (catches a wrong table).** Under `tests/`:
   * **bijection by identity, not by count**: for every row, importing
     `namespace.identifier` delivers exactly the row's `(module, attribute)` object — `is`,
     not `==`, not `len()` — and conversely every public binding any compat namespace
     carries has a row. This subsumes "0 of `__all__` raise" and strengthens it to "and
     each delivers the decided object".
   * **the shadow invariant, re-scoped and hardened**: an identifier that is an
     EMITTED-EXPORT's own name and is routed to a different object is a FAILURE unless its
     row's verdict is `OWED-WINS-EMITTED-YIELDS` with evidence and a `pending` reference —
     and the set of such rows is pinned by the transition test: a NEW one is red, a
     discharged one must be deleted (the existing gate's ratchet, moved from a dict inside
     `tests/test_the_facade_does_not_shadow_an_emitted_class.py` into the decided artifact,
     where it carries evidence instead of being an allowlist).
   * **staleness**: the table names the emission digest it was decided against; the test
     fails when the committed tree moved without a re-resolution. This is the gate CLAUDE.md
     says was "genuinely missing — a GATE, not a table": nothing failed when the table was
     older than the emission it described.
3. **Patch-time refusal (makes the 9302 class impossible).** `codegen/patch.py` refuses a
   patch that adds a `title` whose `pascal_case` equals a word `published.json` binds for a
   DIFFERENT document. That is a pure function of two committed inputs, so it runs inside
   the emission and fails the run with the colliding document named. A patch that mints an
   upstream word for upstream's own subject (a deliberate alignment) passes, because the
   documents match.

And per the instrument doctrine, `python -m survey resolution` (no `--write`) is the
re-measure: it reports table-vs-surface drift into `test-results/resolution/` so a human
reads an artifact, not a heredoc.

---

## 5. The migration, ordered, each step verifiable alone

**Step 0 — re-pin the committed gate.** `shadowed()` measures **25** on this tree today;
the committed `SHADOWED` dict pins **17**, so
`tests/test_the_facade_does_not_shadow_an_emitted_class.py` is red on this branch right now
(fresh: `Asset`, `Audience`, `ByPackageItem`, `Components`, `Creative`, `HistoryItem`,
`Identity`, `Location`, `Metric`, `Pagination`, `Payload`, `Setup`, `Subject`, `Value`;
stale: `BuildCreativeResponse2/3/4`, `Category`, `Countries`, `Renders`). Re-pin with
cause annotations. Red before: that file. Green proof: it passes; nothing else moves.

**Step 1 — build the resolution as a measurement only.** `survey/resolution.py` derives
the table from the existing artifacts (tree dump, both join tables, `name-table-9.6.1.json`,
`published.json`, `adcp.core`, registry) and LIFTS today's live surface as the value column
— decisions deferred, so the table states what is, with claims and verdicts attached.
Red: nothing. Green proof: `test-results/resolution/` reports zero drift between table and
surface except the enumerated known rows (the 25, the `DOMAIN_ONLY` identity quartet
`Agent`/`AudienceSource`/`Exclusivity`/`Source`).

**Step 2 — the facade renders from the table.** Replace `owners()`' chain-walk with the
table read; keep every refusal gate; run `scripts/regenerate_facade.py`. Because step 1
lifted the live surface, the expected diff is comments/provenance only. Red: none expected;
if `tests/test_one_name_one_module.py` reddens, a row disagrees with the chain and that IS
the finding — fix the row or name the carve-out. Green proof: byte-diff of
`src/adcp/types/__init__.py` is empty of binding changes; 0 advertised words raise.

**Step 3 — the module writers render from the table.** Split `adapter_surface --write`
into table production (stays in phase 4) and module rendering (new step after the
resolution); same for `emit_legacy_names`. Green proof: regenerated
`_adapter.py`/`aliases.py`/`legacy.py`/`experimental_identity.py`/`legacy_names.py` are
byte-identical; then delete one row in a scratch run and confirm the writer REFUSES rather
than writes around it (the AuthorizedAgents-shaped hole now cannot open silently).

**Step 4 — turn the arbitration on, land the two cheap repairs.** Enable ranks 3–6 in the
resolution. Flip the measured bucket rows: the **2** `MINTED-DROPPED` aliases
(`test-results/name-conflicts/conflicts.json`, bucket iii) leave the surface; **re-title
patch 9302's** `media-buy/get-products-response.json#/oneOf/4` away from
`GetProductsSubmittedResponse` (upstream's word for
`media-buy/get-products-async-response-submitted.json` — both join tables bind it there,
`document+word-recased`; our patch minted the same string for a different document, which
rank 3 says was never ours to take). Red at this step, by name: the emit byte-compare
(the class renames — re-record), and any test importing the old class name. Per CLAUDE.md,
the re-join runs in the same change as the moved name. Green proof: `shadowed()` loses the
row; transitions diff names exactly the intended rows; bijection test green.

**Step 5 — the patch gate.** Add the title-collision refusal to `codegen/patch.py`, with a
test feeding it a synthetic colliding patch. Red: nothing live (9302 is already repaired in
step 4). Green proof: the synthetic patch is refused with both documents named.

**Step 6 — settle the standing artifacts.**
* **`codegen/published.json`: STAYS, unchanged.** It remains the committed record of
  upstream's published structures — input to the compiler's in-tree binds and now also to
  the patch gate. It was never a decider of contested words; it is a claim source.
* **The 710 in-tree aliases: STAY.** Document-scoped, reproducible, byte-compared,
  sitting beside the class they name — removing them would churn 1,051 modules and break
  document-path consumers for nothing. What changes is their *standing*: they are claims,
  and their flat exposure exists only where a table row grants it. (The 93% in-tree∩facade
  overlap stops being a coincidence of layers and becomes 658 rows with provenance.)
* **The five generated compat modules: STAY** as rendered artifacts at upstream's paths —
  the third import path's module-scope imports in upstream's kept machinery require them.
* **Delete the superseded deciders**: the facade's offer-ranking machinery, the `SHADOWED`
  dict (superseded by table transitions), and the chain-order's arbiter role (documented in
  `_lookup.py` as loader + diagnostic).

Each step is a separate change with its own green proof, and steps 1–3 are
surface-identical by construction, so a diff that moves a binding in those steps is itself
the failure.

---

## 6. The 25 known cases, by cause

Measured today with the gate's own `shadowed()` helper (25) and a per-identifier census of
emitted owners and export status (appendix). The brief's cause split: 23 untitled-node, 1
patch-introduced, 1 mixed.

### 6.1 The patch case — eliminated structurally

`GetProductsSubmittedResponse` (1 emitted owner, exported). Step 4 re-titles our patch and
step 5's gate makes the recurrence impossible. **No upstream issue owed: the colliding
title was ours.** The resolution row meanwhile reads `OWED-WINS-EMITTED-YIELDS, pending:
patches/9302`.

### 6.2 The 23 untitled-node cases — two sub-populations, and they differ in what is owed

The census splits them by how many emitted classes own the word and whether any owner is
on the export surface:

* **Single-owner, exported** — `Action`(1), `AuthorizedAgents`(1), `ByPackageItem`(1),
  `Components`(1), `HistoryItem`(1), `Identity`(1), `Logo`(1), `Method`(1),
  `PublisherProperties`(1), `Results`(1), `Creative`(1) and the mixed row. These are the
  owner's bucket (i) exactly: an OWED word (the facade serves upstream's subject —
  `Action → CreativeAction`, `Results → GetMediaBuyDeliveryResponse`) collides with one
  emitted class whose name came from a bare property key. **The design decides them
  immediately** (rank 3 row, OWED keeps the word) **and eliminates them only via a title
  patch per document, each with an upstream issue** — CLAUDE.md: "the first move at an
  untitled node is a patch that states the title." The patch gives the class a
  subject-bearing document word (`a2ui/user-action.json`'s class stops being `Action`),
  the collision ceases to exist, the row leaves the table, the ratchet enforces the shrink.
  A title patch moves no accepted set, so `survey/patch_acceptance` must read 0 verdict
  changes per patch — that is each patch's green proof.
* **Multi-owner** — `Scope`(7 owners), `Item`(149), `Value`(9), `SizesItem`(6),
  `Location`(4), `Setup`(4), `Subject`(3), `Budget`(2), `Audience`(2), `Pagination`(2),
  `Metric`(2), `Payload`(2), `Asset`(2). This is the brief's hard question: **§4 has no
  subject-bearing word for them, and no single class can own the flat word anyway.** The
  design's answer has three parts:
  1. **The flat word goes to the best CLAIM, and the several classes were never claimants.**
     Most of these owners are INNER shapes the export policy already keeps off the flat
     surface. The word's current server is usually legitimate under the precedence:
     `adcp.types.Scope` is `trust/v1/trust.json`'s own named alias — a document-stated
     subject, routed by `_OWNED` to `adcp.types._schemas.trust.v1.trust` — not an upstream
     graft (neither adapter table has an `adcp.types	Scope` row). Where no claim exists at
     all, the word is `AMBIGUOUS-REFUSED` with the domain-path error, which is `_flat`'s
     behaviour today (`Metric` and `Value` sit in `__adcp_ambiguous__`; the flat word is
     then an OWED alias row, `Metric → MetricsItem`).
  2. **Each inner class keeps its reachable, unambiguous address** — its document module —
     and upstream's own path-lengthened spellings already give most of them flat
     subject-bearing words through existing rows: `_SPELLED` carries
     `AcceptancePolicyProfileScope → Scope`, `BillingNotSupportedDetailsScope → Scope`,
     `CreateContentStandardsRequestScope → Scope`, i.e. the long word routed to the right
     module whose attribute is the short one. Nothing new is minted (§4 holds: those long
     words are upstream's published spellings, served by the alias layer).
  3. **The verdict distinguishes a coincidence from a theft.** These rows become
     `INNER-COINCIDENCE`: an unexported class shares its `__name__` with a word another
     subject legitimately holds. No import collides; the residual cost is DX only (a
     validation error naming `Scope` does not say which of seven). **The design therefore
     re-scopes the hard invariant to the EXPORT surface** — an exported name served as a
     different object is always red, no allowlist — **and records inner coincidences as
     rows, not failures.** Title patches for these are worthwhile where the class name
     reaches consumers in error messages (the `Scope` seven are the worked example), but
     they are batched DX work with upstream issues, not a condition of the architecture —
     patching 149 `Item` nodes to launder a repr is not a defensible ask of upstream.
     Whether inner coincidences are acceptable as permanent recorded rows is §7's second
     escalation, because it re-scopes a gate the owner has seen.

### 6.3 What the design eliminates structurally vs. what needs patches

| population | decided by the table on day one | eliminated structurally by | upstream issue? |
|---|---|---|---|
| patch 9302 case (1) | rank 3 row | step 4 re-title + step 5 gate | no — the title was ours |
| single-owner untitled (≈11) | rank 3 rows with `pending` | one title patch per document | yes, one per document |
| multi-owner untitled (≈13) | `INNER-COINCIDENCE` / rank 5 rows | nothing to eliminate at the architecture level; optional DX title patches | only where patched |
| the next collision, any cause | cannot ship undecided: the writer refuses or the transition test is red | the resolution step itself | n/a |

---

## 7. Decisions the owner must make

1. **Rank 7: a word both upstream releases publish for DIFFERENT subjects (35 rows).**
   Recommendation: **10.2.1 wins the flat word.** Its bundle (3.3.0) is the one this tree
   emits and its machinery is what this repository ships; 9.6.1's meaning stays importable
   at the 9.6.1-documented spelling/path and the migration guide names the move. The
   alternative (9.6.1 wins, installed-base-first) preserves older consumers at the cost of
   the shipped machinery importing the wrong subject — and the Format precedent ("the
   rename must break, not redirect") favours the arrangement where stale code fails loudly
   at validation rather than silently crossing releases.
2. **Re-scoping the shadow gate to the export surface** (§6.2.3): an exported name served
   as another object stays a hard failure forever; an inner-shape coincidence becomes a
   recorded `INNER-COINCIDENCE` row instead of an allowlist entry. Recommendation: yes —
   the export policy already says inner shapes have no flat claim, and the current gate's
   dict is an allowlist of exactly the kind CLAUDE.md says rots. The owner should confirm,
   since it reclassifies 13 of the 25 from "defect pending" to "recorded arrangement".
3. **Which multi-owner untitled nodes get DX title patches** (the `Scope` seven first, by
   recommendation), given each costs an upstream issue and a re-emission. The architecture
   does not depend on any of them.

---

## Appendix: measurements behind this document

* `shadowed()` = 25, run via the committed gate's own helper in this worktree's env
  (identifiers and served objects listed in §5 step 0 / §6); committed `SHADOWED` pins 17
  → the gate is red on `claude/integrate-33` today.
* Emitted owners per identifier (walk of `adcp.types._schemas`, keyed on `__name__` +
  `__adcp_schema__`, the gate's own keying): `Scope` 7, `Item` 149, `Value` 9, `SizesItem`
  6, `Location` 4, `Setup` 4, `Subject` 3, `Budget`/`Audience`/`Pagination`/`Metric`/
  `Payload`/`Asset` 2 each, the remaining twelve 1 each.
* Export status: 20 of the 25 words are in `_flat.__all__`; `Metric` and `Value` are in
  `_flat.__adcp_ambiguous__`; `Action`, `Creative`, `Method` are in neither.
* Facade tables today (`ast` over `src/adcp/types/__init__.py`): `_OWNED` 1,152 modules /
  5,568 words; `_SPELLED` 2,791. `Scope` is routed to `adcp.types._schemas.trust.v1.trust`;
  `AcceptancePolicyProfileScope`/`BillingNotSupportedDetailsScope`/
  `CreateContentStandardsRequestScope` are `_SPELLED` rows onto attribute `Scope`.
* `legacy_names.py` declines `Scope` (13 candidates in its `__adcp_ambiguous__`, line
  11799); neither adapter table carries an `adcp.types	Scope` row — so flat `Scope` is the
  trust document's own alias, not an upstream graft.
* `GetProductsSubmittedResponse`: both `survey/adapter-surface-9.6.1.tsv` and
  `-10.2.1.tsv` bind it `document+word-recased` to
  `..._schemas.media_buy.get_products_async_response_submitted.GetProductsSubmitted`;
  `patches/9302/manifest.json` + `documents/media-buy` carry our colliding title at
  `get-products-response.json#/oneOf/4`.
* Owner's precedence ruling and buckets: `survey/name_conflicts.py` module docstring
  (2026-11-23); measured buckets in `test-results/name-conflicts/conflicts.json`:
  (i) 18 owed-on-emitted, (ii) 131 emitted-on-emitted, (iii) 2 minted-on-emitted.
* Union figures and the 31-word silent drop: `docs/adapter-surface-pipeline.md` (10,758
  rows, `BOUND*` 9,525, 35 subject conflicts; the 2026-12-13 ordering incident).
* The chain order and its arbiter role: `src/adcp/types/_lookup.py:188` (`CONSULTED`);
  the per-object offer keying: `codegen/facade.py:629` and the selection key at `:642-651`.
* In-tree alias mechanism: `codegen/structure.py:139` (`published.json` committed),
  `codegen/ir.py` `Module.recased`/`.restructured`/`.stated`, rendered per `_schemas`
  module; count 710 per the brief's verified measurement (a wider census of module-level
  `Name = LocalClass` statements in `_schemas` reads 885, the difference being spellings
  outside `published.json`'s three bind kinds — the table subsumes both populations as
  claims).
