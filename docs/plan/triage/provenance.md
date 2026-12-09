# PROVENANCE TRIAGE: which of OUR OWN changes on `claude/integrate-33` made things worse

Written 2026-12-09 at `7aaeb36a2` in `/srv/ws/adcp-t4-provenance`. Every figure below carries
the command that produced it and the artifact it was read from. Nothing here was fixed.

**THE QUESTION THIS ANSWERS IS NOT "WHAT IS FAILING".** Three sibling lanes are triaging the
emission suite, the harness and the SDK suite by cause. This document asks the adversarial
half: of the fourteen changes this branch made on top of upstream 10.2.1, **which ones broke
something, and which commit bodies claim a result the measurement contradicts.** The
comfortable reading — "upstream's source arrived with the merge and brought its own failures"
— is partly true and is not the subject here.

**HOW TO RE-RUN ANY OF IT.**

```
cd /srv/ws/adcp-t4-provenance
eval "$(scripts/worktree_env.sh --export)"
```

Artifacts are under `test-results/provenance/` and `test-results/<instrument>/`. The two
probe scripts in `test-results/provenance/` exist because no instrument in `python -m survey`
answers their question and this lane's write scope did not include `survey/`; each states its
population in its own docstring and each is built on `survey/query.py`'s pieces
(`query.nodes` = `bundle.nodes_at` over `catalogue.stating`; `query.class_index` = the
`__adcp_schema__` reading) so the population is the project's and not a new walk.

---

## 1. THE VERDICT TABLE

| # | the change | commit | what it claimed | what was measured | verdict |
|---|---|---|---|---|---|
| 1 | the base-list antichain | `3cd73427c` | the MRO's class SET is unchanged; only the order of unrelated branches can shift | the MRO is **byte-for-byte identical**, not merely set-equal, at the one site where both forms are legal; `redundant_bases` 0 pairs / 0 unimportable over 1,194 modules | **CLEAN** |
| 2 | the URL-carrier ruling | `f09c12ae0` | every URL position carries a pydantic URL type | **1,047 of 2,918 graded pairs** record the class refusing a value its document admits on a URL cause; **all 1,047 pass**; 706 `NARROWED` sites on `format`/`maxLength`/`minLength` declare it, and CLAUDE.md records the decision as the owner's | **CLEAN as a decision** — see §4.2 for what the pass is actually asserting |
| 3 | `required` with no `properties` becomes a class | `3cd73427c` | moves such a node from the MAPPING row to the OBJECT row | **14 nodes** in the population; **0** of them carry `additionalProperties` or `patternProperties` as a schema, so **no node lost a `dict[K,V]` it should have kept** | **CLEAN** |
| 4 | `patch.rebased` | `3cd73427c` | acceptance cannot move, because both spellings already resolved to the same document | over the 4 carried documents: **67 scalar values changed, 0 of them outside a `$ref`** | **CLEAN** (latent hazard, §4.4) |
| 5 | the catalogue `Position.KEY` row + the step-1 guard | `d7713217b` | 5 constraint symbols renamed | the 5 old spellings are gone from `adcp.types.constraints` and the 5 new ones resolve; **no consumer**: no row in either adapter table names any of the five, and no live import does | **CLEAN** |
| 6 | the union-branch index predicate | `3826ba34b` | 80 positions gained an index on 3.3, 1 name changed, 0 on 3.2; the three names are `RoleString`/`ScopeString`/`GrantSourceString` | the 1 name change is real and live (`TimeGranularityTimezoneModes` → `Require`); **the three names do not exist at HEAD** — a sibling lane titled those nodes instead, so they are `AdCPAgentType`/`AdCPScope`/`AdCPGrantSource` | **CLEAN, measurement SUPERSEDED** (§4.6) |
| 7 | `MatchesPattern` | `cebaddf36` | published as `{"allOf": [{"pattern": …}]}` and both patterns enforce | verified: `model_json_schema()` carries `pattern` (the base's) **and** `allOf[0].pattern` (the restatement's), and a witness refused by each is refused by the model | **CLEAN** |
| 8 | the two-hop join and the second key | `c21263301`, `f7142a769` | 67 conflict pairs over 26 words are REPORTED not resolved; a word is reachable if EITHER upstream states it | of the **231 words only upstream 10.2.1 publishes that the new table marks `BOUND`, 135 are not on flat `adcp.types`**; 98 of those are served at no path upstream names either; 2 are advertised in `adcp.types.__all__` and raise | **REGRESSION (98 unreachable, 2 of them advertised)** |
| 9 | the bundle replacement | `7aaeb36a2` | 11 phantom documents out, 1,158/0 emitted, `__all__` 5,021 → 4,979 | correct as the repair it claims. **42 words left `__all__`, 17 arrived.** Nothing live imports the 42 except the stale codemod map, **88 of whose 2,424 targets no longer resolve** | **CLEAN as the repair, 2 regressions shipped with it** (§2.B, §2.D) |
| 10a | the facade refusal gate | `db22e047f` | refuse an empty routing and parse the rendered facade | the gate works and does not cover the case that bit: `facade.published()` reads a publisher's `__all__` as an **`ast` literal with nothing imported** while `facade.owners()` **skips a publisher whose import raises** — so an unimportable publisher's words enter `__all__` and route nowhere | **CLEAN but INSUFFICIENT** — this is the mechanism of §2.B |
| 10b | the `restructured` node key | `072948c20` | 698 words bound on 3.2, 643 on 3.3, 60 lost / 5 gained | **not re-run.** Its artifact (`test-results/restructured-key/population.json`) is gitignored and absent in this worktree | **UNVERIFIED** |
| 10c | the bundle pin move | `f224fd258`, `9b3cf2175` | `3cd73427c` emitted 3.3 and left every gate naming 3.2 | verified from the commits' own evidence and from `3cd73427c`'s committed `verdicts.tsv`, which names `/srv/ws/adcp-v10-merge/src/adcp/types/constraints.py` — **that grade read a different worktree's `adcp`** | **CLEAN, and it invalidates `3cd73427c`'s own figures** (§4.3) |
| 10d | the composed non-class target | `88aa5de64` | §5's `$ref` row at CONJ at a MAPPING target | not independently re-measured. `9b3cf2175` records that its gate **silently measured bundle 3.2** (7 conjuncts, no `trust/v1/trust.json`) against counts asserted for 3.3 until that commit repaired the pin | **UNVERIFIED** |
| 10e | the §5(b) compose-not-declare row | `d3abae8e3`, `60cd4a858` | a restated `pattern` composes; two patterns do not compose in any constraint spelling | verified as part of #7. `60cd4a858` is itself a correction of `3f1f34589`, written one commit earlier, and is the only self-correction on the branch | **CLEAN** |

