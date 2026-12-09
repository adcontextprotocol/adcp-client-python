# The SDK suite's 367 reds, every one attributed

`make test-fast` on `claude/t2-sdk` at **`7aaeb36a2`** (bundle AdCP 3.3.0, upstream adcp
10.2.1 merged):

```
20,726 passed | 352 failed | 14 collect-errors | 1 error | 3,330 skipped | 1 xfailed
                                                      = 367 red report entries
```

The reference point, **ours immediately before the v10 merge**, at **`a177b7bcc`** (bundle
3.2), same suite, same box, same command:

```
16,523 passed | 2 failed | 0 collect-errors | 0 errors | 2,824 skipped | 1 xfailed
                                                      =   2 red report entries
```

> **A NOTE ON THE POPULATION, because two figures are in circulation.** The brief for this
> triage quoted **350 failed / 14 errors = 364**. The run recorded here is a fresh
> `make test-fast` at the same commit and reads **352 failed / 14 collect-errors / 1 error
> = 367**. Nothing in the tree changed between them; the three extra are (a) one
> `OSError: No space left on device` inside an sdist build — `df` reported `/` at 99 % while
> two suites ran — and (b) two reds under `--dist loadfile` that land in a different worker's
> chunk. **The table below adds to 367, which is this run's own number, and
> `survey/sdk_triage.py` exits non-zero if it ever stops adding up.** Every figure in this
> document names the commit it came from.

### How to reproduce every figure here

```bash
cd /srv/ws/adcp-t2-sdk && eval "$(scripts/worktree_env.sh --export)"
make test-fast                                        # -> test-results/sdk/report.json
python -m survey sdk_suite_causes \
    --baseline /srv/ws/adcp-t2-baseline/test-results/sdk/report.json   # the signatures
python -m survey sdk_triage \
    --baseline /srv/ws/adcp-t2-baseline/test-results/sdk/report.json   # the causes
```

| artifact | what it holds |
|---|---|
| `test-results/sdk/report.json` | the run at `7aaeb36a2` |
| `test-results/sdk/make-test-fast.log` | its console, including the summary line quoted above |
| `/srv/ws/adcp-t2-baseline/test-results/sdk/report.json` | the run at `a177b7bcc` (worktree created for this triage, `PYTEST_WORKERS=10`, plus `http-message-signatures` and `joserfc` which the shared env lacks) |
| `test-results/sdk-suite-causes/{causes,failures}.tsv` | 160 mechanical signatures over the 367 |
| `test-results/sdk-triage/{causes,reds}.tsv`, `summary.json`, `run.log` | the cause table, and one row per red with its cause, kind, baseline verdict and test-file provenance |
| `test-results/t2-probe/{bind_capabilities_words.py,without-probe.log,with-probe.log}` | the counterfactual that proves cause 2 |

---

## 1. The one number that stops the wrong reading

**"We broke 350 tests" is false.** Of the 367 reds, **230 sit in a test file whose copy at
`7aaeb36a2` is BYTE-IDENTICAL to upstream 10.2.1's own** (`git rev-parse HEAD:<file>` ==
`git rev-parse e4af7b081:<file>`), and **201 of the 367 nodeids did not exist at
`a177b7bcc` at all**. They are upstream's tests, arriving with the merge, graded against a
tree they were not written for.

| the test file at `7aaeb36a2` is | reds |
|---|---|
| byte-identical to upstream 10.2.1's (`e4af7b081`) | **230** |
| byte-identical to ours pre-merge (`a177b7bcc`) | **36** |
| neither — the merge edited it | **101** |
| | **367** |

| the nodeid at `a177b7bcc` | reds |
|---|---|
| ran and passed (`green`) — a real regression | **164** |
| ran and failed (`red`) — never green | **2** |
| was never collected (`absent`) — cannot be a regression | **201** |
| | **367** |

Both splits are per-red columns of `test-results/sdk-triage/reds.tsv`. Provenance is NOT a
verdict on its own — an upstream test can be red because our emission is wrong — which is
why every row below carries its own proof.

