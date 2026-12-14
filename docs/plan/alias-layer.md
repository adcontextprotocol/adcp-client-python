# The alias layer: claims in, one binding out

A downstream application keeps its import spelling. Code written against an upstream
`adcp` release imports `GetProductsResponse` from `adcp.types`, or a class from one of
upstream's own module paths, and that import resolves — to the class this tree emits for
the same subject. The alias layer is the set of generated modules that serve those
spellings.

The layer contributes **claims**; it does not bind. No alias module, no join table, and
no facade decides what a public identifier means. One step — the resolution — reads every
claim, applies one precedence, and writes one row per identifier into
`survey/identifier-resolution.tsv`. Every module that serves a compatibility identifier
renders rows from that table, and a writer handed no row writes nothing.

## What a claim is

A claim is one source asserting that one identifier, in one namespace, should deliver one
emitted class. It carries three things: the `(namespace, identifier)` key, the
`(module, attribute)` it proposes, and the artifact it comes from. The claim's kind is
derivable from its artifact, never asserted by hand:

| kind | the claim | stated by |
|---|---|---|
| owed | an upstream release publishes the identifier for a subject this tree emits | a `BOUND` row of a join table, or a bind in `codegen/published.json` |
| emitted | the compiler's own export surface binds the identifier | the emitted tree |
| minted | an alias this repository coins; no release publishes it | the alias tables |

An inner class's `__name__` — a class the export surface does not carry — is recorded
beside the claims but is not one. An unexported class claims no public word, so an inner
name that matches a served word is a coincidence the table records, not a contest.

## Where claims come from

Every claim source is a committed artifact, so the resolution is a function of the
repository and of nothing a run has to rediscover:

- **`codegen/published.json`** — upstream's published surface, which the compiler reads.
  Its binds are the document-scoped alias assignments each emitted module carries beside
  the class they name.
- **`survey/adapter-surface-9.6.1.tsv`** and **`survey/adapter-surface-10.2.1.tsv`** —
  the joins. Each holds one row per public name one upstream release declares, resolved
  to the class this tree emits for the same subject.
- **The emitted tree itself** — its export surface is the emitted claim on each flat
  word.

A join table is the faithful record of one collection against one release. It proposes;
it never binds. The same sentence holds for the compiler's export surface: an exported
name is a claim on the flat word, and the table is where the claim wins or yields.

## The resolution turns claims into one binding

The resolution runs after the joins and before every module writer. For each
`(namespace, identifier)` it gathers the claims, applies the precedence below, and writes
one row: one `(module, attribute)`, the claims with their kinds and artifacts, a verdict
naming the rule that fired, and evidence.

The namespaces are the compatibility surfaces: the flat root `adcp.types`, and the
upstream module paths `adcp.types.aliases`, `adcp.types.legacy`,
`adcp.types.experimental_identity`, `adcp.types._adapter`, and
`adcp.types.legacy_names`. The domain namespaces `adcp.types.domains.<domain>.<document>`
are not in the table: they are the compiler's own output, a function of the pinned
bundle, and the resolution may not touch them. That boundary is what keeps the emitted
tree reproducible from the bundle and the byte-compare gate honest.

## The precedence

One rule set, applied identically at every contested identifier:

1. An identifier that names a submodule of the package is never routed to a class.
2. **An owed upstream identifier wins; the emitted name yields, by a title patch at its
   own document.** An alias serves a word someone else publishes, so it cannot move; an
   emitted name is this repository's to choose, and the patch gives the emitted class a
   word its document states. Nothing is minted: the yielded name is the document's own.
3. **A minted alias that collides with an emitted name is dropped.** Nobody publishes the
   word, so nothing is owed it, and the cheapest correct repair is to stop serving it.
4. **Two emitted names contending for one flat word each take the document's
   next-nearest word.** Where a document offers none, the word is refused and the
   refusal's error names the domain paths that do resolve.
5. **Where the two upstream releases bind one identifier to different subjects, the row
   records both targets and no precedence resolves it.** Uniqueness of a word is not
   identity of a subject, and a rule that picked a winner silently would retarget an
   import without any consumer choosing it.

The verdict column names the rule that fired: `UNCONTESTED`,
`OWED-WINS-EMITTED-YIELDS`, `MINTED-DROPPED`, `NEXT-NEAREST-WORD`, `INNER-COINCIDENCE`,
`AMBIGUOUS-REFUSED`, or `ESCALATED`. A row every rule declines is `ESCALATED`: the
resolution refuses rather than guesses, and an escalated identifier is served by no
writer until its row names one target.

## Evidence outlives the layer

A row's evidence names a schema document and pointer a reader can check against the
bundle — never a generated artifact. A justification that points at a previous run's
output evaporates at the next regeneration; a sentence about a document stays true
whether or not any layer exists. A row whose only support would be the layer being
generated is not a binding, and the resolution records it as the refusal it is.

## The renderers

Four writers serve compatibility identifiers, and each is a projection of the table's
rows for its namespace:

| renderer | renders |
|---|---|
| `codegen/facade.py`, run by `scripts/regenerate_facade.py` | the flat root's literals in `src/adcp/types/__init__.py` — `__all__`, `_OWNED`, `_SPELLED`, `_NAMES_A_MODULE` |
| `survey/adapter_surface.py` | the per-module alias files at upstream's module paths |
| `survey/emit_legacy_names.py` | `src/adcp/types/legacy_names.py` |
| `codegen.mirror.stubs` | the typed projection, so the type checker and the runtime agree by construction |

A renderer formats; it never decides. Forbidden to every renderer: choosing a target,
breaking a tie, consulting the live package to pick an owner, and writing an identifier
the table does not carry. A renderer refuses — writes nothing — for an identifier with no
row, a row whose target its module does not bind, and a table whose recorded tree digest
differs from the committed tree's. A refusal is loud and leaves a verdict; a silently
dropped line is invisible. For that reason, no renderer may decline a row on its own
judgment.

The runtime lookup chain in `src/adcp/types/_lookup.py` is a loader, not an arbiter. It
resolves the rendered literals; because the table is total over every advertised word,
the order in which the chain consults its layers decides nothing about what a public
word means.

## What the layer guarantees a consumer

- **The spelling keeps resolving.** A name an upstream release publishes for a subject
  this tree emits resolves at the spelling and module path that release uses.
- **An alias is the class, not a copy of it.** `adcp.types.aliases.X is <the emitted
  class>` holds, so `isinstance` checks and `match` statements behave identically
  whichever spelling constructed the value.
- **A word means one thing.** Importing an identifier delivers exactly its row's
  `(module, attribute)` object, and a word that would mean two things is refused rather
  than served.
- **A word that changes meaning cannot ship silently.** The per-row gate grades object
  identity, and a row whose verdict changes is a named transition, not a moved total.