---

## 2. THE REGRESSIONS, AND THE ONE NOBODY ON THE BRANCH NAMED

### A. Twenty-one branch classes lost their pinned `status: submitted`; two of them break their union parent outright

**4 harness reds, 21 silently-widened branches, 5 response families.**

```
python test-results/provenance/probe_pins.py
# -> test-results/provenance/pins.json
```

```
classes probed                                     2639
raised something other than ValidationError           2
nodes pinning a key the class does not declare       59
   ... and the inherited annotation does NOT pin it  22   (21 × `status`, 1 × `$schema`)
```

The two that raise:

```
adcp.types._schemas.media_buy.control_media_buy_response.ControlMediaBuyResponse
   PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be of type `Literal`
adcp.types._schemas.media_buy.media_buy_commitment_response.MediaBuyCommitmentResponse
   PydanticUserError: Model 'CommitmentSubmitted' needs field 'status' to be of type `Literal`
```

Four union parents cannot validate ANY payload — `ControlMediaBuyResponse`,
`AcceptProposalResponse`, `BuyProductsResponse`, `MediaBuyCommitmentResponse` — and they
raise `PydanticUserError`, which is a *programming* error and not a `ValidationError`, so a
consumer's `except ValidationError` does not catch it. These are exactly the 4
`fail:accepts:model_error` rows of `src/adcp/types/verdicts.tsv`.

The other 19 fail silently. Measured live:

```
ControlSubmitted.model_fields['status'].annotation  ->  <enum 'TaskStatus'>   (not Literal['submitted'])
ControlSubmitted.model_fields['status'].default     ->  PydanticUndefined
ControlSubmitted(task_id='t1')                      ->  ValidationError: status Field required
```

The document at `media-buy/control-media-buy-response.json#/oneOf/2` states
`"status": {"type": "string", "const": "submitted"}` and `required: ["status"]`. So the class
is both **wider than its node** (the whole `TaskStatus` enum where the node admits one value)
and in breach of the owner's ruling that a branch's discriminator defaults to its branch
value — *"when you instantiate the model of the success response you know that `status` would
be `success`"*.

#### Reproduction, and the parent showing it absent

| commit | `src/adcp/types/verdicts.tsv` header | the 4 `model_error` rows |
|---|---|---|
| `877a93ef0` (parent) | `verdicts over 2918 pairs: 2918 pass, 0 not pass` | absent |
| `3cd73427c` | `verdicts over 2915 pairs: 2892 pass, 23 not pass` | **present** |
| `7aaeb36a2` (HEAD) | `verdicts over 2918 pairs: 2897 pass, 21 not pass` | **present** |

```
for sha in 877a93ef0 3cd73427c 7aaeb36a2; do
  git show $sha:src/adcp/types/verdicts.tsv |
    awk -F'\t' 'NR>6 && $4!="verdict=pass" {print $4"\t"$1"\t"$2}' | sort
done
# -> test-results/provenance/verdict-transitions/*.notpass
```

#### It is NOT the base-list antichain, and it is NOT any of the three emitter repairs

A sibling lane attributed it to the antichain. Measured against:

```
TaskSubmitted in ControlMediaBuyResponse.__mro__  ->  False
```

The antichain drops a base another base already inherits. `TaskSubmitted` is **not** an
ancestor of `ControlMediaBuyResponse`, so the predicate is false at this base list and
nothing was dropped — the emitted base list is `(ControlMediaBuyResponse, TaskSubmitted)`,
exactly the document's two conjuncts. `git show --stat 3cd73427c -- codegen/` lists
`compiler.py`, `emit.py`, `lower/composition.py`, `lower/objects.py`, `patch.py`,
`schema/parse.py` — **`codegen/lower/inherited.py` is not in it.**