---

## 2. The cause table

`kind 1` = the 3.3 bundle moved a subject · `kind 2` = the v10 merge brought upstream's
source or its tests · `kind 3` = never green · `kind 4` = a real defect this emission or
these thirteen lanes introduced · `kind 0` = the box, not the tree.

| # | cause | reds | tests | subjects | kind | green / absent | points at |
|---|---|---|---|---|---|---|---|
| 1 | 3.3 folds `core/protocol-envelope.json` into **58 more documents**, so `status` is required where 3.2 required nothing | **100** | 64 | 22 signatures over 22 files | **1** | 38 / 62 | `schemas/cache/3.3/core/protocol-envelope.json` (`required: ["status"]`) |
| 2 | upstream's kept machinery imports `Sdk` / `Account` / `Component` from the domains mirror, and the mirror **IS** the emitted module | **61** | 47 | 3 words | **2** | 33 / 28 | `src/adcp/server/implementation.py:79,199`; `src/adcp/capabilities.py:20,207`; `src/adcp/types/experimental_identity.py` |
| 3 | 3.3's reporting-subscription / delivery-offering / principal documents moved | **23** | 19 | ~8 nodes in 3 documents | **1** | 0 / 23 | `schemas/cache/3.3/core/reporting-delivery-offering.json`, `core/reporting-subscription.json` |
| 4 | 3.3's `core/reporting-webhook.json` ADDS `operation_id`; the tests assert 3.2's "no node states it" | **21** | 8 | 1 document, 15 assertions | **1** | 21 / 0 | `schemas/cache/3.3/core/reporting-webhook.json`; `tests/test_reporting_webhook_operation_id.py` |
| 5 | the merge's `src/adcp/core.py` **lost three members** of upstream v10's `TaskResult` | **20** | 10 | 3 members | **4** | 8 / 12 | `src/adcp/core.py:266` |
| 6 | `AdCPBaseModel`'s extra policy: ours is `ignore`, upstream v10's is `allow` | **17** | 10 | 1 | **2** | 10 / 7 | `src/adcp/types/base.py:109,132` |
| 7 | a derived artefact or surface gate the re-emission invalidated, nothing re-recorded | **12** | 9 | 12 signatures over 7 gates | **4** | 9 / 3 | CLAUDE.md's instrument map, `survey/union-census-3.2.tsv`, the public-API snapshot, `adcp.types.__all__` vs its `TYPE_CHECKING` block |
| 8 | the envelope's `status` reaches a branch that **pins** it, and the pinned `Literal` loses to the base's `TaskStatus` | **10** | 5 | 2 response families | **4** | 4 / 6 | `src/adcp/types/_schemas/media_buy/control_media_buy_response.py`; `codegen/compiler.py`'s `the_bases_nothing_inherits` |
| 9 | upstream v10's account projection reads `Account.destination_billing_entity`, which the document admits at no value | **9** | 9 | 1 field | **2** | 7 / 2 | `src/adcp/decisioning/account_projection.py:110,448` |
| 10 | upstream's 3.3 reporting-subscription suite arrived with the merge — kind settled, per-red document unread | **9** | 9 | 9 signatures | **2** | 0 / 9 | 9 upstream-verbatim files, all of `core/reporting-subscription.json` |
| 11 | 3.3 declares `operation_id`, and **our** source still reads it off `model_extra` | **8** | 7 | 1 | **4** | 2 / 6 | `src/adcp/webhooks.py:520` |
| 12 | the 3.3 re-emission **moved an emitted name** and no alias row followed | **7** | 7 | 6 words | **4** | 7 / 0 | `survey/adapter-surface-10.2.1.tsv`, `src/adcp/types/legacy_names.py` |
| 13 | upstream v10 machinery our tree replaced, imported at module scope by its own tests | **7** | 7 | 5 words | **2** | 0 / 7 | `scripts/post_generate_fixes.py`, `adcp.types.base.{OmitUnsetDefault,null_admitting_fields,is_omit_unset_default}`, `adcp.types.aliases.macro_declaration_model` |
| 14 | upstream v10's served-version negotiation sends `get_principal` / `request_account` where our client sends `get_adcp_capabilities` twice | **7** | 6 | 1 | **2** | 0 / 7 | `tests/test_negotiate_from_served_version.py`; `src/adcp/client.py` negotiation |
| 15 | upstream's async task-type dispatch tests read a **bare union**; ours is a parent whose branches are subclasses | **6** | 6 | 1 | **2** | 0 / 6 | `tests/test_async_result_dispatch.py` |
| 16 | upstream's tests are keyed on upstream's **generator-numbered** class names | **5** | 5 | 5 spellings | **2** | 0 / 5 | `CreateMediaBuyResponse1`, `PostalArea1`, `ListProductsResponse1`, `CreateMediaBuySuccess`, `GetProductsAsyncWorking` |
| 17 | upstream v10 makes the **wire name** the default of `model_dump` (#1615); our `AdCPBaseModel` does not | **5** | 4 | 1 | **2** | 0 / 5 | `src/adcp/types/base.py`; `tests/test_dump_wire_names.py` |
| 18 | **a public word changed MEANING**: `adcp.AgentDeployment` now names `DeploymentPlatform` | **4** | 4 | 1 word | **4** | 4 / 0 | `src/adcp/types/aliases.py:167` |
| 19 | never green | **2** | 2 | 2 | **3** | 0 / 0 | `tests/test_decisioning_capabilities_submodule.py`, `tests/test_error_narrowing.py` |
| 20 | upstream's test needs the `adcp-reporting-storage` extra, which this environment does not install | **2** | 2 | 1 | **2** | 0 / 2 | `tests/test_reporting_storage_facade.py` |
| 21 | the box ran out of disk during an sdist build | **1** | 1 | 1 | **0** | 1 / 0 | `tests/test_notification_outbox_artifacts.py`; `df` reported `/` at 99 % |
| — | **UNCLASSIFIED** | **31** | 30 | 28 signatures over 24 files | — | 20 / 11 | §4 |
| | **total** | **367** | | | | **164 / 201** | |

### By kind

| kind | reds | share |
|---|---|---|
| 1 — the 3.3 bundle moved a subject | **144** | 39 % |
| 2 — the v10 merge brought upstream's source or tests | **128** | 35 % |
| 3 — never green | **2** | 0.5 % |
| 4 — **ours**: a defect this emission or these lanes introduced | **61** | 17 % |
| 0 — the box | **1** | 0.3 % |
| — unclassified | **31** | 8 % |
| | **367** | |

---

## 3. The proofs, cause by cause

A cause earns its reds by a **probe**, a **run at another commit**, or a **witness replayed
at both commits** — never by co-occurring with them.

### Cause 1 (100 reds, kind 1) — 3.3 folds the protocol envelope into 58 more documents

**The measurement.** Documents under `schemas/cache/<v>/` (excluding `bundled/`, `mcp/`,
`a2a/`, `registries/`) that mention `core/protocol-envelope.json`: **80 in 3.2, 138 in 3.3 —
58 gained it, 0 lost it.** `core/protocol-envelope.json` states `required: ["status"]` in
both bundles. Among the 58: every `core/async-response-refs/**` arm,
`media-buy/{get-products,create-media-buy,update-media-buy,build-creative,sync-catalogs}-async-response-{working,submitted,input-required}.json`,
`media-buy/{list-products,list-proposals,refine-proposals,request-proposals,control-media-buy,media-buy-commitment,list-collections}-response.json`,
`governance/{check-governance,report-plan-adjustment,report-plan-outcome}-response.json`,
`account/request-account-response.json`, `core/compact-task-{working,input-required}.json`.

**The witness, replayed at both commits.**
`media-buy/get-products-async-response-working.json` states **no `required` and no `allOf`**
in 3.2, and `allOf: [$ref core/protocol-envelope.json, $ref core/task-working.json]` in 3.3:

```python
AdCPAsyncResponseData.model_validate({"errors": [{"code": "NOT_FOUND", "message": "..."}]})
# a177b7bcc  -> ADMITS, as GetProductsAsyncWorking
# 7aaeb36a2  -> REFUSES: "...no branch's document admits this payload; the branch that
#               matched is core/async-response-data.json#/anyOf/0, which the document
#               refuses: 'status' is a required property"
AdCPAsyncResponseData.model_validate({"products": [], "status": "completed"})
# a177b7bcc  -> ADMITS      7aaeb36a2 -> REFUSES ('working' was expected)
```

So the 42-arm `anyOf` of `core/async-response-data.json` is unchanged (same 42 titles in
both bundles) and its ARMS narrowed. The reds reach the report under 22 different
signatures — `ValidationError <X>.status: missing`, `ValidationError <X>: oneOf/anyOf`,
`ValidationError: 'status' is a required property`, `KeyError: 'status'`,
`AdcpError[INVALID_REQUEST]: ... Field required (field: 'status')` — and **9 of them do not
name it in their own `longrepr` at all**: the signing-conformance harness catches the
refusal and re-reports it as `payload_invalid`, `WebhookOutcome does not carry an owned
delivery claim` or a bare `assert False`. They are reachable only through the captured log,
which `survey.sdk_suite_causes --mentions` prints as its `SWALLOWED` column. **This
supersedes the earlier triage's row 18**, which read those 4 `webhook_receiver.py` reds as a
merge-resolution loss at `src/adcp/webhook_receiver.py:825`; the `_owned_claim` raise is
downstream of the arm refusal, not its cause.

**One negative control inside the same cause.** 36 of the 100 are
`tests/test_account_id_references.py` (upstream-verbatim, absent at baseline) reading
`ValidationError GetAdCPCapabilitiesResponse.status: missing`. That one is **not** a
narrowing: `GetAdCPCapabilitiesResponse` already required `status` at `a177b7bcc`, and
refuses the test's exact payload there too. The document that requires it
(`core/protocol-envelope.json` via the response's `allOf`) is the same in both bundles. The
test is simply new.

### Cause 2 (61 reds, kind 2) — the three capabilities words — PROVED BY PROBE

`src/adcp/server/implementation.py:199` does
`from adcp.types.domains.protocol.get_adcp_capabilities_response import Sdk`. That path is
the compatibility mirror and the mirror **is** the private module object bound under a
second name (`src/adcp/types/domains/__init__.py`), so the only words it can serve are the
words the emission declares — `SdksItem`, `ComponentsItem`,
`GetAdCPCapabilitiesResponseAccount`. All three upstream spellings are `BOUND` in
`survey/adapter-surface-10.2.1.tsv` and reachable at `adcp.types.capabilities`; none is
reachable at the path upstream types. Because the imports are at module scope, one failure
takes the whole file.

**The probe.** `test-results/t2-probe/bind_capabilities_words.py` binds exactly those three
words onto `adcp.types._schemas.protocol.get_adcp_capabilities_response` and touches
nothing else; it is loaded with `-p` and no source file is modified. Over the 22 files that
carry these reds:

```
without the probe   58 failed +  4 collect-errors   (test-results/t2-probe/without-probe.log)
with    the probe   13 failed +  0 collect-errors   (test-results/t2-probe/with-probe.log)
```

**So the three words own 49 of those 62 reds.** The 13 survivors are the surface gates of
cause 7 (`test_lazy_types`, `test_one_name_one_path`, `test_public_words_resolve`,
`test_the_facade_is_annotatable`, `test_scalar_roots`, `test_freezegun_models`) plus
`test_experimental_identity`'s own three — which is how the two causes are told apart rather
than guessed at. The six reds reading
`module 'adcp.types' has no attribute 'AccountCapabilities'` belong here: the word is
declared at `src/adcp/types/experimental_identity.py:104` and advertised in
`adcp.types.__all__` (`src/adcp/types/__init__.py:217`), and that module cannot import
because of the `Account` word — so a live `__all__` names a word that raises, which is the
exact hazard CLAUDE.md records as the gate the `BOUND` count cannot see.

### Cause 5 (20 reds, kind 4) — the merge dropped three members of `TaskResult`

`diff <(git show e4af7b081:src/adcp/types/core.py) src/adcp/core.py` is **57 lines, and
every one is a deletion from upstream's side**:

```
dispatched: Literal[False] | None = None          # the field
@property expected_confirmation_at                 # AdCP 3.3's seller estimate
@property mutation_outcome                         # AdCP 3.3's not_applied/unknown/applied
from datetime import datetime                      # which the first property needs
```

Upstream v10 has no `src/adcp/core.py`; it keeps these at `src/adcp/types/core.py`, and our
tree restores upstream's hand-written types at `adcp.core` (see
`src/adcp/types/core.py`'s own docstring). The merge resolved that file to OUR copy, which
never had the three members — `src/adcp/core.py`'s `TaskResult` is byte-for-byte the same at
`a177b7bcc` and `7aaeb36a2`. 12 reds read
`'TaskResult[Any]' object has no attribute 'dispatched'`, 5 the other two members, and one
is a bare `assert False` because `TaskResult(..., dispatched=False)` silently drops the
kwarg under `extra="ignore"` and `is_pre_dispatch_error` then reads `None`.

**One-line repair:** add `dispatched: Literal[False] | None = None` after
`src/adcp/core.py:266` (`replayed`), and restore the two properties from
`e4af7b081:src/adcp/types/core.py:283-318`.

### Cause 6 (17 reds, kind 2) — `extra: ignore` against `extra: allow`

`src/adcp/types/base.py` is **byte-identical** `a177b7bcc..7aaeb36a2`
(`git diff --stat` is empty), and declares
`_resolve_extra_policy() -> Literal["ignore", "forbid"]` at line 109. Upstream v10 at
`e4af7b081:src/adcp/types/base.py` declares `Literal["allow", "forbid"]` (upstream #1614).
`tests/test_strict_validation_env.py` at `7aaeb36a2` is byte-identical to upstream's
(`9256bee`) and different from ours pre-merge (`f8898b4`). **So the test moved and the
policy did not** — which confirms the earlier triage's reading that this is not the
base-list change. The 17 span `test_strict_validation_env.py` (10),
`test_open_objects.py` (4) and `test_extra_policy.py` (3).

### Cause 11 (8 reds, kind 4) — `operation_id` read off `model_extra` under a 3.3 document

`src/adcp/webhooks.py:520`, with its own comment:

```python
# ``core/reporting-webhook.json`` states five properties -- url, token,
# authentication, reporting_frequency, requested_metrics -- and
# ``additionalProperties: true``.  ``operation_id`` is none of the five, so it
# reaches the class as an EXTRA and lives in ``model_extra``; ...
operation_id = (webhook.model_extra or {}).get("operation_id")
if not operation_id:
    ...
    raise ReportingWebhookOperationIdMissingError(media_buy_ids=media_buy_ids)
```

3.3 **declares** `operation_id` (`x-added-in: 3.3.0`), the emitted `ReportingWebhook` carries
it as a field, so `model_extra` never holds it and the function refuses **every registration
that carries the value**. The line is ours: it is at `a177b7bcc:src/adcp/webhooks.py:401`
and absent from upstream v10. **One-line repair:** read
`getattr(webhook, "operation_id", None) or (webhook.model_extra or {}).get("operation_id")`.

### Cause 12 (7 reds, kind 4) — an emitted name moved and no alias row followed

**The witness, replayed at both commits.** The class at
`SchemaRef(document='media-buy/create-media-buy-response.json', pointer='#/oneOf/2')`:

```
a177b7bcc  CreateMediaBuyResponseSubmitted
7aaeb36a2  CreateMediaBuyResponseAsync
```

and the arm's `title` is `CreateMediaBuySubmitted` in **both** bundles (3.3 only re-shaped
the arm's body from inline properties to `allOf: [$ref core/task-submitted.json]`). Four
public words that resolved at `a177b7bcc` raise now:
`adcp.types.media_buy.CreateMediaBuyResponseSubmitted`,
`adcp.types.media_buy.BuildCreativeResponseSubmitted`,
`adcp.types._schemas.media_buy.refine_proposals_response.Completed` (now `Finalized`) and
`adcp.types.Setup`. CLAUDE.md: *"A NAME THAT EXISTED BEFORE IS A MAPPING QUESTION, NEVER A
RENAME QUESTION."* **The repair is the two-hop join re-run against the names this emission
spells, not a rename** — `survey/adapter-surface-10.2.1.tsv` and
`src/adcp/types/legacy_names.py`, per `docs/adapter-surface-pipeline.md`.

### Cause 18 (4 reds, kind 4) — THE MOST SERIOUS ITEM

`src/adcp/types/aliases.py:167`:

```python
from adcp.types.core import DeploymentPlatform as AgentDeployment
```

**The witness, replayed at both commits:**

```python
from adcp import AgentDeployment, PlatformDeployment
# a177b7bcc  AgentDeployment -> DeploymentAgent     PlatformDeployment -> DeploymentPlatform
# 7aaeb36a2  AgentDeployment -> DeploymentPlatform  PlatformDeployment -> DeploymentPlatform
#            ... the SAME object twice
```

`core/deployment.json`'s two arms and both emitted classes
(`DeploymentPlatform` at `#/oneOf/0`, `DeploymentAgent` at `#/oneOf/1`) are **unchanged**
between 3.2 and 3.3 and present at both commits. Only the alias row moved. This is a
public word that stayed importable and changed meaning — the outcome CLAUDE.md names as the
worst available — and the gate that exists to catch it
(`tests/test_two_words_two_subjects.py`) is itself red on cause 2, so it could not.
**One-line repair:** `from adcp.types.core import DeploymentAgent as AgentDeployment` at
`src/adcp/types/aliases.py:167`.

### Cause 19 (2 reds, kind 3) — never green, VERIFIED BY RUNNING IT THERE

Not inferred. The run at `a177b7bcc`
(`/srv/ws/adcp-t2-baseline/test-results/sdk/make-test-fast.log`) reports
`2 failed, 16523 passed, 2824 skipped, 1 xfailed` and the two failures are exactly:

```
tests/test_decisioning_capabilities_submodule.py::test_wire_spec_names_resolve_in_submodule
tests/test_error_narrowing.py::test_e2e_creative_manifest_missing_width_height_surfaces_actionable_errors
```

Both are red at `7aaeb36a2` too, and `survey.sdk_triage` grades them `baseline_red` from the
report rather than from a reading. The cause-3 rule is **first** in `RULES` so that a
never-green red can never be attributed to a change.

### The remaining rows, in one line each

* **Cause 3** — `ReportingDeliveryOffering.method` / `.method.provider` / `: enum`,
  `SyncPrincipalRequest.configuration.reporting_subscriptions.0.scope: min/maxProperties`,
  `.destination: required`, `ReportingSubscriptionState.prior_versions: dependencies`,
  `AgentReportingDestinationState.setup: required`. 23 of 23 are `absent` at baseline and
  20 sit in upstream-verbatim files; `core/reporting-subscription.json` is 3.3-only.
* **Cause 4** — 21 reds in one file, all `green` at baseline, all quoting 3.2's reading in
  their own comments (*"the key is an EXTRA on the registration — no node of these documents
  states it"*) and one asserting
  `"operation_id" not in ReportingWebhook.model_fields` outright. 3.2 states
  `required: ['url','authentication','reporting_frequency']` and no `operation_id`; 3.3
  states `required: ['url','reporting_frequency']`, `+operation_id`, `+signing_profile` and
  `not: {required: [authentication, signing_profile]}`.
* **Cause 7** — each gate is in a file byte-identical to ours at `a177b7bcc` and each red is
  the gate reporting **its own artifact stale**: CLAUDE.md's instrument map (which does not
  list `dict_positions`, `redundant_bases` or `sdk_suite_causes`),
  `survey/union-census-3.2.tsv`, the public-API snapshot, `adcp.types.__all__` against the
  `TYPE_CHECKING` block, `test_every_public_path_names_a_document`,
  `test_one_name_one_module`, `test_protocol_envelope_inheritance`. They also survive the
  cause-2 probe, which is the evidence that they are their own fault. **This triage adds a
  fourth ungrouped instrument**: `python -m survey` now reads *74 instruments* and lists
  `sdk_triage`, so `test_every_instrument_is_in_exactly_one_group` gains a parametrisation
  and the re-record of CLAUDE.md's map owes a row for it. CLAUDE.md is outside this triage's
  write scope and was deliberately not edited; `python -m survey instrument_map` writes it.
* **Cause 8** — pydantic names the fault itself:
  `PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be of type Literal`.
  `ControlSubmitted(ControlMediaBuyResponse, TaskSubmitted)` resolves `status` to the
  envelope's `TaskStatus` rather than to `Literal['submitted']`. The trigger is cause 1 —
  3.3's `media-buy/control-media-buy-response.json` gained the envelope `$ref` — and the MRO
  is ours: `codegen/compiler.py`'s `the_bases_nothing_inherits` drops a subsumed base but
  does not ORDER the survivors. The earlier triage's reading of this row survives.
* **Cause 9** — `core/account.json` states
  `destination_billing_entity: {"not": {}}` and root `not: {required: [...]}`, **identically
  in 3.2 and 3.3**, so the read model admits the field at no value and the emission declares
  no field. `Account` has 26 fields and no `destination_billing_entity` at BOTH commits.
  What moved is `src/adcp/decisioning/account_projection.py` (+91 lines) and its test (+40),
  both in the merge. Per CLAUDE.md, *"the kept machinery that requires it is what changes."*
* **Cause 10** — kind settled by provenance (all nine files byte-identical to upstream's,
  all nine nodeids `absent`), per-red document unread. See §4 for what finishing it costs.
* **Cause 13** — six module-scope `ImportError`s at collection, so the tests never ran here;
  all six files are upstream-verbatim and absent at baseline.
* **Cause 17** — `tests/test_dump_wire_names.py` declares its **own**
  `_Aliased(AdCPBaseModel)` with `Field(alias="$schema")` and `Field(alias="pass")`, so no
  document and no emitted class is involved: the subject is `AdCPBaseModel`'s dump default
  alone, and the file's own docstring cites upstream #1615 (*"SDK 10 makes the wire name the
  default"*). Repair is in `src/adcp/types/base.py`, not in the emitter.
* **Cause 21** — `OSError: [Errno 28] No space left on device` under
  `/tmp/build-via-sdist-*/`. `df` reported `/` at **99 %** while this triage ran two suites.
  Nothing in the tree is named. Re-run it before reading anything into it.

---

## 3a. The six headline signatures, reconciled

The figures that were in circulation before this triage, against this run:

| the signature as quoted | this run | its cause here |
|---|---|---|
| `ImportError: cannot import name 'Sdk' …` — 42 | **42** | cause 2 |
| `ImportError: cannot import name 'Account' …` — 10 | **11** | cause 2 |
| `'TaskResult[Any]' object has no attribute 'dispatched'` — 12 | **12** (plus 8 for the other two members and the kwarg) | cause 5 |
| `AttributeError: __pydantic_core_schema__` — 10 | **10, and they are not their own subject** | **cause 8.** `survey.sdk_suite_causes --mentions __pydantic_core_schema__` reports 11 reds mentioning it; 10 are signed `PydanticUserError: Model 'ControlSubmitted' needs field 'status' to be of type Literal` and the `AttributeError` is the same failure read from a later frame, after the model's schema build has already raised. One fault, two spellings |
| `assert 'ignore' == 'allow'` — 10 | **10** (17 with the rest of the policy's reds) | cause 6 |
| `'Account' object has no attribute 'destination_billing_entity'` — 8 | **8** (9 with the dump assertion) | cause 9 |

---

## 4. UNCLASSIFIED — 31 reds, and what each would take

Every one is a singleton or a pair, and **20 of the 31 were `green` at `a177b7bcc`**, so
this is the residue that matters most. Each needs **one document reading or one node-id
re-run**, which is a per-red cost and not a group measurement. The full list with signature,
baseline verdict and file provenance is `test-results/sdk-triage/reds.tsv`
(`$6 == "UNCLASSIFIED"`).

| group | reds | baseline | what it would take |
|---|---|---|---|
| in a file byte-identical to **ours** at `a177b7bcc`, green there: `test_reporting_offering_conditional_widening` (`canonicalization_contract_version` required in the document, not on the class), `test_control_request_intent`, `test_derive_packages` (`#/definitions/money` → `#/properties/.../total_budget_commitment`), `test_legacy_asset_helpers` (`'text'` vs `'video_brief'`), `test_manifest_response_readback` (0 of 42 branches admit `{}`) | 5 | green | **highest value: these are ours, unchanged, and were passing.** One document diff each between `schemas/cache/3.2/<doc>` and `schemas/cache/3.3/<doc>`; if the document did not move, the red is kind 4 |
| in a file the merge EDITED, green there: `test_client` ×2, `test_wire_types` ×2, `test_decisioning_negotiation` ×2, `test_discovery_payload_size` ×2, `test_server_dx` ×2, `test_feed_version`, `test_canonical_formats_v1_to_v2`, `test_targeting_overlay_schema`, `test_reporting_status_capabilities` | 14 | green | `git diff a177b7bcc HEAD -- <file>` first: if the merge replaced the assertion the red is kind 2, if it kept ours it is a document diff like the row above |
| in a file byte-identical to **upstream's**: `test_decisioning_33_seller_rules` ×2, `test_account_change`, `test_account_requests_seller`, `test_expected_confirmation_at`, `test_protocol_task_status_alias`, `test_reporting_subscription_managed`, `test_tmpx_macro_removal` (absent); `test_decisioning_capabilities_projection` (green) | 9 | 8 absent, 1 green | the kind is almost certainly 2 — 8 of 9 were never green here — but the SUBJECT is unnamed, so none can be closed. One reading each |
| in a file the merge edited, absent there: `test_negotiation`, `test_trusted_match_validation` ×2 | 3 | absent | as above |

**None of these 31 is being counted as kind 4 or as not-kind-4.** They are 8 % of the run
and the only honest statement about them is that they have not been read.

---

## 5. What a reader should do with this

1. **The 61 kind-4 reds are the work.** They are five subjects, and three of them are
   one-line repairs: `src/adcp/types/aliases.py:167` (cause 18, a public word that changed
   meaning), `src/adcp/webhooks.py:520` (cause 11), `src/adcp/core.py:266` (cause 5).
   The other two are a join and a re-record: cause 12 is
   `docs/adapter-surface-pipeline.md`'s three phases, cause 7 is re-deriving seven
   artifacts.
2. **Cause 8 is the only kind-4 that is an emitter change** — base ORDERING in
   `codegen/compiler.py` — and it is 10 reds.
3. **The 144 kind-1 reds are tests to rewrite against 3.3, not code to fix.** 100 of them
   are one sentence: 58 documents gained the protocol envelope, so a payload without
   `status` is refused. A fixture sweep, not 22 investigations.
4. **The 128 kind-2 reds are the merge's own ledger** and should be triaged against
   `MIGRATION_v9_to_v10.md` rather than against the emission. Three of them name a decision
   rather than a defect: the extra policy (cause 6), the dump default (cause 17) and the
   union shape (cause 15) are places where upstream v10 and this tree disagree on purpose.
5. **Do not read a count as a subject count.** Cause 2's 61 reds are **three words**; cause
   1's 100 are **one clause of one document**. Conversely cause 7's 12 reds are **seven
   separate artifacts**, each needing its own re-record.