#### The actual cause, with the repair site

The trigger is the bundle: 3.2's `#/oneOf/2` stated `status` inline with no `allOf`; 3.3
makes it `allOf: [core/task-submitted.json]` and `core/task-submitted.json` states
`status: {const: submitted}` itself. Two bases now declare `status`.

* **`codegen/lower/composition.py:1429`** — `inherited.update(inherits.properties)` seeds the
  map with the caller's own base (the union base, which carries `ProtocolEnvelope.status`, the
  wide `TaskStatus`).
* **`codegen/lower/composition.py:1757`** — `inherited.update(target.declares.properties)`
  then lets each `$ref` conjunct **overwrite** it, so `inherited['status']` ends as
  `TaskSubmitted`'s `{"const": "submitted"}`.
* **`codegen/lower/inherited.py:929`** — *"Otherwise it adds nothing and the field is
  INHERITED: no line, no shadow."* The node's own `const: submitted` matches what
  `inherited['status']` says, so no field is written.
* Python then resolves `status` from the **first** base, which is the envelope's.

`inherited` is last-writer-wins; Python is first-base-wins. **The same reading was already
taken for requiredness and not for the declaration map** —
`codegen/lower/composition.py:1361` says so in its own words: *"Requiredness as the MRO
RESOLVES it, which is not the union of the bases' … `bases=(*bases, *conjunct_bases)` below
puts the caller's own base FIRST, python resolves a field from the first base that declares
it"*, and `_note_mro` exists for exactly that. The declaration map never got it.

#### Why no gate saw it

* `survey/enum_widening` reports `ACCEPTED SET OVER DOCUMENTS MOVED — the only defect kind: 0`
  (`test-results/enum-widening/widening.json`). By construction it cannot see this: it grades
  the accepted set through the document's own screen, which masks a class wider than its node.
* The harness has **no check for "a branch's discriminator defaults to its branch value"** at
  all. The pair at `#/oneOf/2` reads `verdict=pass` on all six columns.
* `7aaeb36a2`'s body calls all 21 not-pass rows *"witness-construction gaps"*. **That is false
  for 4 of the 21.** They are a model that cannot be built.

---

### B. Five words in `adcp.types.__all__` raise, and a public module is unimportable

**CLAUDE.md's own gate: *"THE GATE IS 'DOES ANY LIVE `__all__` NAME A WORD THAT RAISES'"*.**

```
adcp.__all__          769 names,  0 raise
adcp.types.__all__  4,979 names,  5 raise
```

(`test-results/provenance/surface-raises.json`.) The five are `AccountCapabilities`,
`AgentOnboarding`, `GrantAbsentDetails`, `TrustAgent`, `TrustGrant`. Each appears in
`src/adcp/types/__init__.py`'s literal `__all__` and is bound nowhere.

They enter at `3cd73427c` and are still there at HEAD:

```
for sha in 4bd6ae697 3cd73427c f2fb0e184 c21263301 7aaeb36a2; do
  git show $sha:src/adcp/types/__init__.py |
    grep -cE '^    "(AccountCapabilities|AgentOnboarding|GrantAbsentDetails|TrustAgent|TrustGrant)",$'
done
# 0 5 5 5 5
```

The single publisher is **`src/adcp/types/experimental_identity.py`**, whose `__all__` lists
22 words — and the module does not import:

```
ImportError: cannot import name 'Account' from 'adcp.types._schemas.protocol.get_adcp_capabilities_response'
#  raised at src/adcp/types/experimental_identity.py:47
```

`Account` has never existed in that emitted module at any commit on this branch. The module
is upstream's (last touched `7472aae08`, 2026-10-27) and arrived with `5c78857d8` — so the
*import* is upstream's. **Advertising its words is ours**, and the mechanism is the facade:

* `codegen/facade.py:447` `published()` — *"Every producer's own list, concatenated. Nothing
  imported, nothing derived."* `__all__` is read by `ast` out of the file.
* `facade.owners()` — *"skips every candidate whose consult raises ImportError,
  deliberately"* (`db22e047f`'s own body).

So an unimportable publisher **contributes to `__all__` and routes nothing**. There is no
gate: `tests/test_lazy_types.py:428` asks this question but only over
`PARTIAL_MODULES = ("media_buy", "creative", "signals", "protocol")`, and
`experimental_identity` is not in it.

`adcp.types.experimental_identity` is a documented public module —
`CHANGELOG.next.md` advertises *"adcp.types.experimental_identity binds the generated 3.3
types"* — and it is unimportable at HEAD. That is a larger fact than the five words.

---

### C. The second compatibility key reached the table and not the surface

```
python test-results/provenance/probe_second_key.py
# -> test-results/provenance/second-key.json, second-key-paths.json
```

```
9.6.1 table rows                                                      9,832
10.2.1 table rows                                                    10,585
words only upstream 10.2.1 publishes                                    318
   ... of those, BOUND in the 10.2.1 table                              231
         reachable from flat adcp.types                                  96
         NOT reachable from flat adcp.types                             135
            ... but served at upstream's OWN module path                 37
            ... reachable only at our own `_schemas`/`public` path        98
            ... resolvable nowhere at all                                 0
            ... advertised in adcp.types.__all__ anyway                   2   (TrustAgent, TrustGrant)
```

**98 is the figure, and 135 is not** — an earlier pass of this lane read 135 as "unreachable
from upstream's module path too", on a four-word sample. The script above is the population;
37 of the 135 *are* served where upstream names them, so the gap a consumer of upstream 10.2.1
actually meets is **98 words plus the 2 that raise**.

`c21263301` added `survey/adapter-surface-10.2.1.tsv` (10,588 lines) and touched
`survey/adapter_surface.py`, the 9.6.1 table, two docs and one test. It did **not** regenerate
`src/adcp/types/legacy_names.py`, `_adapter.py`, `_flat.py` or `__init__.py`. `7aaeb36a2`
regenerated `__init__.py`, `_adapter.py` and `_flat.py` but **not** `legacy_names.py` and
**not** `adapter-surface-10.2.1.tsv` — whose header still reads
`# joined at f2fb0e184062a024fe832bcdcb87c47d8d107a45`, two commits and one bundle
replacement ago.

So the change whose stated purpose is *"So that it is reachable from 9.x and from 10.x"*
leaves 98 of its own 231 `BOUND` words reachable at no path either upstream names.

**AND THE ANSWER TO "DID ANY OF THE 67 CONFLICTS SILENTLY RETARGET A WORD" IS NO.** Diffed by
TRANSITION over the `(module, name)` key, not by total
(`test-results/provenance/table-transitions.json`):

| interval | rows | shared | target moved | verdict moved |
|---|---|---|---|---|
| `877a93ef0` → `3cd73427c` | 9,789 → 9,756 | 9,755 | 368 | 322 |
| `3cd73427c` → `f2fb0e184` | 9,756 → 9,788 | 9,756 | 245 | 282 |
| `f2fb0e184` → `c21263301` (**the second key alone**) | 9,788 → 9,788 | 9,788 | **0** | **0** |
| `c21263301` → `7aaeb36a2` (**the bundle replacement**) | 9,788 → 9,832 | 9,788 | **0** | **0** |

The second key is purely additive over the primary table, exactly as claimed: no word's target
moved and no verdict moved. (`c21263301`'s own *"3 moved target"* is measured against an
earlier base than `f2fb0e184`, which is why it does not appear here.) The 322 verdict moves at
`3cd73427c` and the 282 back at `f2fb0e184` are the same rows going out and returning — the
3.3 emission landing, then the join being re-run against it, which is the intended order.

**And there are no dead targets** (`test-results/provenance/dead-targets.json`):

```
9.6.1    BOUND* rows 8,802   rows whose target does NOT resolve: 0
10.2.1   BOUND* rows 9,307   rows whose target does NOT resolve: 0
```

0 verdict moves across a bundle replacement that dropped 11 documents looks wrong and is not:
no row of the 9.6.1 table names any of the 11, because all eleven are 3.3-era documents that
upstream 9.6.1 never published a word for. The 42 words that left `__all__` left from **our**
emission, not from either compatibility table.

---

### D. The codemod map drifted from the alias layer it is generated beside

```
# 2,424 distinct `adcp.types…` targets in src/adcp/migrate/_generated_maps.py
# -> test-results/provenance/migrate-map-unresolved.json
targets    2,424
unresolved    88     (every one "no attribute")
```

`src/adcp/migrate/_generated_maps.py` was last written **2026-11-23** (`ad46d8d62`) and is not
touched anywhere on this branch, while the bundle moved 3.2 → 3.3, 11 documents left and
hundreds of names moved.

Its own header claims this cannot happen:

> **ONE GENERATOR, ONE TABLE, TWO OUTPUTS.** … Both are the same statement about the same
> rows — an old name and the class holding its subject now — so they are emitted together and
> **cannot drift**.

They drifted. Nothing in `tests/` or `tests_emit/` grades the map's targets (`grep -rln
"_generated_maps" tests/ tests_emit/` is empty), and nothing under `src/` imports the module
either, so the codemod maps are generated, uninvoked and now 3.6 % wrong.

---

### E. The structural hazard: the patched-bundle and compile caches are keyed on a PATH, are shared across all nine worktrees, and were wrong on this branch

This is not a new finding — `7aaeb36a2` reports it — but its disposition is *"The cached
directory was removed by hand; the row stays open"*, and it is live.

```
python -c "from pathlib import Path; from codegen import patch, store; \
  print(store.key(Path('schemas/cache/3.3'), (patch._patch_set_digest([Path(n) for n in patch.BUILD]),)))"
be622c6d1b2184fcb97da0def4bf0ec5e091844b6cda0643e3a530193feff387
/srv/ws/.adcp-cache/patched-bundle/be622c6d…   exists, 1,775 json files
schemas/cache/3.3                              1,770 json files   (1,775 = 1,770 + 5 patch additions)
```

`codegen/store.py:143` `key()` = `compiler_digest()` (every `.py` under `codegen/`) +
the published bundle's **path** + the member list. Its own docstring:

> Over the PATH and never over the bundle's CONTENT, which is the tempting repair and the
> expensive one: the set asked for is already in the key, and a digest over 836 MB of
> resolved JSON would be paid on every lookup to answer what the path answers **for free**.

`7aaeb36a2` touched **no file under `codegen/`** (`git show --stat 7aaeb36a2 -- codegen/` is
empty), so the compiler digest did not move, the path did not move, the patch digest did not
move — and 11 documents left the bundle under the same key. `CACHE_ROOT` is
`/srv/ws/.adcp-cache`, shared by every worktree, and it still holds `patched-bundle`
directories of **1,786** files dated 2026-12-07 and 2026-12-08 beside the live 1,775.

`tests_emit/compiled._compiled` sits one level down and keys on the patched directory's own
path, i.e. on `be622c6d…` — which was the same string for both bundles.

---

## 3. CLAIMS IN COMMIT BODIES ON THIS BRANCH THAT THE MEASUREMENT CONTRADICTS

Quoted verbatim, with the measurement that refutes each.

**C1 — `7aaeb36a2`:** *"harness 2,918 graded pairs, 2,897 pass, 21 not (the 21 are
**witness-construction gaps**)"*.
Four of the 21 are not witness gaps. They are
`fail:accepts:model_error` / `PydanticUserError: Model 'ControlSubmitted' needs field 'status'
to be of type \`Literal\`` — a model that cannot be built with any witness. §2.A.

**C2 — `3cd73427c`:** *"`compiler.the_bases_nothing_inherits` … runs in
`lower.objects.declare_object` — **the one funnel every class's base list passes through**"*.
`codegen/lower/envelope.py:216` `adopt()` appends a base to the bases of **finished**
`ClassDecl`s (`replace(declaration, bases=(*declaration.bases, taken))`), after that funnel,
with no antichain applied. 26 member classes. It costs nothing today —
`survey/redundant_bases` reports 0 pairs — but the sentence as written is false, and it is the
sentence a future reader will rely on.

**C3 — `3cd73427c`:** *"all 6 raising words are one cause,
`src/adcp/types/experimental_identity.py` failing on its `TrustJson` import"*.
The `TrustJson` cause closed at `7aaeb36a2` (`trust/v1/trust.json` now emits, 1,158/0) and
**five words still raise**, under a second cause in the same module —
`ImportError: cannot import name 'Account'`. "One cause" was the first of at least two, and
`7aaeb36a2` reports the new count without re-attributing it. §2.B.

**C4 — `3826ba34b`:** *"THE THREE NAMES, FROM THE DOCUMENTS' OWN WORDS: `/definitions/role/anyOf/1`
→ `RoleString`, `/definitions/scope/anyOf/2` → `ScopeString`, `/definitions/grant_source/anyOf/1`
→ `GrantSourceString`"*.
None of the three exists at HEAD (`grep -rn "RoleString\|ScopeString\|GrantSourceString"
src/adcp/types/` is empty). A sibling lane, `a9c852b1b`, titled those three nodes in the
document, so they are `AdCPAgentType`, `AdCPScope` and `AdCPGrantSource`. The patch is the
right move by CLAUDE.md's own rule (*"A MISSING TITLE IS PATCHED, NOT ARGUED ABOUT"*) — what
is wrong is that the union-index predicate's entire justification and its entire measured
blast radius were computed against a bundle another lane then changed, and nothing re-measured
it after the merge.

**C5 — `3826ba34b`:** *"THE SURFACE GATE, which is not a count: `adcp.__all__` 769 names / **43
raise** … BEFORE and AFTER, the same words either side. **Pre-existing at this base and
untouched**"*.
At HEAD, `adcp.__all__` is **769 names / 0 raise**. Blocking `http_message_signatures` and
`joserfc` at the import hook reproduces a non-zero count (**121**), so the 43 is an artifact of
an environment missing an optional dependency and not a property of the surface. A raise count
taken without the optional extras installed is not the gate CLAUDE.md asks for.

**C6 — `codegen/patch.py:379` `for_build`, quoted and relied on by `3cd73427c`:** *"so an edit
to the override table moves the directory, **there is nothing to invalidate by hand**, and the
compile store beneath keys on this directory's own path and **cannot be handed a compile of the
other bundle**."*
`7aaeb36a2`, two commits later, on the same function: *"`codegen/store.py:144` keys the
materialisation on the bundle's NAME and never its content, so replacing 1,781 files with 1,770
left the digest `be622c6d…` unmoved … **The cached directory was removed by hand**."* The two
sentences cannot both be true. Measured: the key at HEAD is still `be622c6d…`. §2.E.

**C7 — `src/adcp/migrate/_generated_maps.py` header:** *"they are emitted together and **cannot
drift**."* 88 of 2,424 targets no longer resolve. §2.D.

**C8 — `codegen/harness.py:2944` on the `admits` check:** *"**IT IS NOT AN EXEMPTION.** The
refusals are still counted, still carry their rows, and a cause NO declaration names still
fails the pair — so a declaration narrows what is reported and never what is measured."*
True of the counting and misleading about the obligation. `declared` is built at
`codegen/harness.py:8670` as
`{cause for one in (*pair.declared, *narrowed_in_subtree(pair.model)) if one.kind == NARROWED
for cause in _NARROWED_CAUSES.get(one.keyword, ())}` and compared through `_cause_code`, which
**strips the location**. So **one** `format` narrowing anywhere in a pair's reachable subtree
admits `url_parsing`, `url_scheme` *and* `url_syntax_violation` at **every** field of that
pair. Measured: of the 1,047 pairs that record a URL-cause narrowing, **939 carry no
declaration at their own node at all** (`widening=absent:no_declarations`) and pass on a
declaration reached through the subtree walk. What the column asserts is "this pair's subtree
contains at least one format narrowing", not "this node declared the narrowing it made".

**C9 — `3cd73427c`:** *"`compliance/comply-test-controller-request.json` states `{"type":
"object", "required": ["type", "value"]}` at
`/properties/params/properties/property_delivery/items/properties/identifier`"*.
The published file does hold that node, but over `patch.for_build(schemas/cache/3.3)` — the
bundle the compiler actually reads — the only `required`-with-no-`properties` node in that
document is `#/allOf/10/then/properties/params/oneOf/1/properties/result`
(`test-results/provenance/required-only.json`). The published file's index is
`allOf/11`, not `allOf/10`, so the patched document is not the one the pointer was read from.
The claim about the *repair* stands; the pointer cited as its evidence does not resolve in the
bundle the repair runs over.

---

## 4. NOTES ON THE CLEAN VERDICTS, SO THEY ARE NOT RE-LITIGATED

### 4.1 The antichain, proved rather than argued

```
python -c "
from adcp.types._schemas.core.postal_area import CountrySystemValues
from adcp.types._base import AdCPBaseModel
class After(CountrySystemValues): pass
class Before(CountrySystemValues, AdCPBaseModel): pass
print([c.__name__ for c in After.__mro__] == [c.__name__ for c in Before.__mro__])"
True
```

`core/postal-area.json#/anyOf/0` is the one drop site where both forms are legal (the other
12 were `TypeError: Cannot create a consistent MRO`). The MRO, the field set and every
annotation are identical. The claim "only the order of unrelated branches can shift" is
weaker than the truth: C3 linearisation of a base list from which a subsumed base is removed
is the same sequence, so **no field resolution can move**.

```
python -m survey redundant_bases --report      # test-results/redundant-bases/bases.json
modules walked 1194   unimportable 0   classes 3481   redundant base pairs 0
```

### 4.2 The URL carrier

```
python -m survey approximation_reasons         # test-results/approximation-reasons/
1,206 distinct SITES;  format 248 + maxLength 227 + minLength 231 = 706 NARROWED sites
awk over src/adcp/types/verdicts.tsv:
  pairs with a URL-cause narrowing note  1,047   (pass 1,047)
     widening=absent:no_declarations     939
     widening=pass                       108
```

The narrowing **is** declared, 706 sites, and CLAUDE.md records the decision as the owner's
own intent, so this is not a reading-1 violation to file. The defect, if any, is the precision
of the declaration's reach — C8 above — and that is a harness question, not an emission one.

### 4.3 `3cd73427c`'s figures were taken against the wrong pin and in another worktree

`f224fd258`'s own body: *"`3cd73427c` emitted bundle 3.3 and left every gate naming 3.2"*, and
*"`./verify` HAD NO BEFORE FIGURE … a wrong pin does not shift its counts — it stops the
command"*. And `3cd73427c`'s committed `verdicts.tsv` carries four `absent:unimportable` rows
whose traceback reads
`ImportError: cannot import name 'ParamsAllowedTasksItem' from 'adcp.types.constraints'
(/srv/ws/adcp-v10-merge/src/adcp/types/constraints.py)` — a **different worktree's** file.
That is MEMORY.md's `venv-editable-pth-names-one-sibling-worktree` firing inside a committed
artifact. So `3cd73427c`'s `harness 2,896 of 2,915` should not be quoted as a measurement of
that tree.

### 4.4 `patch.rebased` is safe here and not safe by construction

```
# test-results/provenance/rebased.json
patches/9302/.../get-products-response.json      13 scalars changed, 0 outside a $ref
patches/9302/.../asset-union.json                25 scalars changed, 0 outside a $ref
patches/9267/.../get-reporting-status-response.json  26 scalars changed, 0 outside a $ref
patches/9354/.../app-item.json                    3 scalars changed, 0 outside a $ref
```

67 total, matching the claim. But `rebased` is `text.replace(prefix, target)` over the whole
file's bytes (`codegen/patch.py:1809`). The safety is a property of these four documents'
contents, not of the function: a carried document mentioning the publication base inside a
`description`, an `examples` entry, a `const` or a `pattern` would have it rewritten, and that
*would* move the accepted set. Nothing gates it. One assertion — "every replacement landed at
a `$ref`" — would.

### 4.5 The renamed constraint symbols have no consumer

```
adcp.types.constraints.OpenProfiles  False   OpenProfilesKey  True
adcp.types.constraints.UniversalMacro False  StrUniversalMacro True
adcp.types.constraints.AcceptancePolicyProfileRegionAliases False  …Key True
adcp.types.constraints.ContextMatchResponseRouterPublisherSignalsByProvider False  …Key True
```

No row in `survey/adapter-surface-9.6.1.tsv` or `-10.2.1.tsv` has `name` equal to any of the
five old spellings, and no file outside the regenerated tree imports one.
`adcp.types.OpenProfiles` and `adcp.types.UniversalMacro` still resolve — to the mapping alias
and the root union respectively, which are different subjects from the key constraints that
were renamed.

### 4.6 The union-index predicate's one live effect

`Require` (`src/adcp/types/_schemas/core/targeting_overlay_requirements.py:73`) is in
`adcp.types.__all__` and resolves; `TimeGranularityTimezoneModes` is gone from `__all__` and
raises `AttributeError`. Neither word appears in either adapter table, so no upstream
spelling depends on the move and CLAUDE.md's four-shape mapping question has no claimant. What
is left is a very generic public word (`Require`) minted in place of a specific one, with no
row recording the move.

### 4.7 The committed tree is current, so the artifacts above describe HEAD

```
python -m pytest tests_emit/test_emit.py -k committed_tree -q
1 passed
```

(7.9 s, answered from `/srv/ws/.adcp-cache/emit-cache`; the key includes a digest of every
`.py` under `codegen/` and the document population, both of which moved at `7aaeb36a2`, so the
pass is not a stale entry. It does **not** include the bundle's content — §2.E.)

### 4.8 The committed grade reproduces exactly, and its provenance stamp is one commit stale

An independent `./verify` was run at HEAD in this worktree (1,098.9 s, 0.3766 s per pair) and
its `verdicts.tsv` is **byte-identical** to the one committed at `7aaeb36a2`:

```
# verdicts over 2918 graded pairs: 2897 pass, 21 not pass
# accepts 2897/21/0  refuses 2897/0/17  dump 2897/0/21  widening 230/3/2685
# undeclared 2757/4/157  admits 2898/4/16   (pass/fail/absent)
```

Copies: `test-results/provenance/verdicts-rerun-at-7aaeb36a2.tsv` and
`verify-rerun-at-7aaeb36a2.json`. (`./verify` writes into `src/adcp/types/`, which is outside
this lane's write scope; both files were restored with `git checkout --` and the working tree
is clean apart from this document.)

So every figure read off `src/adcp/types/verdicts.tsv` above describes HEAD. But the committed
`src/adcp/types/verify.json` records

```
"provenance": {"head": "c21263301+dirty", "tree": "src/adcp/types/_schemas"}
```

— the grade `7aaeb36a2` ships was taken at the **previous commit with uncommitted changes in
the tree**, and the stamp was never refreshed. It happens to be right, which is the only
reason this is a note and not a finding; a grade whose own provenance says `+dirty` is not a
grade of the commit that carries it.

### 4.9 The 42 words that left `__all__`

```
# test-results/provenance/all-delta/*.all  (the literal __all__ at six commits)
4bd6ae697 4,616 -> 877a93ef0 4,668 -> 3cd73427c 4,926 -> f2fb0e184 5,004
          -> c21263301 5,004 -> 7aaeb36a2 4,979      (42 lost, 17 gained)
```

Lost: `Always AudienceEvidenceTarget BidPrice Catalogs CreativeAssignments DataProviderSignal
DefinitionPin DefinitionPinDataProviderSignalReference
DefinitionPinPublisherFormatOptionReference DefinitionPinPublisherPlacementReference
DefinitionPinReferenceKind FormatIds FormatOption FormatOptionKind GetAccountRequestsRequest
GetAccountRequestsResponse Impressions ItemPlacementSelection PackageRequestAgencyEstimateNumber
PackageRequestAudienceEvidencePins PackageRequestBudget PackageRequestDailyBudgetCap
PackageRequestEndTime PackageRequestFormatOptionRefs PackageRequestMinSpendTarget
PackageRequestOptimizationGoals PackageRequestPerformanceStandards PackageRequestPricingOptionId
PackageRequestStartTime Params Paused PlacementRef PriceAdjustments PriceAdjustmentsItem
PriceAdjustmentsMismatchDetails PublisherCollection PublisherFormatOption PublisherPlacement
PublisherPlacementReference ReferenceDefinitionChangedDetails RightsScope
RightsScopeExclusivity`

Gained: `Implementation ImplementationComponent LaterProposals MacroDeclaration1…10
OpenOpportunities ProtocolTaskStatus Result4 Sdk`.

Of the 42, the only live references anywhere outside the regenerated tree are `Impressions`
and `Params` in `src/adcp/migrate/_generated_maps.py` — i.e. §2.D and nothing else. The drop
itself is correct: the subjects left the protocol with the 11 phantom documents, which is
CLAUDE.md's fourth shape (*CLOSED, WITH THE DOCUMENT NAMED*), and the documents are named in
`7aaeb36a2`'s diff. **No row records it.**

---

## 5. WHERE EACH FINDING IS TRACKED

| finding | bead |
|---|---|
| §2.A the 21 lost `status` pins | `adcp-client-python-km5a` — **re-titled** (its headline said "10 reds, 5 response families"; the population is 21 classes over 21 documents and 2 of them break their union parent) and noted with the exact site |
| §2.B the 5 raising words and the unimportable publisher | `adcp-client-python-rq1e` (new, P0) |
| §2.C the second key reaching the table and not the surface | `adcp-client-python-34kl` (new, P1) |
| §2.D the 88 unresolved codemod-map targets | `adcp-client-python-7of5` (new, P2) |
| §2.E the content-blind cache keys | `adcp-client-python-ug82` — already open, noted with the HEAD measurement and with the `for_build` docstring that contradicts it |
| the `word-unique` retarget of `adcp.types.registry.Agent` | `adcp-client-python-0nzx` — already open, not re-measured by this lane |

---

## 6. THE REPAIRS, WITH FILE AND LINE — NOT APPLIED

| what | where |
|---|---|
| `inherited` is last-writer-wins while Python is first-base-wins; apply `_note_mro`'s reading to the DECLARATION map and not only to requiredness | `codegen/lower/composition.py:1429` (seed) and `:1757` (overwrite); the silent arm is `codegen/lower/inherited.py:929` |
| no check asserts that a branch's discriminator is pinned to its branch's value; the 2 `PydanticUserError` cases prove a pair can read `verdict=pass` on all six columns while the parent cannot validate anything | `codegen/harness.py` (a seventh check), or a clause in `tests_emit/` over `test-results/provenance/pins.json`'s population |
| `facade.published()` reads an unimportable publisher's `__all__` by `ast` while `facade.owners()` skips it, so a word enters `__all__` routed nowhere | `codegen/facade.py:447` `published()`; the skip is in `facade.owners()`; the missing gate is the one CLAUDE.md names — assert 0 raising words over `adcp.__all__` and `adcp.types.__all__`, with the optional extras installed |
| `adcp.types.experimental_identity` imports a name no document states | `src/adcp/types/experimental_identity.py:47` — by CLAUDE.md's rule the kept machinery changes, not the types |
| the compatibility union reaches the table and not the alias layer | regenerate `src/adcp/types/legacy_names.py` from BOTH tables (`python -m survey emit_legacy_names`), and re-join `survey/adapter-surface-10.2.1.tsv`, whose header is pinned at `f2fb0e184` |
| the codemod map is not regenerated with the alias layer it claims it cannot drift from | `survey/adapter_surface.py:3797` (`CODEMOD`); and a gate asserting every target resolves |
| the patched-bundle and compile store keys do not include the published bundle's content | `codegen/store.py:143` `key()`; `codegen/patch.py:452` (`for_build`'s `store.key(...)` call); a cheap content key is the published bundle's own `*.provenance.json` digest, which `7aaeb36a2` recomputed and which is already a function of the directory |
| `patch.rebased` is a blind `text.replace` with no assertion that every replacement landed at a `$ref` | `codegen/patch.py:1803-1810` |
| `TimeGranularityTimezoneModes` → `Require` is a public move with no row | `survey/adapter-surface-*.tsv`, or the naming override table |

---

## 7. IF EXACTLY ONE CHANGE COULD BE REVERTED

**`3826ba34b`, the union-branch index predicate.**

Not because it is the biggest cost — it is the smallest — but because it is the only change on
the list whose **entire surviving effect at HEAD is a cost**. The two refusals it was written
to clear (`trust/v1/trust.json` at `/definitions/role`, and
`trust/v1/trust-acknowledgements.json` chained behind it) are cleared *independently* by
`a9c852b1b`, which titles the three untitled branches in the document — the move CLAUDE.md
prescribes for exactly this shape. With that patch in place the collision the predicate exists
to break has no node to occur at, which is why the three names the commit reports
(`RoleString`, `ScopeString`, `GrantSourceString`) do not appear anywhere in the tree. What is
left of the change is one public rename, `TimeGranularityTimezoneModes` → the generic word
`Require`, with no row in either compatibility table and no mapping note.

**The test that would settle it, and which this lane did not run:** emit
`patch.for_build(schemas/cache/3.3)` with `3826ba34b` reverted and `a9c852b1b` kept, and check
that the emission is still 1,158/0 and that `Require` reverts to
`TimeGranularityTimezoneModes`. A whole-bundle emission is ~10 min and must pass `--package`
or ~700 verdict rows come back `absent:unimportable`.

Everything else on the list is either correct (1, 3, 4, 5, 7), the owner's stated decision
(2), the branch's whole purpose (9), or a repair that is incomplete rather than wrong (8, 10a)
— and the worst thing on the branch, the 21 lost `status` pins, is not a revert at all. It is
two lines in `codegen/lower/composition.py` and it was never anybody's change: the bundle
changed under a rule that had already been corrected once, for requiredness, and not for the
declaration beside it.
