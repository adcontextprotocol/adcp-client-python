# Porting an application off upstream `adcp`

**This package ships the types the AdCP schema bundle states, and nothing else.** It is not
a replacement for upstream's `adcp` wheel and does not intend to become one: the server,
decisioning, reporting, signing and canonical-format layers are hand-written, no document
states them, and nothing here can derive them. `README.md` measures that split and names
the instrument beside every figure; this document is the other half of the same answer —
**for each name an application imports, what to use instead, or the sentence saying there
is nothing and why.**

**READ THIS FIRST, BECAUSE IT DECIDES WHETHER THE REST APPLIES TO YOU.** You cannot install
this wheel *beside* upstream's. Both distributions own the `adcp` import root, so the
installer interleaves them at file granularity, the order decides who wins each file, and
`pip check` reports the result as healthy. Measured, both orders, in a throwaway virtual
environment:

| | upstream installed first, then this | this installed first, then upstream |
|---|---|---|
| `adcp.types.core.PaginationRequest` | ours, with its `__adcp_schema__` | `ImportError` |
| `import adcp.server` | `ImportError` | imports |
| `import adcp.decisioning` | `ImportError` | imports |
| `len(adcp.__all__)` | 0 | 748 |
| `uv pip check` | all compatible | all compatible |

Neither order is a working mixture and no tool says so. **So an application that needs the
machinery keeps upstream's wheel and does not install this one.** What this package is for
is code that needs the AdCP *types* — a client, a library, a service that speaks the
protocol and owns its own transport — and the entries below are written for the port that
follows from that choice.

---

## `adcp.types.common`: 68 names a domain path no longer carries

**If you import a type from `adcp.types` flat, nothing here applies to you** — the flat
spelling still resolves and still gives the same object. This section is for code that
imports from a **domain** path, `from adcp.types.enums import AccountStatus`.

A type the schema bundle states in more than one domain's documents is ONE type, and §3a
homes it in "the narrowest namespace that contains every position referencing it … from
more than one domain → the shared namespace". The owner's ruling of 2026-11-26 is that the
promotion applies and that a type stated at a document root is not an exception, so **68
names moved off 10 domain surfaces onto `adcp.types.common`**:

| they left | how many |
|---|---|
| `adcp.types.core` | 39 |
| `adcp.types.enums` | 13 |
| `adcp.types.media_buy` | 4 |
| `adcp.types.creative`, `adcp.types.formats` | 3 each |
| `adcp.types.protocol` | 2 |
| `adcp.types.adagents`, `adcp.types.collection`, `adcp.types.compliance`, `adcp.types.content_standards` | 1 each |

```python
# BEFORE -- the domain path, which raises now
from adcp.types.enums import AccountStatus
# -> ImportError: cannot import name 'AccountStatus' from 'adcp.types.enums'

# AFTER -- the shared namespace
from adcp.types.common import AccountStatus

# UNCHANGED -- the flat spelling, which the compatibility layer answers
from adcp.types import AccountStatus
```

**It raises rather than redirecting, and that is deliberate.** §1 gives a class exactly one
domain path; a second one left behind at the old domain would be a name that keeps
importing while meaning "this type belongs to `enums`", which is the claim the move exists
to retract. The object is unmoved — `adcp.types.common.AccountStatus` is the very class the
private module built, so `isinstance` holds across every spelling that still resolves, and
the public-API snapshot records **0 changed resolutions** against 68 moved names.

`python -m survey catalogue_homes` is the instrument: it writes
`test-results/catalogue-homes/homes.json`, which carries the whole population per layer
(L0 37, L2 31, L2C 0, L2A 0) and the `from` → `to` pair for every one of the 68 words.

---

## `buyer`, `seller`, and `domains.brand_discovery`: the partial modules are gone

**If you import a type from `adcp.types` flat, nothing here applies to you** — the flat
spelling resolves and gives the same object. This section is for code that imports from a
**partial module path**: `from adcp.types.buyer import BrandIdentity`,
`from adcp.types.seller import Account`, or `from adcp.types.domains.brand_discovery
import Brand`. Those three modules do not exist on this package, and the ruling
(2026-12-01) is that they do not come back: `buyer` and `seller` were upstream's
hand-written curated partial surfaces — "a stable, narrow alternative to importing the
whole `adcp.types` namespace" — re-created here as re-export lists, and
`domains.brand_discovery` served the discovery schema's classes beside the `brand` domain
that declares them. Every binding the three modules carried was a second spelling of an
object another module declares, which the one-name rule (one object, one domain path)
excludes, so the emission confines those words to the compat roots and retires the
module outright: no stub, no `__adcp_refused__` table, no module at the path. Nothing on
this tree imports them.

**What to write instead: import the name from the flat `adcp.types`.** Every word the
modules carried is served there (or at the compat roots `adcp.types.aliases`,
`adcp.types.legacy_names`, `adcp.types.legacy`) — the emission measured 60 words at
`buyer`, 48 at `seller` and 110 at `domains.brand_discovery`, and each one still resolves:

```python
# BEFORE -- the partial module, which raises ModuleNotFoundError now
from adcp.types.buyer import BrandIdentity
from adcp.types.seller import Account

# AFTER -- the flat surface, the same objects
from adcp.types import BrandIdentity, Account
# BrandIdentity is BrandDiscoveryBrand; one object, both spellings at the flat root
```

The discovery schema's bare-word names that collide with another domain's are namespaced
on the `adcp.types.brand` domain surface — the discovery `Brand` is
`adcp.types.brand.BrandDiscoveryBrand` — and the v3→v4 codemod maps every old
`brand_discovery` name to its one new path, so `adcp migrate v3-to-v4 --apply` rewrites
those imports. Upstream's flat `adcp.types.__all__` also published the module names
themselves, `buyer` and `seller`, as names; there is no replacement for either — they
named a module this package does not ship, and the names to import are the words above.

---

## Validate with `strict_validate`, not `model_validate`

**Every class in this package carries `strict_validate`, and it is the call to make.** It
validates the payload against the schema node the class was compiled from, then hands the
same payload to `model_validate` — so you get exactly the instance `model_validate` would
have given you, after the document has had its say:

```python
Root.strict_validate(payload)      # schema first, then the model
Root.model_validate(payload)       # the model alone
```

It is not a different constructor and it is not a stricter mode of the class. It is the
same construction with the document's own verdict in front of it, and it calls
`model_validate` underneath.

**Why it exists: a Python type annotation cannot say everything a JSON Schema node says.**
The gaps are not exotic and you will meet them on ordinary fields:

| the document says | the annotation says | what differs |
|---|---|---|
| `type: integer` | `int` | pydantic coerces `"1"` and `True` to `1`; the document refuses both |
| an optional property | `X \| None = None` | `None` means *absent* to the document and *an explicit null* to the annotation — two different payloads |
| `oneOf` branches split by which key is present | one class, both fields optional | the exclusivity has nowhere to live in the signature |
| a `pattern`, a `maxLength`, a conditional | an `Annotated` constraint, or a rule | expressible, but only some of them, and only one at a time |
| `format: uri` **and** a `pattern` | a URL carrier (`AdCPWireUrl`, `HostedWireUrl`, `WireAnyUrl`) | pydantic refuses to put a `pattern` on a URL type at all, so the carrier keeps the field and the pattern becomes a declared widening the document still enforces |
| `maxProperties: 1` | one class, both selectors optional | `maxProperties` counts the keys an instance **holds**, so `{"a": true, "b": null}` holds two — the class reads the null as absence and admits it, the document does not |


Some of these we close at the type — an optional non-nullable property now refuses an
explicit null. Others cannot be closed without making the class *wrong in the other
direction*: forcing `int` to strict would reject `1.0`, which the document **accepts**,
because JSON Schema treats a number with zero fractional part as an integer. **Trading a
permissive reading for a wrong one is not a fix.**

So the schema half is where those facts live, and `strict_validate` is how you consult it.

**The cost is a `jsonschema` validation per call** — negligible beside a network round trip,
and far cheaper than the alternatives: carrying the schema's rules a second time in
hand-written checks, or shipping types so contorted that the annotation stops telling a
reader what the field is. **The runtime penalty is small; the complexity and the degraded
developer experience of the alternative are not.**

Use `model_validate` where the payload has already been checked, or where you are
constructing an instance yourself rather than parsing one. Use `strict_validate` at every
boundary where a payload arrives from somewhere else.

**AND ASSERT THROUGH IT IN YOUR TESTS.** A test that expects a payload to be *refused* is
grading wire behaviour, so it has to ask the surface that carries the document's rule — a
`pytest.raises(ValidationError)` around a bare constructor grades the annotation instead, and
the annotation is deliberately the more permissive of the two. Measured on this package's own
suite: eleven clauses asserted a refusal against a constructor and read as regressions the
moment a class took its ergonomic shape, while every payload they named is still refused by
`strict_validate` — the accepted set over documents had not moved at all.

```python
# grades the annotation, and passes or fails for reasons the document does not state
with pytest.raises(ValidationError):
    Scope.model_validate({"all_media_buys": True, "media_buy_ids": None})

# grades the document, which is what "must be refused" means
with pytest.raises(ValidationError):
    Scope.strict_validate({"all_media_buys": True, "media_buy_ids": None})
```

**A corollary for fixtures: build them conformant.** A stub that fabricates a response the
schema refuses fails inside the fixture, not in the code under test — so the clause reports a
defect in whatever it was exercising and the real cause is one call earlier. Where the subject
*is* a non-conformant peer, construct a payload the document admits and then perturb it past
validation, so the degradation path you mean to grade is the thing that runs.

---

## The set, the instrument, and what an entry owes

> **Maintaining this surface is a separate job with its own runbook.** Every name below
> binds because a generated table maps it to the class this tree emits for the same
> subject, and a writer turns that table into the modules you import. To regenerate the
> table after the emission moves, or to find out why a name stopped binding, read
> [Regenerate the compatibility surface](adapter-surface-pipeline.md). A name that stops
> binding is almost always a stale table rather than a renamed class.

**The set every figure here is over: the 503 distinct names, from 82 distinct modules, that
upstream's own consumer-facing code imports.** That is upstream's `v9.2.0` checkout — its
80 `examples/**/*.py` files and the 477 Python fences of `README.md`, `llms.txt`,
`MIGRATION*.md`, `docs/**/*.md` and `skills/**` — with every `import adcp…` parsed by `ast`
and every imported name attributed to the module that *defines* it on the **installed
upstream `adcp` 9.6.1 wheel**. Not upstream's export surface, which is 27,094 public
`(module, name)` rows and mostly reachable only because a module declares no `__all__`; a
percentage over that set would mean nothing.

Two instruments, and every figure below says which one it comes from:

- **`survey/consumer_imports.py`** — the census the README's first table quotes: 503 names,
  82 modules, 120 (23.9%) defined by `adcp.types`, 23 (4.6%) resolving nowhere.
- **`survey/migration_notes.py`** — this document's own instrument. It partitions the same
  503 names into the buckets below and then **grades this file**, exiting non-zero on any
  name it owes an entry for and does not name. Its join is on **identity** — the field set
  read by wire alias, or the enumeration's value list — and never on a name, which is
  `docs/plan/final-state.md` reading 10's rule and the reason this partition does not move
  when a class of ours is renamed.

**How the 503 partition** (`survey/migration_notes.py`, upstream `adcp` 9.6.1 against
`src/adcp/types` of this tree):

| bucket | names | this guide |
|---|---|---|
| machinery this package does not ship | 360 | §1 |
| resolves nowhere on upstream's own wheel | 23 | §2 |
| on the type surface, but not a type | 13 | §3 |
| on the type surface, with no schema subject | 8 | §4 |
| on the type surface, meaning something else | 7 | §5 |
| on the type surface, with no identity for the instrument to join on | 7 | §6 |
| **owed an entry here** | **418** | |
| a class of ours holds the same identity — the alias layer's | 85 | §7 |

**418 + 85 = 503.** The second row is why **the denominator for "what do we owe" is 480 and
not 503**: reading 10 says a name that raises on upstream's own wheel is a finding about
them and not a name we owe, and 23 of the 503 do exactly that. 480 of 503 is the set a
reader can hold this package to; the other 23 are reported in §2 with their errors because
a reader whose code imports one of them needs to know it was already broken.

**An entry gives one of three answers, and the third is a correct entry.** A real
destination, named as an import path with the bundle document behind it; *no replacement*,
with why; or *undecided*, naming what would decide it. **Inventing a destination is the
defect** — reading 10: "minting a nodeless class to satisfy an import is the back door this
ordering exists to close."

**How the 418 entries answer, counted off the sections below:**

| answer | names | |
|---|---|---|
| a real import path of this package | 26 | §2 (10) · §3 (6) · §4 (2) · §5 (4) · §6 (4) |
| no replacement, with the reason | 386 | §1 (360) · §2 (13) · §3 (7) · §4 (5) · §5 (1) |
| undecided, with what would decide it | 6 | §4 (1) · §5 (2) · §6 (3) |

**386 of the 418 are "no replacement", and 360 of those are one sentence**: the machinery in
§1, which no document states. The honest reading of this table is that **porting an
application off upstream's wheel is a decision about the machinery and not a rename
exercise** — the type spellings are mostly handled (§7's 85 and these 26), and everything
else is the layer this package was never going to ship.

**Two words, used strictly.** *The bundle* is the schema repository
`adcontextprotocol/adcp`, the documents this package compiles. *Upstream's wheel* is the
Python package `adcp` on PyPI. They are different things.

---

## §1. Machinery: 360 names, and upstream's wheel still has every one

**These are the 360 names whose defining module on upstream's wheel is not under
`adcp.types`.** There is no replacement for any of them here and there will not be: none is
stated by a bundle document, so this package has nothing to derive one from. Every one of
them is still on upstream's `adcp` wheel at the module named beside it, unchanged — the
finding is about *this* package's scope and not about upstream's code.

**What to do instead, and it is a decision about your application rather than an import
rewrite.** If your code reaches any of these, the machinery is what your application is
built on; keep upstream's wheel (see the table at the top of this document — you cannot
have both). If you reach only a few of them — a `client`, an `exceptions` class, a
`webhooks` verifier — those are the places worth owning yourself, because each is a
hand-written layer over a transport you already control, and the types underneath them are
what this package gives you.

Grouped by the top-level child of `adcp` that defines them, then by defining module. **32
top-level children define these 360 names** — the 8 subpackages and 22 top-level modules
`README.md` lists, plus `adcp._version` and `adcp._null_clear`, which are private on
upstream's wheel and reached anyway by its own documentation.

<!-- GENERATED: survey/migration_notes.py writes the partition these names come from; the
     gate at the end of this document fails if one goes missing. -->

**`adcp.reporting`** — a subpackage; 74 names from 35 defining modules.

- `adcp.reporting._testing_failures` — `ReportingFailurePlan` · `ReportingTestBarrier`
- `adcp.reporting.currency` — `require_single_currency`
- `adcp.reporting.feed.store` — `ReportingFeedStore`
- `adcp.reporting.fixtures` — `redacted_capabilities` · `redacted_snapshot_request`
- `adcp.reporting.inline_source` — `InlineFetchResult` · `MetricEvidence` · `metric_delayed_through` · `metric_unsupported_everywhere`
- `adcp.reporting.ledger.consumer_status` — `ConsumerStatusIngest`
- `adcp.reporting.ledger.delivery_models` — `ReportingDestinationBinding` · `ReportingMaterializationAttempt` · `ReportingObligationDeliveryRecord`
- `adcp.reporting.ledger.models` — `ReportingConfiguration` · `ReportingConfigurationGenerationKey` · `ReportingDeliveryEscalation` · `ReportingObligationRecord` · `ReportingRevisionRecord`
- `adcp.reporting.ledger.notification_models` — `ReportingNotificationError`
- `adcp.reporting.ledger.producer` — `ProducerOfferings` · `ReportingProducer`
- `adcp.reporting.ledger.status` — `ReportingStatusHandler`
- `adcp.reporting.ledger.status_server` — `ReportingStatusCallerResolver` · `ReportingStatusNotificationHandler`
- `adcp.reporting.materializer.contracts` — `ReportingDestinationResolver` · `ReportingDestinationWriter` · `ReportingIOContext` · `ReportingWriterError` · `ReportingWriterFailure`
- `adcp.reporting.materializer.reference` — `ReferenceReportingDestinationWriter` · `ReferenceReportingResolver` · `reference_verifier`
- `adcp.reporting.materializer.service` — `ReportingMaterializerService`
- `adcp.reporting.materializer.verification` — `ReportingDestinationIO` · `ReportingRevisionRowReader` · `ReportingRevisionVerifier` · `ReportingRevisionVerifierRegistry` · `ReportingVerifiedDestination`
- `adcp.reporting.outbox.activity` — `ReportingActivityProjector`
- `adcp.reporting.outbox.identity` — `resolve_reporting_consumer`
- `adcp.reporting.outbox.routing` — `ReportingEnvelopeCipher` · `ReportingNotificationSubscription` · `ReportingSigningResolver` · `ReportingSubscriptionResolver`
- `adcp.reporting.outbox.status` — `ReportingStatusProjector` · `ReportingStatusSweeper`
- `adcp.reporting.outbox.status_service` — `ReportingStatusNotificationLifecycle` · `ReportingStatusService`
- `adcp.reporting.outbox.status_support` — `ReportingStatusSupport` · `validate_status_claims`
- `adcp.reporting.outbox.support` — `ReportingActivitySupport`
- `adcp.reporting.outbox.worker` — `ReportingNotificationWorker`
- `adcp.reporting.production.configuration` — `ReportingProductionConfigurationTask`
- `adcp.reporting.production.notifications` — `ReportingProductionSigning` · `production_notification_workers`
- `adcp.reporting.production.offerings` — `ReportingProductionOffering`
- `adcp.reporting.production.service` — `ReportingProductionDestination` · `ReportingProductionSupport`
- `adcp.reporting.receipts` — `ReceiptAccountResolver`
- `adcp.reporting.receipts.handler` — `ReportingReceiptHandler`
- `adcp.reporting.service` — `ReliableReportingService` · `ReportingAccountContext` · `ReportingAdapter` · `ReportingContextResolver`
- `adcp.reporting.service_lifecycle` — `ReliableReportingShutdownTimeoutError` · `ReliableReportingState`
- `adcp.reporting.service_production` — `ReportingProductionOptions` · `ReportingServiceOffering`
- `adcp.reporting.source` — `ReportingSourceCapabilitiesV1` · `ReportingSourceSliceRequestV1`
- `adcp.reporting.testing` — `DeterministicReportingClock` · `ScriptedReportingAdapter` · `run_reporting_adapter_conformance`

**`adcp.server`** — a subpackage; 69 names from 17 defining modules.

- `adcp.server` — `DISCOVERY_METHODS` · `DISCOVERY_TOOLS` · `MessageParser` · `SkillMiddleware` · `TokenValidator`
- `adcp.server.a2a_push_security` — `normalize_allowed_push_hosts` · `resolve_push_destination_settings` · `scope_from_server_context` · `validate_a2a_push_notification_url`
- `adcp.server.a2a_server` — `create_a2a_server`
- `adcp.server.auth` — `AUTHENTICATED_TENANT_METADATA_KEY` · `AuthRequest` · `BearerTokenAuth` · `BearerTokenAuthMiddleware` · `Principal` · `PrincipalResolverError` · `ROUTED_TENANT_METADATA_KEY` · `auth_context_factory` · `enforce_authenticated_tenant` · `validator_from_token_map`
- `adcp.server.base` — `ADCPHandler` · `AccountAwareToolContext` · `ToolContext`
- `adcp.server.governance_enforcement` — `GovernanceEnforcementDecision` · `make_governance_enforcement_middleware`
- `adcp.server.helpers` — `AccountError` · `adcp_error` · `cancel_media_buy_response` · `resolve_account` · `resolve_account_into_context` · `valid_actions_for_status`
- `adcp.server.idempotency.backends` — `MemoryBackend` · `PgBackend`
- `adcp.server.idempotency.store` — `IdempotencyStore`
- `adcp.server.idempotency.webhook_dedup` — `WebhookDedupStore`
- `adcp.server.mcp_sessions` — `get_mcp_session_stats`
- `adcp.server.mcp_tools` — `validate_discovery_set`
- `adcp.server.responses` — `activate_signal_response` · `build_creative_response` · `capabilities_response` · `delivery_response` · `legacy_creative_formats_response` · `list_creatives_response` · `log_event_response` · `media_buy_response` · `media_buys_response` · `preview_creative_response` · `products_response` · `signals_response` · `sync_accounts_response` · `sync_catalogs_response` · `sync_creatives_response` · `sync_governance_response` · `update_media_buy_response`
- `adcp.server.serve` — `RequestMetadata` · `ServeConfig` · `create_mcp_server`
- `adcp.server.signed_requests` — `RequestSignatureVerification`
- `adcp.server.tenant_router` — `InMemorySubdomainTenantRouter` · `SubdomainTenantMiddleware` · `SubdomainTenantRouter` · `Tenant` · `current_tenant` · `normalize_host_key`
- `adcp.server.test_controller` — `INSECURE_ALLOW_ALL` · `TestControllerError` · `TestControllerStore` · `_list_scenarios` · `register_test_controller`

**`adcp.decisioning`** — a subpackage; 68 names from 30 defining modules.

- `adcp.decisioning` — `BillingMode` · `BuyerAgentStatus` · `TaskTransition`
- `adcp.decisioning.account_projection` — `project_account_for_response` · `project_business_entity_for_response` · `strip_credentials_from_wire_result` · `to_wire_account` · `to_wire_sync_accounts_row`
- `adcp.decisioning.accounts` — `AccountStore` · `ExplicitAccounts` · `NaturalKeyAccounts` · `ResolveContext` · `SingletonAccounts`
- `adcp.decisioning.context` — `AuthInfo` · `RequestContext`
- `adcp.decisioning.errors` — `MediaBuyNotFoundError` · `ServiceUnavailableError`
- `adcp.decisioning.handler` — `PlatformHandler`
- `adcp.decisioning.media_buy_store` — `create_media_buy_store`
- `adcp.decisioning.mock_ad_server` — `InMemoryMockAdServer` · `MockAdServer`
- `adcp.decisioning.negotiation` — `execute_refinement_batch`
- `adcp.decisioning.pg.lazy` — `LazyTaskRegistry` · `LazyTaskWebhookOutbox`
- `adcp.decisioning.pg.media_buy_context_store` — `PgMediaBuyContextStore`
- `adcp.decisioning.pg.task_registry` — `PgTaskRegistry`
- `adcp.decisioning.pg.task_webhook_outbox` — `PgTaskWebhookOutbox`
- `adcp.decisioning.platform` — `DecisioningCapabilities` · `DecisioningPlatform`
- `adcp.decisioning.platform_router` — `PlatformRouter`
- `adcp.decisioning.proposal_manager` — `FinalizeProposalRequest` · `FinalizeProposalSuccess` · `MockProposalManager` · `ProposalCapabilities`
- `adcp.decisioning.proposal_store` — `create_dev_proposal_store`
- `adcp.decisioning.recipe` — `CapabilityOverlap` · `Recipe`
- `adcp.decisioning.refine` — `RefineResult` · `RefinementOutcome`
- `adcp.decisioning.registry` — `ApiKeyCredential` · `BuyerAgent` · `BuyerAgentDefaultTerms` · `BuyerAgentRegistry` · `OAuthCredential` · `bearer_only_registry` · `mixed_registry` · `signing_only_registry`
- `adcp.decisioning.registry_cache` — `AuditingBuyerAgentRegistry` · `CachingBuyerAgentRegistry` · `RateLimitedBuyerAgentRegistry`
- `adcp.decisioning.roster_store` — `create_roster_account_store`
- `adcp.decisioning.serve` — `create_adcp_server_from_platform` · `serve`
- `adcp.decisioning.specialisms.sales` — `SalesPlatform`
- `adcp.decisioning.state_machines` — `assert_media_buy_transition`
- `adcp.decisioning.task_registry` — `InMemoryTaskRegistry` · `ListableTaskRegistry` · `TaskHandoffContext` · `TaskRegistry`
- `adcp.decisioning.types` — `Account` · `AdcpError` · `SalesResult` · `SyncAccountsResultRow`
- `adcp.decisioning.update_media_buy` — `decompose_update_media_buy` · `disallowed_update_media_buy_mutations`
- `adcp.decisioning.upstream` — `StaticBearer` · `UpstreamHttpClient`
- `adcp.decisioning.validate_capabilities` — `validate_capabilities_response_shape_async`

**`adcp.canonical_formats`** — a subpackage; 26 names from 7 defining modules.

- `adcp.canonical_formats.format_options` — `FormatKindNotInClosedSetError` · `find_declaration_by_kind` · `find_declaration_by_v1_format_id` · `validate_format_kind_in_options`
- `adcp.canonical_formats.narrowing` — `check_narrows` · `narrowing_advisory`
- `adcp.canonical_formats.pixel_tracker` — `PixelTrackerBatchResult` · `PixelTrackerDowngrade` · `PixelTrackerUpgrade` · `downgrade_pixel_tracker` · `downgrade_pixel_trackers` · `upgrade_v1_tracker` · `upgrade_v1_trackers`
- `adcp.canonical_formats.projection` — `CanonicalFormatLegacyResolutionContext` · `LegacyFormatConversionContext` · `migrated_format_option_id` · `normalize_legacy_creative_request` · `project_canonical_response_to_legacy` · `projection_adapters_from_catalog_snapshots`
- `adcp.canonical_formats.registry` — `load_default_registry`
- `adcp.canonical_formats.v1_to_v2` — `V1CatalogProjection` · `V1ToV2Projection` · `project_v1_catalog_to_v2` · `project_v1_format_to_declaration`
- `adcp.canonical_formats.v2_to_v1` — `project_declaration_to_v1` · `project_product_to_v1`

**`adcp.signing`** — a subpackage; 23 names from 16 defining modules.

- `adcp.signing` — `DEFAULT_ALLOWED_PORTS`
- `adcp.signing.agent_resolver` — `async_resolve_agent` · `verify_from_agent_url`
- `adcp.signing.autosign` — `SigningConfig`
- `adcp.signing.brand_jwks` — `BrandJsonJwksResolver`
- `adcp.signing.client` — `install_signing_event_hook` · `signing_operation`
- `adcp.signing.crypto` — `load_private_key_pem`
- `adcp.signing.errors` — `SignatureVerificationError`
- `adcp.signing.jwks` — `CachingJwksResolver` · `StaticJwksResolver`
- `adcp.signing.keygen` — `generate_signing_keypair`
- `adcp.signing.middleware` — `unauthorized_response_headers` · `verify_starlette_request`
- `adcp.signing.pg.replay_store` — `PgReplayStore`
- `adcp.signing.replay` — `InMemoryReplayStore`
- `adcp.signing.signer` — `sign_request`
- `adcp.signing.signer_keys` — `JwksUriSignerKeys` · `StaticSignerKeys`
- `adcp.signing.verifier` — `VerifierCapability` · `VerifyOptions`
- `adcp.signing.webhook_verifier` — `WebhookVerifyOptions` · `verify_webhook_from_agent_url`

**`adcp.exceptions`** — a top-level module; 13 names from 1 defining module.

- `adcp.exceptions` — `ADCPAuthenticationError` · `ADCPConnectionError` · `ADCPError` · `ADCPProtocolError` · `ADCPResponseEncodingError` · `ADCPResponseTooLargeError` · `ADCPTimeoutError` · `ADCPToolNotFoundError` · `ADCPWebhookSignatureError` · `AdagentsNotFoundError` · `AdagentsValidationError` · `IdempotencyConflictError` · `IdempotencyExpiredError`

**`adcp.adagents`** — a top-level module; 11 names from 1 defining module.

- `adcp.adagents` — `domain_matches` · `fetch_adagents` · `fetch_agent_authorizations` · `find_authorized_agent_entries` · `get_all_properties` · `get_all_tags` · `get_properties_by_agent` · `resolve_properties_for_agent` · `validate_adagents_structure` · `verify_agent_authorization` · `verify_agent_for_property`

**`adcp.client`** — a top-level module; 10 names from 1 defining module.

- `adcp.client` — `ADCPClient` · `ADCPMultiAgentClient` · `DEFAULT_MAX_RESPONSE_BYTES` · `WIRE_RESPONSE_METADATA_KEY` · `creative_agent` · `test_agent` · `test_agent_a2a` · `test_agent_a2a_no_auth` · `test_agent_client` · `test_agent_no_auth`

**`adcp.webhooks`** — a top-level module; 9 names from 1 defining module.

- `adcp.webhooks` — `ReportingWebhookOperationIdMissingError` · `WebhookChallengeError` · `WebhookDestinationPolicy` · `WebhookDestinationValidationError` · `challenge_webhook_destination` · `create_mcp_webhook_payload` · `deliver` · `generate_webhook_idempotency_key` · `validate_webhook_destination_url`

**`adcp.compat`** — a subpackage; 6 names from 3 defining modules.

- `adcp.compat.negotiated_catalog_purchase` — `CoordinatorBuyProductsInput` · `MediaBuyLifecycleCoordinator`
- `adcp.compat.purchase_continuation` — `LegacyPurchaseCoordinator` · `PendingTaskResolution` · `ReconciliationResult`
- `adcp.compat.sqlite_continuation_store` — `SqliteCompatibilityContinuationStore`

**`adcp.media_buy_actions`** — a top-level module; 6 names from 1 defining module.

- `adcp.media_buy_actions` — `ActionAvailabilityStatus` · `ChangeTermSelection` · `assess_media_buy_action` · `assess_update_media_buy_actions` · `materialize_change_terms` · `project_available_actions`

**`adcp.testing`** — a subpackage; 6 names from 5 defining modules.

- `adcp.testing` — `TEST_AGENT_TOKEN`
- `adcp.testing.decisioning` — `build_test_client`
- `adcp.testing.harness` — `SellerA2AClient` · `SellerTestClient`
- `adcp.testing.models` — `build_all_models`
- `adcp.testing.test_helpers` — `create_test_agent`

**`adcp.oauth`** — a top-level module; 5 names from 1 defining module.

- `adcp.oauth` — `InMemoryPendingOAuthFlowStore` · `OAuthIssuerBinding` · `complete_oauth_authorization` · `discover_oauth_metadata` · `start_oauth_authorization`

**`adcp.webhook_sender`** — a top-level module; 4 names from 1 defining module.

- `adcp.webhook_sender` — `ScopePermanentlyUnknown` · `ScopeTransientlyUnavailable` · `WebhookSender` · `WebhookSenderResolution`

**`adcp.property_lists`** — a top-level module; 3 names from 1 defining module.

- `adcp.property_lists` — `MCPPropertyListFetcher` · `ProductPropertyPolicy` · `check_property_list_reference`

**`adcp.substitution`** — a top-level module; 3 names from 1 defining module.

- `adcp.substitution` — `NativeMacroMapping` · `ValueMacroMapping` · `translate_universal_macros`

**`adcp.validation`** — a subpackage; 3 names from 2 defining modules.

- `adcp.validation.client_hooks` — `SERVER_DEFAULT_VALIDATION` · `ValidationHookConfig`
- `adcp.validation.schema_validator` — `validate_request`

**`adcp.webhook_receiver`** — a top-level module; 3 names from 1 defining module.

- `adcp.webhook_receiver` — `LegacyHmacFallback` · `WebhookReceiver` · `WebhookReceiverConfig`

**`adcp.acceptance`** — a top-level module; 2 names from 1 defining module.

- `adcp.acceptance` — `AcceptancePolicyOutcome` · `AcceptancePolicyResolver`

**`adcp.audit_sink`** — a top-level module; 2 names from 1 defining module.

- `adcp.audit_sink` — `AuditEvent` · `AuditSink`

**`adcp.governance`** — a top-level module; 2 names from 1 defining module.

- `adcp.governance` — `GovernanceCommitment` · `InMemoryGovernanceReplayStore`

**`adcp.identifiers`** — a top-level module; 2 names from 1 defining module.

- `adcp.identifiers` — `normalize_identifier` · `validate_publisher_domain`

**`adcp._null_clear`** — a top-level module; 1 name from 1 defining module.

- `adcp._null_clear` — `nullable_request_paths`

**`adcp._version`** — a top-level module; 1 name from 1 defining module.

- `adcp._version` — `normalize_to_release_precision`

**`adcp.feed_mirror`** — a top-level module; 1 name from 1 defining module.

- `adcp.feed_mirror` — `FeedMirror`

**`adcp.negotiation`** — a top-level module; 1 name from 1 defining module.

- `adcp.negotiation` — `refine_proposals_verified`

**`adcp.notification_outbox_pg`** — a top-level module; 1 name from 1 defining module.

- `adcp.notification_outbox_pg` — `PgNotificationOutbox`

**`adcp.observability`** — a top-level module; 1 name from 1 defining module.

- `adcp.observability` — `is_tracing_available`

**`adcp.registry`** — a top-level module; 1 name from 1 defining module.

- `adcp.registry` — `RegistryClient`

**`adcp.task_options`** — a top-level module; 1 name from 1 defining module.

- `adcp.task_options` — `TaskOptions`

**`adcp.webhook_supervisor`** — a top-level module; 1 name from 1 defining module.

- `adcp.webhook_supervisor` — `InMemoryWebhookDeliverySupervisor`

**`adcp.webhook_transport_hooks`** — a top-level module; 1 name from 1 defining module.

- `adcp.webhook_transport_hooks` — `DockerLocalhostRewrite`

---

## §2. 23 names that resolve nowhere on upstream's own 9.6.1 wheel

**A name that raises on upstream's wheel is not a name this package owes** — reading 10 —
and it is reported here with the error because an application still carrying one of these
imports is already broken against the wheel it has installed.

**20 of the 23 raise at the name**: 17 an `AttributeError`, and 3 an `ImportError` carrying
upstream's own migration note. **The other 3 are spelled at a module upstream's wheel does
not have at all.**

**AND THAT 20 IS WHERE THIS DOCUMENT CORRECTS `README.md`, so read which set each figure is
over.** The README says "23 names resolve nowhere … and **21 of them raise**". 21 is the
count of **`(module, name)` pairs** that raise, which is what `survey/consumer_imports.py`
collects; **by NAME it is 20.** The extra pair is `adcp.GetAdcpCapabilitiesRequest`, which
raises at `adcp` and **resolves at `adcp.types`** — so it is a name upstream still has, it
is not one of the 23, and it is in §7's alias-layer set. Three figures, three sets: **21
pairs raise · 20 names raise · 23 names resolve nowhere.** None of them is wrong and none of
them is interchangeable.

| the name, as consumer code spells it | what upstream's 9.6.1 wheel does | what this package has |
|---|---|---|
| `adcp.BrandManifest` | `ImportError`: "was removed in adcp 4.0: use `BrandReference(domain=...)` on requests; read `ResolvedBrand.brand` from the response" | no class of that name; the replacement upstream names is a type, and §7's instrument places `BrandReference` in the alias layer |
| `adcp.Pricing` | `ImportError`: "was removed in adcp 4.0: use the discriminated pricing classes (e.g. `CpmFixedRatePricingOption`)" | the discriminated options are under `adcp.types.pricing_options`; `Pricing` itself has no document |
| `adcp.FormatCategory` | `ImportError`: "was removed in adcp 4.0: removed without replacement — format metadata carries category info" | **no replacement, and upstream says so too.** Its other spelling, `adcp.types.generated_poc.enums.format_category`, raises an `ImportError` pointing at `adcp.types.FormatId` — **which also does not exist on their wheel**, and is the row below |
| `adcp.types.FormatId` | `AttributeError` | **`adcp.types.core.FormatReferenceStructuredObject`**, from `core/format-id.json` — and read that document before using it, because it carries `"deprecated": true` and its own text says new products use `format_options`, `format_kind` and `format_option_ref`. The name differs because the document's title is "Format Reference (Structured Object)" |
| `adcp.types.ImageAsset` | `AttributeError` | **`adcp.types.core.ImageAsset`**, from `core/assets/image-asset.json` |
| `adcp.types.UrlAsset` | `AttributeError` | **`adcp.types.core.URLAsset`**, from `core/assets/url-asset.json`. The acronym is cased differently and that is the only difference |
| `adcp.SubAsset`, `adcp.TextSubAsset`, `adcp.MediaSubAsset` | `AttributeError` each | **no replacement.** The bundle has twenty asset documents under `core/assets/` and states no sub-asset subject in any of them — searched for `sub_assets`, `subAssets` and the title "Sub Asset", zero documents. Use the asset document your payload actually carries |
| `adcp.BuildCreativeRequest` | `AttributeError` | **`adcp.types.media_buy.BuildCreativeRequest`**, from `media-buy/build-creative-request.json` |
| `adcp.types.BuildCreativeSuccessResponse` | `AttributeError` | **`adcp.types.media_buy.BuildCreativeSuccess`**, from `media-buy/build-creative-response.json` — one of that document's seven exported declarations, beside `BuildCreativeResponse`, `BuildCreativeError` and the rest |
| `adcp.PreviewCreativeRequest` | `AttributeError` | **`adcp.types.creative.PreviewCreativeRequest`**, from `creative/preview-creative-request.json` |
| `adcp.types.ListCreativeFormatsRequest` | `AttributeError` | **`adcp.types.media_buy.ListCreativeFormatsRequest`**, from `media-buy/list-creative-formats-request.json` |
| `adcp.CreateMediaBuySuccess` | `AttributeError` | **`adcp.types.media_buy.CreateMediaBuySuccess`**, from `media-buy/create-media-buy-response.json` |
| `adcp.CreateMediaBuyError` | `AttributeError` | **`adcp.types.media_buy.CreateMediaBuyError`**, from `media-buy/create-media-buy-response.json` |
| `adcp.types.legacy.LegacyCreative` | `AttributeError` | **no replacement.** A legacy-compatibility class is a hand-written layer by definition and no document states one |
| `adcp.canonical_formats.V1Tracker` | `AttributeError` | **no replacement**; `canonical_formats` is machinery (§1) |
| `adcp.server.responses.creative_formats_response` | `AttributeError` | **no replacement**; `server` is machinery (§1) |
| `adcp.types._generated.Product1` | `AttributeError` | a private module's structurally-numbered name. The product subject is `core/product.json` → `adcp.types.core.Product`, and §5 is about what that rename does and does not carry |
| `adcp.types.domains.core.product.PublisherProperties4` | `AttributeError` | same: a structurally-numbered inner name of upstream's generated tree, absent from the wheel it is spelled against |
| `adcp.types.generated_poc.bundled.creative.build_creative_response.Assets9` | `ModuleNotFoundError`: no module `adcp.types.generated_poc.bundled.creative` | **no replacement**, and the module the import names does not exist upstream either |
| `adcp.discovery.PropertyCrawler`, `adcp.discovery.get_property_index` | `ModuleNotFoundError`: no module `adcp.discovery` | **no replacement.** `adcp.discovery` is a module upstream's own documentation imports from and its wheel does not ship |

**The `FormatCategory` row is the one worth reading twice**, because it is a chain: upstream's
migration note sends a reader to `adcp.types.FormatId`, and that name raises an
`AttributeError` on the same wheel. `FormatCategory` has no document and no replacement;
`FormatId` has one, `core/format-id.json`, and the document deprecates itself. So the chain's
honest end is "read the two documents", and neither half of it is reachable by following the
note.

**Ten of the 23 get a real import path** — `FormatId`, `ImageAsset`, `UrlAsset`,
`BuildCreativeRequest`, `BuildCreativeSuccessResponse`, `PreviewCreativeRequest`,
`ListCreativeFormatsRequest`, `CreateMediaBuySuccess`, `CreateMediaBuyError` and `Product1` —
which is a finding about the documents rather than a favour: each of those subjects is stated
by a bundle document, their wheel does not resolve the name, and this package compiled the
document anyway. **The other 13 have no replacement**, and the reason is given per row.

---

## §3. On the type surface, but not a type: 13 names

**These 13 resolve on upstream's wheel, under `adcp.types`, and are not classes.** Five are
functions, one is a metaclass value, and seven are `typing` aliases — which matters, because
`typing.Annotated[A | B, Field(discriminator=…)]` is not something an application can
subclass, `isinstance`-check, or give a schema reference to. Reading 3 makes a union of ours
a **root class that dispatches**, so where upstream has an alias we have a class, and that
is a real destination and not a near-miss.

**The seven aliases, with a destination:**

| upstream | what it is | this package |
|---|---|---|
| `adcp.types.AccountReference` | a `UnionType` (`A \| B`) | **`adcp.types.core.AccountReference`**, a dispatching root from `core/account-ref.json` |
| `adcp.types.ListProductsResponse` | an `Annotated` union | **`adcp.types.media_buy.ListProductsResponse`**, from `media-buy/list-products-response.json` |
| `adcp.types.signals.SignalTargeting` | an `Annotated` union, defined by `adcp.types._eager` | **`adcp.types.core.SignalTargeting`**, from `core/signal-targeting.json` |
| `adcp.types.VendorPricingOption` | an `Annotated` union over `VendorPricingOption7`…`11` | **`adcp.types.core.VendorPricingOption`**, from `core/vendor-pricing-option.json` |
| `adcp.types.VendorPricingOptionUnion` | **the same object** — `VendorPricingOption is VendorPricingOptionUnion` is `True` on their wheel | the same destination, `adcp.types.core.VendorPricingOption`. One object at two spellings is the multiplicity reading 6 forbids reproducing, so this package has one name |
| `adcp.WholesaleFeedEvent` | an `Annotated` union of nine branches | **`adcp.types.core.WholesaleFeedEvent`**, from `core/wholesale-feed-event.json` |
| `adcp.types.CanonicalFormatKindStr` | `Annotated[str, AfterValidator(require_canonical_format_kind)]` | **no replacement for the wrapper.** The documents make a `format_kind` a `str` and this package keeps it one; the enumeration of the kinds the pinned bundle declares is **`adcp.types.core.CanonicalFormatKind`**, and a model field is not annotated with it |

**The five functions and the one metaclass value — no replacement, and the reason is the
same for all six:** a function is behaviour, and a schema document states no behaviour, so
there is no node to derive one from.

| upstream | what it does | instead |
|---|---|---|
| `adcp.types.is_canonical_format_kind` | tests a value against a vocabulary (default: the sixteen kinds of the pin) | **no replacement.** Compare against `adcp.types.core.CanonicalFormatKind` yourself — and note upstream's own docstring says the set that matters is the seller's, not the library's |
| `adcp.types.require_canonical_format_kind` | the raising form of the above | **no replacement**, same answer |
| `adcp.types.validate_union` | dispatches a payload across a union by hand | **no replacement, and none is needed**: reading 3 makes every union of ours a root that dispatches, so `Root.strict_validate(payload)` is the operation |
| `adcp.types.guards.is_adcp_success` | a `TypeGuard` over upstream's response wrapper | **no replacement.** It guards `adcp.types.core.TaskResult`, which is itself nodeless — §4 |
| `adcp.types.legacy.coerce_legacy_assets` | rewrites pre-3.x asset payloads | **no replacement.** A migration of wire data is not a type |
| `adcp.types.SchemaVariant` | a metaclass-backed selector for which bundle version's classes to use | **no replacement.** This package compiles **one** bundle, named on every class by `__adcp_schema__`, and a wheel is the artifact (reading 8) — the version is the wheel's, not a runtime switch |

---

## §4. On the type surface, with no schema subject: 8 names

**Each of these eight is defined by one of upstream's own hand-written layers under
`adcp.types`** — a base layer, a "core type definitions" module, a version-pinned base, the
canonical-creative layer — **so no bundle document states the thing the name denotes, an
alias has nothing to point at, and reading 10 forbids minting a class to satisfy the
import.** Where an identity of ours comes *close*, the overlap is given with its number — as
**evidence a reader checks against the document, not as a destination**. Two rows name a
real import path anyway, for the *subject beside* the nodeless one (the 3.2 request where
upstream pinned 3.1), and one row — `Creative` — is undecided rather than absent, for the
reason its entry gives.

| upstream | what it is | instead |
|---|---|---|
| `adcp.types.base.AdCPBaseModel` | their Pydantic base, carrying serialization behaviour | **no replacement you import.** Every model here already serializes by the document; there is a base in this tree and reading 6 keeps it private, so it is not part of the surface |
| `adcp.types.base.AdcpRequest` | a marker base for request models | **no replacement.** No document states a "request" supertype; the request documents are each compiled to their own class |
| `adcp.types.base.AdcpResponse` | a marker base for response models | **no replacement**, same reason. `adcp.types.envelopes` carries what the response *documents* state, which is not the same thing as a marker |
| `adcp.types.core.AgentConfig` | an agent's URI, auth and timeout settings — client configuration | **no replacement.** Configuration is the client's, and the client is machinery (§1). Nearest identity of ours: 0.08 agreement, which is noise |
| `adcp.types.core.TaskResult` | their task-execution result wrapper: `success`, `error`, `needs_input`, `data`, `metadata`, `replayed` | **no replacement.** This is a transport's result object. The schema states per-task *response* documents, and those are what this package compiles. Nearest identity of ours: 0.25, against an unrelated compliance class |
| `adcp.types.canonical_creative.Creative` (spelled `adcp.Creative`) | a hand-written creative class with 28 fields | **undecidable as an import today, and the honest answer is a pointer rather than a path.** The nearest identity of ours agrees **0.96** and is `adcp.types._schemas.creative.list_creatives_response.CreativesItem`, from `creative/list-creatives-response.json` — a class this package *has* and reading 6 does not export, because it is an inner declaration rather than a document root. Whether it gets an export is `adcp-client-python-2m5.2`'s decision, which is the thing that would turn this row into a path |
| `adcp.types.versioned_bases.v31.ListCreativesRequestBase` | the request as AdCP 3.1 stated it, pinned | **no replacement for the pin.** The 3.2 request is **`adcp.types.creative.ListCreativesRequest`** from `creative/list-creatives-request.json`, and the identities agree **0.89** — the difference is the version, which is the wheel's and not a class's |
| `adcp.types.versioned_bases.v31.PackageRequestBase` | the 3.1 package request, pinned | same: **`adcp.types.media_buy.PackageRequest`** from `media-buy/package-request.json`, identities agreeing **0.84**. No replacement for the pinned base itself |

---

## §5. Where upstream's name means something else: 7 names

**An alias here would be worse than an import error.** Reading 10: it "hands a caller
something that silently is not what it asked for". So each of these takes a note giving
**both sets**, and the destination — where there is one — is named with what it does and
does not carry.

### `TaskStatus` — the case the rule is written from

`adcp.types.core.TaskStatus` is a transport's **five** states. The bundle's
`enums/task-status.json` states **nine**. They are not the same enumeration and neither
contains the other.

| | values |
|---|---|
| upstream's `adcp.types.core.TaskStatus` | `completed` · `failed` · `needs_input` · `submitted` · `working` |
| the document, `enums/task-status.json` → **`adcp.types.enums.TaskStatus`** | `submitted` · `working` · `input-required` · `completed` · `canceled` · `failed` · `rejected` · `auth-required` · `unknown` |

Agreement: **0.40**. `needs_input` is upstream's spelling of the document's
`input-required`; `canceled`, `rejected`, `auth-required` and `unknown` have no counterpart
in their five. **So `from adcp.types.core import TaskStatus` has no drop-in here, and an
application that compares `status == TaskStatus.needs_input` must be ported by reading the
document, not by renaming an import.** Upstream's own generated enumeration for the same
document — `adcp.types.GeneratedTaskStatus`, nine values — *does* match ours exactly, and is
in §7 rather than here.

### The `canonical_creative` layer — five names that share a word with a document

Upstream's `adcp.types.canonical_creative` is a hand-written layer, and in UPSTREAM's package
`adcp.Product`, `adcp.Package`, `adcp.CreativeManifest`, `adcp.Format` and
`adcp.types.ProductFormatDeclaration` all resolve into it. **All five have a class of ours
carrying the same word, and only three of the five are a rename** — the field sets below are
what tells them apart, which is the whole reason the word is not allowed to decide.

**THAT LAYER IS NOT IN THIS PACKAGE** (`adcp-client-python-2f52`). It was restored here for a
while, at upstream's own path and bytes; it is deleted, because 32 of its 36 classes subclass
an emitted class of ours and then SUPPRESS a field the class's own document states —
`Product.format_ids` was a class attribute holding `None`, hiding the inherited field, and
`core/product.json` states `format_ids` with `deprecated: true` and `x-removed-in: 4.0.0`.
`deprecated` is metadata, not absence. So in THIS package the flat words resolve to the
documents' own classes, which is what the table below tells you to port to:

| flat word | resolves here to |
|---|---|
| `adcp.Product` | `core/product.json`'s root — `format_ids` present |
| `adcp.Package` | `core/package.json`'s root — `format_ids`, `format_ids_pending`, `format_ids_to_provide` present |
| `adcp.Placement` | `core/placement.json`'s root — `format_ids` present |
| `adcp.ProductFilters`, `adcp.CreativeFilters` | their own documents' roots — `format_ids` present |
| `adcp.CreativeManifest`, `adcp.CreativeAsset` | their own documents' roots — `format_id` present |
| `adcp.Format` | `core/format.json`'s root, which the bundle marks `deprecated: true` as a whole. **Read the `adcp.Format` row below before porting**: it is the v1 named-format definition and not a canonical declaration, and which subject the flat word SHOULD denote is `adcp-client-python`'s Format-union question and is not settled by this removal |
| `adcp.types.ProductFormatDeclaration` | `core/product-format-declaration.json`'s root |
| `adcp.MediaBuyPackage`, `adcp.DeliveryCreative`, `adcp.CreateMediaBuySuccessResponse`, `adcp.UpdateMediaBuySuccessResponse`, `adcp.CreateMediaBuyErrorResponse`, `adcp.is_canonical_format_kind`, `adcp.require_canonical_format_kind`, `adcp.CanonicalFormatKindStr` | **no longer resolve.** Each raises with the reason, recorded by name in `adcp.types._adapter.__adcp_refused__` — reading 10's "a name with no schema subject gets a migration note and never a class" |
| `adcp.Creative` | `protocol/get-adcp-capabilities-response.json`'s inner `Creative`, bound because it is the only declaration of that word in this tree. **Identity `differs` and the row at the top of this section is the one to read**: the nearest identity of upstream's listed creative is `creative/list-creatives-response.json`'s `CreativesItem` at 0.96, which this package has and does not export |

Three functions and a base class went with the file and are not re-expressed anywhere:
`strip_legacy_creative_identity` (a dict walk that deleted `format_id`/`format_ids` keys),
`sanitize_canonical_schema` (the same deletion over a JSON Schema), and
`CanonicalBoundaryModel` (the base that did both on `model_dump`, `model_dump_json` and
`model_json_schema`). A payload this package serializes now carries the fields its document
states.

| upstream | this package | agreement | the difference, field by field |
|---|---|---|---|
| `adcp.Product` | **`adcp.types.core.Product`** (`core/product.json`) | 0.98 | ours is a **superset**: all 59 of their field names, plus `format_ids`. Port it as a rename and read `format_ids` |
| `adcp.Package` | **`adcp.types.core.Package`** (`core/package.json`) | 0.92 | ours is a superset: their 34, plus `format_ids`, `format_ids_pending`, `format_ids_to_provide` |
| `adcp.CreativeManifest` | **`adcp.types.core.CreativeManifest`** (`core/creative-manifest.json`) | 0.91 | ours is a superset: their 10, plus `format_id` |
| `adcp.types.ProductFormatDeclaration` | **not a rename.** Ours of that name is `core/product-format-declaration.json` and shares 10 of their 12 fields; `format_kind` and `params` are theirs alone, and five fields (`locale_policy`, `sample_render_url`, `technical_requirements_complete`, `tracker_execution_contract`, `v1_format_ref`) are the document's alone | 0.71 at best | Port by reading `core/product-format-declaration.json`. The nearest identities of ours tie at 0.75 between `core/canonical-format-option.json` and `core/creative-operation-format-declaration.json`, and a tie is not a verdict |
| `adcp.Format` | **`adcp.types.core.Format` is a different subject and must not be used as the destination.** Their `Format` carries the same 12 fields as their `ProductFormatDeclaration` — a canonical *declaration*. Ours of that name is `core/format.json`: `format_id`, `assets`, `renders`, `pricing_options`, 20 fields, and **zero** shared with theirs | 0.00 against our `Format` | Read `core/product-format-declaration.json` and `core/canonical-format-option.json` — the two documents whose identities tie at 0.75 — and pick by the fields your code uses. **This is the row where a mechanical rename silently changes the subject** |

### `ReportingWebhook` — one field upstream carries and the document does not

`adcp.types.domains.core.reporting_webhook.ReportingWebhook` has six fields.
`core/reporting-webhook.json` states five, and this package's
**`adcp.types.core.ReportingWebhook`** has exactly those five. The sixth is upstream's
`operation_id`, which the document does not mention — searched, and the document's
`properties` are `authentication`, `reporting_frequency`, `requested_metrics`, `token`, `url`.
**Destination: `adcp.types.core.ReportingWebhook`. There is no `operation_id` and no node
behind one**, so if your code sets it, it is sending a field the protocol does not define.
Agreement 0.83.

---

## §6. The instrument's undecided seven: four the bundle settles, three it does not

**`survey/migration_notes.py` reports all seven of these as `UNDECIDED`, and this section
settles four of them.** That is not the instrument being wrong: its join is an identity
comparison, and for these seven it had nothing to compare — upstream's object is a union
root, whose field set is `{"root"}` and says nothing about its subject. Reading 10 names what
decides a case like that, and it is not a stronger comparison: **"name the schema node, or
say there isn't one"**, and "every many-to-one target is decided by reading the bundle
first — whether it REFERENCES one node from the others or RESTATES it". So the four below are
decided by reading the bundle, and the three after them are left undecided with the thing
that would decide each.

**Four, decided by the document and not by the word.** Each pair's defining module on
upstream's wheel is named for a bundle document, this package compiles that same document,
and the destination is the declaration that document states — a subject match, which is the
key reading 10 allows, rather than a shared word, which is not.

| upstream | the document both sides name | this package |
|---|---|---|
| `adcp.types.AcceptancePolicyProfileIds` | `core/acceptance-policy-profile-ids.json` | **`adcp.types.core.AcceptancePolicyProfileIDs`** — the only declaration that document states. The acronym is cased differently and that is the whole difference |
| `adcp.ContextObject` | `core/context.json` | **`adcp.types.core.ContextObject`** — one declaration, same name |
| `adcp.PropertyTag` | `core/property-tag.json` | **`adcp.types.core.PropertyTag`** — one declaration, same name |
| `adcp.decisioning.capabilities.Features` | `protocol/get-adcp-capabilities-response.json` **references** `core/media-buy-features.json` — at `/properties/media_buy/properties/features/allOf/0`, read off the document, and the other four `allOf` branches are `if`/`then` conditions that declare no property | **`adcp.types.core.MediaBuyFeatures`**, from `core/media-buy-features.json`. A reference and not a restatement, so this is one subject and the destination is a rename. **With one finding attached**: upstream's class has 11 fields and the document states 10 — the extra is `canonical_creatives`, which appears in neither `core/media-buy-features.json` nor the bundled capabilities document, so no node in the pinned bundle states it. Identity agreement 0.91, and that missing 0.09 is exactly this field |

**Three this guide does not decide**, and the reason is the same for all three: a class of
ours holds the subject, the question is whether a caller needs to spell it, and reading 10
says that answer is "an EXPORT or a NAME — never a split class", which makes it
`adcp-client-python-2m5.2`'s to give and not this document's.

| upstream | the document | what a reader can do today | what would decide it |
|---|---|---|---|
| `adcp.types.GeoCountry` | `core/targeting.json`, whose only exported declaration here is `adcp.types.core.TargetingOverlay` | read the geo fields off `TargetingOverlay` | whether this package's fold of `core/targeting.json` keeps every fact the document states — in which case their `GeoCountry` is redundant — or loses one, which is a reading 1 defect in the walk and outranks this question entirely |
| `adcp.types.error_details.SupportedVersion` | `error-details/version-unsupported.json`, compiled to exactly one exported class, `adcp.types.error_details.VersionUnsupportedDetails` | read the supported versions off that class | whether the folded class is awkward enough for a caller that the inner declaration needs an export |
| `adcp.types.SyncCreativeResult` | `creative/sync-creatives-response.json`, whose exports are `SyncCreativesResponse`, `SyncCreativesSuccess`, `SyncCreativesError` and `SyncCreativesResponseSubmitted` | read the per-creative results off `SyncCreativesSuccess` | the same export decision. The nearest identity of ours agrees **0.88** and is `adcp.types._schemas.creative.sync_creatives_response.CreativesItem`, a class this package has and reading 6 does not export because it is an inner declaration |

**Those three and `Creative` in §4 are one question asked four times**: a class of ours holds
the subject at a private module, because reading 6 exports document roots and union branches
and not inner declarations. They become paths the moment the export decision is taken, and
they are written as pointers until then rather than as paths a reader would type today.

---

## §7. What this guide deliberately does not cover

**85 of the 503 names already have a class of ours holding the same identity**, and they are
not listed here on purpose: an alias for each is `adcp-client-python-82m.7`'s work, and a
migration entry beside it would be a second answer to one question. The rule that layer is
held to is reading 10's — an alias is keyed on a schema subject, never on a name — and the
consequence for a reader of this guide is that **an import spelling absent from §1 to §6 is
one the alias layer is meant to keep working**, not one nobody looked at. To see which 85,
run the instrument: they are the `ALIAS LAYER` bucket of `migration-partition.json`.

**And `GetAdcpCapabilitiesRequest` is in this set, which is the other half of §2's
correction to the README.** It raises at `adcp` and resolves at `adcp.types`, so it is a
raising *pair* and not a raising *name* — the 21st of the README's 21, and the reason §2
counts 20. It is a name upstream still has, a class of ours holds its identity, and the
alias layer is what keeps it working.

---

## §8. Member spellings — the ATTRIBUTE a caller types, not the class

**Every section above is about a NAME an application imports. This one is about an
attribute OF one, and it is the granularity the instrument's identity join cannot reach:**
the join is over a class's field set or an enumeration's value list, and our value lists are
upstream's exactly, so an enumeration whose every member a caller spells differently joins
as a clean match. Measured in the drop-in lane: **3,282 of upstream 9.6.1's own behavioural
tests failed on ONE member** — more than any class name in this guide — and the member was
`Recovery.transient`.

**Our generated members are `UPPER_SNAKE` because that is PYTHON's** — `HTTPStatus.CONTINUE`,
`Signals.SIGHUP`, `AddressFamily.AF_UNSPEC` — **and upstream's are the value pushed through
`datamodel-code-generator`'s identifier sanitiser.** `core/error.json` states the value list
`transient|correctable|terminal` and says nothing about the attribute a caller types, so neither
spelling is the document's. **This package now emits both**, as a class-body line beside the
canonical member:

```python
class Recovery(StrEnum):
    TRANSIENT = 'transient'
    transient = MemberAlias('TRANSIENT')
    ...
```

`Recovery.transient is Recovery.TRANSIENT` — the same object, not a second member.
`len(Recovery.__members__)` is 3, the value set is the document's three strings, and
`Recovery('transient')` works as it always did.

**AND THE SPELLING IS THE SANITISER'S OUTPUT, NOT THE VALUE VERBATIM — which is the one line
of this section that USED TO SEND A CALLER TO REWRITE A LINE THAT WORKS.** Where the value is
already an identifier the two coincide and the distinction is invisible. Where it is not,
upstream does not refuse it: it replaces every character outside `[0-9A-Za-z_]` with `_`,
suffixes a python keyword with `_`, and prefixes `field_` to anything that cannot begin an
identifier. So

```python
AdCPProtocol.media_buy      # upstream — and HERE, from enums/adcp-protocol.json's 'media-buy'
Background.dark_bg          # upstream — and HERE, from brand.json's 'dark-bg'
VastVersion.field_1_0       # upstream — and HERE, from '1.0'
BinaryVerdict.pass_         # upstream — and HERE, from 'pass', which a class body refuses bare
```

all resolve on this package, each `is` its `UPPER_SNAKE` member. The four clauses are read off
upstream's installed 9.6.1 wheel and reproduce **6,159 of 6,159** of its generated member
attributes, so an attribute named here is one a caller of their package actually writes.

So **for nearly every member this section owes nothing and a port needs no edit**: most member
spellings carry the value verbatim, a further set carry the sanitiser's spelling, and the rest
already ARE it (the derived spelling is itself the `UPPER_SNAKE` name — `Method.GET` and
`AuthenticationScheme.HMAC_SHA256` are the attribute on both packages, so nothing is owed and
nothing changed).

**What IS owed is the spellings the sanitiser cannot rescue, plus 2 at one node.** Each is a
real edit for a caller who typed upstream's spelling, and each has one of three reasons:

| reason | what to write instead |
|---|---|
| `no python identifier derives from the value` | the `UPPER_SNAKE` member, or the constructor |
| `a name the enumeration already resolves` | the `UPPER_SNAKE` member, or the constructor |
| `two values sanitise onto one attribute` | the string — there is no class |
| `already the canonical member name` | **nothing — unchanged** |

**`no python identifier derives from the value` — the INTEGER members, and nothing else.** A
non-string value has no attribute spelling at all on either package: upstream's generator
names such a member from the value too, and an integer cannot begin an identifier. Reading 10
names a leading digit, the empty string and pure punctuation in this class as well; the
derivation read off upstream's wheel says they are *not* in it, because `field_` rescues all
three (`'1.0'` → `field_1_0`, `'3d_render'` → `field_3d_render`), and this document records
that disagreement rather than repeating the clause.

**`a name the enumeration already resolves` — the one place this package deliberately does
NOT follow upstream's derivation.** The derived spelling is a name the enumeration already has
before any member is declared: `name`, `value`, `count`, `index`, `format`, `title`, `split`,
`center`, `capitalize`. The first two are `enum.Enum`'s own `name` and `value` descriptors, and
upstream's wheel does bind over them — `name = 'name'` appears in eight of its generated
classes — which makes `Kind.NAME.name` return the member instead of `'NAME'`: the enum protocol
broken on a class whose document says nothing about python attributes. The rest are `str`
methods a member inherits. This package refuses the spelling instead, so

```python
Kind.name                   # upstream
Kind.NAME                   # here — or Kind('name')
```

**`two values sanitise onto one attribute` — 2 spellings, at one node, and there is no
class to spell them on.** `formats/canonical/html5.json#/properties/clicktag_macro` states
`["clickTag", "clickTAG"]`, which our `UPPER_SNAKE` naming maps onto one attribute —
`CLICKTAG` for both. The row renders a `Literal['clickTag', 'clickTAG']` and no enumeration,
so this is the one place a port loses the member object as well as the spelling: the field
holds and accepts the plain strings, and both values are carried exactly as the document
writes them.

```python
ClickTagMacro.clickTag      # upstream
"clickTag"                  # here — the field is Literal['clickTag', 'clickTAG']
```

**Both tables are DERIVED and gated.** The reasons are
`codegen.lower.enum.member_aliases` over the tree a fresh run emits, and
`tests/test_the_member_spelling_is_emitted.py` partitions every member spelling across the
four reasons and the two emitted halves — verbatim and sanitised — requires this section to
name three of them in the compiler's own words, and reddens if a fifth reason is added to the
compiler and not to this document. The live counts are in
`adcp-client-python-tuuc`, not here: a figure in a porting guide goes stale on the next bundle
and a stale figure gets believed.

---

## §9. Provisional words — an alias that RECORDS upstream's spelling of an untitled node

**Every name in this section is PROVISIONAL and an application should expect to stop using
it.** It is a word upstream's wheel publishes for a node the AdCP bundle gives *no title*,
and the only reason it is bound here at all is that upstream already shipped the commitment.

`docs/plan/final-state.md` reading 10 states both halves:

> **NO ALIAS POINTS AT A NAME THIS COMPILER MINTED FROM STRUCTURE.** … such a name is
> *pending* an upstream title. Publishing an alias onto it makes a placeholder permanent and
> public …
>
> **UNLESS THE ALIAS IS UPSTREAM'S OWN PUBLISHED WORD, DECLARED DEPRECATED AND PENDING.**
> Where upstream's wheel already ships that spelling, the commitment exists and is theirs;
> an alias **records** it rather than minting it … So the alias is admissible **and the
> migration entry must say the word is PROVISIONAL** — naming the untitled node by pointer
> and the upstream ask that would title it.

**AND THE EXPORT CAME FIRST, which is reading 6's clause of 2026-11-07.** Until that clause
landed the class behind each of these words was declared privately and reachable at no public
path at all, so the alias had nothing to bind: "an EXPORT or a NAME, never a split. The alias
layer cannot reach a private name." Reading 6 now exports **an untitled inner node under its
parent's name and its key, always** — read transitively, the node's whole chain through the
document — so each word below has a surface name of ours to record itself onto. **That word
of ours is itself pending the same upstream title**; it is derived from the document's own
path and is stable under the bundle's growth, which is the property a placeholder needs, but
it is not a name the protocol chose.

| upstream's word | the untitled node | our surface name | the ask that would retire both |
|---|---|---|---|
| `PixelTrackerMethod` | `core/assets/pixel-tracker-asset.json#/properties/method` | `adcp.types.core.PixelTrackerAssetMethod` | give the enumeration at that pointer a `title` — upstream's own generator derives `PixelTrackerMethod` from the parent and the key exactly as this package does, so neither side is choosing the word and only the bundle can settle it |

```python
from adcp.types import PixelTrackerMethod          # upstream's word — PROVISIONAL
from adcp.types.core import PixelTrackerAssetMethod  # ours — also pending the title

PixelTrackerMethod is PixelTrackerAssetMethod       # True: one object, two names
```

**THE PAIR IS THE UNIT AND NEITHER HALF IS ADMISSIBLE ALONE.** The alias is declared in
`src/adcp/types/compat.py`'s `__adcp_provisional__`, which maps each word to the pointer
above, and `tests/test_the_alias_layer_is_names.py::test_every_provisional_alias_is_paired_with_its_migration_entry`
requires every entry of that mapping to appear here with its pointer and the word
`PROVISIONAL`. An alias added without an entry is a red run, not an undocumented name.

**WHAT IS NOT HERE YET, measured.** Reading 6's clause puts **1,343 inner words** on the
domain surface, and the set of upstream spellings that are now recordable against one of
them is larger than this table: **58 names** of the drop-in census (`survey/dropin_blocking.py`
on `dropin/9.6-b`) and at least **26** of upstream's flat `adcp.types.__all__` have a class
of ours at the right node and a word of ours that differs from upstream's. Deciding each of
those is the alias layer's own re-derivation — `survey/alias_surface.py`, whose committed
table was built when those rows were invisible to its join — and it is tracked rather than
guessed at here.

---

<!-- GENERATED by survey/mechanical_aliases.py -- do not edit between the fences -->

## §10. The mechanical 1:1 structural aliases

**Every row below is a PAIR, and the pair is the unit** — `docs/plan/final-state.md` reading
10: "an alias whose entry is missing is a reading 10 FAILURE and not partial credit, because
an undisclosed substitution is the exact defect this reading refused, arriving with our name
on it instead of theirs."

**WHAT MAKES THESE ROWS MECHANICAL IS THAT NOTHING WAS DECIDED.**
`survey/structural_signature.py` compares the two sides by the class's own **resolved JSON
schema** — the wire names, the optionality, the defaults, the discriminators and the
constraint keywords, canonicalised by the normalisations that file states with its reason for
each. A row is here only when the two schemas are **EQUAL**. Reading 10's "the split is
proved PER ELEMENT, never by a ratio" is the rule for identities that *differ*; here no
element differs, so there is no element to argue and no judgment was exercised. A reader who
distrusts a row distrusts a normalisation, and every one of them is named in
`survey/mechanical-9.6.1.tsv`'s own header.

**452 pairs**, from the 738 1:1 declarations the instrument
found against upstream 9.6.1 — the remainder of that bucket already resolved flat
(230 names) or is withheld for a reason stated below.

**27 rows are plain and 425 are PROVISIONAL**, and the difference
is whose word *ours* is. Upstream's word, on the left, is always theirs — that is what makes
the narrowed clause apply at all. Where the bundle **titles** our word the row is plain; where
it titles nothing at that node our word is derived from the parent and the key, so the alias
*records* upstream's commitment rather than minting one and **the row says PROVISIONAL**. The
upstream ask is the same sentence in every provisional row and is stated once here rather than
425 times: **give the node at that pointer a `title`.** Upstream's generator
derives its word from the parent and the key exactly as this package does, so neither side is
choosing it and only the bundle can settle it.

| upstream's word | our surface name | the node the document states it at | status |
|---|---|---|---|
| `A2UiBoundValue1` | `adcp.types.a2ui.A2UIBoundValueLiteralString` | `a2ui/bound-value.json#/oneOf/0` | PROVISIONAL |
| `A2UiBoundValue2` | `adcp.types.a2ui.A2UIBoundValueLiteralNumber` | `a2ui/bound-value.json#/oneOf/1` | PROVISIONAL |
| `A2UiBoundValue3` | `adcp.types.a2ui.A2UIBoundValueLiteralBoolean` | `a2ui/bound-value.json#/oneOf/2` | PROVISIONAL |
| `A2UiBoundValue4` | `adcp.types.a2ui.A2UIBoundValuePath` | `a2ui/bound-value.json#/oneOf/3` | PROVISIONAL |
| `A2UiBoundValue5` | `adcp.types.a2ui.A2UIBoundValueLiteralStringPath` | `a2ui/bound-value.json#/oneOf/4` | PROVISIONAL |
| `AccountSelection` | `adcp.types.core.AccountTimezoneCapabilityAccountSelection` | `—` | PROVISIONAL |
| `Action3` | `adcp.types.core.CanonicalMediaBuyActionRefineProposalsAction` | `—` | PROVISIONAL |
| `Action33` | `adcp.types.protocol.ValidatedPrincipalDryRunAction` | `—` | PROVISIONAL |
| `Action4` | `adcp.types.core.CanonicalMediaBuyActionSyncCreativesAction` | `—` | PROVISIONAL |
| `ActionResponse` | `adcp.types.sponsored_intelligence.SISendMessageRequestActionResponse` | `sponsored-intelligence/si-send-message-request.json#/properties/action_response` | PROVISIONAL |
| `ActivationStatus` | `adcp.types.core.ProductSignalTargetingOptionActivationStatus` | `—` | PROVISIONAL |
| `Actor` | `adcp.types.core.AccountChangeActor` | `core/account-change.json#/properties/actor` | PROVISIONAL |
| `AdcpAgentsAuthorization1` | `adcp.types.adagents.AdCPAgentsAuthorizationAuthoritativeLocation` | `adagents.json#/oneOf/0` | PROVISIONAL |
| `Adjustment` | `adcp.types.pricing_options.PriceBreakdownAdjustmentsItem` | `pricing-options/price-breakdown.json#/properties/adjustments/items` | PROVISIONAL |
| `AdjustmentMagnitudeItem` | `adcp.types.core.ReportingReliabilityStatisticsAdjustmentMagnitudeItem` | `core/reporting-reliability-statistics.json#/properties/adjustment_magnitude/items` | PROVISIONAL |
| `AdvanceTo` | `adcp.types.compliance.ComplyTestControllerRequestParamsAdvanceTo` | `—` | PROVISIONAL |
| `AffectedEntityType` | `adcp.types.core.WholesaleFeedEventWholesaleFeedBulkChangeFeedPayloadAffectedEntityType` | `—` | PROVISIONAL |
| `Aggregation` | `adcp.types.core.ReportingReportDefinitionMetricsItemAggregation` | `—` | PROVISIONAL |
| `AiActRiskClass` | `adcp.types.core.SignalDefinitionModelingAiActRiskClass` | `—` | PROVISIONAL |
| `Allocations` | `adcp.types.governance.SyncPlansRequestPlansItemBudgetAllocationsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/properties/allocations/additionalProperties` | PROVISIONAL |
| `AllowedStatus` | `adcp.types.media_buy.MediaBuyChangeTermAllowedStatusesItem` | `—` | PROVISIONAL |
| `Alternatives` | `adcp.types.media_buy.ProposalRefinementAlternatives` | `media-buy/proposal-refinement.json#/properties/alternatives` | PROVISIONAL |
| `AnimationSpeed` | `adcp.types.brand.BrandDiscoveryMotionGuidelinesAnimationSpeed` | `—` | PROVISIONAL |
| `ApprovalStatus` | `adcp.types.core.RightsConstraintApprovalStatus` | `—` | PROVISIONAL |
| `Architecture` | `adcp.types.brand.BrandDiscoveryHouseArchitecture` | `—` | PROVISIONAL |
| `Art9Basis` | `adcp.types.core.SignalDefinitionArt9Basis` | `—` | PROVISIONAL |
| `ArtifactRef` | `adcp.types.trusted_match.ContextMatchRequestArtifactRefsItem` | `trusted-match/context-match-request.json#/properties/artifact_refs/items` | PROVISIONAL |
| `AssetSource` | `adcp.types.formats.CanonicalFormatHostedAudioAssetSource` | `—` | PROVISIONAL |
| `AssetSource5` | `adcp.types.formats.CanonicalFormatNativeInFeedAssetSource` | `—` | PROVISIONAL |
| `Assignment` | `adcp.types.creative.SyncCreativesRequestAssignmentsItem` | `creative/sync-creatives-request.json#/properties/assignments/items` | PROVISIONAL |
| `AssignmentProjection` | `adcp.types.creative.ListCreativesRequestAssignmentProjection` | `—` | PROVISIONAL |
| `AttestationMode` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItemAttestationMode` | `—` | PROVISIONAL |
| `Audience` | `adcp.types.core.SignalModelingDisclosureJurisdictionsItemAudience` | `—` | PROVISIONAL |
| `AudienceScope` | `adcp.types.core.SignalDefinitionAudienceScope` | `—` | PROVISIONAL |
| `AudienceSource` | `adcp.types.enums.AudienceSource` | `—` | TITLED |
| `AudienceType` | `adcp.types.media_buy.SyncAudiencesRequestAudiencesItemAudienceType` | `—` | PROVISIONAL |
| `AudioCodec` | `adcp.types.core.VideoAssetRequirementsAudioCodecsItem` | `—` | PROVISIONAL |
| `AudioCodec2` | `adcp.types.formats.CanonicalFormatHostedAudioAudioCodecsItem` | `—` | PROVISIONAL |
| `Auth` | `adcp.types.core.GeographicPlaceResolverAuth` | `—` | PROVISIONAL |
| `AuthoritativeParty` | `adcp.types.core.ReportingDeliveryConfigurationAuthoritativeParty` | `—` | PROVISIONAL |
| `AuthorizationSummary` | `adcp.types.property.ValidatePropertyDeliveryResponseAuthorizationSummary` | `property/validate-property-delivery-response.json#/properties/authorization_summary` | PROVISIONAL |
| `AvailabilityHorizon` | `adcp.types.core.ProductOfferFiltersAvailabilityHorizon` | `core/product-offer-filters.json#/properties/availability_horizon` | PROVISIONAL |
| `AvailableReportingFrequency` | `adcp.types.enums.ReportingFrequency` | `—` | TITLED |
| `Axis` | `adcp.types.core.PrincipalDeclarationsStateExclusionsItemAxis` | `—` | PROVISIONAL |
| `BackgroundContrast` | `adcp.types.brand.BrandDiscoveryLogoPlacementBackgroundContrast` | `—` | PROVISIONAL |
| `Backgrounds` | `adcp.types.brand.BrandDiscoveryCompositionRulesBackgrounds` | `brand.json#/definitions/composition_rules/properties/backgrounds` | PROVISIONAL |
| `Bank` | `adcp.types.core.BusinessEntityBank` | `core/business-entity.json#/properties/bank` | PROVISIONAL |
| `Baseline` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetricsAudienceDistributionBaseline` | `—` | PROVISIONAL |
| `Basis` | `adcp.types.core.ReportingReliabilityStatisticsEvidenceBasis` | `—` | PROVISIONAL |
| `BatchFrequency` | `adcp.types.media_buy.CreateMediaBuyRequestArtifactWebhookBatchFrequency` | `—` | PROVISIONAL |
| `BitDepth` | `adcp.types.core.VideoAssetAudioBitDepth` | `—` | PROVISIONAL |
| `Bleed` | `adcp.types.core.BleedUniform` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/0` | PROVISIONAL |
| `Bleed1` | `adcp.types.core.BleedBottomLeftRightTop` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/1` | PROVISIONAL |
| `BodyStyle` | `adcp.types.core.VehicleItemBodyStyle` | `—` | PROVISIONAL |
| `BorderRadius` | `adcp.types.brand.BrandDiscoveryBorderRadius` | `brand.json#/definitions/border_radius` | PROVISIONAL |
| `Bounds` | `adcp.types.core.OverlayBounds` | `core/overlay.json#/properties/bounds` | PROVISIONAL |
| `BrandAgent` | `adcp.types.brand.BrandDiscoveryBrandAgent` | `brand.json#/definitions/brand_agent` | PROVISIONAL |
| `BrandAgentEntry` | `adcp.types.brand.BrandDiscoveryBrandAgentEntry` | `brand.json#/definitions/brand_agent_entry` | PROVISIONAL |
| `BrandDiscovery1` | `adcp.types.brand.AuthoritativeLocationRedirect` | `brand.json#/oneOf/0` | TITLED |
| `BrandDiscovery2` | `adcp.types.brand.HouseRedirect` | `brand.json#/oneOf/1` | TITLED |
| `BrandDiscovery3` | `adcp.types.brand.BrandAgent` | `brand.json#/oneOf/2` | TITLED |
| `BrandShapes` | `adcp.types.brand.BrandDiscoveryBrandShapes` | `brand.json#/definitions/brand_shapes` | PROVISIONAL |
| `BucketSemantics` | `adcp.types.core.SignalCoverageForecastBucketSemantics` | `—` | PROVISIONAL |
| `BudgetCappingTimezoneBasis` | `adcp.types.protocol.GetAdCPCapabilitiesResponseBudgetCappingTimezoneBasis` | `—` | TITLED |
| `BuyerReason` | `adcp.types.core.ErrorBuyerReason` | `core/error.json#/properties/buyer_reason` | PROVISIONAL |
| `ByActionSourceItem` | `adcp.types.core.DeliveryMetricsByActionSourceItem` | `core/delivery-metrics.json#/properties/by_action_source/items` | PROVISIONAL |
| `ByEventTypeItem` | `adcp.types.core.DeliveryMetricsByEventTypeItem` | `core/delivery-metrics.json#/properties/by_event_type/items` | PROVISIONAL |
| `CAEnum` | `adcp.types.core.PostalCountrySystemCASystem` | `—` | PROVISIONAL |
| `Calendar` | `adcp.types.core.ReportingReportDefinitionCalendar` | `core/reporting-report-definition.json#/properties/calendar` | PROVISIONAL |
| `CancellationFee` | `adcp.types.core.CancellationPolicyCancellationFee` | `core/cancellation-policy.json#/properties/cancellation_fee` | PROVISIONAL |
| `CancellationTerms` | `adcp.types.media_buy.CommercialTermsCancellationTerms` | `media-buy/commercial-terms.json#/properties/cancellation_terms` | PROVISIONAL |
| `CanonicalAssetSource` | `adcp.types.formats.CanonicalFormatHostedAudioAssetSource` | `—` | PROVISIONAL |
| `CanonicalCompositionModel` | `adcp.types.formats.CanonicalFormatBaseCompositionModel` | `—` | PROVISIONAL |
| `Capability` | `adcp.types.enums.CreativeAgentCapability` | `—` | TITLED |
| `CapabilityReportingDeliveryMethod` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCapabilityReportingDeliveryMethod` | `—` | TITLED |
| `ChannelAllocation` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemChannelAllocationValue` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/channel_allocation/additionalProperties` | PROVISIONAL |
| `Channels` | `adcp.types.governance.SyncPlansRequestPlansItemChannels` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels` | PROVISIONAL |
| `Claim2` | `adcp.types.brand.VerifyPropertyClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/2/properties/claim` | PROVISIONAL |
| `Claim3` | `adcp.types.brand.VerifyTrademarkClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/3/properties/claim` | PROVISIONAL |
| `ClaimedValue` | `adcp.types.creative.CreativeAuditObservationDetailsClaimedValue` | `creative/audit-observation.json#/properties/details/properties/claimed_value` | PROVISIONAL |
| `Classification` | `adcp.types.core.RegistryEventClassification` | `—` | PROVISIONAL |
| `ClassificationSource` | `adcp.types.governance.ReportedOutcomeErrorClassificationSource` | `—` | PROVISIONAL |
| `CloseReason` | `adcp.types.core.OpportunityContextCloseReason` | `—` | PROVISIONAL |
| `Codes` | `adcp.types.error_details.VendorErrorCodeRegistryVendorsValueCodesValue` | `error-details/vendor-error-codes.json#/properties/vendors/additionalProperties/properties/codes/additionalProperties` | PROVISIONAL |
| `CollectionIdentifier` | `adcp.types.core.RegistryEventCollectionIdentifier` | `core/registry-event.json#/$defs/collectionIdentifier` | PROVISIONAL |
| `ColorGuide` | `adcp.types.brand.BrandDiscoveryAssetLibraryColorGuide` | `brand.json#/definitions/asset_library/properties/color_guide` | PROVISIONAL |
| `ColorTemperature` | `adcp.types.brand.BrandDiscoveryPhotographyStyleColorTemperature` | `—` | PROVISIONAL |
| `Colors` | `adcp.types.brand.BrandDiscoveryColors` | `brand.json#/definitions/colors` | PROVISIONAL |
| `Colorway` | `adcp.types.brand.BrandDiscoveryColorway` | `brand.json#/definitions/colorway` | PROVISIONAL |
| `Component` | `adcp.types.a2ui.SIComponentCatalogComponentsItem` | `—` | PROVISIONAL |
| `CompositionModel` | `adcp.types.formats.CanonicalFormatBaseCompositionModel` | `—` | PROVISIONAL |
| `CompositionRules` | `adcp.types.brand.BrandDiscoveryCompositionRules` | `brand.json#/definitions/composition_rules` | PROVISIONAL |
| `Compression` | `adcp.types.core.AccountReportingBucketCompression` | `—` | PROVISIONAL |
| `ConfidenceInterval` | `adcp.types.core.PerformanceFeedbackAssertionEvidenceConfidenceInterval` | `core/performance-feedback-assertion.json#/properties/evidence/properties/confidence_interval` | PROVISIONAL |
| `ConnectionType` | `adcp.types.core.DownstreamConnectionRequirementConnectionType` | `—` | PROVISIONAL |
| `Consent` | `adcp.types.trusted_match.IdentityMatchRequestConsent` | `trusted-match/identity-match-request.json#/properties/consent` | PROVISIONAL |
| `ConsentScopeEnum` | `adcp.types.sponsored_intelligence.SIIdentityConsentScopeItem` | `—` | PROVISIONAL |
| `Constraint` | `adcp.types.core.CanvasConstraintConstraint` | `—` | PROVISIONAL |
| `ConsumerIdentity` | `adcp.types.core.DatasetQueryConsumerIdentitiesItem` | `core/audience-activation-method.json#/oneOf/3/properties/consumer_identities/items` | PROVISIONAL |
| `ConsumerStatus` | `adcp.types.core.ReportingConsumerStatusConsumerStatus` | `—` | PROVISIONAL |
| `Contact1` | `adcp.types.brand.BrandDiscoveryBrandContact` | `brand.json#/definitions/brand/properties/contact` | PROVISIONAL |
| `Content` | `adcp.types.core.EventCustomDataContentsItem` | `core/event-custom-data.json#/properties/contents/items` | PROVISIONAL |
| `ContentFormat` | `adcp.types.content_standards.ArtifactAssetsItemTextContentFormat` | `—` | PROVISIONAL |
| `ContextForCheckout` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoffContextForCheckout` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff/properties/context_for_checkout` | PROVISIONAL |
| `ConversionTracking` | `adcp.types.core.ProductConversionTracking` | `core/product.json#/properties/conversion_tracking` | PROVISIONAL |
| `CoreGovernanceAgent` | `adcp.types.core.AccountGovernanceAgentsItem` | `core/account.json#/properties/governance_agents/items` | PROVISIONAL |
| `CornerStyle` | `adcp.types.brand.BrandDiscoveryIconographyCornerStyle` | `—` | PROVISIONAL |
| `CostPer` | `adcp.types.core.BiddingPolicyCostPer` | `core/bidding-policy.json#/properties/cost_per` | PROVISIONAL |
| `Coverage` | `adcp.types.property.PropertyFeatureDefinitionCoverage` | `property/property-feature-definition.json#/properties/coverage` | PROVISIONAL |
| `CoverageRequirement` | `adcp.types.core.ReportingDeliveryConfigurationCoverageRequirement` | `—` | PROVISIONAL |
| `CoverageStatus` | `adcp.types.property.PropertyFeatureResultCoverageStatus` | `—` | PROVISIONAL |
| `CoversContentDigest` | `adcp.types.protocol.GetAdCPCapabilitiesResponseRequestSigningCoversContentDigest` | `—` | PROVISIONAL |
| `Cpm` | `adcp.types.media_buy.ProposalRefinementConstraintsCpm` | `media-buy/proposal-refinement.json#/properties/constraints/properties/cpm` | PROVISIONAL |
| `CreativeApprovalMode` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyCreativeApprovalMode` | `—` | PROVISIONAL |
| `CreativeSlot` | `adcp.types.core.PlacementPresentationDocumentCreativeSlot` | `core/placement-presentation.json#/properties/creative_slot` | PROVISIONAL |
| `DaastEvent` | `adcp.types.core.DAASTTrackerConstraintsDaastEvent` | `—` | PROVISIONAL |
| `DataSource` | `adcp.types.core.SignalDefinitionDataSourcesItem` | `—` | PROVISIONAL |
| `DataThroughPrecision` | `adcp.types.core.ReportingRevisionDataThroughPrecision` | `—` | PROVISIONAL |
| `Decision` | `adcp.types.governance.ReportPlanAdjustmentRequestDecision` | `—` | PROVISIONAL |
| `DeclaredBy` | `adcp.types.sponsored_intelligence.SISponsoredContextDeclaredBy` | `sponsored-intelligence/si-sponsored-context.json#/properties/declared_by` | PROVISIONAL |
| `DegreeType` | `adcp.types.core.EducationItemDegreeType` | `—` | PROVISIONAL |
| `DeliveryConfigGeneration` | `adcp.types.media_buy.GetReportingStatusResponseScopeDeliveryConfigGenerationsItem` | `media-buy/get-reporting-status-response.json#/properties/scope/properties/delivery_config_generations/items` | PROVISIONAL |
| `DeliveryMode` | `adcp.types.media_buy.CreateMediaBuyRequestArtifactWebhookDeliveryMode` | `—` | PROVISIONAL |
| `DepthOfField` | `adcp.types.brand.BrandDiscoveryPhotographyStyleDepthOfField` | `—` | PROVISIONAL |
| `DerivativeOf` | `adcp.types.core.InstallmentDerivativeOf` | `core/installment.json#/properties/derivative_of` | PROVISIONAL |
| `DestinationMode` | `adcp.types.core.ReportingDeliveryOfferingMethodDestinationModesItem` | `—` | PROVISIONAL |
| `DestinationType` | `adcp.types.core.DestinationItemDestinationType` | `—` | PROVISIONAL |
| `Detail` | `adcp.types.core.EventSourceHealthDetail` | `core/event-source-health.json#/properties/detail` | PROVISIONAL |
| `Disclaimer` | `adcp.types.brand.BrandDiscoveryBrandDisclaimersItem` | `brand.json#/definitions/brand/properties/disclaimers/items` | PROVISIONAL |
| `DisclosureCommitment` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceiptDisclosureCommitment` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt/properties/disclosure_commitment` | PROVISIONAL |
| `DisclosureObligation` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligation` | `sponsored-intelligence/si-sponsored-context.json#/properties/disclosure_obligation` | PROVISIONAL |
| `DiscriminatorItem` | `adcp.types.core.ErrorIssuesItemDiscriminatorItem` | `core/error.json#/properties/issues/items/properties/discriminator/items` | PROVISIONAL |
| `Disposition` | `adcp.types.media_buy.AcceptancePolicyRuleDisposition` | `—` | PROVISIONAL |
| `DocumentRole` | `adcp.types.error_details.VASTVersionMismatchDetailsDocumentRole` | `—` | PROVISIONAL |
| `DriftMetrics` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetrics` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics` | PROVISIONAL |
| `Effect1` | `adcp.types.core.AccountIdentityChangePreviewNonblockingImpactsItemEffect` | `—` | PROVISIONAL |
| `Elevation` | `adcp.types.brand.BrandDiscoveryElevation` | `brand.json#/definitions/elevation` | PROVISIONAL |
| `EmbeddedProvenanceItem` | `adcp.types.core.ProvenanceEmbeddedProvenanceItem` | `core/provenance.json#/properties/embedded_provenance/items` | PROVISIONAL |
| `EmploymentType` | `adcp.types.core.JobItemEmploymentType` | `—` | PROVISIONAL |
| `Escalation` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryEscalationsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/escalations/items` | PROVISIONAL |
| `EscalationRateTrend` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetricsEscalationRateTrend` | `—` | PROVISIONAL |
| `EstimationBasis` | `adcp.types.core.DeliveryMetricsOohMetricsEstimationBasis` | `—` | PROVISIONAL |
| `EvalBudget` | `adcp.types.core.EvaluatorSpecEvalBudget` | `core/evaluator-spec.json#/properties/eval_budget` | PROVISIONAL |
| `ExcludedBy` | `adcp.types.media_buy.GetProductsResponseFilterDiagnosticsExcludedByValue` | `media-buy/get-products-response.json#/properties/filter_diagnostics/properties/excluded_by/additionalProperties` | PROVISIONAL |
| `Exclusion` | `adcp.types.core.PrincipalDeclarationsStateExclusionsItem` | `core/principal-declarations-state.json#/properties/exclusions/items` | PROVISIONAL |
| `ExecutionMode` | `adcp.types.core.DemographicTargetingCapabilityAgeExecutionModesItem` | `—` | PROVISIONAL |
| `Exemplar` | `adcp.types.governance.PolicyEntryExemplar` | `governance/policy-entry.json#/$defs/exemplar` | PROVISIONAL |
| `Exemplars` | `adcp.types.governance.PolicyEntryExemplars` | `governance/policy-entry.json#/properties/exemplars` | PROVISIONAL |
| `ExpandPaginationItem` | `adcp.types.creative.ListTransformersRequestCreativeAgentExpandPaginationItem` | `creative/list-transformers-request.json#/properties/expand_pagination/items` | PROVISIONAL |
| `ExperienceLevel` | `adcp.types.core.JobItemExperienceLevel` | `—` | PROVISIONAL |
| `Facet` | `adcp.types.governance.PolicyCategoryDefinitionFacetsItem` | `governance/policy-category-definition.json#/properties/facets/items` | PROVISIONAL |
| `FailureCode` | `adcp.types.core.ReportingConsumerStatusFailureCode` | `—` | PROVISIONAL |
| `Feature` | `adcp.types.property.ValidationResultFeaturesItem` | `property/validation-result.json#/properties/features/items` | PROVISIONAL |
| `FieldModel` | `adcp.types.core.MacroDeclarationLocationField` | `—` | PROVISIONAL |
| `FieldTruncation` | `adcp.types.core.TruncationSentinelTruncation` | `core/truncation-sentinel.json#/properties/_truncation` | PROVISIONAL |
| `Fields` | `adcp.types.media_buy.FieldsItem` | `—` | PROVISIONAL |
| `FilterDiagnostics` | `adcp.types.media_buy.GetProductsResponseFilterDiagnostics` | `media-buy/get-products-response.json#/properties/filter_diagnostics` | PROVISIONAL |
| `FinalityBasis` | `adcp.types.core.ReportingRevisionFinalityBasis` | `—` | PROVISIONAL |
| `Flight` | `adcp.types.media_buy.ProposalRefinementConstraintsFlight` | `media-buy/proposal-refinement.json#/properties/constraints/properties/flight` | PROVISIONAL |
| `FollowUp` | `adcp.types.sponsored_intelligence.SITerminateSessionResponseFollowUp` | `sponsored-intelligence/si-terminate-session-response.json#/properties/follow_up` | PROVISIONAL |
| `FontFile` | `adcp.types.brand.BrandDiscoveryFontFile` | `brand.json#/definitions/font_file` | PROVISIONAL |
| `Forced` | `adcp.types.compliance.ForcedDirectiveSuccessForced` | `compliance/comply-test-controller-response.json#/oneOf/3/properties/forced` | PROVISIONAL |
| `FormatKind` | `adcp.types.core.CanonicalFormatOptionFormatKind` | `—` | PROVISIONAL |
| `Framing` | `adcp.types.brand.BrandDiscoveryPhotographyStyleFraming` | `brand.json#/definitions/photography_style/properties/framing` | PROVISIONAL |
| `Freshness` | `adcp.types.core.RegistryFeedResponseFreshness` | `core/registry-feed-response.json#/properties/freshness` | PROVISIONAL |
| `From` | `adcp.types.creative.CreativeStatusChangedWebhookTransitionFrom` | `—` | PROVISIONAL |
| `FuelType` | `adcp.types.core.VehicleItemFuelType` | `—` | PROVISIONAL |
| `GBEnum` | `adcp.types.core.PostalCountrySystemGBSystem` | `—` | PROVISIONAL |
| `GeneratedTaskStatus` | `adcp.types.enums.TaskStatus` | `—` | TITLED |
| `GetBrandIdentityField` | `adcp.types.brand.GetBrandIdentityRequestFieldsItem` | `—` | PROVISIONAL |
| `GovernanceAuthentication` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItemAuthentication` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items/properties/authentication` | PROVISIONAL |
| `GovernedAction` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemGovernedActionsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/governed_actions/items` | PROVISIONAL |
| `GradientStyle` | `adcp.types.brand.BrandDiscoveryCompositionRulesOverlaysGradientStyle` | `—` | PROVISIONAL |
| `GrantStatus` | `adcp.types.core.RightsConstraintGrantStatus` | `—` | PROVISIONAL |
| `GraphicElement` | `adcp.types.brand.BrandDiscoveryGraphicElement` | `brand.json#/definitions/graphic_element` | PROVISIONAL |
| `GraphicStyle` | `adcp.types.brand.BrandDiscoveryGraphicStyle` | `brand.json#/definitions/graphic_style` | PROVISIONAL |
| `GuidelineSeverity` | `adcp.types.brand.BrandDiscoveryGuidelineSeverity` | `—` | PROVISIONAL |
| `Handoff` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoff` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff` | PROVISIONAL |
| `HostReceipt` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceipt` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt` | PROVISIONAL |
| `Iconography` | `adcp.types.brand.BrandDiscoveryIconography` | `brand.json#/definitions/iconography` | PROVISIONAL |
| `IdentifierMatchProof` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItemIdentifierMatchProofsItem` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items/properties/identifier_match_proofs/items` | PROVISIONAL |
| `IdentityUpdates1` | `adcp.types.protocol.AccountIdentityUpdatesUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates/oneOf/1` | TITLED |
| `ImageFormat1` | `adcp.types.formats.CanonicalFormatNativeInFeedImageFormatsItem` | `—` | PROVISIONAL |
| `ImageRef` | `adcp.types.core.PlacementPresentationDocumentImageDecorationImageRef` | `core/placement-presentation.json#/definitions/image_decoration/properties/image_ref` | PROVISIONAL |
| `Immutability` | `adcp.types.core.ReportingResourceImmutability` | `—` | PROVISIONAL |
| `Impact` | `adcp.types.core.AccountIdentityChangePreviewImpact` | `core/account-identity-change-preview.json#/definitions/impact` | PROVISIONAL |
| `Impressions` | `adcp.types.media_buy.ProposalRefinementConstraintsImpressions` | `media-buy/proposal-refinement.json#/properties/constraints/properties/impressions` | PROVISIONAL |
| `IncompleteItem` | `adcp.types.signals.GetSignalsResponseIncompleteItem` | `signals/get-signals-response.json#/properties/incomplete/items` | PROVISIONAL |
| `IncompleteItem3` | `adcp.types.media_buy.ListProductsResponseIncompleteItem` | `media-buy/list-products-response.json#/properties/incomplete/items` | PROVISIONAL |
| `Issue` | `adcp.types.core.ErrorIssuesItem` | `core/error.json#/properties/issues/items` | PROVISIONAL |
| `IssueState` | `adcp.types.core.ReportingStatusIssueIssueState` | `—` | PROVISIONAL |
| `Issuer` | `adcp.types.governance.PolicyEntryIssuer` | `governance/policy-entry.json#/properties/issuer` | PROVISIONAL |
| `Jurisdiction` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligationJurisdictionsItem` | `sponsored-intelligence/si-sponsored-context.json#/properties/disclosure_obligation/properties/jurisdictions/items` | PROVISIONAL |
| `KeepMode` | `adcp.types.media_buy.BuildCreativeVariantSuccessKeepModeApplied` | `—` | PROVISIONAL |
| `KeywordTargetsAddItem` | `adcp.types.core.KeywordTarget` | `core/keyword-target.json#` | TITLED |
| `LandingPage` | `adcp.types.enums.LandingPageRequirement` | `—` | TITLED |
| `LatencyPercentiles` | `adcp.types.core.ReportingReliabilityStatisticsLatencyPercentiles` | `core/reporting-reliability-statistics.json#/definitions/LatencyPercentiles` | PROVISIONAL |
| `Layer` | `adcp.types.core.PlacementPresentationDocumentLayer` | `—` | PROVISIONAL |
| `LegacyPostalCodeSystem` | `adcp.types.enums.CountryFusedPostalCodeSystem` | `—` | TITLED |
| `LegacyProposalTotalBudgetGuidance` | `adcp.types.core.ProposalTotalBudgetGuidance` | `core/proposal.json#/properties/total_budget_guidance` | PROVISIONAL |
| `Level` | `adcp.types.core.EducationItemLevel` | `—` | PROVISIONAL |
| `LicenseType` | `adcp.types.brand.BrandDiscoveryTrademarkLicenseType` | `—` | PROVISIONAL |
| `ListCreativesField` | `adcp.types.brand.GetBrandIdentityRequestFieldsItem` | `—` | PROVISIONAL |
| `ListingType` | `adcp.types.core.RealEstateItemListingType` | `—` | PROVISIONAL |
| `LocalizationUnavailable` | `adcp.types.creative.ListCreativesResponseCreativesItemLocalizationUnavailable` | `creative/list-creatives-response.json#/properties/creatives/items/properties/localization_unavailable` | PROVISIONAL |
| `LockupType` | `adcp.types.brand.BrandDiscoveryMarkLockupLockupType` | `—` | PROVISIONAL |
| `LogoPlacement` | `adcp.types.brand.BrandDiscoveryLogoPlacement` | `brand.json#/definitions/logo_placement` | PROVISIONAL |
| `ME` | `adcp.types.core.PostalCountrySystemUSSystem` | `—` | PROVISIONAL |
| `MappingStatus` | `adcp.types.core.MacroProcessingCapabilityMappingStatus` | `—` | PROVISIONAL |
| `MatchKey` | `adcp.types.core.SignalDefinitionOnboarderMatchKeysItem` | `—` | PROVISIONAL |
| `MaterialStage` | `adcp.types.core.DeadlinePolicyMaterialStagesItem` | `core/deadline-policy.json#/properties/material_stages/items` | PROVISIONAL |
| `MaxSpend` | `adcp.types.media_buy.BuildCreativeRequestMaxSpend` | `media-buy/build-creative-request.json#/properties/max_spend` | PROVISIONAL |
| `MediaBuyDeliveryStatus` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemStatus` | `—` | PROVISIONAL |
| `Methodology` | `adcp.types.core.SignalDefinitionMethodology` | `—` | PROVISIONAL |
| `Metric` | `adcp.types.compliance.ComplyTestControllerRequestParamsMetricsItem` | `compliance/comply-test-controller-request.json#/properties/params/properties/metrics/items` | PROVISIONAL |
| `Metro` | `adcp.types.trusted_match.ContextMatchRequestGeoMetro` | `trusted-match/context-match-request.json#/properties/geo/properties/metro` | PROVISIONAL |
| `Mileage` | `adcp.types.core.VehicleItemMileage` | `core/vehicle-item.json#/properties/mileage` | PROVISIONAL |
| `MinimumSize` | `adcp.types.brand.BrandDiscoveryLogoUsageRuleMinimumSize` | `brand.json#/definitions/logo_usage_rule/properties/minimum_size` | PROVISIONAL |
| `MismatchCode` | `adcp.types.core.ReportingConsumerStatusMismatchCode` | `—` | PROVISIONAL |
| `MismatchReason` | `adcp.types.error_details.VASTVersionMismatchDetailsMismatchReason` | `—` | PROVISIONAL |
| `MixTargets` | `adcp.types.governance.SyncPlansRequestPlansItemChannelsMixTargetsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels/properties/mix_targets/additionalProperties` | PROVISIONAL |
| `Modality` | `adcp.types.core.EducationItemModality` | `—` | PROVISIONAL |
| `Model` | `adcp.types.trusted_match.OfferPriceModel` | `—` | PROVISIONAL |
| `ModuleType` | `adcp.types.core.JavaScriptAssetRequirementsModuleType` | `—` | PROVISIONAL |
| `MotionGuidelines` | `adcp.types.brand.BrandDiscoveryMotionGuidelines` | `brand.json#/definitions/motion_guidelines` | PROVISIONAL |
| `NativeCommitEvidence` | `adcp.types.core.ReportingVerificationNativeCommitEvidence` | `core/reporting-verification.json#/properties/native_commit_evidence` | PROVISIONAL |
| `NotificationAuthentication` | `adcp.types.core.NotificationConfigAuthentication` | `core/notification-config.json#/properties/authentication` | PROVISIONAL |
| `ObligationCounts` | `adcp.types.media_buy.GetReportingStatusResponseObligationCounts` | `media-buy/get-reporting-status-response.json#/properties/obligation_counts` | PROVISIONAL |
| `ObservedThrough` | `adcp.types.core.ReportingVerificationNativeCommitEvidenceObservedThrough` | `—` | PROVISIONAL |
| `Onboarder` | `adcp.types.core.SignalDefinitionOnboarder` | `core/signal-definition.json#/properties/onboarder` | PROVISIONAL |
| `Operator` | `adcp.types.core.PackageSignalTargetingGroupOperator` | `—` | PROVISIONAL |
| `Option` | `adcp.types.core.TransformerParamOptionsItem` | `core/transformer-param.json#/properties/options/items` | PROVISIONAL |
| `Ordering` | `adcp.types.brand.BrandDiscoveryMarkLockupOrdering` | `—` | PROVISIONAL |
| `Orientation1` | `adcp.types.brand.BrandDiscoveryGraphicElementOrientation` | `—` | PROVISIONAL |
| `Origin` | `adcp.types.error_details.PolicyViolationDetailsOrigin` | `—` | PROVISIONAL |
| `OriginalError` | `adcp.types.error_details.StaleResponseDetailsOriginalError` | `error-details/stale-response.json#/properties/original_error` | PROVISIONAL |
| `Outcome` | `adcp.types.core.AttestationEvaluationOutcome` | `—` | PROVISIONAL |
| `OutcomeState` | `adcp.types.governance.ReportPlanOutcomeResponseOutcomeState` | `—` | PROVISIONAL |
| `OutputFormat` | `adcp.types.enums.PreviewOutputFormat` | `—` | TITLED |
| `OverlayUnit` | `adcp.types.core.OverlayBoundsUnit` | `—` | PROVISIONAL |
| `Overlays` | `adcp.types.brand.BrandDiscoveryCompositionRulesOverlays` | `brand.json#/definitions/composition_rules/properties/overlays` | PROVISIONAL |
| `Package` | `adcp.types.governance.ReportPlanOutcomeRequestSellerResponsePackagesItem` | `governance/report-plan-outcome-request.json#/properties/seller_response/properties/packages/items` | PROVISIONAL |
| `Pagination` | `adcp.types.creative.GetCreativeDeliveryResponsePagination` | `creative/get-creative-delivery-response.json#/properties/pagination` | PROVISIONAL |
| `Palette` | `adcp.types.brand.BrandDiscoveryAssetLibraryColorGuidePalettesItem` | `brand.json#/definitions/asset_library/properties/color_guide/properties/palettes/items` | PROVISIONAL |
| `Panel` | `adcp.types.core.DeliveryMetricsOohMetricsPanelsItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/panels/items` | PROVISIONAL |
| `Parameters` | `adcp.types.pricing_options.CPPPricingOptionParameters` | `pricing-options/cpp-option.json#/properties/parameters` | PROVISIONAL |
| `ParentMatchBehavior` | `adcp.types.core.SignalDefinitionTaxonomyParentMatchBehavior` | `—` | PROVISIONAL |
| `Path` | `adcp.types.core.RemoveTargetingSetValuesPath` | `—` | PROVISIONAL |
| `Payload1` | `adcp.types.core.RegistryEventPropertyStalePropertyPayload` | `core/registry-event.json#/oneOf/3/properties/payload` | PROVISIONAL |
| `People` | `adcp.types.brand.BrandDiscoveryPhotographyStyleSubjectPeople` | `brand.json#/definitions/photography_style/properties/subject/properties/people` | PROVISIONAL |
| `PeriodAnchorPolicy` | `adcp.types.core.ReportingScheduleOfferingPeriodAnchorPolicy` | `—` | PROVISIONAL |
| `PeriodTimezonePolicy` | `adcp.types.core.ReportingScheduleOfferingPeriodTimezonePolicy` | `—` | PROVISIONAL |
| `Phase` | `adcp.types.core.OpportunityContextPhase` | `—` | PROVISIONAL |
| `PhotographyStyle` | `adcp.types.brand.BrandDiscoveryPhotographyStyle` | `brand.json#/definitions/photography_style` | PROVISIONAL |
| `Platform` | `adcp.types.core.AppItemPlatform` | `—` | PROVISIONAL |
| `PolicyRef` | `adcp.types.media_buy.AcceptancePolicyProfilePolicyRefsItem` | `media-buy/acceptance-policy-profile.json#/properties/policy_refs/items` | PROVISIONAL |
| `PortfolioEntry` | `adcp.types.brand.BrandDiscoveryPortfolioEntry` | `brand.json#/definitions/portfolio_entry` | PROVISIONAL |
| `PostalArea111` | `adcp.types.core.PostalAreaCountrySystemValues` | `core/postal-area.json#/anyOf/0` | PROVISIONAL |
| `PostalArea2` | `adcp.types.core.PostalAreaWithFusedSystem` | `core/postal-area.json#/anyOf/1` | TITLED |
| `PreOnboardingPrecisionLevel` | `adcp.types.core.SignalDefinitionOnboarderPreOnboardingPrecisionLevel` | `—` | PROVISIONAL |
| `PreferredPosition` | `adcp.types.brand.BrandDiscoveryLogoPlacementPreferredPosition` | `—` | PROVISIONAL |
| `Presence` | `adcp.types.core.SignalForecastDimensionPresence` | `—` | PROVISIONAL |
| `ProducerIdentity` | `adcp.types.core.ReportingDeliveryOfferingMethodProducerIdentity` | `core/reporting-delivery-offering.json#/properties/method/properties/producer_identity` | PROVISIONAL |
| `ProductChangeMap1` | `adcp.types.core.ProductChangeMapValue` | `—` | PROVISIONAL |
| `ProductFocus` | `adcp.types.brand.BrandDiscoveryPhotographyStyleSubjectProductFocus` | `—` | PROVISIONAL |
| `ProductFormatSellerPreference` | `adcp.types.core.ProductFormatDeclarationSellerPreference` | `—` | PROVISIONAL |
| `ProductResponseField` | `adcp.types.media_buy.ProductResponseFieldsItem` | `—` | PROVISIONAL |
| `ProductionStatus` | `adcp.types.core.ReportingObligationProductionStatus` | `—` | PROVISIONAL |
| `PropagationSurface` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyPropagationSurfacesItem` | `—` | PROVISIONAL |
| `PropertyFeature` | `adcp.types.property.PropertyFeature` | `property/property-feature.json#` | TITLED |
| `PropertyIdentifier` | `adcp.types.core.PlacementDefinitionIdentifiersItem` | `core/placement-definition.json#/properties/identifiers/items` | PROVISIONAL |
| `PropertySource` | `adcp.types.core.RegistryEventPropertySource` | `—` | PROVISIONAL |
| `ProvenanceRequirements` | `adcp.types.core.CreativePolicyProvenanceRequirements` | `core/creative-policy.json#/properties/provenance_requirements` | PROVISIONAL |
| `Provider` | `adcp.types.content_standards.ArtifactAssetAccessServiceAccountProvider` | `—` | PROVISIONAL |
| `Proximity` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligationProximity` | `—` | PROVISIONAL |
| `PublisherEntry` | `adcp.types.aao.AAODirectoryAgentPublishersInverseLookupResponsePublisherEntry` | `aao/agent-publishers.json#/definitions/PublisherEntry` | PROVISIONAL |
| `Purpose` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItemPurpose` | `—` | PROVISIONAL |
| `QuartileData` | `adcp.types.core.DeliveryMetricsQuartileData` | `core/delivery-metrics.json#/properties/quartile_data` | PROVISIONAL |
| `QuerySummary` | `adcp.types.creative.ListCreativesResponseQuerySummary` | `creative/list-creatives-response.json#/properties/query_summary` | PROVISIONAL |
| `Range` | `adcp.types.protocol.CreativeFeaturesItemRange` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/property_features/items/properties/range` | PROVISIONAL |
| `Readiness` | `adcp.types.core.ReportingDeliveryReadyWebhookReadiness` | `—` | PROVISIONAL |
| `RealEstateUnit` | `adcp.types.core.RealEstateItemAreaUnit` | `—` | PROVISIONAL |
| `Realism` | `adcp.types.brand.BrandDiscoveryPhotographyStyleRealism` | `—` | PROVISIONAL |
| `RecommendedAction` | `adcp.types.core.ReportingStatusIssueRecommendedAction` | `—` | PROVISIONAL |
| `ReconciliationStatus` | `adcp.types.core.ReportingObligationReconciliationStatus` | `—` | PROVISIONAL |
| `Rectangle` | `adcp.types.core.PlacementPresentationDocumentRectangle` | `core/placement-presentation.json#/definitions/rectangle` | PROVISIONAL |
| `RedirectReason` | `adcp.types.brand.HouseRedirectRedirectReason` | `—` | PROVISIONAL |
| `ReferenceMutability` | `adcp.types.formats.CanonicalFormatBaseReferenceMutability` | `—` | PROVISIONAL |
| `RegistrationTask` | `adcp.types.protocol.CapabilityChangeNotificationsSupportedRegistrationTask` | `—` | PROVISIONAL |
| `RegulatoryBasi` | `adcp.types.governance.AttributeDefinitionRegulatoryBasisItem` | `governance/attribute-definition.json#/properties/regulatory_basis/items` | PROVISIONAL |
| `RegulatoryFramework` | `adcp.types.governance.PolicyCategoryDefinitionRegulatoryFrameworksItem` | `governance/policy-category-definition.json#/properties/regulatory_frameworks/items` | PROVISIONAL |
| `RelatedCollection` | `adcp.types.core.CollectionRelatedCollectionsItem` | `core/collection.json#/properties/related_collections/items` | PROVISIONAL |
| `Relationship` | `adcp.types.brand.BrandDiscoveryPropertyRelationship` | `—` | PROVISIONAL |
| `RelationshipKind` | `adcp.types.core.IndicatorsChangedWebhookRelationshipKind` | `—` | PROVISIONAL |
| `RelationshipTrust` | `adcp.types.brand.SearchBrandsResponseSearchBrandResultRelationshipTrust` | `—` | PROVISIONAL |
| `RemovalReason` | `adcp.types.core.WholesaleFeedEventRemovalReason` | `—` | PROVISIONAL |
| `Renders` | `adcp.types.core.RendersItemDimensions` | `core/format.json#/properties/renders/items/oneOf/0` | PROVISIONAL |
| `Renders1` | `adcp.types.core.RendersItemParametersFromFormatId` | `core/format.json#/properties/renders/items/oneOf/1` | PROVISIONAL |
| `ReportCalendarTimezoneBasis` | `adcp.types.core.ReportingReportDefinitionReportCalendarTimezoneBasis` | `—` | TITLED |
| `ReportingAuthoritativeParty` | `adcp.types.core.ReportingDeliveryConfigurationAuthoritativeParty` | `—` | PROVISIONAL |
| `ReportingConsumerFailureCode` | `adcp.types.core.ReportingConsumerStatusFailureCode` | `—` | PROVISIONAL |
| `ReportingConsumerMismatchCode` | `adcp.types.core.ReportingConsumerStatusMismatchCode` | `—` | PROVISIONAL |
| `ReportingConsumerStatusValue` | `adcp.types.core.ReportingConsumerStatusConsumerStatus` | `—` | PROVISIONAL |
| `ReportingDeliveryConfigLifecycleState` | `adcp.types.core.ReportingDeliveryConfigurationStateReportingDeliveryConfigLifecycleState` | `—` | PROVISIONAL |
| `ReportingFeedPurpose` | `adcp.types.core.ReportingDeliveryOfferingReportingFeedPurpose` | `—` | TITLED |
| `ReportingIssueRecommendedAction` | `adcp.types.core.ReportingStatusIssueRecommendedAction` | `—` | PROVISIONAL |
| `ReportingIssueState` | `adcp.types.core.ReportingStatusIssueIssueState` | `—` | PROVISIONAL |
| `ReportingMode` | `adcp.types.core.DemographicReportingCapabilityAgeReportingModesItem` | `—` | PROVISIONAL |
| `ReportingObligationCounts` | `adcp.types.media_buy.SuccessfulLookupObligationCounts` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/obligation_counts` | PROVISIONAL |
| `ReportingOrchestration` | `adcp.types.core.ReportingDeliveryMethodReportingOrchestration` | `—` | TITLED |
| `ReportingPeriod` | `adcp.types.creative.GetCreativeDeliveryResponseReportingPeriod` | `creative/get-creative-delivery-response.json#/properties/reporting_period` | PROVISIONAL |
| `ReportingScheduleAlignment` | `adcp.types.core.ReportingScheduleReportingScheduleAlignment` | `—` | TITLED |
| `ReportingStatusView` | `adcp.types.media_buy.GetReportingStatusRequestReportingStatusView` | `—` | TITLED |
| `RequestType` | `adcp.types.creative.PreviewCreativeRequestRequestType` | `—` | PROVISIONAL |
| `RequiredGeoTargetingItem` | `adcp.types.core.ProductFiltersRequiredGeoTargetingItem` | `core/product-filters.json#/properties/required_geo_targeting/items` | PROVISIONAL |
| `Requirement` | `adcp.types.property.ValidationResultFeaturesItemRequirement` | `property/validation-result.json#/properties/features/items/properties/requirement` | PROVISIONAL |
| `ResolutionModel` | `adcp.types.core.SignalTargetingRulesResolutionModel` | `—` | PROVISIONAL |
| `ResolvedPolicy` | `adcp.types.governance.SyncPlansResponsePlansItemResolvedPoliciesItem` | `governance/sync-plans-response.json#/properties/plans/items/properties/resolved_policies/items` | PROVISIONAL |
| `ResponsibleParty` | `adcp.types.core.ReportingStatusIssueResponsibleParty` | `—` | PROVISIONAL |
| `Responsive` | `adcp.types.core.FormatRendersItemDimensionsResponsive` | `core/format.json#/properties/renders/items/properties/dimensions/properties/responsive` | TITLED |
| `Result` | `adcp.types.core.ProvenanceVerificationItemResult` | `—` | PROVISIONAL |
| `ResultEntry1` | `adcp.types.brand.VerifyBrandClaimsResultSuccess` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/0` | TITLED |
| `ResultEntry2` | `adcp.types.brand.VerifyBrandClaimsResultError` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/1` | TITLED |
| `ResultKind` | `adcp.types.creative.ValidateInputResultResultKind` | `—` | PROVISIONAL |
| `RevokedPublisherDomain` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain1` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain2` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain3` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain4` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain5` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `RevokedPublisherDomain6` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | PROVISIONAL |
| `Right` | `adcp.types.core.SignalDefinitionDataSubjectRightsChannelsItemRightsItem` | `—` | PROVISIONAL |
| `RightsAgent` | `adcp.types.brand.BrandDiscoveryRightsAgent` | `brand.json#/definitions/rights_agent` | PROVISIONAL |
| `RightsAttestations` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyRightsAttestations` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/rights_attestations` | PROVISIONAL |
| `Roas` | `adcp.types.core.BiddingPolicyRoas` | `core/bidding-policy.json#/properties/roas` | PROVISIONAL |
| `Role2` | `adcp.types.core.ReferenceAssetRole` | `—` | PROVISIONAL |
| `RotationMode` | `adcp.types.core.CreativeAssignmentRotationMode` | `—` | PROVISIONAL |
| `Salary` | `adcp.types.core.JobItemSalary` | `core/job-item.json#/properties/salary` | PROVISIONAL |
| `Sandbox` | `adcp.types.core.HTMLAssetRequirementsSandbox` | `—` | PROVISIONAL |
| `Scale` | `adcp.types.brand.BrandDiscoverySpacingScale` | `brand.json#/definitions/spacing/properties/scale` | PROVISIONAL |
| `Scheme` | `adcp.types.enums.AuthenticationScheme` | `—` | TITLED |
| `Scope1` | `adcp.types.brand.BrandDiscoveryAuthorizedOperatorScopesItem` | `—` | PROVISIONAL |
| `ScopeFromBillingNotSupported` | `adcp.types.error_details.BillingNotSupportedDetailsScope` | `—` | PROVISIONAL |
| `ScopeFromDownstreamConnectionRequirement` | `adcp.types.core.DownstreamConnectionRequirementScope` | `—` | PROVISIONAL |
| `ScopeFromRateLimited` | `adcp.types.error_details.RateLimitedDetailsScope` | `—` | PROVISIONAL |
| `SealedCredential` | `adcp.types.trusted_match.IdentityMatchRequestSealedCredentialsItem` | `trusted-match/identity-match-request.json#/properties/sealed_credentials/items` | PROVISIONAL |
| `Security` | `adcp.types.core.WebhookAssetSecurity` | `core/assets/webhook-asset.json#/properties/security` | PROVISIONAL |
| `SeedSource` | `adcp.types.core.SignalDefinitionModelingSeedSource` | `core/signal-definition.json#/properties/modeling/properties/seed_source` | PROVISIONAL |
| `Segment` | `adcp.types.creative.VideoBriefSegmentsItem` | `creative/video-brief.json#/properties/segments/items` | PROVISIONAL |
| `Selector` | `adcp.types.core.RemoveTargetingSetValuesSelector` | `core/targeting-modification.json#/oneOf/1/properties/selector` | PROVISIONAL |
| `SellerPreference` | `adcp.types.core.ProductFormatDeclarationSellerPreference` | `—` | PROVISIONAL |
| `Semantics` | `adcp.types.media_buy.GetProductsResponseFilterDiagnosticsSemantics` | `—` | PROVISIONAL |
| `Sentiment` | `adcp.types.trusted_match.ContextMatchRequestContextSignalsSentiment` | `—` | PROVISIONAL |
| `ServingPolicy` | `adcp.types.formats.CanonicalFormatCoordinatedPlacementsComponentsItemServingPolicy` | `—` | PROVISIONAL |
| `Severity` | `adcp.types.core.DiagnosticIssueSeverity` | `—` | PROVISIONAL |
| `ShippingAddress` | `adcp.types.sponsored_intelligence.SIIdentityUserShippingAddress` | `sponsored-intelligence/si-identity.json#/properties/user/properties/shipping_address` | PROVISIONAL |
| `SiSponsoredContextDeclaredBy` | `adcp.types.sponsored_intelligence.SISponsoredContextDeclaredBy` | `sponsored-intelligence/si-sponsored-context.json#/properties/declared_by` | PROVISIONAL |
| `SignalCondition4` | `adcp.types.media_buy.BuildCreativeRequestSignalConditionsItem` | `media-buy/build-creative-request.json#/properties/signal_conditions/items` | PROVISIONAL |
| `SignalType` | `adcp.types.enums.SignalAvailabilityType` | `—` | TITLED |
| `Snapshot` | `adcp.types.creative.ListCreativesResponseCreativesItemSnapshot` | `creative/list-creatives-response.json#/properties/creatives/items/properties/snapshot` | PROVISIONAL |
| `SortApplied` | `adcp.types.creative.ListCreativesResponseQuerySummarySortApplied` | `creative/list-creatives-response.json#/properties/query_summary/properties/sort_applied` | PROVISIONAL |
| `Source` | `adcp.types.core.ErrorSource` | `—` | PROVISIONAL |
| `SourceAdcpVersion` | `adcp.types.media_buy.RequestProposalsResponsePurchaseContinuationLegacyCreateSourceAdcpVersion` | `—` | PROVISIONAL |
| `Spacing` | `adcp.types.brand.BrandDiscoverySpacing` | `brand.json#/definitions/spacing` | PROVISIONAL |
| `Specification` | `adcp.types.core.ProductProductCardDetailedSpecificationsItem` | `core/product.json#/properties/product_card_detailed/properties/specifications/items` | PROVISIONAL |
| `Spot` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsSpot` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/spot` | PROVISIONAL |
| `StandardEnum` | `adcp.types.sponsored_intelligence.SICapabilitiesComponentsStandardItem` | `—` | PROVISIONAL |
| `StartingPosition` | `adcp.types.account.ListAccountChangesRequestStartingPosition` | `—` | PROVISIONAL |
| `Status46` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceiptDisclosureCommitmentStatus` | `—` | PROVISIONAL |
| `Status51` | `adcp.types.governance.SyncPlansResponsePlansItemCategoriesItemStatus` | `—` | PROVISIONAL |
| `StatusFromDownstreamConnectionRequirement` | `adcp.types.core.DownstreamConnectionRequirementStatus` | `—` | PROVISIONAL |
| `StatusFromMacroResolutionResult` | `adcp.types.core.MacroResolutionResultStatus` | `—` | PROVISIONAL |
| `StatusSummary` | `adcp.types.creative.ListCreativesResponseStatusSummary` | `creative/list-creatives-response.json#/properties/status_summary` | PROVISIONAL |
| `Statuses` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryStatuses` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/statuses` | PROVISIONAL |
| `Storyboard` | `adcp.types.core.RegistryEventCompliancePayloadStoryboardsItem` | `core/registry-event.json#/$defs/compliancePayload/properties/storyboards/items` | PROVISIONAL |
| `StoryboardStatus` | `adcp.types.core.RegistryEventStoryboardStatus` | `—` | PROVISIONAL |
| `StringArray` | `adcp.types.core.StringArray` | `—` | PROVISIONAL |
| `StrokeStyle` | `adcp.types.brand.BrandDiscoveryGraphicStyleStrokeStyle` | `—` | PROVISIONAL |
| `Structural` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural` | PROVISIONAL |
| `Style` | `adcp.types.brand.BrandDiscoveryFontFileStyle` | `—` | PROVISIONAL |
| `Style1` | `adcp.types.brand.BrandDiscoveryIconographyStyle` | `—` | PROVISIONAL |
| `Style2` | `adcp.types.brand.BrandDiscoveryCompositionRulesTextureStyle` | `—` | PROVISIONAL |
| `StyleType` | `adcp.types.brand.BrandDiscoveryGraphicStyleStyleType` | `—` | PROVISIONAL |
| `Subject` | `adcp.types.brand.BrandDiscoveryPhotographyStyleSubject` | `brand.json#/definitions/photography_style/properties/subject` | PROVISIONAL |
| `SupportedChange` | `adcp.types.protocol.AccountIdentityUpdatesSupportedSupportedChangesItem` | `—` | PROVISIONAL |
| `SupportedDeliveryMethod` | `adcp.types.core.AttestationCapabilitiesSupportedDeliveryMethodsItem` | `—` | PROVISIONAL |
| `SupportedDimension` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyProposalRefinementSupportedDimensionsItem` | `—` | PROVISIONAL |
| `SupportedIdentifierType` | `adcp.types.protocol.SupportedHashedIdentifiersItem` | `—` | PROVISIONAL |
| `SupportedPresenceMode` | `adcp.types.core.ProductAudienceEvidenceRequirementsEvidencePresence` | `—` | PROVISIONAL |
| `SupportedRequirementMode` | `adcp.types.core.ProductAudienceEvidenceRequirementsRequirementMode` | `—` | PROVISIONAL |
| `SupportedScope` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyBudgetCappingSupportedScopesItem` | `—` | PROVISIONAL |
| `SupportedSection` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpPrincipalSupportedSectionsItem` | `—` | PROVISIONAL |
| `SyncGovernanceGovernanceAgent` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItem` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items` | PROVISIONAL |
| `Target` | `adcp.types.creative.ValidateInputResultTarget` | `creative/validate-input-result.json#/properties/target` | PROVISIONAL |
| `TaskStatus` | `adcp.types.enums.TaskStatus` | `—` | TITLED |
| `TerminationContext` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContext` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context` | PROVISIONAL |
| `Terms` | `adcp.types.core.InsertionOrderTerms` | `core/insertion-order.json#/properties/terms` | PROVISIONAL |
| `TextEntrance` | `adcp.types.brand.BrandDiscoveryMotionGuidelinesTextEntrance` | `—` | PROVISIONAL |
| `TextTransform` | `adcp.types.brand.BrandDiscoveryTypeScaleEntryTextTransform` | `—` | PROVISIONAL |
| `Texture` | `adcp.types.brand.BrandDiscoveryCompositionRulesTexture` | `brand.json#/definitions/composition_rules/properties/texture` | PROVISIONAL |
| `Thresholds` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetricsThresholds` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics/properties/thresholds` | PROVISIONAL |
| `TimeBasedView` | `adcp.types.core.DeliveryMetricsTimeBasedViewsItem` | `core/delivery-metrics.json#/properties/time_based_views/items` | PROVISIONAL |
| `TimeRange` | `adcp.types.content_standards.GetMediaBuyArtifactsRequestTimeRange` | `content-standards/get-media-buy-artifacts-request.json#/properties/time_range` | PROVISIONAL |
| `TimeUnit` | `adcp.types.pricing_options.TimeBasedPricingOptionParametersTimeUnit` | `—` | PROVISIONAL |
| `Timing` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligationTiming` | `—` | PROVISIONAL |
| `TmpxProviders` | `adcp.types.trusted_match.IdentityMatchResponseRouterPublisherTmpxProvidersValue` | `trusted-match/identity-match-response.json#/properties/tmpx_providers/additionalProperties` | PROVISIONAL |
| `TotalBudget` | `adcp.types.core.InsertionOrderTermsTotalBudget` | `core/insertion-order.json#/properties/terms/properties/total_budget` | PROVISIONAL |
| `TotalBudgetGuidance` | `adcp.types.core.ProposalTotalBudgetGuidance` | `core/proposal.json#/properties/total_budget_guidance` | PROVISIONAL |
| `Tracks` | `adcp.types.core.RegistryEventCompliancePayloadTracksValue` | `—` | PROVISIONAL |
| `Trademark` | `adcp.types.brand.BrandDiscoveryTrademark` | `brand.json#/definitions/trademark` | PROVISIONAL |
| `TransactionIntent` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContextTransactionIntent` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context/properties/transaction_intent` | PROVISIONAL |
| `TranscriptFormat` | `adcp.types.content_standards.AssetsItemAudioTranscriptFormat` | `—` | PROVISIONAL |
| `TranscriptSource` | `adcp.types.content_standards.ArtifactAssetsItemVideoTranscriptSource` | `—` | PROVISIONAL |
| `TranscriptSource1` | `adcp.types.content_standards.ArtifactAssetsItemAudioTranscriptSource` | `—` | PROVISIONAL |
| `TransitionStyle` | `adcp.types.brand.BrandDiscoveryMotionGuidelinesTransitionStyle` | `—` | PROVISIONAL |
| `Transmission` | `adcp.types.core.VehicleItemTransmission` | `—` | PROVISIONAL |
| `Trust` | `adcp.types.core.BrandResponseAuthorizationResultTrust` | `—` | PROVISIONAL |
| `Type1` | `adcp.types.brand.BrandDiscoveryGraphicElementType` | `—` | PROVISIONAL |
| `Type2` | `adcp.types.brand.BrandDiscoveryAssetLibraryType` | `—` | PROVISIONAL |
| `TypeScale` | `adcp.types.brand.BrandDiscoveryVisualGuidelinesTypeScale` | `brand.json#/definitions/visual_guidelines/properties/type_scale` | PROVISIONAL |
| `TypeScaleEntry` | `adcp.types.brand.BrandDiscoveryTypeScaleEntry` | `brand.json#/definitions/type_scale_entry` | PROVISIONAL |
| `TypesAllowedEnum` | `adcp.types.brand.BrandDiscoveryCompositionRulesBackgroundsTypesAllowedItem` | `—` | PROVISIONAL |
| `UnavailableBehavior` | `adcp.types.core.MacroDeclarationUnavailableBehavior` | `—` | PROVISIONAL |
| `UnavailableReason` | `adcp.types.core.AccountChangeRepairUnavailableReason` | `—` | PROVISIONAL |
| `UnknownHandling` | `adcp.types.core.DemographicTargetingCapabilityAgeUnknownHandling` | `—` | PROVISIONAL |
| `Usage` | `adcp.types.brand.BrandDiscoveryBrandShapesUsage` | `brand.json#/definitions/brand_shapes/properties/usage` | PROVISIONAL |
| `Usage1` | `adcp.types.brand.BrandDiscoveryIconographyUsage` | `brand.json#/definitions/iconography/properties/usage` | PROVISIONAL |
| `User` | `adcp.types.sponsored_intelligence.SIIdentityUser` | `sponsored-intelligence/si-identity.json#/properties/user` | PROVISIONAL |
| `V1CanonicalDimensions` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructuralDimensions` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural/properties/dimensions` | PROVISIONAL |
| `V1CanonicalGlobPattern` | `adcp.types.registries.V1PatternFormatIdGlob` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/0` | PROVISIONAL |
| `V1CanonicalStructural` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural` | PROVISIONAL |
| `V1CanonicalStructuralPattern` | `adcp.types.registries.V1PatternStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1` | PROVISIONAL |
| `V1Pattern` | `adcp.types.registries.V1PatternFormatIdGlob` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/0` | PROVISIONAL |
| `V1Pattern1` | `adcp.types.registries.V1PatternStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1` | PROVISIONAL |
| `ValidityHint` | `adcp.types.core.AttestationReferenceValidityHint` | `core/attestation-reference.json#/properties/validity_hint` | PROVISIONAL |
| `Value` | `adcp.types.core.SignalDefinitionTaxonomyValuesItem` | `core/signal-definition.json#/properties/taxonomy/properties/values/items` | PROVISIONAL |
| `ValueMapping` | `adcp.types.core.SignalDefinitionTaxonomyValueMappingsItem` | `core/signal-definition.json#/properties/taxonomy/properties/value_mappings/items` | PROVISIONAL |
| `ValueSource` | `adcp.types.core.TransformerParamValueSource` | `—` | PROVISIONAL |
| `VariableType` | `adcp.types.core.CreativeVariableVariableType` | `—` | PROVISIONAL |
| `VariantAxis` | `adcp.types.media_buy.BuildCreativeRequestVariantAxis` | `media-buy/build-creative-request.json#/properties/variant_axis` | PROVISIONAL |
| `VastEvent` | `adcp.types.core.VASTTrackerConstraintsVastEvent` | `—` | PROVISIONAL |
| `VastValidation` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionCreativeSpecsVastValidation` | `—` | PROVISIONAL |
| `VehicleUnit` | `adcp.types.core.VehicleItemMileageUnit` | `—` | PROVISIONAL |
| `VenueBreakdownItem` | `adcp.types.core.DeliveryMetricsDoohMetricsVenueBreakdownItem` | `core/delivery-metrics.json#/properties/dooh_metrics/properties/venue_breakdown/items` | PROVISIONAL |
| `VerificationLevel` | `adcp.types.trusted_match.IdentityMatchRequestIdentitiesItemAttestationVerificationLevel` | `—` | PROVISIONAL |
| `VerificationPath` | `adcp.types.core.ReportingVerificationVerificationPath` | `—` | PROVISIONAL |
| `ViewThreshold1` | `adcp.types.pricing_options.ViewThresholdDurationSeconds` | `pricing-options/cpv-option.json#/properties/parameters/properties/view_threshold/oneOf/1` | PROVISIONAL |
| `ViewedSecondsHistogramItem` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsHistogramItem` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_histogram/items` | PROVISIONAL |
| `ViewedSecondsPercentiles` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsPercentiles` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_percentiles` | PROVISIONAL |
| `VoiceSynthesis` | `adcp.types.brand.BrandDiscoveryBrandVoiceSynthesis` | `brand.json#/definitions/brand/properties/voice_synthesis` | PROVISIONAL |
| `Watermark` | `adcp.types.core.ProvenanceWatermarksItem` | `core/provenance.json#/properties/watermarks/items` | PROVISIONAL |
| `WholesaleFeedVersioning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWholesaleFeedVersioning` | `protocol/get-adcp-capabilities-response.json#/properties/wholesale_feed_versioning` | PROVISIONAL |

**WHAT IS WITHHELD, AND WHY — counted, not omitted.**

* **40 words reach two different declarations of
  ours** depending on which module of upstream's the import came from. Reading 10: "a name
  resolves to a *different* class of ours depending on which upstream module the import came
  from, so one flat alias cannot serve both." One flat namespace cannot hold two meanings for
  one word, so these take a migration note and no alias — and the alternative on offer is an
  arbitrary pick, which is the silent substitution this reading exists to refuse.
* **0 declarations of ours reach no
  `adcp.types.<domain>` export.** §4's own remedy applies and it is not this layer's: "an
  EXPORT or a NAME, never a split. The alias layer cannot reach a private name."

Both lists are re-derivable with `survey/mechanical_aliases.py --report`, which prints them
by name.

<!-- END GENERATED -->
---

<!-- GENERATED by survey/node_keyed_aliases.py -- do not edit between the fences -->

## §11. The node-keyed aliases, on upstream's declared flat surface

**Every row below is a PAIR, and the pair is the unit** — `docs/plan/final-state.md` reading
10: "an alias whose entry is missing is a reading 10 FAILURE and not partial credit."

**WHAT DECIDED THE TARGET IS THE DOCUMENT NODE, WITH IDENTITY AS A GATE.** Upstream's
defining module names the document; our declarations compiled from *that document* are the
candidates; the class's identity — the field set read by wire alias, or the enum's value
list — is a **gate on that candidate set and never the proposal**, because the error-envelope
field set is shared by forty classes of ours and identity alone over the whole tree "matches"
everything. A name no rule resolved is left out and reported, never minted
(`survey/probes/build_map.py`, `survey/dropin_blocking.py`).

**AND THE COUNT IS OVER THE DELIBERATE SURFACE, WHICH IS THE LARGER FIGURE CORRECTED.** The
map carries **2626 rows over 2318 distinct names**, keyed at
`adcp.types.domains.<document>` — upstream's *generated layout*, which reading 10 calls a
spelling and not a name, and which no `__all__` of theirs declares. Upstream's own
hand-written flat `__all__` holds **939** names, and
**436** of the map's names are on it. The other
**1882** are reachable only through their generated layout: reading
10 is explicit that "a name reachable only because a module forgot to declare what it exports
is not a name an application was invited to import, and treating it as one makes upstream's
omission our obligation." Those spellings are served in the tree by a RULE and not a table,
and they get no flat word here.

**69 pairs written**, 25 plain and 44 PROVISIONAL. The
difference is whose word *ours* is: where the bundle **titles** our word the row is plain;
where it titles nothing at that node our word is derived from the parent and the key, so the
alias *records* upstream's commitment and the row says PROVISIONAL. The upstream ask is the
same sentence for every provisional row and is stated once: **give the node at that pointer a
`title`.**

| upstream's word | our surface name | the node the document states it at | status |
|---|---|---|---|
| `AcceptancePolicyDiscovery` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAcceptancePolicyDiscovery` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/acceptance_policy_discovery` | PROVISIONAL |
| `AcceptancePolicyProfileId` | `adcp.types.core.ReportingMediaBuyId` | `—` | PROVISIONAL |
| `AcceptedLoss` | `adcp.types.media_buy.RequestProposalsResponsePurchaseContinuationLegacyCreateLossesItem` | `—` | PROVISIONAL |
| `AcquireRightsResponse1` | `adcp.types.brand.AcquireRightsAcquired` | `brand/acquire-rights-response.json#/oneOf/0` | TITLED |
| `Action` | `adcp.types.a2ui.A2UIUserActionAction` | `a2ui/user-action.json#/properties/action` | PROVISIONAL |
| `ActivateSignalResponse1` | `adcp.types.signals.ActivateSignalSuccess` | `signals/activate-signal-response.json#/oneOf/0` | TITLED |
| `AggregatedTotals` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseAggregatedTotals` | `media-buy/get-media-buy-delivery-response.json#/properties/aggregated_totals` | PROVISIONAL |
| `AiTool` | `adcp.types.core.ProvenanceAiTool` | `core/provenance.json#/properties/ai_tool` | PROVISIONAL |
| `AssignedPackage` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItem` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments/properties/assigned_packages/items` | PROVISIONAL |
| `Assignments` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignments` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments` | PROVISIONAL |
| `CalibrateContentResponse1` | `adcp.types.content_standards.CalibrateContentResponseVerdict` | `content-standards/calibrate-content-response.json#/oneOf/0` | PROVISIONAL |
| `CatalogFieldBinding1` | `adcp.types.core.CatalogFieldBindingCatalogGroup` | `core/requirements/catalog-field-binding.json#/oneOf/2` | PROVISIONAL |
| `ComplyTestControllerResponse1` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | TITLED |
| `CreateContentStandardsResponse1` | `adcp.types.content_standards.CreateContentStandardsResponseStandardsId` | `content-standards/create-content-standards-response.json#/oneOf/0` | PROVISIONAL |
| `CreativeAgent` | `adcp.types.creative.ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem` | `creative/list-creative-formats-response.json#/properties/creative_agents/items` | PROVISIONAL |
| `CreativeApproval` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItemCreativeApprovalsItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items` | PROVISIONAL |
| `CreditLimit` | `adcp.types.core.AccountCreditLimit` | `core/account.json#/properties/credit_limit` | PROVISIONAL |
| `DailyBreakdownItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemDailyBreakdownItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/daily_breakdown/items` | PROVISIONAL |
| `DeliveryMeasurement` | `adcp.types.core.ProductDeliveryMeasurement` | `core/product.json#/properties/delivery_measurement` | PROVISIONAL |
| `DoohMetrics` | `adcp.types.core.DeliveryMetricsDoohMetrics` | `core/delivery-metrics.json#/properties/dooh_metrics` | PROVISIONAL |
| `Fonts` | `adcp.types.brand.BrandDiscoveryFonts` | `brand.json#/definitions/fonts` | PROVISIONAL |
| `FormatCard` | `adcp.types.core.LegacyFormatFormatCard` | `core/format.json#/properties/format_card` | PROVISIONAL |
| `FormatCardDetailed` | `adcp.types.core.FormatFormatCard` | `core/format.json#/properties/format_card` | PROVISIONAL |
| `GetAccountFinancialsResponse1` | `adcp.types.account.GetAccountFinancialsSuccess` | `account/get-account-financials-response.json#/oneOf/0` | TITLED |
| `GetBrandIdentityResponse1` | `adcp.types.brand.GetBrandIdentitySuccess` | `brand/get-brand-identity-response.json#/oneOf/0` | TITLED |
| `GetContentStandardsResponse1` | `adcp.types.content_standards.GetContentStandardsResponseBranch0` | `content-standards/get-content-standards-response.json#/oneOf/0` | PROVISIONAL |
| `GetCreativeFeaturesResponse1` | `adcp.types.creative.GetCreativeFeaturesResponse` | `creative/get-creative-features-response.json#` | TITLED |
| `GetMediaBuyArtifactsResponse1` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyId` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0` | PROVISIONAL |
| `GetRightsResponse1` | `adcp.types.brand.GetRightsSuccess` | `brand/get-rights-response.json#/oneOf/0` | TITLED |
| `Input` | `adcp.types.creative.PreviewCreativeSingleResponsePreviewsItemInput` | `creative/preview-creative-response.json#/oneOf/0/properties/previews/items/properties/input` | PROVISIONAL |
| `ListContentStandardsResponse1` | `adcp.types.content_standards.ListContentStandardsResponseStandards` | `content-standards/list-content-standards-response.json#/oneOf/0` | PROVISIONAL |
| `LogEventResponse1` | `adcp.types.media_buy.LogEventSuccess` | `media-buy/log-event-response.json#/oneOf/0` | TITLED |
| `MeasurementPeriod` | `adcp.types.content_standards.GetMediaBuyArtifactsRequestTimeRange` | `content-standards/get-media-buy-artifacts-request.json#/properties/time_range` | PROVISIONAL |
| `Method` | `adcp.types.core.ReportingDeliveryOfferingMethod` | `core/reporting-delivery-offering.json#/properties/method` | PROVISIONAL |
| `PrincipalAppliedResult` | `adcp.types.protocol.AppliedPrincipalConfiguration` | `protocol/sync-principal-response.json#/properties/result/oneOf/0` | TITLED |
| `PrincipalCurrentResult` | `adcp.types.protocol.CurrentPrincipalConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/0` | TITLED |
| `PrincipalReadFailedResult` | `adcp.types.protocol.FailedPrincipalRead` | `protocol/get-principal-response.json#/properties/result/oneOf/3` | TITLED |
| `PrincipalRecognizedResult` | `adcp.types.protocol.RecognizedPrincipalWithoutStandingConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/1` | TITLED |
| `PrincipalSyncFailedResult` | `adcp.types.protocol.FailedPrincipalSync` | `protocol/sync-principal-response.json#/properties/result/oneOf/2` | TITLED |
| `PrincipalUnconfiguredResult` | `adcp.types.protocol.UnconfiguredPrincipal` | `protocol/get-principal-response.json#/properties/result/oneOf/2` | TITLED |
| `PrincipalValidatedResult` | `adcp.types.protocol.ValidatedPrincipalDryRun` | `protocol/sync-principal-response.json#/properties/result/oneOf/1` | TITLED |
| `ProductCard` | `adcp.types.core.ProductProductCard` | `core/product.json#/properties/product_card` | PROVISIONAL |
| `ProductCardDetailed` | `adcp.types.core.ProductProductCardDetailed` | `core/product.json#/properties/product_card_detailed` | PROVISIONAL |
| `ProductCatalog` | `adcp.types.brand.BrandDiscoveryProductCatalog` | `brand.json#/definitions/product_catalog` | PROVISIONAL |
| `PropertyList` | `adcp.types.property.PropertyList` | `property/property-list.json#` | TITLED |
| `ProvidePerformanceFeedbackResponse1` | `adcp.types.media_buy.ProvidePerformanceFeedbackSuccess` | `media-buy/provide-performance-feedback-response.json#/oneOf/0` | TITLED |
| `RefinementApplied1` | `adcp.types.media_buy.RefinementAppliedItemRequest` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/0` | PROVISIONAL |
| `RefinementApplied2` | `adcp.types.media_buy.RefinementAppliedItemProduct` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/1` | PROVISIONAL |
| `RefinementApplied3` | `adcp.types.media_buy.RefinementAppliedItemProposal` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/2` | PROVISIONAL |
| `ReportingBucket` | `adcp.types.core.AccountReportingBucket` | `core/account.json#/properties/reporting_bucket` | PROVISIONAL |
| `Request` | `adcp.types.creative.PreviewCreativeRequestRequestsItem` | `creative/preview-creative-request.json#/properties/requests/items` | PROVISIONAL |
| `SyncAccountsResponse1` | `adcp.types.account.SyncAccountsSuccess` | `account/sync-accounts-response.json#/oneOf/0` | TITLED |
| `SyncAudiencesResponse1` | `adcp.types.media_buy.SyncAudiencesSuccess` | `media-buy/sync-audiences-response.json#/oneOf/0` | TITLED |
| `SyncCatalogsResponse1` | `adcp.types.media_buy.SyncCatalogsSuccess` | `media-buy/sync-catalogs-response.json#/oneOf/0` | TITLED |
| `SyncCreativesResponse1` | `adcp.types.creative.SyncCreativesSuccess` | `creative/sync-creatives-response.json#/oneOf/0` | TITLED |
| `SyncCreativesResponse3` | `adcp.types.creative.SyncCreativesError` | `creative/sync-creatives-response.json#/oneOf/1` | TITLED |
| `SyncEventSourcesResponse1` | `adcp.types.media_buy.SyncEventSourcesSuccess` | `media-buy/sync-event-sources-response.json#/oneOf/0` | TITLED |
| `Tags` | `adcp.types.adagents.SignalTagsValue` | `adagents.json#/oneOf/1/properties/tags/additionalProperties` | PROVISIONAL |
| `UnknownFormatAsset` | `adcp.types.core.FormatBaseIndividualAsset` | `core/format.json#/$defs/baseIndividualAsset` | PROVISIONAL |
| `UnknownGroupAsset` | `adcp.types.core.FormatBaseGroupAsset` | `core/format.json#/$defs/baseGroupAsset` | PROVISIONAL |
| `UpdateContentStandardsResponse1` | `adcp.types.content_standards.UpdateContentStandardsSuccess` | `content-standards/update-content-standards-response.json#/oneOf/0` | TITLED |
| `ValidateContentDeliveryResponse1` | `adcp.types.content_standards.ValidateContentDeliveryResponseResultsSummary` | `content-standards/validate-content-delivery-response.json#/oneOf/0` | PROVISIONAL |
| `VerifyBrandClaimPayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponsePayload` | `brand/verify-brand-claim-response.json#/definitions/signed_response/allOf/1/properties/payload` | PROVISIONAL |
| `VerifyBrandClaimSignedResponse` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponse` | `brand/verify-brand-claim-response.json#/definitions/signed_response` | PROVISIONAL |
| `VerifyBrandClaimSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedSuccessPayload` | `brand/verify-brand-claim-response.json#/definitions/signed_success_payload` | PROVISIONAL |
| `VerifyBrandClaimsErrorResponse` | `adcp.types.brand.VerifyBrandClaimsError` | `brand/verify-brand-claims-response.json#/oneOf/1` | TITLED |
| `VerifyBrandClaimsPayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponsePayload` | `brand/verify-brand-claims-response.json#/definitions/signed_response/allOf/1/properties/payload` | PROVISIONAL |
| `VerifyBrandClaimsSignedResponse` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponse` | `brand/verify-brand-claims-response.json#/definitions/signed_response` | PROVISIONAL |
| `VerifyBrandClaimsSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedSuccessPayload` | `brand/verify-brand-claims-response.json#/definitions/signed_success_payload` | PROVISIONAL |

**WHAT IS WITHHELD, AND WHY — counted, not omitted.**

* **43 words on their declared surface reach two
  different declarations of ours** depending on which module of theirs the import came from.
  Reading 10: "a name resolves to a *different* class of ours depending on which upstream
  module the import came from, so one flat alias cannot serve both." These take a migration
  note and no alias (`adcp-client-python-r482`).
* **23 words are THEIRS, declared by a
  hand-written module of theirs and not by their generated tree** — read off their own
  `_eager.py`, which is what their `adcp/types/__init__.py` resolves every flat `__getattr__`
  through. Reading 10: "where upstream's name means a different set of values, an alias is a
  DEFECT and not a bridge ... that name takes a migration note naming both sets." Their
  `canonical_creative.Format` requires `[format_kind, params]`; `core/format.json` requires
  `[format_id, name]`; **no shared required element, so disjoint on its face.** Measured cost
  of writing them anyway: `from adcp.types import Format` handed back our generated class and
  148 of their behavioural tests failed on a silent substitution.
* **293 already resolve flat** and owe nothing.
* **8 targets reach no `adcp.types.<domain>` export.**
  §4's own remedy applies and it is not this layer's: "an EXPORT or a NAME, never a split.
  The alias layer cannot reach a private name."
* **0 targets do not resolve at all**, which is a
  defect of the map and is reported rather than skipped.

Re-derivable with `survey/node_keyed_aliases.py --report`, which prints each by name.

<!-- END GENERATED -->
---

<!-- GENERATED by survey/alias_destinations.py -- do not edit between the markers -->

## §12. The spellings that RESOLVE: the alias is upstream's word, the emitted path is the document's

**NOTHING IN THIS SECTION IS GOING AWAY, and an application that changes none of its imports
goes on working.** The six sections above are about names that FAIL. This one is about the
**4,085 that WORK**: an upstream spelling the alias layer binds, resolving onto a
class this compiler emitted from a bundle document. Until now they were documented only by
their absence from those six, and the owner's ruling is that their absence said the wrong
thing about them.

### Construct from the payload and let the model choose the branch

**A CALLER SHOULD NEVER NAME A BRANCH CLASS, and this is the AdCP data model rather than a
feature of this package.** At 8 nodes the bundle states an XOR — a
`required` clause per branch with a `not` forbidding the other's key — so a creative is
addressed one way or the other and never both.
`creative/list-creatives-response.json#/properties/creatives/items` is the case to read: two
branches titled *"Listed creative (named-format reference)"* and *"Listed creative (canonical
format kind)"*, selected by whether `format_id` or `format_kind` is present. So hand the
payload to the base and let it dispatch:

```python
from adcp.types.creative import ListCreativesResponseCreativesItem

ListCreativesResponseCreativesItem.model_validate({**base, "format_id": ref})
# -> ListedCreativeNamedFormatReference
ListCreativesResponseCreativesItem.model_validate({**base, "format_kind": "image"})
# -> ListedCreativeCanonicalFormatKind
ListCreativesResponseCreativesItem.model_validate(
    {**base, "format_id": ref, "format_kind": "image"}
)
# -> refused: "0 of these clauses hold, the document admits exactly one"
ListCreativesResponseCreativesItem.model_validate(base)
# -> refused, the same sentence
```

The XOR is enforced structurally and the caller does not choose. **This holds for anyone
implementing AdCP 3.2–3.3 in any language** — our classes reproduce the document's clause,
they do not invent it — so the guidance is not "use our helper", it is *a creative is
addressed one way or the other, pass what you have, and the model decides*.

**AND WHERE AN UPSTREAM SPELLING REACHES ONE OF THOSE BASES, THAT IS THE FUTURE-PROOF FORM
AND NOT MERELY THE EMITTED PATH.** Upstream's word at such a node names a class that carried
both addressing forms as optional fields, and the edit worth making there is not a rename: it
is to stop selecting a class at all and hand the payload over. **16 rows below
reach one of the 8 bases** and carry **PAYLOAD** in their last
column — `Catchment`, `Creative`, `CreativeAsset`, `CreativeManifest`, `Creatives`, `Creatives1`, `FrequencyCapImpressionConstraints`, `FrequencyCapIntervalConstraints`, `LegacyCreativeAsset`, `ListCreativesCanonicalCreative`, `ListCreativesCreative`, `ListCreativesCreativeItem`, `ListCreativesLegacyCreative`, `ListCreativesResponseCreativesItem`, `ProductFiltersGeoProximityItem`, `TargetingOverlayGeoProximityItem` — and
18 reach a branch class directly and carry **BRANCH**.
For every other row the emitted-path rule below is the whole of it. The
8 nodes are `adcp-client-python-j0fr`'s census, taken from it rather
than re-derived here.

### The rule, stated once rather than per row

**BOTH SPELLINGS ARE TRUE AND ONE OF THEM IS A FUNCTION OF THE DOCUMENT.** An alias is a
NAME and never a second type — every statement in the layers `adcp.types.__getattr__`
consults (`_adapter.py`, `_flat.py`, `legacy_names.py`, `aliases.py`) is a re-export, so the
object reached through upstream's word IS the object
the walk emitted, `isinstance` holds across every spelling of one subject, and
`adcp.types.<word> is adcp.types.<domain>.<Name>` for every row below. What separates the two
columns is whose word each one is:

- **the left column is upstream's word**, recorded from their 9.6.1 wheel. It keeps
  resolving. It is pinned to a release of theirs and to nothing else.
- **the right column is the document's**, derived from the node the declaration was compiled
  from. A bundle bump moves it with the document — and it can retire an upstream word
  entirely, which is the one thing the left column cannot survive.

So the emitted path is what a new line should be written against, and an existing line that
works needs no edit. **This is a precedence between two live spellings and not a
deprecation**: no row below is scheduled for removal, and nothing in this section is a
breaking change. The six sections above keep the breaking changes, which are theirs.

### How the 4,085 rows were derived

Read off the compiler's own record and the alias layers' own tables, never off this file's
text — `survey/alias_destinations.py`, committed, and `--write` rewrites this section whole.
The tables are the layers `adcp.types.__getattr__` consults, in its order, as many as exist
— 4 today — and the counts are this run's, read off the modules themselves:

| the table | names | what it is |
|---|---|---|
| `adcp.types._adapter.__all__` | 1,112 | upstream's own module-scope flat imports |
| `adcp.types._flat.__all__` | 3,983 | every word this compiler itself emitted |
| `adcp.types.legacy_names.__all__` | 3,465 | the legacy names the flat chain serves |
| `adcp.types.aliases.__all__` | 427 | the hand-maintained alias table |
| **the union** | **6,091** | a word may stand in two tables |

The union is 6,091 and not 8,987, the 4-table sum, which
double-counts a word that stands in two tables — `adcp-client-python-b2pm` measured the same
contrast before the retirement replaced the layer set. Of those
6,091 words, **4,085 reach a class this compiler emitted**, and each
row states four things: the word an application writes today, the emitted class, that
class's own path, and the node the document states it at. The class is the last segment of
the path, so one column carries both.

A row's target is found by OBJECT and never by name: `adcp.types._surface` is the compiler's
own per-domain export record, 24 domains, and a path is admissible only
where the object at it IS the object upstream's word resolves to. 4,085 of the
4,085 rows have exactly one such path, and 3,998 of them are in the domain
their own document derives — so no row picks between two paths and none of them is served by
a module outside the domain surface. Which layer answers is `adcp.types.__getattr__`'s
precedence order and not a membership test: the chain is `adcp.types._lookup.CONSULTED`'s
own — `_adapter` then `_flat` then `legacy_names` then `aliases` —
**_flat** 2,613, **_adapter** 1,031, **legacy_names** 438, **unattributed** 3.

**AND THE TOP-LEVEL DEMAND IS READ AND NOT EXCLUDED, which is a blind spot the adapter
census has.** That census ranges over what upstream's kept machinery imports and cannot see
`adcp/__init__.py`'s `_LAZY` map, so it under-measures the `from adcp import <Name>`
surface. Read here: of its
746 names,
**503 are already in one of the 4 tables** (455 of them
are rows below), **1 resolve at `adcp.types` with no alias
at all** because our own walk emitted the same word, and **242 raise
there** — §1's machinery, which no document states and this section owes nothing.

| the word written today | the emitted class, at its own path | the document and pointer | layer |
|---|---|---|---|
| `A2UIBoundValue` | `adcp.types.a2ui.A2UIBoundValue` | `a2ui/bound-value.json#` | _flat |
| `A2UIBoundValueLiteralString` | `adcp.types.a2ui.A2UIBoundValueLiteralString` | `a2ui/bound-value.json#/oneOf/0` | _flat |
| `A2UIBoundValuePath` | `adcp.types.a2ui.A2UIBoundValuePath` | `a2ui/bound-value.json#/oneOf/3` | _flat |
| `A2UIComponent` | `adcp.types.a2ui.A2UIComponent` | `a2ui/component.json#` | _flat |
| `A2UISurface` | `adcp.types.a2ui.A2UISurface` | `a2ui/surface.json#` | _flat |
| `A2UIUserAction` | `adcp.types.a2ui.A2UIUserAction` | `a2ui/user-action.json#` | _flat |
| `A2UIUserActionAction` | `adcp.types.a2ui.A2UIUserActionAction` | `a2ui/user-action.json#/properties/action` | _flat |
| `A2UiBoundValue` | `adcp.types.a2ui.A2UIBoundValue` | `a2ui/bound-value.json#` | _flat |
| `A2UiBoundValue1` | `adcp.types.a2ui.A2UIBoundValueLiteralString` | `a2ui/bound-value.json#/oneOf/0` | _flat |
| `A2UiBoundValue2` | `adcp.types.a2ui.LiteralNumber` | `a2ui/bound-value.json#/oneOf/1` | _flat |
| `A2UiBoundValue3` | `adcp.types.a2ui.LiteralBoolean` | `a2ui/bound-value.json#/oneOf/2` | _flat |
| `A2UiBoundValue4` | `adcp.types.a2ui.A2UIBoundValuePath` | `a2ui/bound-value.json#/oneOf/3` | _flat |
| `A2UiBoundValue5` | `adcp.types.a2ui.LiteralStringPath` | `a2ui/bound-value.json#/oneOf/4` | _flat |
| `A2UiComponent` | `adcp.types.a2ui.A2UIComponent` | `a2ui/component.json#` | _adapter |
| `A2UiSurface` | `adcp.types.a2ui.A2UISurface` | `a2ui/surface.json#` | _adapter |
| `A2UiUserAction` | `adcp.types.a2ui.A2UIUserAction` | `a2ui/user-action.json#` | _flat |
| `A2ui` | `adcp.types.sponsored_intelligence.SICapabilitiesA2ui` | `sponsored-intelligence/si-capabilities.json#/properties/a2ui` | legacy_names |
| `AAODirectoryAgentPublishersInverseLookupResponse` | `adcp.types.aao.AAODirectoryAgentPublishersInverseLookupResponse` | `aao/agent-publishers.json#` | _flat |
| `AAODirectoryAgentPublishersInverseLookupResponsePublisherEntry` | `adcp.types.aao.AAODirectoryAgentPublishersInverseLookupResponsePublisherEntry` | `aao/agent-publishers.json#/definitions/PublisherEntry` | _flat |
| `AUPostcode` | `adcp.types.core.AUPostcode` | `core/postal-country-system.json#/anyOf/5` | _flat |
| `AaoDirectoryAgentPublishersInverseLookupResponse` | `adcp.types.aao.AAODirectoryAgentPublishersInverseLookupResponse` | `aao/agent-publishers.json#` | _flat |
| `AcceptProposal` | `adcp.types.protocol.AcceptProposal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/3` | _flat |
| `AcceptProposalInputRequired` | `adcp.types.media_buy.AcceptProposalInputRequired` | `media-buy/accept-proposal-async-response-input-required.json#` | _flat |
| `AcceptProposalRequest` | `adcp.types.media_buy.AcceptProposalRequest` | `media-buy/accept-proposal-request.json#` | _adapter |
| `AcceptProposalRequestIoAcceptance` | `adcp.types.media_buy.AcceptProposalRequestIoAcceptance` | `media-buy/accept-proposal-request.json#/properties/io_acceptance` | _flat |
| `AcceptProposalRequestOpportunity` | `adcp.types.media_buy.AcceptProposalRequestOpportunity` | `media-buy/accept-proposal-request.json#/properties/opportunity` | _flat |
| `AcceptProposalSubmitted` | `adcp.types.media_buy.AcceptProposalSubmitted` | `media-buy/accept-proposal-async-response-submitted.json#` | _flat |
| `AcceptProposalWorking` | `adcp.types.media_buy.AcceptProposalWorking` | `media-buy/accept-proposal-async-response-working.json#` | _flat |
| `AcceptanceContext` | `adcp.types.media_buy.AcceptanceContext` | `media-buy/acceptance-context.json#` | _adapter |
| `AcceptanceContextSubjectsItem` | `adcp.types.media_buy.AcceptanceContextSubjectsItem` | `media-buy/acceptance-context.json#/properties/subjects/items` | _flat |
| `AcceptancePolicyCatalog` | `adcp.types.media_buy.AcceptancePolicyCatalog` | `media-buy/acceptance-policy-catalog.json#` | _adapter |
| `AcceptancePolicyDiscovery` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAcceptancePolicyDiscovery` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/acceptance_policy_discovery` | _adapter |
| `AcceptancePolicyProfile` | `adcp.types.media_buy.AcceptancePolicyProfile` | `media-buy/acceptance-policy-profile.json#` | _adapter |
| `AcceptancePolicyProfileIDs` | `adcp.types.core.AcceptancePolicyProfileIDs` | `core/acceptance-policy-profile-ids.json#` | _flat |
| `AcceptancePolicyProfileIds` | `adcp.types.core.AcceptancePolicyProfileIDs` | `core/acceptance-policy-profile-ids.json#` | _adapter |
| `AcceptancePolicyProfilePolicyRefsItem` | `adcp.types.media_buy.AcceptancePolicyProfilePolicyRefsItem` | `media-buy/acceptance-policy-profile.json#/properties/policy_refs/items` | _flat |
| `AcceptancePolicyProfileScope` | `adcp.types.media_buy.AcceptancePolicyProfileScope` | `media-buy/acceptance-policy-profile.json#/properties/scope` | _flat |
| `AcceptancePolicyRequirement` | `adcp.types.media_buy.AcceptancePolicyRequirement` | `media-buy/acceptance-policy-requirement.json#` | _adapter |
| `AcceptancePolicyRequirement1` | `adcp.types.media_buy.CategoryDeclaration` | `media-buy/acceptance-policy-requirement.json#/oneOf/0` | _flat |
| `AcceptancePolicyRequirement10` | `adcp.types.media_buy.Disclosure` | `media-buy/acceptance-policy-requirement.json#/oneOf/9` | _flat |
| `AcceptancePolicyRequirement11` | `adcp.types.media_buy.TargetingRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/10` | _flat |
| `AcceptancePolicyRequirement12` | `adcp.types.media_buy.CreativeRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/11` | _flat |
| `AcceptancePolicyRequirement13` | `adcp.types.media_buy.DestinationRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/12` | _flat |
| `AcceptancePolicyRequirement14` | `adcp.types.media_buy.FormatRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/13` | _flat |
| `AcceptancePolicyRequirement15` | `adcp.types.media_buy.TimeRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/14` | _flat |
| `AcceptancePolicyRequirement16` | `adcp.types.media_buy.TransparencyReporting` | `media-buy/acceptance-policy-requirement.json#/oneOf/15` | _flat |
| `AcceptancePolicyRequirement17` | `adcp.types.media_buy.Custom` | `media-buy/acceptance-policy-requirement.json#/oneOf/16` | _flat |
| `AcceptancePolicyRequirement2` | `adcp.types.media_buy.AdvertiserVerification` | `media-buy/acceptance-policy-requirement.json#/oneOf/1` | _flat |
| `AcceptancePolicyRequirement3` | `adcp.types.media_buy.AdvertiserEligibility` | `media-buy/acceptance-policy-requirement.json#/oneOf/2` | _flat |
| `AcceptancePolicyRequirement4` | `adcp.types.media_buy.FundingRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/3` | _flat |
| `AcceptancePolicyRequirement5` | `adcp.types.media_buy.Certification` | `media-buy/acceptance-policy-requirement.json#/oneOf/4` | _flat |
| `AcceptancePolicyRequirement6` | `adcp.types.media_buy.License` | `media-buy/acceptance-policy-requirement.json#/oneOf/5` | _flat |
| `AcceptancePolicyRequirement7` | `adcp.types.media_buy.PriorAuthorization` | `media-buy/acceptance-policy-requirement.json#/oneOf/6` | _flat |
| `AcceptancePolicyRequirement8` | `adcp.types.media_buy.AccountSetup` | `media-buy/acceptance-policy-requirement.json#/oneOf/7` | _flat |
| `AcceptancePolicyRequirement9` | `adcp.types.media_buy.SalesAssisted` | `media-buy/acceptance-policy-requirement.json#/oneOf/8` | _flat |
| `AcceptancePolicyRule` | `adcp.types.media_buy.AcceptancePolicyRule` | `media-buy/acceptance-policy-rule.json#` | _adapter |
| `AcceptedAttestationIssuers1` | `adcp.types.core.Brand` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/0` | _flat |
| `AcceptedAttestationIssuers2` | `adcp.types.core.ItemAgent` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/1` | _flat |
| `AcceptedAttestationIssuers3` | `adcp.types.core.Origin` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/2` | _flat |
| `AcceptedGovernanceAgents` | `adcp.types.governance.AcceptedGovernanceAgents` | `governance/accepted-governance-agents.json#` | _flat |
| `AcceptedGovernanceAgentsAnyOfItem` | `adcp.types.governance.AcceptedGovernanceAgentsAnyOfItem` | `governance/accepted-governance-agents.json#/properties/any_of/items` | _flat |
| `AcceptedIssuer` | `adcp.types.core.AttestationCapabilitiesAcceptedIssuersItem` | `core/attestation-capabilities.json#/properties/accepted_issuers/items` | _flat |
| `AccessibilityViolationDetails` | `adcp.types.error_details.AccessibilityViolationDetails` | `error-details/accessibility-violation.json#` | _adapter |
| `AccessibilityViolationDetailsViolationsItem` | `adcp.types.error_details.AccessibilityViolationDetailsViolationsItem` | `error-details/accessibility-violation.json#/properties/violations/items` | _flat |
| `Account` | `adcp.types.core.Account` | `core/account.json#` | _adapter |
| `AccountAuthorization` | `adcp.types.core.AccountAuthorization` | `core/account-authorization.json#` | _adapter |
| `AccountChange` | `adcp.types.core.AccountChange` | `core/account-change.json#` | _flat |
| `AccountChangeActor` | `adcp.types.core.AccountChangeActor` | `core/account-change.json#/properties/actor` | _flat |
| `AccountChangeFeedSupported` | `adcp.types.protocol.AccountChangeFeedSupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/change_feed/oneOf/0` | _flat |
| `AccountChangeFeedUnsupported` | `adcp.types.protocol.AccountChangeFeedUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/change_feed/oneOf/1` | _flat |
| `AccountChangeOrigin` | `adcp.types.core.AccountChangeOrigin` | `core/account-change.json#/properties/origin` | _flat |
| `AccountChangeRecordedWebhook` | `adcp.types.core.AccountChangeRecordedWebhook` | `core/account-change-recorded-webhook.json#` | _flat |
| `AccountChangeRecordedWebhookResource` | `adcp.types.core.AccountChangeRecordedWebhookResource` | `core/account-change-recorded-webhook.json#/properties/resource` | _flat |
| `AccountChangeRepair` | `adcp.types.core.AccountChangeRepair` | `core/account-change.json#/properties/repair` | _flat |
| `AccountChangeResource` | `adcp.types.core.AccountChangeResource` | `core/account-change.json#/properties/resource` | _flat |
| `AccountCreditLimit` | `adcp.types.common.AccountCreditLimit` | `core/account.json#/properties/credit_limit` | _flat |
| `AccountCurrencyMode` | `adcp.types.enums.AccountCurrencyMode` | `enums/account-currency-mode.json#` | _flat |
| `AccountGovernanceAgentsItem` | `adcp.types.common.AccountGovernanceAgentsItem` | `core/account.json#/properties/governance_agents/items` | _flat |
| `AccountIdReference` | `adcp.types.core.AccountReferenceAccountId` | `core/account-ref.json#/oneOf/0` | _adapter |
| `AccountIdentityChange` | `adcp.types.core.AccountIdentityChange` | `core/account-identity-change.json#` | _flat |
| `AccountIdentityChange1` | `adcp.types.core.AccountIdentityChangePending` | `core/account-identity-change.json#/oneOf/0` | _flat |
| `AccountIdentityChange2` | `adcp.types.core.AccountIdentityChangeRejected` | `core/account-identity-change.json#/oneOf/1` | _flat |
| `AccountIdentityChangeBlocked` | `adcp.types.core.AccountIdentityChangeBlocked` | `core/account-identity-change-preview.json#/oneOf/2` | _flat |
| `AccountIdentityChangePending` | `adcp.types.core.AccountIdentityChangePending` | `core/account-identity-change.json#/oneOf/0` | _flat |
| `AccountIdentityChangePreview` | `adcp.types.core.AccountIdentityChangePreview` | `core/account-identity-change-preview.json#` | _flat |
| `AccountIdentityChangePreview1` | `adcp.types.core.AccountIdentityChangeWouldApply` | `core/account-identity-change-preview.json#/oneOf/0` | _flat |
| `AccountIdentityChangePreview2` | `adcp.types.core.AccountIdentityChangeWouldRequireApproval` | `core/account-identity-change-preview.json#/oneOf/1` | _flat |
| `AccountIdentityChangePreview3` | `adcp.types.core.AccountIdentityChangeBlocked` | `core/account-identity-change-preview.json#/oneOf/2` | _flat |
| `AccountIdentityChangePreviewImpact` | `adcp.types.core.AccountIdentityChangePreviewImpact` | `core/account-identity-change-preview.json#/definitions/impact` | _flat |
| `AccountIdentityChangePreviewNonblockingImpactsItem` | `adcp.types.core.AccountIdentityChangePreviewNonblockingImpactsItem` | `core/account-identity-change-preview.json#/definitions/nonblocking_impacts/items` | _flat |
| `AccountIdentityChangeRejected` | `adcp.types.core.AccountIdentityChangeRejected` | `core/account-identity-change.json#/oneOf/1` | _flat |
| `AccountIdentityChangeWouldApply` | `adcp.types.core.AccountIdentityChangeWouldApply` | `core/account-identity-change-preview.json#/oneOf/0` | _flat |
| `AccountIdentityChangeWouldRequireApproval` | `adcp.types.core.AccountIdentityChangeWouldRequireApproval` | `core/account-identity-change-preview.json#/oneOf/1` | _flat |
| `AccountIdentityUpdatesSupported` | `adcp.types.protocol.AccountIdentityUpdatesSupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates/oneOf/0` | _flat |
| `AccountIdentityUpdatesUnsupported` | `adcp.types.protocol.AccountIdentityUpdatesUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates/oneOf/1` | _flat |
| `AccountMovedDetails` | `adcp.types.error_details.AccountMovedDetails` | `error-details/account-moved.json#` | _adapter |
| `AccountNotificationsSupported` | `adcp.types.protocol.AccountNotificationsSupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/notifications/oneOf/0` | _flat |
| `AccountNotificationsUnsupported` | `adcp.types.protocol.AccountNotificationsUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/notifications/oneOf/1` | _flat |
| `AccountReference` | `adcp.types.core.AccountReference` | `core/account-ref.json#` | _adapter |
| `AccountReference1` | `adcp.types.core.AccountReferenceAccountId` | `core/account-ref.json#/oneOf/0` | _adapter |
| `AccountReference2` | `adcp.types.core.AccountReferenceBrandOperator` | `core/account-ref.json#/oneOf/1` | _adapter |
| `AccountReferenceAccountId` | `adcp.types.core.AccountReferenceAccountId` | `core/account-ref.json#/oneOf/0` | _flat |
| `AccountReferenceBrandOperator` | `adcp.types.core.AccountReferenceBrandOperator` | `core/account-ref.json#/oneOf/1` | _flat |
| `AccountReferenceById` | `adcp.types.core.AccountReferenceAccountId` | `core/account-ref.json#/oneOf/0` | _adapter |
| `AccountReferenceByNaturalKey` | `adcp.types.core.AccountReferenceBrandOperator` | `core/account-ref.json#/oneOf/1` | _adapter |
| `AccountReportingBucket` | `adcp.types.core.AccountReportingBucket` | `core/account.json#/properties/reporting_bucket` | _flat |
| `AccountScope` | `adcp.types.enums.AccountScope` | `enums/account-scope.json#` | _adapter |
| `AccountSetupRequiredDetails` | `adcp.types.error_details.AccountSetupRequiredDetails` | `error-details/account-setup-required.json#` | _adapter |
| `AccountStatus` | `adcp.types.common.AccountStatus` | `enums/account-status.json#` | _flat |
| `AccountStatusChangedWebhook` | `adcp.types.core.AccountStatusChangedWebhook` | `core/account-status-changed-webhook.json#` | _flat |
| `AccountStatusChangedWebhookSetup` | `adcp.types.core.AccountStatusChangedWebhookSetup` | `core/account-status-changed-webhook.json#/properties/setup` | _flat |
| `AccountTimezoneCapability` | `adcp.types.core.AccountTimezoneCapability` | `core/account-timezone-capability.json#` | _flat |
| `AccountWithAuthorization` | `adcp.types.core.AccountWithAuthorization` | `core/account-with-authorization.json#` | _adapter |
| `AccountingPeriod` | `adcp.types.common.ReportingAdjustmentAccountingPeriod` | `core/reporting-adjustment.json#/properties/accounting_period` | _flat |
| `Accounts` | `adcp.types.account.ProvisioningMode` | `account/sync-accounts-request.json#/properties/accounts/items/oneOf/0` | _flat |
| `Accounts1` | `adcp.types.account.SettingsUpdateMode` | `account/sync-accounts-request.json#/properties/accounts/items/oneOf/1` | _flat |
| `Accreditation` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurementMetricsItemAccreditationsItem` | `protocol/get-adcp-capabilities-response.json#/properties/measurement/properties/metrics/items/properties/accreditations/items` | _flat |
| `AcpHandoff` | `adcp.types.sponsored_intelligence.SITerminateSessionResponseAcpHandoff` | `sponsored-intelligence/si-terminate-session-response.json#/properties/acp_handoff` | legacy_names |
| `AcquireRights` | `adcp.types.protocol.AcquireRights` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/7` | _flat |
| `AcquireRightsAcquired` | `adcp.types.brand.AcquireRightsAcquired` | `brand/acquire-rights-response.json#/oneOf/0` | _flat |
| `AcquireRightsAcquiredDisclosure` | `adcp.types.brand.AcquireRightsAcquiredDisclosure` | `brand/acquire-rights-response.json#/oneOf/0/properties/disclosure` | _flat |
| `AcquireRightsAcquiredResponse` | `adcp.types.brand.AcquireRightsAcquired` | `brand/acquire-rights-response.json#/oneOf/0` | _adapter |
| `AcquireRightsAcquiredRightsConstraint` | `adcp.types.brand.AcquireRightsAcquiredRightsConstraint` | `brand/acquire-rights-response.json#/oneOf/0/properties/rights_constraint` | _flat |
| `AcquireRightsError` | `adcp.types.brand.AcquireRightsError` | `brand/acquire-rights-response.json#/oneOf/3` | _flat |
| `AcquireRightsErrorResponse` | `adcp.types.brand.AcquireRightsError` | `brand/acquire-rights-response.json#/oneOf/3` | _adapter |
| `AcquireRightsPendingApproval` | `adcp.types.brand.AcquireRightsPendingApproval` | `brand/acquire-rights-response.json#/oneOf/1` | _flat |
| `AcquireRightsPendingResponse` | `adcp.types.brand.AcquireRightsPendingApproval` | `brand/acquire-rights-response.json#/oneOf/1` | _adapter |
| `AcquireRightsRejected` | `adcp.types.brand.AcquireRightsRejected` | `brand/acquire-rights-response.json#/oneOf/2` | _flat |
| `AcquireRightsRejectedResponse` | `adcp.types.brand.AcquireRightsRejected` | `brand/acquire-rights-response.json#/oneOf/2` | _adapter |
| `AcquireRightsRequest` | `adcp.types.brand.AcquireRightsRequest` | `brand/acquire-rights-request.json#` | _adapter |
| `AcquireRightsRequestCampaign` | `adcp.types.brand.AcquireRightsRequestCampaign` | `brand/acquire-rights-request.json#/properties/campaign` | _flat |
| `AcquireRightsResponse` | `adcp.types.brand.AcquireRightsResponse` | `brand/acquire-rights-response.json#` | _adapter |
| `AcquireRightsResponse1` | `adcp.types.brand.AcquireRightsAcquired` | `brand/acquire-rights-response.json#/oneOf/0` | _adapter |
| `AcquireRightsResponse2` | `adcp.types.brand.AcquireRightsPendingApproval` | `brand/acquire-rights-response.json#/oneOf/1` | _adapter |
| `AcquireRightsResponse3` | `adcp.types.brand.AcquireRightsRejected` | `brand/acquire-rights-response.json#/oneOf/2` | _adapter |
| `AcquireRightsResponse4` | `adcp.types.brand.AcquireRightsError` | `brand/acquire-rights-response.json#/oneOf/3` | _adapter |
| `Action` | `adcp.types.enums.CreativeAction` | `enums/creative-action.json#` | _adapter |
| `ActionNotAllowedDetails` | `adcp.types.error_details.ActionNotAllowedDetails` | `error-details/action-not-allowed.json#` | _adapter |
| `ActionNotAllowedReason` | `adcp.types.enums.ActionNotAllowedReason` | `enums/action-not-allowed-reason.json#` | _adapter |
| `ActionResponse` | `adcp.types.sponsored_intelligence.SISendMessageRequestActionResponse` | `sponsored-intelligence/si-send-message-request.json#/properties/action_response` | legacy_names |
| `ActionSource` | `adcp.types.enums.ActionSource` | `enums/action-source.json#` | _flat |
| `ActivateSignal` | `adcp.types.protocol.ActivateSignal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/6` | _flat |
| `ActivateSignalError` | `adcp.types.signals.ActivateSignalError` | `signals/activate-signal-response.json#/oneOf/1` | _flat |
| `ActivateSignalErrorResponse` | `adcp.types.signals.ActivateSignalError` | `signals/activate-signal-response.json#/oneOf/1` | _adapter |
| `ActivateSignalRequest` | `adcp.types.signals.ActivateSignalRequest` | `signals/activate-signal-request.json#` | _adapter |
| `ActivateSignalResponse` | `adcp.types.signals.ActivateSignalResponse` | `signals/activate-signal-response.json#` | _adapter |
| `ActivateSignalResponse1` | `adcp.types.signals.ActivateSignalSuccess` | `signals/activate-signal-response.json#/oneOf/0` | _adapter |
| `ActivateSignalResponse2` | `adcp.types.signals.ActivateSignalError` | `signals/activate-signal-response.json#/oneOf/1` | _adapter |
| `ActivateSignalSuccess` | `adcp.types.signals.ActivateSignalSuccess` | `signals/activate-signal-response.json#/oneOf/0` | _flat |
| `ActivateSignalSuccessResponse` | `adcp.types.signals.ActivateSignalSuccess` | `signals/activate-signal-response.json#/oneOf/0` | _adapter |
| `ActivationKey` | `adcp.types.core.ActivationKey` | `core/activation-key.json#` | _flat |
| `ActivationKey1` | `adcp.types.core.SegmentId` | `core/activation-key.json#/oneOf/0` | _adapter |
| `ActivationKey2` | `adcp.types.core.KeyValue` | `core/activation-key.json#/oneOf/1` | _adapter |
| `Actor` | `adcp.types.core.AccountChangeActor` | `core/account-change.json#/properties/actor` | legacy_names |
| `AdCPAgentsAuthorization` | `adcp.types.adagents.AdCPAgentsAuthorization` | `adagents.json#` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryContact` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryContact` | `adagents.json#/oneOf/1/properties/contact` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryFormatsItem` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryFormatsItem` | `adagents.json#/oneOf/1/properties/formats/items` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryPlacementTagsValue` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryPlacementTagsValue` | `adagents.json#/oneOf/1/properties/placement_tags/additionalProperties` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryPropertyFeaturesItem` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryPropertyFeaturesItem` | `adagents.json#/oneOf/1/properties/property_features/items` | _flat |
| `AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `AdCPAssetGroupVocabularyRegistry` | `adcp.types.core.AdCPAssetGroupVocabularyRegistry` | `core/asset-group-vocabulary.json#` | _flat |
| `AdCPAssetTypeRegistry` | `adcp.types.creative.AdCPAssetTypeRegistry` | `creative/asset-types/index.json#` | _flat |
| `AdCPAsyncResponseData` | `adcp.types.core.AdCPAsyncResponseData` | `core/async-response-data.json#` | _flat |
| `AdCPAsyncResponseDataCompactTaskInputRequired` | `adcp.types.core.AdCPAsyncResponseDataCompactTaskInputRequired` | `core/async-response-data.json#/anyOf/14` | _flat |
| `AdCPAsyncResponseDataCompactTaskWorking` | `adcp.types.core.AdCPAsyncResponseDataCompactTaskWorking` | `core/async-response-data.json#/anyOf/13` | _flat |
| `AdCPAsyncResponseDataGetSignalsResponse` | `adcp.types.core.AdCPAsyncResponseDataGetSignalsResponse` | `core/async-response-data.json#/anyOf/15` | _flat |
| `AdCPAsyncResponseDataMediaBuyDeliveryWebhookResult` | `adcp.types.core.AdCPAsyncResponseDataMediaBuyDeliveryWebhookResult` | `core/async-response-data.json#/anyOf/26` | _flat |
| `AdCPAsyncResponseDataRejected` | `adcp.types.core.AdCPAsyncResponseDataRejected` | `core/async-response-data.json#/anyOf/1` | _flat |
| `AdCPAsyncResponseDataSubmitted` | `adcp.types.core.AdCPAsyncResponseDataSubmitted` | `core/async-response-data.json#/anyOf/12` | _flat |
| `AdCPAudienceSync` | `adcp.types.core.AdCPAudienceSync` | `core/audience-activation-method.json#/oneOf/0` | _flat |
| `AdCPExtensionFileSchema` | `adcp.types.extensions.AdCPExtensionFileSchema` | `extensions/extension-meta.json#` | _flat |
| `AdCPExtensionRegistry` | `adcp.types.extensions.AdCPExtensionRegistry` | `extensions/index.json#` | _flat |
| `AdCPFormatShapeVocabularyRegistry` | `adcp.types.core.AdCPFormatShapeVocabularyRegistry` | `core/format-shape-vocabulary.json#` | _flat |
| `AdCPProtocol` | `adcp.types.enums.AdCPProtocol` | `enums/adcp-protocol.json#` | _flat |
| `AdCPSpecialism` | `adcp.types.enums.AdCPSpecialism` | `enums/specialism.json#` | _flat |
| `AdCPVersionEnvelope` | `adcp.types.core.AdCPVersionEnvelope` | `core/version-envelope.json#` | _flat |
| `AdInventoryConfiguration` | `adcp.types.core.AdInventoryConfiguration` | `core/ad-inventory-config.json#` | _flat |
| `Adcp` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcp` | `protocol/get-adcp-capabilities-response.json#/properties/adcp` | legacy_names |
| `AdcpAgentsAuthorization` | `adcp.types.adagents.AdCPAgentsAuthorization` | `adagents.json#` | _flat |
| `AdcpAgentsAuthorization1` | `adcp.types.adagents.AuthoritativeLocation` | `adagents.json#/oneOf/0` | _flat |
| `AdcpAgentsAuthorization2` | `adcp.types.adagents.AuthoritativeLocation` | `adagents.json#/oneOf/0` | legacy_names |
| `AdcpAssetGroupVocabularyRegistry` | `adcp.types.core.AdCPAssetGroupVocabularyRegistry` | `core/asset-group-vocabulary.json#` | _flat |
| `AdcpAssetTypeRegistry` | `adcp.types.creative.AdCPAssetTypeRegistry` | `creative/asset-types/index.json#` | _flat |
| `AdcpAsyncResponseData` | `adcp.types.core.AdCPAsyncResponseData` | `core/async-response-data.json#` | _flat |
| `AdcpExtensionFileSchema` | `adcp.types.extensions.AdCPExtensionFileSchema` | `extensions/extension-meta.json#` | _flat |
| `AdcpExtensionRegistry` | `adcp.types.extensions.AdCPExtensionRegistry` | `extensions/index.json#` | _flat |
| `AdcpFormatShapeVocabularyRegistry` | `adcp.types.core.AdCPFormatShapeVocabularyRegistry` | `core/format-shape-vocabulary.json#` | _flat |
| `AdcpProtocol` | `adcp.types.enums.AdCPProtocol` | `enums/adcp-protocol.json#` | _adapter |
| `AdcpSpecialism` | `adcp.types.enums.AdCPSpecialism` | `enums/specialism.json#` | _flat |
| `AdcpVersionEnvelope` | `adcp.types.core.AdCPVersionEnvelope` | `core/version-envelope.json#` | _adapter |
| `AdditionalItem` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsAdditionalItem` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/additional/items` | _flat |
| `Adjustment` | `adcp.types.pricing_options.PriceBreakdownAdjustmentsItem` | `pricing-options/price-breakdown.json#/properties/adjustments/items` | _flat |
| `AdjustmentMagnitudeItem` | `adcp.types.core.ReportingReliabilityStatisticsAdjustmentMagnitudeItem` | `core/reporting-reliability-statistics.json#/properties/adjustment_magnitude/items` | _flat |
| `AdvertiserEligibility` | `adcp.types.media_buy.AdvertiserEligibility` | `media-buy/acceptance-policy-requirement.json#/oneOf/2` | _flat |
| `AdvertiserIndustry` | `adcp.types.enums.AdvertiserIndustry` | `enums/advertiser-industry.json#` | _adapter |
| `AdvertiserVerification` | `adcp.types.media_buy.AdvertiserVerification` | `media-buy/acceptance-policy-requirement.json#/oneOf/1` | _flat |
| `AgeDeterminationBasis` | `adcp.types.enums.AgeDeterminationBasis` | `enums/age-determination-basis.json#` | _flat |
| `AgeVerificationMethod` | `adcp.types.enums.AgeVerificationMethod` | `enums/age-verification-method.json#` | _flat |
| `AgentComplianceChangedAgent` | `adcp.types.core.AgentComplianceChangedAgent` | `core/registry-event.json#/oneOf/12` | _flat |
| `AgentDeclarations` | `adcp.types.core.AgentDeclarations` | `core/principal-declarations.json#` | _adapter |
| `AgentDeployment` | `adcp.types.core.DeploymentAgent` | `core/deployment.json#/oneOf/1` | _adapter |
| `AgentDestination` | `adcp.types.core.DestinationAgent` | `core/destination.json#/oneOf/1` | _adapter |
| `AgentDiscoveredAgent` | `adcp.types.core.AgentDiscoveredAgent` | `core/registry-event.json#/oneOf/9` | _flat |
| `AgentEncryptionKey` | `adcp.types.core.AgentEncryptionKey` | `core/agent-encryption-key.json#` | _flat |
| `AgentNotificationConfig` | `adcp.types.core.AgentNotificationConfig` | `core/agent-notification-config.json#` | _adapter |
| `AgentNotificationConfigState` | `adcp.types.core.AgentNotificationConfigState` | `core/agent-notification-config-state.json#` | _adapter |
| `AgentNotificationConfigStateAuthentication` | `adcp.types.core.AgentNotificationConfigStateAuthentication` | `core/agent-notification-config-state.json#/properties/authentication` | _flat |
| `AgentPermissionDeniedDetails` | `adcp.types.error_details.AgentPermissionDeniedDetails` | `error-details/agent-permission-denied.json#` | _adapter |
| `AgentPlacementFormatDeclaration` | `adcp.types.core.AgentPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/12` | _flat |
| `AgentProfilePayload` | `adcp.types.core.RegistryEventAgentProfilePayload` | `core/registry-event.json#/$defs/agentProfilePayload` | legacy_names |
| `AgentProfileUpdatedAgent` | `adcp.types.core.AgentProfileUpdatedAgent` | `core/registry-event.json#/oneOf/11` | _flat |
| `AgentRemovedAgent` | `adcp.types.core.AgentRemovedAgent` | `core/registry-event.json#/oneOf/10` | _flat |
| `AgentReportingDestination` | `adcp.types.core.AgentReportingDestination` | `core/agent-reporting-destination.json#` | _adapter |
| `AgentReportingDestination1` | `adcp.types.core.FileTransferDestination` | `core/agent-reporting-destination.json#/oneOf/0` | _flat |
| `AgentReportingDestination2` | `adcp.types.core.WarehouseMaterializationDestination` | `core/agent-reporting-destination.json#/oneOf/1` | _flat |
| `AgentReportingDestination3` | `adcp.types.core.DatasetShareRecipient` | `core/agent-reporting-destination.json#/oneOf/2` | _flat |
| `AgentReportingDestinationState` | `adcp.types.core.AgentReportingDestinationState` | `core/agent-reporting-destination-state.json#` | _adapter |
| `AgentReportingDestinationStateSetup` | `adcp.types.core.AgentReportingDestinationStateSetup` | `core/agent-reporting-destination-state.json#/properties/setup` | _flat |
| `AgentSigningKey` | `adcp.types.core.AgentSigningKey` | `core/agent-signing-key.json#` | _flat |
| `AgentVerificationEarnedAgent` | `adcp.types.core.AgentVerificationEarnedAgent` | `core/registry-event.json#/oneOf/13` | _flat |
| `AgentVerificationLostAgent` | `adcp.types.core.AgentVerificationLostAgent` | `core/registry-event.json#/oneOf/14` | _flat |
| `AgentWebhookChallenge` | `adcp.types.core.AgentWebhookChallenge` | `core/agent-webhook-challenge.json#` | _flat |
| `AgentWebhookChallengeDeliveryAuth` | `adcp.types.core.AgentWebhookChallengeDeliveryAuth` | `core/agent-webhook-challenge.json#/properties/delivery_auth` | _flat |
| `AgenticAdvertisingOrgVerificationTokenClaims` | `adcp.types.core.AgenticAdvertisingOrgVerificationTokenClaims` | `core/verification-token-claims.json#` | _flat |
| `AgenticadvertisingOrgVerificationTokenClaims` | `adcp.types.core.AgenticAdvertisingOrgVerificationTokenClaims` | `core/verification-token-claims.json#` | _flat |
| `Aggregate` | `adcp.types.property.ValidatePropertyDeliveryResponseAggregate` | `property/validate-property-delivery-response.json#/properties/aggregate` | legacy_names |
| `AggregatedTotals` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseAggregatedTotals` | `media-buy/get-media-buy-delivery-response.json#/properties/aggregated_totals` | _adapter |
| `AiTool` | `adcp.types.core.ProvenanceAiTool` | `core/provenance.json#/properties/ai_tool` | _adapter |
| `Allocations` | `adcp.types.governance.SyncPlansRequestPlansItemBudgetAllocationsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/properties/allocations/additionalProperties` | _flat |
| `AllowedIntervals` | `adcp.types.core.AllowedIntervals` | `core/frequency-cap-interval-constraints.json#/oneOf/0` | _flat · **BRANCH** |
| `AllowedValues` | `adcp.types.core.AllowedValues` | `core/frequency-cap-impression-constraints.json#/oneOf/0` | _flat · **BRANCH** |
| `Alternatives` | `adcp.types.media_buy.ProposalRefinementAlternatives` | `media-buy/proposal-refinement.json#/properties/alternatives` | _flat |
| `AnyOf1` | `adcp.types.governance.AgentUrl` | `governance/accepted-governance-agents.json#/properties/any_of/items/oneOf/0` | _flat |
| `AnyOf2` | `adcp.types.governance.Verification` | `governance/accepted-governance-agents.json#/properties/any_of/items/oneOf/1` | _flat |
| `AppItem` | `adcp.types.core.AppItem` | `core/app-item.json#` | _flat |
| `AppliedPrincipalConfiguration` | `adcp.types.protocol.AppliedPrincipalConfiguration` | `protocol/sync-principal-response.json#/properties/result/oneOf/0` | _flat |
| `AppliesTo` | `adcp.types.core.WholesaleFeedEventAppliesTo` | `core/wholesale-feed-event.json#/$defs/appliesTo` | legacy_names |
| `AppliesTo1` | `adcp.types.core.Public` | `core/wholesale-feed-event.json#/$defs/appliesTo/oneOf/0` | _flat |
| `AppliesTo2` | `adcp.types.core.AppliesToAccount` | `core/wholesale-feed-event.json#/$defs/appliesTo/oneOf/1` | _flat |
| `AppliesToAccount` | `adcp.types.core.AppliesToAccount` | `core/wholesale-feed-event.json#/$defs/appliesTo/oneOf/1` | _flat |
| `Artifact` | `adcp.types.content_standards.Artifact` | `content-standards/artifact.json#` | _adapter |
| `ArtifactAssetAccess` | `adcp.types.content_standards.ArtifactAssetAccess` | `content-standards/artifact.json#/$defs/asset_access` | _flat |
| `ArtifactAssetsItem` | `adcp.types.content_standards.ArtifactAssetsItem` | `content-standards/artifact.json#/properties/assets/items` | _flat |
| `ArtifactIdentifiers` | `adcp.types.content_standards.ArtifactIdentifiers` | `content-standards/artifact.json#/properties/identifiers` | _flat |
| `ArtifactMetadata` | `adcp.types.content_standards.ArtifactMetadata` | `content-standards/artifact.json#/properties/metadata` | _flat |
| `ArtifactRef` | `adcp.types.trusted_match.ContextMatchRequestArtifactRefsItem` | `trusted-match/context-match-request.json#/properties/artifact_refs/items` | _flat |
| `ArtifactWebhook` | `adcp.types.media_buy.CreateMediaBuyRequestArtifactWebhook` | `media-buy/create-media-buy-request.json#/properties/artifact_webhook` | legacy_names |
| `ArtifactWebhookPayload` | `adcp.types.content_standards.ArtifactWebhookPayload` | `content-standards/artifact-webhook-payload.json#` | _adapter |
| `ArtifactWebhookPayloadArtifactsItem` | `adcp.types.content_standards.ArtifactWebhookPayloadArtifactsItem` | `content-standards/artifact-webhook-payload.json#/properties/artifacts/items` | _flat |
| `ArtifactWebhookPayloadPagination` | `adcp.types.content_standards.ArtifactWebhookPayloadPagination` | `content-standards/artifact-webhook-payload.json#/properties/pagination` | _flat |
| `ArtifactsMediaBuyId` | `adcp.types.content_standards.ArtifactsMediaBuyId` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0` | _flat |
| `Ask` | `adcp.types.media_buy.Ask` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/3` | _flat |
| `AssessmentStatus` | `adcp.types.enums.AssessmentStatus` | `enums/assessment-status.json#` | _flat |
| `Asset` | `adcp.types.brand.GetBrandIdentitySuccessAssetsItem` | `brand/get-brand-identity-response.json#/oneOf/0/properties/assets/items` | _adapter |
| `AssetAccess` | `adcp.types.content_standards.ArtifactAssetAccess` | `content-standards/artifact.json#/$defs/asset_access` | legacy_names |
| `AssetAccess1` | `adcp.types.content_standards.BearerToken` | `content-standards/artifact.json#/$defs/asset_access/oneOf/0` | _flat |
| `AssetAccess2` | `adcp.types.content_standards.ServiceAccount` | `content-standards/artifact.json#/$defs/asset_access/oneOf/1` | _flat |
| `AssetAccess3` | `adcp.types.content_standards.SignedUrl` | `content-standards/artifact.json#/$defs/asset_access/oneOf/2` | _flat |
| `AssetContentType` | `adcp.types.enums.AssetContentType` | `enums/asset-content-type.json#` | _adapter |
| `AssetImage` | `adcp.types.core.AssetImage` | `core/product-card-reference-asset.json#/properties/asset/oneOf/0` | _flat |
| `AssetInstance` | `adcp.types.core.AssetVariant` | `core/assets/asset-union.json#` | _adapter |
| `AssetMarkdown` | `adcp.types.core.AssetMarkdown` | `core/product-card-reference-asset.json#/properties/asset/oneOf/2` | _flat |
| `AssetOutsideAcceptedVersionIntersection` | `adcp.types.error_details.AssetOutsideAcceptedVersionIntersection` | `error-details/vast-version-mismatch.json#/anyOf/0` | _flat |
| `AssetPoolBinding` | `adcp.types.core.CatalogFieldBindingAssetPoolBinding` | `core/requirements/catalog-field-binding.json#/definitions/AssetPoolBinding` | legacy_names |
| `AssetRequirements` | `adcp.types.core.AssetRequirements` | `core/requirements/asset-requirements.json#` | _flat |
| `AssetRequirementsAudio` | `adcp.types.core.AssetRequirementsAudio` | `core/requirements/asset-requirements.json#/anyOf/2` | _flat |
| `AssetRequirementsImage` | `adcp.types.core.AssetRequirementsImage` | `core/requirements/asset-requirements.json#/anyOf/0` | _flat |
| `AssetRequirementsMarkdown` | `adcp.types.core.AssetRequirementsMarkdown` | `core/requirements/asset-requirements.json#/anyOf/4` | _flat |
| `AssetRequirementsText` | `adcp.types.core.AssetRequirementsText` | `core/requirements/asset-requirements.json#/anyOf/3` | _flat |
| `AssetRequirementsVideo` | `adcp.types.core.AssetRequirementsVideo` | `core/requirements/asset-requirements.json#/anyOf/1` | _flat |
| `AssetRequirementsWebhook` | `adcp.types.core.AssetRequirementsWebhook` | `core/requirements/asset-requirements.json#/anyOf/11` | _flat |
| `AssetType` | `adcp.types.enums.AssetContentType` | `enums/asset-content-type.json#` | _adapter |
| `AssetUrl` | `adcp.types.core.AssetUrl` | `core/product-card-reference-asset.json#/properties/asset/oneOf/3` | _flat |
| `AssetVariant` | `adcp.types.core.AssetVariant` | `core/assets/asset-union.json#` | _adapter |
| `AssetVariantAudio` | `adcp.types.core.AssetVariantAudio` | `core/assets/asset-union.json#/oneOf/2` | _flat |
| `AssetVariantCatalog` | `adcp.types.core.AssetVariantCatalog` | `core/assets/asset-union.json#/oneOf/19` | _flat |
| `AssetVariantCss` | `adcp.types.core.AssetVariantCss` | `core/assets/asset-union.json#/oneOf/14` | _flat |
| `AssetVariantDaastInline` | `adcp.types.core.AssetVariantDaastInline` | `core/assets/asset-union.json#/oneOf/16` | _flat |
| `AssetVariantDaastTracker` | `adcp.types.core.AssetVariantDaastTracker` | `core/assets/asset-union.json#/oneOf/24` | _flat |
| `AssetVariantDaastUrl` | `adcp.types.core.AssetVariantDaastUrl` | `core/assets/asset-union.json#/oneOf/15` | _flat |
| `AssetVariantHtml` | `adcp.types.core.AssetVariantHtml` | `core/assets/asset-union.json#/oneOf/10` | _flat |
| `AssetVariantImage` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | _flat |
| `AssetVariantJavascript` | `adcp.types.core.AssetVariantJavascript` | `core/assets/asset-union.json#/oneOf/11` | _flat |
| `AssetVariantMarkdown` | `adcp.types.core.AssetVariantMarkdown` | `core/assets/asset-union.json#/oneOf/17` | _flat |
| `AssetVariantText` | `adcp.types.core.AssetVariantText` | `core/assets/asset-union.json#/oneOf/8` | _flat |
| `AssetVariantUrl` | `adcp.types.core.AssetVariantUrl` | `core/assets/asset-union.json#/oneOf/9` | _flat |
| `AssetVariantVastInline` | `adcp.types.core.AssetVariantVastInline` | `core/assets/asset-union.json#/oneOf/4` | _flat |
| `AssetVariantVastTracker` | `adcp.types.core.AssetVariantVastTracker` | `core/assets/asset-union.json#/oneOf/23` | _flat |
| `AssetVariantVastUrl` | `adcp.types.core.AssetVariantVastUrl` | `core/assets/asset-union.json#/oneOf/3` | _flat |
| `AssetVariantVideo` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | _flat |
| `AssetVariantWebhook` | `adcp.types.core.AssetVariantWebhook` | `core/assets/asset-union.json#/oneOf/13` | _flat |
| `AssetVariantZip` | `adcp.types.core.AssetVariantZip` | `core/assets/asset-union.json#/oneOf/12` | _flat |
| `AssetVideo` | `adcp.types.core.AssetVideo` | `core/product-card-reference-asset.json#/properties/asset/oneOf/1` | _flat |
| `Assets` | `adcp.types.core.IndividualImageAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/0` | _adapter |
| `Assets1` | `adcp.types.content_standards.ItemText` | `content-standards/artifact.json#/properties/assets/items/oneOf/0` | _flat |
| `Assets10` | `adcp.types.core.IndividualAudioAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/2` | _adapter |
| `Assets11` | `adcp.types.core.IndividualTextAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/3` | _adapter |
| `Assets12` | `adcp.types.core.IndividualMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/4` | _adapter |
| `Assets13` | `adcp.types.core.IndividualHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/5` | _adapter |
| `Assets14` | `adcp.types.core.IndividualCssAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/6` | _adapter |
| `Assets15` | `adcp.types.core.IndividualJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/7` | _adapter |
| `Assets16` | `adcp.types.core.IndividualZipAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/8` | _flat |
| `Assets17` | `adcp.types.core.IndividualVastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/9` | _adapter |
| `Assets18` | `adcp.types.core.IndividualDaastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/10` | _adapter |
| `Assets19` | `adcp.types.core.IndividualUrlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/11` | _adapter |
| `Assets2` | `adcp.types.content_standards.Image` | `content-standards/artifact.json#/properties/assets/items/oneOf/1` | _flat |
| `Assets20` | `adcp.types.core.IndividualWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/12` | _adapter |
| `Assets21` | `adcp.types.core.IndividualBriefAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/13` | _adapter |
| `Assets22` | `adcp.types.core.IndividualCatalogAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/14` | _adapter |
| `Assets23` | `adcp.types.core.IndividualDisplayTagAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/15` | _flat |
| `Assets24` | `adcp.types.core.IndividualPublishedPostAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/16` | _flat |
| `Assets25` | `adcp.types.core.IndividualCardAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/17` | _flat |
| `Assets26` | `adcp.types.core.IndividualPixelTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/18` | _flat |
| `Assets27` | `adcp.types.core.IndividualVastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/19` | _flat |
| `Assets28` | `adcp.types.core.IndividualDaastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/20` | _flat |
| `Assets29` | `adcp.types.core.RepeatableGroupAsset` | `core/format.json#/properties/assets/items/oneOf/1` | _adapter |
| `Assets3` | `adcp.types.content_standards.Video` | `content-standards/artifact.json#/properties/assets/items/oneOf/2` | _flat |
| `Assets31` | `adcp.types.core.GroupImageAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/0` | _adapter |
| `Assets32` | `adcp.types.core.GroupVideoAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/1` | _adapter |
| `Assets33` | `adcp.types.core.GroupAudioAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/2` | _adapter |
| `Assets34` | `adcp.types.core.GroupTextAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/3` | _adapter |
| `Assets35` | `adcp.types.core.GroupMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/4` | _adapter |
| `Assets36` | `adcp.types.core.GroupHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/5` | _adapter |
| `Assets37` | `adcp.types.core.GroupCssAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/6` | _adapter |
| `Assets38` | `adcp.types.core.GroupJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/7` | _adapter |
| `Assets39` | `adcp.types.core.GroupZipAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/8` | _flat |
| `Assets4` | `adcp.types.content_standards.Audio` | `content-standards/artifact.json#/properties/assets/items/oneOf/3` | _flat |
| `Assets40` | `adcp.types.core.GroupVastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/9` | _adapter |
| `Assets41` | `adcp.types.core.GroupDaastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/10` | _adapter |
| `Assets42` | `adcp.types.core.GroupUrlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/11` | _adapter |
| `Assets43` | `adcp.types.core.GroupWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/12` | _adapter |
| `Assets44` | `adcp.types.core.GroupBriefAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/13` | _flat |
| `Assets45` | `adcp.types.core.GroupCatalogAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/14` | _flat |
| `Assets46` | `adcp.types.core.GroupDisplayTagAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/15` | _flat |
| `Assets47` | `adcp.types.core.GroupPublishedPostAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/16` | _flat |
| `Assets48` | `adcp.types.core.GroupCardAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/17` | _flat |
| `Assets49` | `adcp.types.core.GroupPixelTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/18` | _flat |
| `Assets50` | `adcp.types.core.GroupVastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/19` | _flat |
| `Assets51` | `adcp.types.core.GroupDaastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/20` | _flat |
| `Assets9` | `adcp.types.core.IndividualVideoAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/1` | _adapter |
| `Assets94` | `adcp.types.core.RepeatableGroupAsset` | `core/format.json#/properties/assets/items/oneOf/1` | _adapter |
| `AssignOrUpdate` | `adcp.types.creative.AssignOrUpdate` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/0` | _flat |
| `AssignedPackage` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItem` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments/properties/assigned_packages/items` | _adapter |
| `Assignment` | `adcp.types.creative.SyncCreativesRequestAssignmentsItem` | `creative/sync-creatives-request.json#/properties/assignments/items` | _flat |
| `AssignmentOperations1` | `adcp.types.creative.AssignOrUpdate` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/0` | _flat |
| `AssignmentOperations2` | `adcp.types.creative.Unassign` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/1` | _flat |
| `AssignmentOperations3` | `adcp.types.creative.ReplaceAssignment` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/2` | _flat |
| `Assignments` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignments` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments` | _adapter |
| `Attestation` | `adcp.types.trusted_match.IdentityMatchRequestIdentitiesItemAttestation` | `trusted-match/identity-match-request.json#/properties/identities/items/properties/attestation` | legacy_names |
| `AttestationAgentIssuer` | `adcp.types.core.AttestationAgentIssuer` | `core/attestation-issuer.json#/oneOf/1` | _flat |
| `AttestationAgentSubject` | `adcp.types.core.AttestationAgentSubject` | `core/attestation-subject.json#/oneOf/1` | _flat |
| `AttestationBrandIssuer` | `adcp.types.core.AttestationBrandIssuer` | `core/attestation-issuer.json#/oneOf/0` | _flat |
| `AttestationBrandSubject` | `adcp.types.core.AttestationBrandSubject` | `core/attestation-subject.json#/oneOf/0` | _flat |
| `AttestationCapabilities` | `adcp.types.core.AttestationCapabilities` | `core/attestation-capabilities.json#` | _flat |
| `AttestationCapabilitiesAcceptedIssuersItem` | `adcp.types.core.AttestationCapabilitiesAcceptedIssuersItem` | `core/attestation-capabilities.json#/properties/accepted_issuers/items` | _flat |
| `AttestationCapabilitiesAcceptedIssuersItemResolversItem` | `adcp.types.core.AttestationCapabilitiesAcceptedIssuersItemResolversItem` | `core/attestation-capabilities.json#/properties/accepted_issuers/items/properties/resolvers/items` | _flat |
| `AttestationCapabilitiesAcceptedVerifiersItem` | `adcp.types.core.AttestationCapabilitiesAcceptedVerifiersItem` | `core/attestation-capabilities.json#/properties/accepted_verifiers/items` | _flat |
| `AttestationClaim` | `adcp.types.enums.AttestationClaim` | `enums/attestation-claim.json#` | _flat |
| `AttestationCredentialUriLocator` | `adcp.types.core.AttestationCredentialUriLocator` | `core/attestation-reference.json#/properties/locator/oneOf/0` | _flat |
| `AttestationEvaluation` | `adcp.types.core.AttestationEvaluation` | `core/attestation-evaluation.json#` | _flat |
| `AttestationEvaluationActionBinding` | `adcp.types.core.AttestationEvaluationActionBinding` | `core/attestation-evaluation.json#/properties/action_binding` | _flat |
| `AttestationEvaluation_1` | `adcp.types.core.AttestationEvaluation` | `core/attestation-evaluation.json#` | legacy_names |
| `AttestationIssuer` | `adcp.types.core.AttestationIssuer` | `core/attestation-issuer.json#` | _flat |
| `AttestationIssuer1` | `adcp.types.core.AttestationBrandIssuer` | `core/attestation-issuer.json#/oneOf/0` | _flat |
| `AttestationIssuer2` | `adcp.types.core.AttestationAgentIssuer` | `core/attestation-issuer.json#/oneOf/1` | _flat |
| `AttestationIssuer3` | `adcp.types.core.AttestationOriginIssuer` | `core/attestation-issuer.json#/oneOf/2` | _flat |
| `AttestationIssuerCredentialIdLocator` | `adcp.types.core.AttestationIssuerCredentialIdLocator` | `core/attestation-reference.json#/properties/locator/oneOf/1` | _flat |
| `AttestationOriginIssuer` | `adcp.types.core.AttestationOriginIssuer` | `core/attestation-issuer.json#/oneOf/2` | _flat |
| `AttestationRef` | `adcp.types.core.AudienceEvidenceAttestationRefsItem` | `core/audience-evidence.json#/properties/attestation_refs/items` | _flat |
| `AttestationReference` | `adcp.types.core.AttestationReference` | `core/attestation-reference.json#` | _flat |
| `AttestationReferenceEmbeddedCredential` | `adcp.types.core.AttestationReferenceEmbeddedCredential` | `core/attestation-reference.json#/properties/embedded_credential` | _flat |
| `AttestationReferenceLocator` | `adcp.types.core.AttestationReferenceLocator` | `core/attestation-reference.json#/properties/locator` | _flat |
| `AttestationReferenceValidityHint` | `adcp.types.core.AttestationReferenceValidityHint` | `core/attestation-reference.json#/properties/validity_hint` | _flat |
| `AttestationReferenceVerifyAgent` | `adcp.types.core.AttestationReferenceVerifyAgent` | `core/attestation-reference.json#/properties/verify_agent` | _flat |
| `AttestationResourceSubject` | `adcp.types.core.AttestationResourceSubject` | `core/attestation-subject.json#/oneOf/2` | _flat |
| `AttestationSubject` | `adcp.types.core.AttestationSubject` | `core/attestation-subject.json#` | _flat |
| `AttestationSubject1` | `adcp.types.core.AttestationBrandSubject` | `core/attestation-subject.json#/oneOf/0` | _flat |
| `AttestationSubject2` | `adcp.types.core.AttestationAgentSubject` | `core/attestation-subject.json#/oneOf/1` | _flat |
| `AttestationSubject3` | `adcp.types.core.AttestationResourceSubject` | `core/attestation-subject.json#/oneOf/2` | _flat |
| `AttributeDefinition` | `adcp.types.governance.AttributeDefinition` | `governance/attribute-definition.json#` | _flat |
| `AttributeDefinitionRegulatoryBasisItem` | `adcp.types.governance.AttributeDefinitionRegulatoryBasisItem` | `governance/attribute-definition.json#/properties/regulatory_basis/items` | _flat |
| `AttributionMethodology` | `adcp.types.enums.AttributionMethodology` | `enums/attribution-methodology.json#` | _flat |
| `AttributionModel` | `adcp.types.enums.AttributionModel` | `enums/attribution-model.json#` | _flat |
| `AttributionWindow` | `adcp.types.common.AttributionWindow` | `core/attribution-window.json#` | _flat |
| `Audience` | `adcp.types.media_buy.SyncAudiencesRequestAudiencesItem` | `media-buy/sync-audiences-request.json#/properties/audiences/items` | _adapter |
| `AudienceActivation` | `adcp.types.core.ProductAudienceActivation` | `core/product.json#/properties/audience_activation` | legacy_names |
| `AudienceActivationMethod` | `adcp.types.core.AudienceActivationMethod` | `core/audience-activation-method.json#` | _flat |
| `AudienceActivationMethod1` | `adcp.types.core.AdCPAudienceSync` | `core/audience-activation-method.json#/oneOf/0` | _flat |
| `AudienceActivationMethod2` | `adcp.types.core.TMPIdentityMatch` | `core/audience-activation-method.json#/oneOf/1` | _flat |
| `AudienceActivationMethod3` | `adcp.types.core.AudienceActivationMethodFileTransfer` | `core/audience-activation-method.json#/oneOf/2` | _flat |
| `AudienceActivationMethod4` | `adcp.types.core.AudienceActivationMethodDatasetQuery` | `core/audience-activation-method.json#/oneOf/3` | _flat |
| `AudienceActivationMethod5` | `adcp.types.core.AudienceActivationMethodCleanRoom` | `core/audience-activation-method.json#/oneOf/4` | _flat |
| `AudienceActivationMethod6` | `adcp.types.core.AudienceActivationMethodPlatformDistribution` | `core/audience-activation-method.json#/oneOf/5` | _flat |
| `AudienceActivationMethodCleanRoom` | `adcp.types.core.AudienceActivationMethodCleanRoom` | `core/audience-activation-method.json#/oneOf/4` | _flat |
| `AudienceActivationMethodDatasetQuery` | `adcp.types.core.AudienceActivationMethodDatasetQuery` | `core/audience-activation-method.json#/oneOf/3` | _flat |
| `AudienceActivationMethodFileTransfer` | `adcp.types.core.AudienceActivationMethodFileTransfer` | `core/audience-activation-method.json#/oneOf/2` | _flat |
| `AudienceActivationMethodPlatformDistribution` | `adcp.types.core.AudienceActivationMethodPlatformDistribution` | `core/audience-activation-method.json#/oneOf/5` | _flat |
| `AudienceActivationMethods` | `adcp.types.core.SyncAudiences` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/0` | _flat |
| `AudienceActivationMethods1` | `adcp.types.core.TmpIdentityMatch` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/1` | _flat |
| `AudienceActivationMethods2` | `adcp.types.core.ItemFileTransfer` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/2` | _flat |
| `AudienceActivationMethods3` | `adcp.types.core.ItemDatasetQuery` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/3` | _flat |
| `AudienceActivationMethods4` | `adcp.types.core.ItemCleanRoom` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/4` | _flat |
| `AudienceActivationMethods5` | `adcp.types.core.ItemPlatformDistribution` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/5` | _flat |
| `AudienceCharacteristic` | `adcp.types.core.AudienceCharacteristic` | `core/audience-characteristic.json#` | _flat |
| `AudienceCharacteristicRange` | `adcp.types.core.AudienceCharacteristicRange` | `core/audience-characteristic.json#/properties/range` | _flat |
| `AudienceCharacteristicTaxonomy` | `adcp.types.core.AudienceCharacteristicTaxonomy` | `core/audience-characteristic.json#/properties/taxonomy` | _flat |
| `AudienceConstraints` | `adcp.types.governance.AudienceConstraints` | `governance/audience-constraints.json#` | _flat |
| `AudienceDistribution` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetricsAudienceDistribution` | `governance/check-governance-request.json#/properties/delivery_metrics/properties/audience_distribution` | legacy_names |
| `AudienceDistribution1` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetricsAudienceDistribution` | `governance/check-governance-request.json#/properties/delivery_metrics/properties/audience_distribution` | legacy_names |
| `AudienceEvidence` | `adcp.types.core.AudienceEvidence` | `core/audience-evidence.json#` | _adapter |
| `AudienceEvidenceAttestationRefsItem` | `adcp.types.core.AudienceEvidenceAttestationRefsItem` | `core/audience-evidence.json#/properties/attestation_refs/items` | _flat |
| `AudienceEvidenceAttestationRefsItemSubject` | `adcp.types.core.AudienceEvidenceAttestationRefsItemSubject` | `core/audience-evidence.json#/properties/attestation_refs/items/allOf/1/properties/subject` | _flat |
| `AudienceEvidenceBaseline` | `adcp.types.core.AudienceEvidenceBaseline` | `core/audience-evidence.json#/properties/baseline` | _flat |
| `AudienceEvidenceMethodology` | `adcp.types.enums.AudienceEvidenceMethodology` | `enums/audience-evidence-methodology.json#` | _flat |
| `AudienceEvidencePin` | `adcp.types.core.AudienceEvidencePin` | `core/audience-evidence-pin.json#` | _adapter |
| `AudienceEvidenceRequirements` | `adcp.types.core.AudienceEvidenceRequirements` | `core/audience-evidence-requirements.json#` | _flat |
| `AudienceEvidenceRequirementsMaximumAge` | `adcp.types.core.AudienceEvidenceRequirementsMaximumAge` | `core/audience-evidence-requirements.json#/properties/maximum_age` | _flat |
| `AudienceEvidenceSelection` | `adcp.types.core.AudienceEvidenceSelection` | `core/audience-evidence-selection.json#` | _adapter |
| `AudienceEvidenceSelectionAttestationEvaluationsItem` | `adcp.types.core.AudienceEvidenceSelectionAttestationEvaluationsItem` | `core/audience-evidence-selection.json#/properties/attestation_evaluations/items` | _flat |
| `AudienceEvidenceSelectionAttestationEvaluationsItemEvaluation` | `adcp.types.core.AudienceEvidenceSelectionAttestationEvaluationsItemEvaluation` | `core/audience-evidence-selection.json#/properties/attestation_evaluations/items/properties/evaluation` | _flat |
| `AudienceEvidenceSelectionAttestationEvaluationsItemEvaluationActionBinding` | `adcp.types.core.AudienceEvidenceSelectionAttestationEvaluationsItemEvaluationActionBinding` | `core/audience-evidence-selection.json#/properties/attestation_evaluations/items/properties/evaluation/allOf/1/properties/action_binding` | _flat |
| `AudienceForecastDimension` | `adcp.types.core.AudienceForecastDimension` | `core/forecast-dimension-audience.json#` | _flat |
| `AudienceMember` | `adcp.types.core.AudienceMember` | `core/audience-member.json#` | _flat |
| `AudienceMemberUidsItem` | `adcp.types.core.AudienceMemberUidsItem` | `core/audience-member.json#/properties/uids/items` | _flat |
| `AudienceResolutionMethod` | `adcp.types.enums.AudienceResolutionMethod` | `enums/audience-resolution-method.json#` | _flat |
| `AudienceSelector` | `adcp.types.core.AudienceSelector` | `core/audience-selector.json#` | _flat |
| `AudienceSelector1` | `adcp.types.core.SignalBinary` | `core/audience-selector.json#/oneOf/0` | _flat |
| `AudienceSelector2` | `adcp.types.core.SignalCategorical` | `core/audience-selector.json#/oneOf/1` | _flat |
| `AudienceSelector3` | `adcp.types.core.SignalNumeric` | `core/audience-selector.json#/oneOf/2` | _flat |
| `AudienceSelector4` | `adcp.types.core.Description` | `core/audience-selector.json#/oneOf/3` | _flat |
| `AudienceSource` | `adcp.types.enums.AudienceSource` | `enums/audience-source.json#` | _adapter |
| `AudienceSource1` | `adcp.types.core.Dataset` | `core/audience-source.json#/oneOf/0` | _flat |
| `AudienceSource2` | `adcp.types.core.PlatformSegment` | `core/audience-source.json#/oneOf/1` | _flat |
| `AudienceStatus` | `adcp.types.enums.AudienceStatus` | `enums/audience-status.json#` | _flat |
| `AudienceSubjectType` | `adcp.types.enums.AudienceSubjectType` | `enums/audience-subject-type.json#` | _flat |
| `AudienceTargeting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAudienceTargeting` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/audience_targeting` | legacy_names |
| `AudienceTooSmallDetails` | `adcp.types.error_details.AudienceTooSmallDetails` | `error-details/audience-too-small.json#` | _adapter |
| `Audio` | `adcp.types.content_standards.Audio` | `content-standards/artifact.json#/properties/assets/items/oneOf/3` | _flat |
| `AudioAsset` | `adcp.types.core.AudioAsset` | `core/assets/audio-asset.json#` | _adapter |
| `AudioAssetRequirements` | `adcp.types.core.AudioAssetRequirements` | `core/requirements/audio-asset-requirements.json#` | _flat |
| `AudioChannelLayout` | `adcp.types.enums.AudioChannelLayout` | `enums/audio-channel-layout.json#` | _flat |
| `AudioContent` | `adcp.types.core.AudioAsset` | `core/assets/audio-asset.json#` | _adapter |
| `AudioDistributionType` | `adcp.types.enums.AudioDistributionType` | `enums/audio-distribution-type.json#` | _flat |
| `AudioFormatAsset` | `adcp.types.core.IndividualAudioAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/2` | _adapter |
| `AudioFormatGroupAsset` | `adcp.types.core.GroupAudioAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/2` | _adapter |
| `Authentication` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItemAuthentication` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items/properties/authentication` | _adapter |
| `AuthenticationScheme` | `adcp.types.common.AuthenticationScheme` | `enums/auth-scheme.json#` | _adapter |
| `AuthoritativeLocation` | `adcp.types.adagents.AuthoritativeLocation` | `adagents.json#/oneOf/0` | _flat |
| `AuthoritativeLocationRedirect` | `adcp.types.brand.AuthoritativeLocationRedirect` | `brand.json#/oneOf/0` | _flat |
| `AuthorizationGrantedAuthorization` | `adcp.types.core.AuthorizationGrantedAuthorization` | `core/registry-event.json#/oneOf/17` | _flat |
| `AuthorizationModifiedAuthorization` | `adcp.types.core.AuthorizationModifiedAuthorization` | `core/registry-event.json#/oneOf/19` | _flat |
| `AuthorizationPayload` | `adcp.types.core.RegistryEventAuthorizationPayload` | `core/registry-event.json#/$defs/authorizationPayload` | legacy_names |
| `AuthorizationRequiredDetails` | `adcp.types.error_details.AuthorizationRequiredDetails` | `error-details/authorization-required.json#` | _adapter |
| `AuthorizationResult` | `adcp.types.property.AuthorizationResult` | `property/authorization-result.json#` | _flat |
| `AuthorizationResultViolation` | `adcp.types.property.AuthorizationResultViolation` | `property/authorization-result.json#/properties/violation` | _flat |
| `AuthorizationRevokedAuthorization` | `adcp.types.core.AuthorizationRevokedAuthorization` | `core/registry-event.json#/oneOf/18` | _flat |
| `AuthorizationSummary` | `adcp.types.property.ValidatePropertyDeliveryResponseAuthorizationSummary` | `property/validate-property-delivery-response.json#/properties/authorization_summary` | legacy_names |
| `AuthorizedAgent` | `adcp.types.core.AuthorizedAgentBaseFields` | `core/authorized-agent-base.json#` | _adapter |
| `AuthorizedAgentBaseFields` | `adcp.types.core.AuthorizedAgentBaseFields` | `core/authorized-agent-base.json#` | _flat |
| `AuthorizedAgents` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents1` | `adcp.types.core.ImageFormatDeclaration` | `core/product-format-declaration.json#/oneOf/0` | _adapter |
| `AuthorizedAgents10` | `adcp.types.core.HostedAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/6` | legacy_names |
| `AuthorizedAgents11` | `adcp.types.core.VASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/7` | legacy_names |
| `AuthorizedAgents12` | `adcp.types.core.DAASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/8` | legacy_names |
| `AuthorizedAgents13` | `adcp.types.core.SponsoredPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/9` | legacy_names |
| `AuthorizedAgents14` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents15` | `adcp.types.core.ResponsiveCreativeFormatDeclaration` | `core/product-format-declaration.json#/oneOf/11` | legacy_names |
| `AuthorizedAgents16` | `adcp.types.core.AgentPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/12` | legacy_names |
| `AuthorizedAgents17` | `adcp.types.core.SellerRenderedStatefulDisplayFormatDeclaration` | `core/product-format-declaration.json#/oneOf/13` | legacy_names |
| `AuthorizedAgents18` | `adcp.types.core.CoordinatedPlacementsFormatDeclaration` | `core/product-format-declaration.json#/oneOf/14` | legacy_names |
| `AuthorizedAgents19` | `adcp.types.core.CustomFormatDeclaration` | `core/product-format-declaration.json#/oneOf/15` | legacy_names |
| `AuthorizedAgents2` | `adcp.types.adagents.AuthoritativeLocation` | `adagents.json#/oneOf/0` | _adapter |
| `AuthorizedAgents20` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents21` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents22` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents23` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents24` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents25` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents26` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents27` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents28` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents29` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents3` | `adcp.types.adagents.AuthoritativeLocation` | `adagents.json#/oneOf/0` | _adapter |
| `AuthorizedAgents30` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents31` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents32` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents33` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents34` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents35` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents36` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents37` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents38` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents39` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents4` | `adcp.types.core.HTML5FormatDeclaration` | `core/product-format-declaration.json#/oneOf/1` | _adapter |
| `AuthorizedAgents40` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents41` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents42` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents43` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents44` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents45` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents46` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents47` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents48` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents5` | `adcp.types.adagents.CommunityFormatRegistry` | `adagents.json#/oneOf/1` | _adapter |
| `AuthorizedAgents6` | `adcp.types.core.DisplayTagFormatDeclaration` | `core/product-format-declaration.json#/oneOf/2` | _adapter |
| `AuthorizedAgents7` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem` | `adagents.json#/oneOf/1/properties/authorized_agents/items` | _adapter |
| `AuthorizedAgents8` | `adcp.types.core.HostedVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/4` | legacy_names |
| `AuthorizedAgents9` | `adcp.types.core.VASTVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/5` | legacy_names |
| `AuthorizedAgentsByInlineProperties` | `adcp.types.adagents.InlineProperties` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/2` | _adapter |
| `AuthorizedAgentsByPropertyId` | `adcp.types.adagents.PropertyIds` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/0` | _adapter |
| `AuthorizedAgentsByPropertyTag` | `adcp.types.adagents.PropertyTags` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/1` | _adapter |
| `AuthorizedAgentsByPublisherProperties` | `adcp.types.adagents.PublisherProperties` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/3` | _adapter |
| `AuthorizedAgentsBySignalId` | `adcp.types.adagents.SignalIds` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/4` | _adapter |
| `AuthorizedAgentsBySignalTag` | `adcp.types.adagents.SignalTags` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/5` | _adapter |
| `AvailabilityHorizon` | `adcp.types.core.ProductOfferFiltersAvailabilityHorizon` | `core/product-offer-filters.json#/properties/availability_horizon` | legacy_names |
| `AvailabilityStatus` | `adcp.types.enums.AvailabilityStatus` | `enums/availability-status.json#` | _flat |
| `AvailableMetric` | `adcp.types.enums.AvailableMetric` | `enums/available-metric.json#` | _adapter |
| `AvailablePackage` | `adcp.types.trusted_match.AvailablePackage` | `trusted-match/available-package.json#` | _adapter |
| `AvailableReportingFrequency` | `adcp.types.enums.ReportingFrequency` | `enums/reporting-frequency.json#` | _adapter |
| `Avatar` | `adcp.types.sponsored_intelligence.Avatar` | `sponsored-intelligence/si-capabilities.json#/properties/modalities/properties/avatar/oneOf/1` | _flat |
| `BRCep` | `adcp.types.core.BRCep` | `core/postal-country-system.json#/anyOf/6` | _flat |
| `Balance` | `adcp.types.account.GetAccountFinancialsSuccessBalance` | `account/get-account-financials-response.json#/oneOf/0/properties/balance` | legacy_names |
| `Bank` | `adcp.types.core.BusinessEntityBank` | `core/business-entity.json#/properties/bank` | legacy_names |
| `BaseCollectionSource` | `adcp.types.collection.BaseCollectionSource` | `collection/base-collection-source.json#` | _flat |
| `BaseCollectionSource1` | `adcp.types.collection.DistributionIDsSource` | `collection/base-collection-source.json#/oneOf/0` | _flat |
| `BaseCollectionSource2` | `adcp.types.collection.PublisherCollectionsSource` | `collection/base-collection-source.json#/oneOf/1` | _flat |
| `BaseCollectionSource3` | `adcp.types.collection.PublisherGenresSource` | `collection/base-collection-source.json#/oneOf/2` | _flat |
| `BaseGroupAsset` | `adcp.types.core.LegacyFormatBaseGroupAsset` | `core/format.json#/$defs/baseGroupAsset` | legacy_names |
| `BaseIndividualAsset` | `adcp.types.core.LegacyFormatBaseIndividualAsset` | `core/format.json#/$defs/baseIndividualAsset` | legacy_names |
| `BasePropertySource` | `adcp.types.property.BasePropertySource` | `property/base-property-source.json#` | _flat |
| `BasePropertySource1` | `adcp.types.property.PublisherTagsSource` | `property/base-property-source.json#/oneOf/0` | _flat |
| `BasePropertySource2` | `adcp.types.property.PublisherPropertyIDsSource` | `property/base-property-source.json#/oneOf/1` | _flat |
| `BasePropertySource3` | `adcp.types.property.DirectIdentifiersSource` | `property/base-property-source.json#/oneOf/2` | _flat |
| `Batch` | `adcp.types.core.Batch` | `core/async-response-data.json#/anyOf/28` | _flat |
| `BearerToken` | `adcp.types.content_standards.BearerToken` | `content-standards/artifact.json#/$defs/asset_access/oneOf/0` | _flat |
| `BiddingPolicy` | `adcp.types.core.BiddingPolicy` | `core/bidding-policy.json#` | _flat |
| `BiddingPolicyCapability` | `adcp.types.core.BiddingPolicyCapability` | `core/bidding-policy-capability.json#` | _flat |
| `BiddingPolicyCapabilityMaxBidWithCostPer` | `adcp.types.core.BiddingPolicyCapabilityMaxBidWithCostPer` | `core/bidding-policy-capability.json#/definitions/max_bid_with_cost_per` | _flat |
| `BiddingPolicyCapabilityMaxBidWithRoas` | `adcp.types.core.BiddingPolicyCapabilityMaxBidWithRoas` | `core/bidding-policy-capability.json#/definitions/max_bid_with_roas` | _flat |
| `BiddingPolicyCapabilityPolicyProfile` | `adcp.types.core.BiddingPolicyCapabilityPolicyProfile` | `core/bidding-policy-capability.json#/definitions/policy_profile` | _flat |
| `BiddingPolicyCapabilityScopeCapability` | `adcp.types.core.BiddingPolicyCapabilityScopeCapability` | `core/bidding-policy-capability.json#/definitions/scope_capability` | _flat |
| `BiddingPolicyCostPer` | `adcp.types.core.BiddingPolicyCostPer` | `core/bidding-policy.json#/properties/cost_per` | _flat |
| `BiddingPolicyRoas` | `adcp.types.core.BiddingPolicyRoas` | `core/bidding-policy.json#/properties/roas` | _flat |
| `BillingNotPermittedForAgentDetails` | `adcp.types.error_details.BillingNotPermittedForAgentDetails` | `error-details/billing-not-permitted-for-agent.json#` | _adapter |
| `BillingNotSupportedDetails` | `adcp.types.error_details.BillingNotSupportedDetails` | `error-details/billing-not-supported.json#` | _adapter |
| `BillingParty` | `adcp.types.enums.BillingParty` | `enums/billing-party.json#` | _flat |
| `Binary` | `adcp.types.media_buy.Binary` | `media-buy/build-creative-request.json#/properties/signal_conditions/items/allOf/0` | _flat |
| `BinaryVerdict` | `adcp.types.enums.BinaryVerdict` | `enums/binary-verdict.json#` | _flat |
| `Bleed` | `adcp.types.core.Uniform` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/0` | _flat |
| `Bleed1` | `adcp.types.core.BottomLeftRightTop` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/1` | _flat |
| `Both` | `adcp.types.creative.Both` | `creative/preview-render.json#/oneOf/2` | _flat |
| `BothEmbedding` | `adcp.types.creative.BothEmbedding` | `creative/preview-render.json#/oneOf/0/properties/embedding` | _flat |
| `BothPreviewRender` | `adcp.types.creative.Both` | `creative/preview-render.json#/oneOf/2` | _adapter |
| `BottomLeftRightTop` | `adcp.types.core.BottomLeftRightTop` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/1` | _flat |
| `Bounds` | `adcp.types.core.OverlayBounds` | `core/overlay.json#/properties/bounds` | legacy_names |
| `BoxDecoration` | `adcp.types.core.PlacementPresentationDocumentBoxDecoration` | `core/placement-presentation.json#/definitions/box_decoration` | legacy_names |
| `Brand` | `adcp.types.protocol.GetAdCPCapabilitiesResponseBrand` | `protocol/get-adcp-capabilities-response.json#/properties/brand` | _adapter |
| `BrandAgent` | `adcp.types.brand.BrandAgent` | `brand.json#/oneOf/2` | _flat |
| `BrandAgentType` | `adcp.types.enums.BrandAgentType` | `enums/brand-agent-type.json#` | _flat |
| `BrandCanonicalDocument` | `adcp.types.brand.BrandCanonicalDocument` | `brand.json#/oneOf/4` | _flat |
| `BrandContext` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyIdArtifactsItemBrandContext` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0/properties/artifacts/items/properties/brand_context` | _flat |
| `BrandDiscovery` | `adcp.types.brand.BrandDiscovery` | `brand.json#` | _flat |
| `BrandDiscoveryAsset` | `adcp.types.brand.BrandDiscoveryAsset` | `brand.json#/definitions/asset` | _flat |
| `BrandDiscoveryAssetLibrary` | `adcp.types.brand.BrandDiscoveryAssetLibrary` | `brand.json#/definitions/asset_library` | _flat |
| `BrandDiscoveryAssetLibraryColorGuide` | `adcp.types.brand.BrandDiscoveryAssetLibraryColorGuide` | `brand.json#/definitions/asset_library/properties/color_guide` | _flat |
| `BrandDiscoveryAssetLibraryColorGuidePalettesItem` | `adcp.types.brand.BrandDiscoveryAssetLibraryColorGuidePalettesItem` | `brand.json#/definitions/asset_library/properties/color_guide/properties/palettes/items` | _flat |
| `BrandDiscoveryAuthorizedOperator` | `adcp.types.brand.BrandDiscoveryAuthorizedOperator` | `brand.json#/definitions/authorized_operator` | _flat |
| `BrandDiscoveryBorderRadius` | `adcp.types.brand.BrandDiscoveryBorderRadius` | `brand.json#/definitions/border_radius` | _flat |
| `BrandDiscoveryBrand` | `adcp.types.brand.BrandDiscoveryBrand` | `brand.json#/definitions/brand` | _flat |
| `BrandDiscoveryBrandAgent` | `adcp.types.brand.BrandDiscoveryBrandAgent` | `brand.json#/definitions/brand_agent` | _flat |
| `BrandDiscoveryBrandAgentEntry` | `adcp.types.brand.BrandDiscoveryBrandAgentEntry` | `brand.json#/definitions/brand_agent_entry` | _flat |
| `BrandDiscoveryBrandAvatar` | `adcp.types.brand.BrandDiscoveryBrandAvatar` | `brand.json#/definitions/brand/properties/avatar` | _flat |
| `BrandDiscoveryBrandCollectionsItem` | `adcp.types.brand.BrandDiscoveryBrandCollectionsItem` | `brand.json#/definitions/brand/properties/collections/items` | _flat |
| `BrandDiscoveryBrandContact` | `adcp.types.brand.BrandDiscoveryBrandContact` | `brand.json#/definitions/brand/properties/contact` | _flat |
| `BrandDiscoveryBrandDisclaimersItem` | `adcp.types.brand.BrandDiscoveryBrandDisclaimersItem` | `brand.json#/definitions/brand/properties/disclaimers/items` | _flat |
| `BrandDiscoveryBrandShapes` | `adcp.types.brand.BrandDiscoveryBrandShapes` | `brand.json#/definitions/brand_shapes` | _flat |
| `BrandDiscoveryBrandShapesUsage` | `adcp.types.brand.BrandDiscoveryBrandShapesUsage` | `brand.json#/definitions/brand_shapes/properties/usage` | _flat |
| `BrandDiscoveryBrandVoiceSynthesis` | `adcp.types.brand.BrandDiscoveryBrandVoiceSynthesis` | `brand.json#/definitions/brand/properties/voice_synthesis` | _flat |
| `BrandDiscoveryColorConstraint` | `adcp.types.brand.BrandDiscoveryColorConstraint` | `brand.json#/definitions/color_constraint` | _flat |
| `BrandDiscoveryColorRef` | `adcp.types.brand.BrandDiscoveryColorRef` | `brand.json#/definitions/color_ref` | _flat |
| `BrandDiscoveryColors` | `adcp.types.brand.BrandDiscoveryColors` | `brand.json#/definitions/colors` | _flat |
| `BrandDiscoveryColorway` | `adcp.types.brand.BrandDiscoveryColorway` | `brand.json#/definitions/colorway` | _flat |
| `BrandDiscoveryCompositionRules` | `adcp.types.brand.BrandDiscoveryCompositionRules` | `brand.json#/definitions/composition_rules` | _flat |
| `BrandDiscoveryCompositionRulesBackgrounds` | `adcp.types.brand.BrandDiscoveryCompositionRulesBackgrounds` | `brand.json#/definitions/composition_rules/properties/backgrounds` | _flat |
| `BrandDiscoveryCompositionRulesOverlays` | `adcp.types.brand.BrandDiscoveryCompositionRulesOverlays` | `brand.json#/definitions/composition_rules/properties/overlays` | _flat |
| `BrandDiscoveryCompositionRulesTexture` | `adcp.types.brand.BrandDiscoveryCompositionRulesTexture` | `brand.json#/definitions/composition_rules/properties/texture` | _flat |
| `BrandDiscoveryContact` | `adcp.types.brand.BrandDiscoveryContact` | `brand.json#/definitions/contact` | _flat |
| `BrandDiscoveryDataSubjectContestation` | `adcp.types.brand.BrandDiscoveryDataSubjectContestation` | `brand.json#/definitions/data_subject_contestation` | _flat |
| `BrandDiscoveryElevation` | `adcp.types.brand.BrandDiscoveryElevation` | `brand.json#/definitions/elevation` | _flat |
| `BrandDiscoveryFontFile` | `adcp.types.brand.BrandDiscoveryFontFile` | `brand.json#/definitions/font_file` | _flat |
| `BrandDiscoveryFontRoleFamily` | `adcp.types.brand.BrandDiscoveryFontRoleFamily` | `brand.json#/definitions/font_role/oneOf/1` | _flat |
| `BrandDiscoveryFonts` | `adcp.types.brand.BrandDiscoveryFonts` | `brand.json#/definitions/fonts` | _flat |
| `BrandDiscoveryGraphicElement` | `adcp.types.brand.BrandDiscoveryGraphicElement` | `brand.json#/definitions/graphic_element` | _flat |
| `BrandDiscoveryGraphicStyle` | `adcp.types.brand.BrandDiscoveryGraphicStyle` | `brand.json#/definitions/graphic_style` | _flat |
| `BrandDiscoveryHouse` | `adcp.types.brand.BrandDiscoveryHouse` | `brand.json#/definitions/house` | _flat |
| `BrandDiscoveryIconography` | `adcp.types.brand.BrandDiscoveryIconography` | `brand.json#/definitions/iconography` | _flat |
| `BrandDiscoveryIconographyUsage` | `adcp.types.brand.BrandDiscoveryIconographyUsage` | `brand.json#/definitions/iconography/properties/usage` | _flat |
| `BrandDiscoveryIdentityRelyingParty` | `adcp.types.brand.BrandDiscoveryIdentityRelyingParty` | `brand.json#/definitions/identity_relying_party` | _flat |
| `BrandDiscoveryLogo` | `adcp.types.brand.BrandDiscoveryLogo` | `brand.json#/definitions/logo` | _flat |
| `BrandDiscoveryLogoPlacement` | `adcp.types.brand.BrandDiscoveryLogoPlacement` | `brand.json#/definitions/logo_placement` | _flat |
| `BrandDiscoveryLogoUsageRule` | `adcp.types.brand.BrandDiscoveryLogoUsageRule` | `brand.json#/definitions/logo_usage_rule` | _flat |
| `BrandDiscoveryLogoUsageRuleMinimumSize` | `adcp.types.brand.BrandDiscoveryLogoUsageRuleMinimumSize` | `brand.json#/definitions/logo_usage_rule/properties/minimum_size` | _flat |
| `BrandDiscoveryMarkLockup` | `adcp.types.brand.BrandDiscoveryMarkLockup` | `brand.json#/definitions/mark_lockup` | _flat |
| `BrandDiscoveryMarkLockupSeparator` | `adcp.types.brand.BrandDiscoveryMarkLockupSeparator` | `brand.json#/definitions/mark_lockup/properties/separator` | _flat |
| `BrandDiscoveryMotionGuidelines` | `adcp.types.brand.BrandDiscoveryMotionGuidelines` | `brand.json#/definitions/motion_guidelines` | _flat |
| `BrandDiscoveryPhotographyStyle` | `adcp.types.brand.BrandDiscoveryPhotographyStyle` | `brand.json#/definitions/photography_style` | _flat |
| `BrandDiscoveryPhotographyStyleFraming` | `adcp.types.brand.BrandDiscoveryPhotographyStyleFraming` | `brand.json#/definitions/photography_style/properties/framing` | _flat |
| `BrandDiscoveryPhotographyStyleSubject` | `adcp.types.brand.BrandDiscoveryPhotographyStyleSubject` | `brand.json#/definitions/photography_style/properties/subject` | _flat |
| `BrandDiscoveryPhotographyStyleSubjectPeople` | `adcp.types.brand.BrandDiscoveryPhotographyStyleSubjectPeople` | `brand.json#/definitions/photography_style/properties/subject/properties/people` | _flat |
| `BrandDiscoveryPortfolioEntry` | `adcp.types.brand.BrandDiscoveryPortfolioEntry` | `brand.json#/definitions/portfolio_entry` | _flat |
| `BrandDiscoveryProductCatalog` | `adcp.types.brand.BrandDiscoveryProductCatalog` | `brand.json#/definitions/product_catalog` | _flat |
| `BrandDiscoveryProductCatalogAgenticCheckout` | `adcp.types.brand.BrandDiscoveryProductCatalogAgenticCheckout` | `brand.json#/definitions/product_catalog/properties/agentic_checkout` | _flat |
| `BrandDiscoveryProperty` | `adcp.types.brand.BrandDiscoveryProperty` | `brand.json#/definitions/property` | _flat |
| `BrandDiscoveryRightsAgent` | `adcp.types.brand.BrandDiscoveryRightsAgent` | `brand.json#/definitions/rights_agent` | _flat |
| `BrandDiscoverySpacing` | `adcp.types.brand.BrandDiscoverySpacing` | `brand.json#/definitions/spacing` | _flat |
| `BrandDiscoverySpacingScale` | `adcp.types.brand.BrandDiscoverySpacingScale` | `brand.json#/definitions/spacing/properties/scale` | _flat |
| `BrandDiscoveryTrademark` | `adcp.types.brand.BrandDiscoveryTrademark` | `brand.json#/definitions/trademark` | _flat |
| `BrandDiscoveryTypeScaleEntry` | `adcp.types.brand.BrandDiscoveryTypeScaleEntry` | `brand.json#/definitions/type_scale_entry` | _flat |
| `BrandDiscoveryVisualGuidelines` | `adcp.types.brand.BrandDiscoveryVisualGuidelines` | `brand.json#/definitions/visual_guidelines` | _flat |
| `BrandDiscoveryVisualGuidelinesTypeScale` | `adcp.types.brand.BrandDiscoveryVisualGuidelinesTypeScale` | `brand.json#/definitions/visual_guidelines/properties/type_scale` | _flat |
| `BrandIdentity` | `adcp.types.brand.BrandDiscoveryBrand` | `brand.json#/definitions/brand` | _adapter |
| `BrandKey` | `adcp.types.core.BrandKey` | `core/brand-key.json#` | _flat |
| `BrandKitOverride` | `adcp.types.core.BrandReferenceBrandKitOverride` | `core/brand-ref.json#/properties/brand_kit_override` | legacy_names |
| `BrandRef` | `adcp.types.core.BrandReference` | `core/brand-ref.json#` | legacy_names |
| `BrandReference` | `adcp.types.core.BrandReference` | `core/brand-ref.json#` | _adapter |
| `BrandReferenceBrandKitOverride` | `adcp.types.core.BrandReferenceBrandKitOverride` | `core/brand-ref.json#/properties/brand_kit_override` | _flat |
| `BrandReferenceBrandKitOverrideColors` | `adcp.types.core.BrandReferenceBrandKitOverrideColors` | `core/brand-ref.json#/properties/brand_kit_override/properties/colors` | _flat |
| `BrandReferenceDataSubjectContestation` | `adcp.types.common.BrandReferenceDataSubjectContestation` | `core/brand-ref.json#/properties/data_subject_contestation` | _flat |
| `BrandResponseAuthorizationResult` | `adcp.types.core.BrandResponseAuthorizationResult` | `core/brand-response-authorization-result.json#` | _flat |
| `BrandResponseAuthorizationResult1` | `adcp.types.core.Trusted` | `core/brand-response-authorization-result.json#/oneOf/0` | legacy_names |
| `BrandResponseAuthorizationResult2` | `adcp.types.core.Untrusted` | `core/brand-response-authorization-result.json#/oneOf/1` | legacy_names |
| `Breakpoint` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayStatesItemBreakpointsItem` | `formats/canonical/seller_rendered_stateful_display.json#/properties/states/items/properties/breakpoints/items` | _flat |
| `Brief` | `adcp.types.core.Brief` | `core/assets/asset-union.json#/oneOf/18` | _flat |
| `BriefAsset` | `adcp.types.core.BriefAsset` | `core/assets/brief-asset.json#` | _adapter |
| `BriefFormatAsset` | `adcp.types.core.IndividualBriefAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/13` | _adapter |
| `BrowserFamily` | `adcp.types.enums.BrowserFamily` | `enums/browser-family.json#` | _flat |
| `BrowserRequirement1` | `adcp.types.core.BrowserRequirementFamilies` | `core/targeting-overlay-requirements.json#/definitions/browserRequirement/anyOf/1` | _flat |
| `BrowserRequirementFamilies` | `adcp.types.core.BrowserRequirementFamilies` | `core/targeting-overlay-requirements.json#/definitions/browserRequirement/anyOf/1` | _flat |
| `BrowserSupport1` | `adcp.types.core.BrowserSupportFamilies` | `core/targeting-overlay-support.json#/definitions/browserSupport/anyOf/1` | _flat |
| `BrowserSupportFamilies` | `adcp.types.core.BrowserSupportFamilies` | `core/targeting-overlay-support.json#/definitions/browserSupport/anyOf/1` | _flat |
| `Budget2` | `adcp.types.governance.ReallocationUnlimited` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/oneOf/1` | _flat |
| `BudgetAllocation` | `adcp.types.core.BudgetAllocation` | `core/budget-allocation.json#` | _flat |
| `BudgetAllocation1` | `adcp.types.core.BudgetAllocationFixed` | `core/budget-allocation.json#/oneOf/0` | _flat |
| `BudgetAllocation2` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | _flat |
| `BudgetAllocationFixed` | `adcp.types.core.BudgetAllocationFixed` | `core/budget-allocation.json#/oneOf/0` | _flat |
| `BudgetAllocationSellerOptimized` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | _flat |
| `BudgetCapping` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyBudgetCapping` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/budget_capping` | legacy_names |
| `BudgetChangeConstraints` | `adcp.types.media_buy.BudgetChangeConstraints` | `media-buy/change-term-constraints.json#/oneOf/0` | _adapter |
| `BudgetLimit` | `adcp.types.governance.SyncPlansRequestPlansItemDelegationsItemBudgetLimit` | `governance/sync-plans-request.json#/properties/plans/items/properties/delegations/items/properties/budget_limit` | legacy_names |
| `BudgetRange` | `adcp.types.core.BudgetRange` | `core/budget-range.json#` | _flat |
| `BudgetTooLowDetails` | `adcp.types.error_details.BudgetTooLowDetails` | `error-details/budget-too-low.json#` | _adapter |
| `BuildCreative` | `adcp.types.protocol.BuildCreative` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/5` | _flat |
| `BuildCreativeAsyncInputRequired` | `adcp.types.core.BuildCreativeAsyncInputRequired` | `core/async-response-data.json#/anyOf/30` | _flat |
| `BuildCreativeAsyncSubmitted` | `adcp.types.core.BuildCreativeAsyncSubmitted` | `core/async-response-data.json#/anyOf/31` | _flat |
| `BuildCreativeAsyncWorking` | `adcp.types.core.BuildCreativeAsyncWorking` | `core/async-response-data.json#/anyOf/29` | _flat |
| `BuildCreativeCreative` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItem` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items` | _adapter |
| `BuildCreativeError` | `adcp.types.media_buy.BuildCreativeError` | `media-buy/build-creative-response.json#/oneOf/4` | _flat |
| `BuildCreativeEstimate` | `adcp.types.media_buy.BuildCreativeEstimate` | `media-buy/build-creative-response.json#/oneOf/3` | _flat |
| `BuildCreativeEstimateEstimate` | `adcp.types.media_buy.BuildCreativeEstimateEstimate` | `media-buy/build-creative-response.json#/oneOf/3/properties/estimate` | _flat |
| `BuildCreativeEstimateEstimatePerLeafItem` | `adcp.types.media_buy.BuildCreativeEstimateEstimatePerLeafItem` | `media-buy/build-creative-response.json#/oneOf/3/properties/estimate/properties/per_leaf/items` | _flat |
| `BuildCreativeInputRequired` | `adcp.types.media_buy.BuildCreativeInputRequired` | `media-buy/build-creative-async-response-input-required.json#` | _flat |
| `BuildCreativeMultiSuccess` | `adcp.types.media_buy.BuildCreativeMultiSuccess` | `media-buy/build-creative-response.json#/oneOf/1` | _flat |
| `BuildCreativeMultiSuccessPreview` | `adcp.types.media_buy.BuildCreativeMultiSuccessPreview` | `media-buy/build-creative-response.json#/oneOf/1/properties/preview` | _flat |
| `BuildCreativeMultiSuccessPreviewPreviewsItem` | `adcp.types.media_buy.BuildCreativeMultiSuccessPreviewPreviewsItem` | `media-buy/build-creative-response.json#/oneOf/1/properties/preview/properties/previews/items` | _flat |
| `BuildCreativeMultiSuccessPreviewPreviewsItemInput` | `adcp.types.media_buy.BuildCreativeMultiSuccessPreviewPreviewsItemInput` | `media-buy/build-creative-response.json#/oneOf/1/properties/preview/properties/previews/items/properties/input` | _flat |
| `BuildCreativeRequest` | `adcp.types.media_buy.BuildCreativeRequest` | `media-buy/build-creative-request.json#` | _adapter |
| `BuildCreativeRequestMaxSpend` | `adcp.types.media_buy.BuildCreativeRequestMaxSpend` | `media-buy/build-creative-request.json#/properties/max_spend` | _flat |
| `BuildCreativeRequestSignalConditionsItem` | `adcp.types.media_buy.BuildCreativeRequestSignalConditionsItem` | `media-buy/build-creative-request.json#/properties/signal_conditions/items` | _flat |
| `BuildCreativeRequestVariantAxis` | `adcp.types.media_buy.BuildCreativeRequestVariantAxis` | `media-buy/build-creative-request.json#/properties/variant_axis` | _flat |
| `BuildCreativeResponse` | `adcp.types.media_buy.BuildCreativeResponse` | `media-buy/build-creative-response.json#` | _flat |
| `BuildCreativeResponse1` | `adcp.types.media_buy.BuildCreativeSuccess` | `media-buy/build-creative-response.json#/oneOf/0` | _adapter |
| `BuildCreativeResponse2` | `adcp.types.media_buy.BuildCreativeError` | `media-buy/build-creative-response.json#/oneOf/4` | _adapter |
| `BuildCreativeResponse3` | `adcp.types.media_buy.BuildCreativeMultiSuccess` | `media-buy/build-creative-response.json#/oneOf/1` | _adapter |
| `BuildCreativeResponse4` | `adcp.types.media_buy.BuildCreativeVariantSuccess` | `media-buy/build-creative-response.json#/oneOf/2` | _adapter |
| `BuildCreativeResponse5` | `adcp.types.media_buy.BuildCreativeEstimate` | `media-buy/build-creative-response.json#/oneOf/3` | _adapter |
| `BuildCreativeResponse6` | `adcp.types.media_buy.BuildCreativeResponseSubmitted` | `media-buy/build-creative-response.json#/oneOf/5` | _adapter |
| `BuildCreativeResponseError` | `adcp.types.core.BuildCreativeResponseError` | `core/async-response-data.json#/anyOf/27` | _flat |
| `BuildCreativeResponseStatusTaskId` | `adcp.types.core.BuildCreativeResponseStatusTaskId` | `core/async-response-data.json#/anyOf/27` | _flat |
| `BuildCreativeResponseSubmitted` | `adcp.types.media_buy.BuildCreativeResponseSubmitted` | `media-buy/build-creative-response.json#/oneOf/5` | _flat |
| `BuildCreativeResponseSuccess` | `adcp.types.core.BuildCreativeResponseSuccess` | `core/async-response-data.json#/anyOf/27` | _flat |
| `BuildCreativeSubmitted` | `adcp.types.media_buy.BuildCreativeSubmitted` | `media-buy/build-creative-async-response-submitted.json#` | _flat |
| `BuildCreativeSuccess` | `adcp.types.media_buy.BuildCreativeSuccess` | `media-buy/build-creative-response.json#/oneOf/0` | _flat |
| `BuildCreativeSuccessPreview` | `adcp.types.media_buy.BuildCreativeSuccessPreview` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview` | _flat |
| `BuildCreativeSuccessPreviewPreviewsItem` | `adcp.types.media_buy.BuildCreativeSuccessPreviewPreviewsItem` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items` | _flat |
| `BuildCreativeSuccessPreviewPreviewsItemInput` | `adcp.types.common.BuildCreativeSuccessPreviewPreviewsItemInput` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items/properties/input` | _flat |
| `BuildCreativeVariant` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemVariantsItem` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/variants/items` | legacy_names |
| `BuildCreativeVariantSuccess` | `adcp.types.media_buy.BuildCreativeVariantSuccess` | `media-buy/build-creative-response.json#/oneOf/2` | _flat |
| `BuildCreativeVariantSuccessCreativesItem` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItem` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items` | _flat |
| `BuildCreativeVariantSuccessCreativesItemCatalogItemRef` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemCatalogItemRef` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/catalog_item_ref` | _flat |
| `BuildCreativeVariantSuccessCreativesItemVariantsItem` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemVariantsItem` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/variants/items` | _flat |
| `BuildCreativeVariantSuccessCreativesItemVariantsItemEval` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemVariantsItemEval` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/variants/items/properties/eval` | _flat |
| `BuildCreativeWorking` | `adcp.types.media_buy.BuildCreativeWorking` | `media-buy/build-creative-async-response-working.json#` | _flat |
| `BundledAcceptancePolicyDiscovery` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAcceptancePolicyDiscovery` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/acceptance_policy_discovery` | legacy_names |
| `BusinessEntity` | `adcp.types.core.BusinessEntity` | `core/business-entity.json#` | _adapter |
| `BusinessEntityAddress` | `adcp.types.core.BusinessEntityAddress` | `core/business-entity.json#/properties/address` | _flat |
| `BusinessEntityBank` | `adcp.types.core.BusinessEntityBank` | `core/business-entity.json#/properties/bank` | _flat |
| `BusinessEntityContactsItem` | `adcp.types.core.BusinessEntityContactsItem` | `core/business-entity.json#/properties/contacts/items` | _flat |
| `BuyProducts` | `adcp.types.protocol.BuyProducts` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/2` | _flat |
| `BuyProductsInputRequired` | `adcp.types.media_buy.BuyProductsInputRequired` | `media-buy/buy-products-async-response-input-required.json#` | _flat |
| `BuyProductsRequest` | `adcp.types.media_buy.BuyProductsRequest` | `media-buy/buy-products-request.json#` | _adapter |
| `BuyProductsRequestAccount` | `adcp.types.media_buy.BuyProductsRequestAccount` | `media-buy/buy-products-request.json#/anyOf/1` | _flat |
| `BuyProductsRequestBrand` | `adcp.types.media_buy.BuyProductsRequestBrand` | `media-buy/buy-products-request.json#/anyOf/0` | _flat |
| `BuyProductsRequestOpportunity` | `adcp.types.media_buy.BuyProductsRequestOpportunity` | `media-buy/buy-products-request.json#/properties/opportunity` | _flat |
| `BuyProductsResponse` | `adcp.types.media_buy.MediaBuyCommitmentResponse` | `media-buy/media-buy-commitment-response.json#` | _adapter |
| `BuyProductsSubmitted` | `adcp.types.media_buy.BuyProductsSubmitted` | `media-buy/buy-products-async-response-submitted.json#` | _flat |
| `BuyProductsWorking` | `adcp.types.media_buy.BuyProductsWorking` | `media-buy/buy-products-async-response-working.json#` | _flat |
| `BuyerAgent` | `adcp.types.core.TMPIdentityMatchBuyerAgent` | `core/audience-activation-method.json#/oneOf/1/properties/buyer_agent` | _flat |
| `BuyerReason` | `adcp.types.core.ErrorBuyerReason` | `core/error.json#/properties/buyer_reason` | legacy_names |
| `ByActionSourceItem` | `adcp.types.core.DeliveryMetricsByActionSourceItem` | `core/delivery-metrics.json#/properties/by_action_source/items` | legacy_names |
| `ByAudienceItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByAudienceItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_audience/items` | legacy_names |
| `ByCatalogItemItem` | `adcp.types.core.CatalogItemDeliveryMetrics` | `core/catalog-item-delivery-metrics.json#` | _adapter |
| `ByDemographicItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDemographicItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_demographic/items` | legacy_names |
| `ByDevicePlatformItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDevicePlatformItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_device_platform/items` | legacy_names |
| `ByDeviceTypeItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDeviceTypeItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_device_type/items` | legacy_names |
| `ByEventTypeItem` | `adcp.types.core.DeliveryMetricsByEventTypeItem` | `core/delivery-metrics.json#/properties/by_event_type/items` | legacy_names |
| `ByFormatItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByFormatItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_format/items` | legacy_names |
| `ByPackageItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items` | _adapter |
| `ByPackageItem1` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItemByPackageItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/windows/items/properties/by_package/items` | _flat |
| `BySpotItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemBySpotItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_spot/items` | legacy_names |
| `C2PAWatermarkAction` | `adcp.types.enums.C2PAWatermarkAction` | `enums/c2pa-watermark-action.json#` | _flat |
| `C2PaWatermarkAction` | `adcp.types.enums.C2PAWatermarkAction` | `enums/c2pa-watermark-action.json#` | _flat |
| `C2pa` | `adcp.types.core.ProvenanceC2pa` | `core/provenance.json#/properties/c2pa` | legacy_names |
| `C2paWatermarkAction` | `adcp.types.enums.C2PAWatermarkAction` | `enums/c2pa-watermark-action.json#` | legacy_names |
| `CA` | `adcp.types.core.CA` | `core/postal-country-system.json#/anyOf/2` | _flat |
| `CPAPricingOption` | `adcp.types.pricing_options.CPAPricingOption` | `pricing-options/cpa-option.json#` | _flat |
| `CPCPricingOption` | `adcp.types.pricing_options.CPCPricingOption` | `pricing-options/cpc-option.json#` | _flat |
| `CPCVPricingOption` | `adcp.types.pricing_options.CPCVPricingOption` | `pricing-options/cpcv-option.json#` | _flat |
| `CPMPricingOption` | `adcp.types.pricing_options.CPMPricingOption` | `pricing-options/cpm-option.json#` | _flat |
| `CPPPricingOption` | `adcp.types.pricing_options.CPPPricingOption` | `pricing-options/cpp-option.json#` | _flat |
| `CPPPricingOptionParameters` | `adcp.types.pricing_options.CPPPricingOptionParameters` | `pricing-options/cpp-option.json#/properties/parameters` | _flat |
| `CPVPricingOption` | `adcp.types.pricing_options.CPVPricingOption` | `pricing-options/cpv-option.json#` | _flat |
| `CPVPricingOptionParameters` | `adcp.types.pricing_options.CPVPricingOptionParameters` | `pricing-options/cpv-option.json#/properties/parameters` | _flat |
| `CSS` | `adcp.types.core.CSS` | `core/requirements/asset-requirements.json#/anyOf/6` | _flat |
| `CSSAsset` | `adcp.types.core.CSSAsset` | `core/assets/css-asset.json#` | _flat |
| `CSSAssetRequirements` | `adcp.types.core.CSSAssetRequirements` | `core/requirements/css-asset-requirements.json#` | _flat |
| `CTVAdExperience` | `adcp.types.enums.CTVAdExperience` | `enums/ctv-ad-experience.json#` | _flat |
| `Calendar` | `adcp.types.core.ReportingReportDefinitionCalendar` | `core/reporting-report-definition.json#/properties/calendar` | legacy_names |
| `CalibrateContentErrorResponse` | `adcp.types.content_standards.ObjErrorsContextExt` | `content-standards/calibrate-content-response.json#/oneOf/1` | _adapter |
| `CalibrateContentRequest` | `adcp.types.content_standards.CalibrateContentRequest` | `content-standards/calibrate-content-request.json#` | _adapter |
| `CalibrateContentResponse` | `adcp.types.content_standards.CalibrateContentResponse` | `content-standards/calibrate-content-response.json#` | _adapter |
| `CalibrateContentResponse1` | `adcp.types.content_standards.Verdict` | `content-standards/calibrate-content-response.json#/oneOf/0` | _adapter |
| `CalibrateContentResponse2` | `adcp.types.content_standards.ObjErrorsContextExt` | `content-standards/calibrate-content-response.json#/oneOf/1` | _adapter |
| `CalibrateContentResponseVerdictFeaturesItem` | `adcp.types.content_standards.CalibrateContentResponseVerdictFeaturesItem` | `content-standards/calibrate-content-response.json#/oneOf/0/properties/features/items` | _flat |
| `CalibrateContentSuccessResponse` | `adcp.types.content_standards.Verdict` | `content-standards/calibrate-content-response.json#/oneOf/0` | _adapter |
| `Campaign` | `adcp.types.brand.AcquireRightsRequestCampaign` | `brand/acquire-rights-request.json#/properties/campaign` | legacy_names |
| `CanceledBy` | `adcp.types.common.CanceledBy` | `enums/canceled-by.json#` | _flat |
| `Cancellation` | `adcp.types.media_buy.Cancellation` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/6` | _flat |
| `Cancellation1` | `adcp.types.common.MediaBuyCancellation` | `core/media-buy.json#/properties/cancellation` | legacy_names |
| `CancellationFee` | `adcp.types.core.CancellationPolicyCancellationFee` | `core/cancellation-policy.json#/properties/cancellation_fee` | legacy_names |
| `CancellationPolicy` | `adcp.types.core.CancellationPolicy` | `core/cancellation-policy.json#` | _flat |
| `CancellationPolicyCancellationFee` | `adcp.types.core.CancellationPolicyCancellationFee` | `core/cancellation-policy.json#/properties/cancellation_fee` | _flat |
| `CancellationTerms` | `adcp.types.media_buy.CommercialTermsCancellationTerms` | `media-buy/commercial-terms.json#/properties/cancellation_terms` | legacy_names |
| `CanonicalAccountReference` | `adcp.types.core.CanonicalAccountReference` | `core/canonical-account-ref.json#` | _flat |
| `CanonicalAccountReference1` | `adcp.types.core.CanonicalAccountReferenceAccountId` | `core/canonical-account-ref.json#/anyOf/0` | _flat |
| `CanonicalAccountReference2` | `adcp.types.core.CanonicalAccountReferenceBrandOperator` | `core/canonical-account-ref.json#/anyOf/1` | _flat |
| `CanonicalAccountReferenceAccountId` | `adcp.types.core.CanonicalAccountReferenceAccountId` | `core/canonical-account-ref.json#/anyOf/0` | _flat |
| `CanonicalAccountReferenceBrandOperator` | `adcp.types.core.CanonicalAccountReferenceBrandOperator` | `core/canonical-account-ref.json#/anyOf/1` | _flat |
| `CanonicalAudienceEvidence` | `adcp.types.core.CanonicalAudienceEvidence` | `core/canonical-audience-evidence.json#` | _adapter |
| `CanonicalAudienceEvidenceSelection` | `adcp.types.core.CanonicalAudienceEvidenceSelection` | `core/canonical-audience-evidence-selection.json#` | _adapter |
| `CanonicalBudgetAllocation` | `adcp.types.core.CanonicalBudgetAllocation` | `core/canonical-budget-allocation.json#` | _flat |
| `CanonicalBudgetAllocation1` | `adcp.types.core.CanonicalBudgetAllocationFixed` | `core/canonical-budget-allocation.json#/oneOf/0` | _flat |
| `CanonicalBudgetAllocation2` | `adcp.types.core.CanonicalBudgetAllocationSellerOptimized` | `core/canonical-budget-allocation.json#/oneOf/1` | _flat |
| `CanonicalBudgetAllocationFixed` | `adcp.types.core.CanonicalBudgetAllocationFixed` | `core/canonical-budget-allocation.json#/oneOf/0` | _flat |
| `CanonicalBudgetAllocationSellerOptimized` | `adcp.types.core.CanonicalBudgetAllocationSellerOptimized` | `core/canonical-budget-allocation.json#/oneOf/1` | _flat |
| `CanonicalDeliveryForecast` | `adcp.types.core.CanonicalDeliveryForecast` | `core/canonical-delivery-forecast.json#` | _flat |
| `CanonicalDoohPlacementAttributes` | `adcp.types.core.CanonicalProductPlacementCanonicalDoohPlacementAttributes` | `core/canonical-placement.json#/definitions/CanonicalDoohPlacementAttributes` | legacy_names |
| `CanonicalDoohScreenResolution` | `adcp.types.core.CanonicalProductPlacementCanonicalDoohScreenResolution` | `core/canonical-placement.json#/definitions/CanonicalDoohScreenResolution` | legacy_names |
| `CanonicalForecastPoint` | `adcp.types.core.CanonicalForecastPoint` | `core/canonical-forecast-point.json#` | _flat |
| `CanonicalForecastPointMetrics` | `adcp.types.core.CanonicalForecastPointMetrics` | `core/canonical-forecast-point.json#/properties/metrics` | _flat |
| `CanonicalForecastPointViewability` | `adcp.types.core.CanonicalForecastPointViewability` | `core/canonical-forecast-point.json#/properties/viewability` | _flat |
| `CanonicalForecastVendorMetricValue` | `adcp.types.core.CanonicalForecastVendorMetricValue` | `core/canonical-forecast-vendor-metric-value.json#` | _flat |
| `CanonicalFormatAgentPlacement` | `adcp.types.formats.CanonicalFormatAgentPlacementAISurfaceSponsoredPlacement` | `formats/canonical/agent_placement.json#` | _adapter |
| `CanonicalFormatAgentPlacementAISurfaceSponsoredPlacement` | `adcp.types.formats.CanonicalFormatAgentPlacementAISurfaceSponsoredPlacement` | `formats/canonical/agent_placement.json#` | _flat |
| `CanonicalFormatAgentPlacementAiSurfaceSponsoredPlacement` | `adcp.types.formats.CanonicalFormatAgentPlacementAISurfaceSponsoredPlacement` | `formats/canonical/agent_placement.json#` | _adapter |
| `CanonicalFormatBase` | `adcp.types.formats.CanonicalFormatBase` | `formats/canonical/_base.json#` | _adapter |
| `CanonicalFormatBaseSlotsItem` | `adcp.types.formats.CanonicalFormatBaseSlotsItem` | `formats/canonical/_base.json#/properties/slots/items` | _flat |
| `CanonicalFormatCoordinatedPlacements` | `adcp.types.formats.CanonicalFormatCoordinatedPlacements` | `formats/canonical/coordinated_placements.json#` | _flat |
| `CanonicalFormatCoordinatedPlacementsComponentsItem` | `adcp.types.formats.CanonicalFormatCoordinatedPlacementsComponentsItem` | `formats/canonical/coordinated_placements.json#/properties/components/items` | _flat |
| `CanonicalFormatCoordinatedPlacementsSharedSlotsItem` | `adcp.types.formats.CanonicalFormatCoordinatedPlacementsSharedSlotsItem` | `formats/canonical/coordinated_placements.json#/properties/shared_slots/items` | _flat |
| `CanonicalFormatDAASTAudio` | `adcp.types.formats.CanonicalFormatDAASTAudio` | `formats/canonical/audio_daast.json#` | _flat |
| `CanonicalFormatDaastAudio` | `adcp.types.formats.CanonicalFormatDAASTAudio` | `formats/canonical/audio_daast.json#` | _adapter |
| `CanonicalFormatDisplayTag` | `adcp.types.formats.CanonicalFormatDisplayTag` | `formats/canonical/display_tag.json#` | _adapter |
| `CanonicalFormatDisplayTagSizesItem` | `adcp.types.formats.CanonicalFormatDisplayTagSizesItem` | `formats/canonical/display_tag.json#/properties/sizes/items` | _flat |
| `CanonicalFormatHTML5Banner` | `adcp.types.formats.CanonicalFormatHTML5Banner` | `formats/canonical/html5.json#` | _flat |
| `CanonicalFormatHTML5BannerSizesItem` | `adcp.types.formats.CanonicalFormatHTML5BannerSizesItem` | `formats/canonical/html5.json#/properties/sizes/items` | _flat |
| `CanonicalFormatHostedAudio` | `adcp.types.formats.CanonicalFormatHostedAudio` | `formats/canonical/audio_hosted.json#` | _adapter |
| `CanonicalFormatHostedVideo` | `adcp.types.formats.CanonicalFormatHostedVideo` | `formats/canonical/video_hosted.json#` | _adapter |
| `CanonicalFormatHtml5Banner` | `adcp.types.formats.CanonicalFormatHTML5Banner` | `formats/canonical/html5.json#` | _adapter |
| `CanonicalFormatImage` | `adcp.types.formats.CanonicalFormatImage` | `formats/canonical/image.json#` | _adapter |
| `CanonicalFormatImageCarousel` | `adcp.types.formats.CanonicalFormatImageCarousel` | `formats/canonical/image_carousel.json#` | _adapter |
| `CanonicalFormatImageSizesItem` | `adcp.types.formats.CanonicalFormatImageSizesItem` | `formats/canonical/image.json#/properties/sizes/items` | _flat |
| `CanonicalFormatKind` | `adcp.types.core.CanonicalFormatKind` | `core/canonical-format-kind.json#` | _adapter |
| `CanonicalFormatManifest` | `adcp.types.core.CanonicalFormatManifest` | `core/creative-manifest.json#/oneOf/1` | _flat · **BRANCH** |
| `CanonicalFormatNativeInFeed` | `adcp.types.formats.CanonicalFormatNativeInFeed` | `formats/canonical/native_in_feed.json#` | _adapter |
| `CanonicalFormatNativeInFeedIconSize` | `adcp.types.formats.CanonicalFormatNativeInFeedIconSize` | `formats/canonical/native_in_feed.json#/properties/icon_size` | _flat |
| `CanonicalFormatNativeInFeedMainImageSizesItem` | `adcp.types.formats.CanonicalFormatNativeInFeedMainImageSizesItem` | `formats/canonical/native_in_feed.json#/properties/main_image_sizes/items` | _flat |
| `CanonicalFormatOption` | `adcp.types.core.CanonicalFormatOption` | `core/canonical-format-option.json#` | _flat |
| `CanonicalFormatResponsiveCreative` | `adcp.types.formats.CanonicalFormatResponsiveCreative` | `formats/canonical/responsive_creative.json#` | _adapter |
| `CanonicalFormatSellerRenderedStatefulDisplay` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplay` | `formats/canonical/seller_rendered_stateful_display.json#` | _flat |
| `CanonicalFormatSellerRenderedStatefulDisplayStatesItem` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayStatesItem` | `formats/canonical/seller_rendered_stateful_display.json#/properties/states/items` | _flat |
| `CanonicalFormatSellerRenderedStatefulDisplayStatesItemBreakpointsItem` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayStatesItemBreakpointsItem` | `formats/canonical/seller_rendered_stateful_display.json#/properties/states/items/properties/breakpoints/items` | _flat |
| `CanonicalFormatSellerRenderedStatefulDisplayTransitionsItem` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayTransitionsItem` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items` | _flat |
| `CanonicalFormatSellerRenderedStatefulDisplayUserControls` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayUserControls` | `formats/canonical/seller_rendered_stateful_display.json#/properties/user_controls` | _flat |
| `CanonicalFormatSponsoredPlacement` | `adcp.types.formats.CanonicalFormatSponsoredPlacementRetailMediaCatalogDriven` | `formats/canonical/sponsored_placement.json#` | _adapter |
| `CanonicalFormatSponsoredPlacementRetailMediaCatalogDriven` | `adcp.types.formats.CanonicalFormatSponsoredPlacementRetailMediaCatalogDriven` | `formats/canonical/sponsored_placement.json#` | _adapter |
| `CanonicalFormatTarget` | `adcp.types.creative.CanonicalFormatTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/0` | _flat |
| `CanonicalFormatVASTAudio` | `adcp.types.formats.CanonicalFormatVASTAudio` | `formats/canonical/audio_vast.json#` | _flat |
| `CanonicalFormatVASTVideo` | `adcp.types.formats.CanonicalFormatVASTVideo` | `formats/canonical/video_vast.json#` | _flat |
| `CanonicalFormatVastAudio` | `adcp.types.formats.CanonicalFormatVASTAudio` | `formats/canonical/audio_vast.json#` | _flat |
| `CanonicalFormatVastVideo` | `adcp.types.formats.CanonicalFormatVASTVideo` | `formats/canonical/video_vast.json#` | _adapter |
| `CanonicalMeasurementTerms` | `adcp.types.core.CanonicalMeasurementTerms` | `core/canonical-measurement-terms.json#` | _flat |
| `CanonicalMeasurementTermsBillingMeasurement` | `adcp.types.core.CanonicalMeasurementTermsBillingMeasurement` | `core/canonical-measurement-terms.json#/properties/billing_measurement` | _flat |
| `CanonicalMeasurementTermsMakegoodPolicy` | `adcp.types.core.CanonicalMeasurementTermsMakegoodPolicy` | `core/canonical-measurement-terms.json#/properties/makegood_policy` | _flat |
| `CanonicalMediaBuyAction` | `adcp.types.core.CanonicalMediaBuyAction` | `core/canonical-media-buy-action.json#` | _adapter |
| `CanonicalMediaBuyAction1` | `adcp.types.core.ControlMediaBuy` | `core/canonical-media-buy-action.json#/oneOf/0` | _flat |
| `CanonicalMediaBuyAction2` | `adcp.types.core.RefineProposals` | `core/canonical-media-buy-action.json#/oneOf/1` | _flat |
| `CanonicalMediaBuyAction3` | `adcp.types.core.RefineProposals` | `core/canonical-media-buy-action.json#/oneOf/1` | legacy_names |
| `CanonicalMediaBuyActionFields` | `adcp.types.core.CanonicalMediaBuyActionFields` | `core/canonical-media-buy-action-fields.json#` | _flat |
| `CanonicalMediaBuyActionMode` | `adcp.types.enums.CanonicalMediaBuyActionMode` | `enums/canonical-media-buy-action-mode.json#` | _adapter |
| `CanonicalMediaBuyActionName` | `adcp.types.enums.CanonicalMediaBuyActionName` | `enums/canonical-media-buy-action.json#` | _adapter |
| `CanonicalMediaBuyFeatures` | `adcp.types.core.CanonicalMediaBuyFeatures` | `core/canonical-media-buy-features.json#` | _flat |
| `CanonicalMetricQualifier` | `adcp.types.common.CanonicalMetricQualifier` | `core/canonical-metric-qualifier.json#` | _flat |
| `CanonicalOptimizationGoal` | `adcp.types.core.CanonicalOptimizationGoal` | `core/canonical-optimization-goal.json#` | _flat |
| `CanonicalOptimizationGoal1` | `adcp.types.core.CanonicalOptimizationGoalMetric` | `core/canonical-optimization-goal.json#/oneOf/0` | _flat |
| `CanonicalOptimizationGoal2` | `adcp.types.core.CanonicalOptimizationGoalEvent` | `core/canonical-optimization-goal.json#/oneOf/1` | _flat |
| `CanonicalOptimizationGoal3` | `adcp.types.core.CanonicalOptimizationGoalVendorMetric` | `core/canonical-optimization-goal.json#/oneOf/2` | _flat |
| `CanonicalOptimizationGoalEvent` | `adcp.types.core.CanonicalOptimizationGoalEvent` | `core/canonical-optimization-goal.json#/oneOf/1` | _flat |
| `CanonicalOptimizationGoalEventEventSourcesItem` | `adcp.types.core.CanonicalOptimizationGoalEventEventSourcesItem` | `core/canonical-optimization-goal.json#/oneOf/1/properties/event_sources/items` | _flat |
| `CanonicalOptimizationGoalEventTarget` | `adcp.types.core.CanonicalOptimizationGoalEventTarget` | `core/canonical-optimization-goal.json#/oneOf/1/properties/target` | _flat |
| `CanonicalOptimizationGoalMetric` | `adcp.types.core.CanonicalOptimizationGoalMetric` | `core/canonical-optimization-goal.json#/oneOf/0` | _flat |
| `CanonicalOptimizationGoalMetricTargetFrequency` | `adcp.types.core.CanonicalOptimizationGoalMetricTargetFrequency` | `core/canonical-optimization-goal.json#/oneOf/0/properties/target_frequency` | _flat |
| `CanonicalOptimizationGoalVendorMetric` | `adcp.types.core.CanonicalOptimizationGoalVendorMetric` | `core/canonical-optimization-goal.json#/oneOf/2` | _flat |
| `CanonicalPayload` | `adcp.types.governance.CheckGovernanceResponseDeliveryStatementCanonicalPayload` | `governance/check-governance-response.json#/properties/delivery_statement/properties/canonical_payload` | legacy_names |
| `CanonicalPerformanceStandard` | `adcp.types.core.CanonicalPerformanceStandard` | `core/canonical-performance-standard.json#` | _flat |
| `CanonicalPricingOption` | `adcp.types.core.CanonicalPricingOption` | `core/canonical-pricing-option.json#` | _flat |
| `CanonicalProduct` | `adcp.types.core.CanonicalProduct` | `core/canonical-product.json#` | _flat |
| `CanonicalProductAction` | `adcp.types.core.CanonicalProductAction` | `core/canonical-product-action.json#` | _adapter |
| `CanonicalProductCatalogMatch` | `adcp.types.core.CanonicalProductCatalogMatch` | `core/canonical-product.json#/properties/catalog_match` | _flat |
| `CanonicalProductPlacement` | `adcp.types.core.CanonicalProductPlacement` | `core/canonical-placement.json#` | _flat |
| `CanonicalProductPlacement1` | `adcp.types.core.PublisherRef` | `core/canonical-placement.json#/oneOf/0` | _flat |
| `CanonicalProductPlacement2` | `adcp.types.core.SellerInline` | `core/canonical-placement.json#/oneOf/1` | _flat |
| `CanonicalProductPlacementCanonicalDoohPlacementAttributes` | `adcp.types.core.CanonicalProductPlacementCanonicalDoohPlacementAttributes` | `core/canonical-placement.json#/definitions/CanonicalDoohPlacementAttributes` | _flat |
| `CanonicalProductPlacementCanonicalDoohScreenResolution` | `adcp.types.core.CanonicalProductPlacementCanonicalDoohScreenResolution` | `core/canonical-placement.json#/definitions/CanonicalDoohScreenResolution` | _flat |
| `CanonicalProjectionReference` | `adcp.types.core.CanonicalProjectionReference` | `core/canonical-projection-ref.json#` | _adapter |
| `CanonicalProjectionSlotOverride` | `adcp.types.core.CanonicalProjectionSlotOverride` | `core/canonical-projection-slot-override.json#` | _adapter |
| `CanonicalProposal` | `adcp.types.core.CanonicalProposal` | `core/canonical-proposal.json#` | _flat |
| `CanonicalProposalTotalBudgetGuidance` | `adcp.types.core.CanonicalProposalTotalBudgetGuidance` | `core/canonical-proposal.json#/properties/total_budget_guidance` | _adapter |
| `CanonicalReportingCapabilities` | `adcp.types.core.CanonicalReportingCapabilities` | `core/canonical-reporting-capabilities.json#` | _flat |
| `CanonicalReportingCapabilitiesVendorMetricsItem` | `adcp.types.core.CanonicalReportingCapabilitiesVendorMetricsItem` | `core/canonical-reporting-capabilities.json#/properties/vendor_metrics/items` | _flat |
| `CanonicalReportingCommitment` | `adcp.types.core.CanonicalReportingCommitment` | `core/canonical-reporting-commitment.json#` | _flat |
| `CanonicalReportingCommitment1` | `adcp.types.core.CanonicalReportingCommitmentStandard` | `core/canonical-reporting-commitment.json#/oneOf/0` | _flat |
| `CanonicalReportingCommitment2` | `adcp.types.core.CanonicalReportingCommitmentVendor` | `core/canonical-reporting-commitment.json#/oneOf/1` | _flat |
| `CanonicalReportingCommitmentStandard` | `adcp.types.core.CanonicalReportingCommitmentStandard` | `core/canonical-reporting-commitment.json#/oneOf/0` | _flat |
| `CanonicalReportingCommitmentVendor` | `adcp.types.core.CanonicalReportingCommitmentVendor` | `core/canonical-reporting-commitment.json#/oneOf/1` | _flat |
| `CanonicalSlotOverride` | `adcp.types.core.CanonicalProjectionSlotOverride` | `core/canonical-projection-slot-override.json#` | _adapter |
| `Canvas` | `adcp.types.core.PlacementPresentationDocumentCanvas` | `core/placement-presentation.json#/properties/canvas` | legacy_names |
| `CanvasConstraint` | `adcp.types.core.CanvasConstraint` | `core/canvas-constraint.json#` | _flat |
| `CanvasConstraintRegion` | `adcp.types.core.CanvasConstraintRegion` | `core/canvas-constraint.json#/properties/region` | _flat |
| `CapabilitiesAccount` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccount` | `protocol/get-adcp-capabilities-response.json#/properties/account` | _adapter |
| `CapabilitiesChangedWebhook` | `adcp.types.core.CapabilitiesChangedWebhook` | `core/capabilities-changed-webhook.json#` | _flat |
| `CapabilitiesContentStandards` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyContentStandards` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/content_standards` | legacy_names |
| `CapabilitiesCreative` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreative` | `protocol/get-adcp-capabilities-response.json#/properties/creative` | _adapter |
| `CapabilitiesMediaBuy` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy` | _adapter |
| `CapabilitiesPreview` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativePreview` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/preview` | legacy_names |
| `CapabilitiesPreviewRoute` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativePreviewRoutesItem` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/preview/properties/routes/items` | _adapter |
| `Capability` | `adcp.types.enums.CreativeAgentCapability` | `enums/creative-agent-capability.json#` | _adapter |
| `CapabilityChangeNotificationsSupported` | `adcp.types.protocol.CapabilityChangeNotificationsSupported` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes/properties/notifications/oneOf/0` | _flat |
| `CapabilityChangeNotificationsUnsupported` | `adcp.types.protocol.CapabilityChangeNotificationsUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes/properties/notifications/oneOf/1` | _flat |
| `CapabilityChanges` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpCapabilityChanges` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes` | legacy_names |
| `Card` | `adcp.types.core.Card` | `core/assets/asset-union.json#/oneOf/21` | _flat |
| `CardAsset` | `adcp.types.core.CardAsset` | `core/assets/card-asset.json#` | _adapter |
| `CardAssetMedia` | `adcp.types.core.CardAssetMedia` | `core/assets/card-asset.json#/properties/media` | _flat |
| `Catalog` | `adcp.types.core.Catalog` | `core/catalog.json#` | _adapter |
| `CatalogAction` | `adcp.types.enums.CatalogAction` | `enums/catalog-action.json#` | _adapter |
| `CatalogAsset` | `adcp.types.core.CatalogAsset` | `core/assets/catalog-asset.json#` | _adapter |
| `CatalogExecutionRequirement` | `adcp.types.core.CatalogExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/1` | _flat |
| `CatalogFieldBinding` | `adcp.types.core.CatalogFieldBinding` | `core/requirements/catalog-field-binding.json#` | _adapter |
| `CatalogFieldBinding1` | `adcp.types.core.CatalogGroup` | `core/requirements/catalog-field-binding.json#/oneOf/2` | _adapter |
| `CatalogFieldBindingAssetPool` | `adcp.types.core.CatalogFieldBindingAssetPool` | `core/requirements/catalog-field-binding.json#/oneOf/1` | _flat |
| `CatalogFieldBindingAssetPoolBinding` | `adcp.types.core.CatalogFieldBindingAssetPoolBinding` | `core/requirements/catalog-field-binding.json#/definitions/AssetPoolBinding` | _flat |
| `CatalogFieldBindingCatalogGroupPerItemBindingsItem` | `adcp.types.core.CatalogFieldBindingCatalogGroupPerItemBindingsItem` | `core/requirements/catalog-field-binding.json#/oneOf/2/properties/per_item_bindings/items` | _flat |
| `CatalogFieldBindingScalar` | `adcp.types.core.CatalogFieldBindingScalar` | `core/requirements/catalog-field-binding.json#/oneOf/0` | _flat |
| `CatalogFieldBindingScalarBinding` | `adcp.types.core.CatalogFieldBindingScalarBinding` | `core/requirements/catalog-field-binding.json#/definitions/ScalarBinding` | _flat |
| `CatalogFieldMapping` | `adcp.types.core.CatalogFieldMapping` | `core/catalog-field-mapping.json#` | _adapter |
| `CatalogFormatAsset` | `adcp.types.core.IndividualCatalogAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/14` | _adapter |
| `CatalogGroup` | `adcp.types.core.CatalogGroup` | `core/requirements/catalog-field-binding.json#/oneOf/2` | _flat |
| `CatalogGroupBinding` | `adcp.types.core.CatalogGroup` | `core/requirements/catalog-field-binding.json#/oneOf/2` | _adapter |
| `CatalogItem` | `adcp.types.common.DeliveryBreakdownControls` | `core/delivery-breakdown-controls.json#` | legacy_names |
| `CatalogItemAvailabilityError` | `adcp.types.core.CatalogItemAvailabilityError` | `core/catalog-item-availability-error.json#` | _flat |
| `CatalogItemAvailabilityReference` | `adcp.types.core.CatalogItemAvailabilityReference` | `core/catalog-item-availability-ref.json#` | _flat |
| `CatalogItemAvailabilityState` | `adcp.types.core.CatalogItemAvailabilityState` | `core/catalog-item-availability-state.json#` | _flat |
| `CatalogItemAvailabilityUpdate` | `adcp.types.core.CatalogItemAvailabilityUpdate` | `core/catalog-item-availability-update.json#` | _flat |
| `CatalogItemAvailabilityUpdateResult` | `adcp.types.core.CatalogItemAvailabilityUpdateResult` | `core/catalog-item-availability-update-result.json#` | _flat |
| `CatalogItemDeliveryMetrics` | `adcp.types.core.CatalogItemDeliveryMetrics` | `core/catalog-item-delivery-metrics.json#` | _adapter |
| `CatalogItemRef` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemCatalogItemRef` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/catalog_item_ref` | legacy_names |
| `CatalogItemReferenceNotFoundError` | `adcp.types.core.CatalogItemReferenceNotFoundError` | `core/catalog-item-reference-not-found-error.json#` | _flat |
| `CatalogItemStatus` | `adcp.types.enums.CatalogItemStatus` | `enums/catalog-item-status.json#` | _adapter |
| `CatalogRequirement` | `adcp.types.core.GeographicPlaceRequirementCatalogRequirement` | `core/geo-place-requirement.json#/definitions/catalogRequirement` | legacy_names |
| `CatalogRequirements` | `adcp.types.core.CatalogRequirements` | `core/requirements/catalog-requirements.json#` | _adapter |
| `CatalogSelection` | `adcp.types.core.CatalogSelection` | `core/catalog-selection.json#` | _flat |
| `CatalogType` | `adcp.types.enums.CatalogType` | `enums/catalog-type.json#` | _adapter |
| `Catchment` | `adcp.types.core.Catchment` | `core/catchment.json#` | _flat · **PAYLOAD** |
| `CatchmentGeometry` | `adcp.types.core.CatchmentGeometry` | `core/catchment.json#/oneOf/2` | _flat · **BRANCH** |
| `CatchmentRadius` | `adcp.types.core.CatchmentRadius` | `core/catchment.json#/oneOf/1` | _flat · **BRANCH** |
| `Categorical` | `adcp.types.media_buy.Categorical` | `media-buy/build-creative-request.json#/properties/signal_conditions/items/allOf/0` | _flat |
| `CategoryDeclaration` | `adcp.types.media_buy.CategoryDeclaration` | `media-buy/acceptance-policy-requirement.json#/oneOf/0` | _flat |
| `Certification` | `adcp.types.media_buy.Certification` | `media-buy/acceptance-policy-requirement.json#/oneOf/4` | _flat |
| `ChangeFeed` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccountChangeFeed` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/change_feed` | legacy_names |
| `Channel` | `adcp.types.core.SignalDefinitionDataSubjectRightsChannelsItem` | `core/signal-definition.json#/properties/data_subject_rights/properties/channels/items` | _flat |
| `ChannelAllocation` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemChannelAllocationValue` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/channel_allocation/additionalProperties` | _flat |
| `Channels` | `adcp.types.governance.SyncPlansRequestPlansItemChannels` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels` | legacy_names |
| `CheckGovernanceRequest` | `adcp.types.governance.CheckGovernanceRequest` | `governance/check-governance-request.json#` | _adapter |
| `CheckGovernanceRequest1` | `adcp.types.core.AttestationResourceSubject` | `core/attestation-subject.json#/oneOf/2` | legacy_names |
| `CheckGovernanceRequest2` | `adcp.types.governance.CheckGovernanceRequest` | `governance/check-governance-request.json#` | legacy_names |
| `CheckGovernanceRequest3` | `adcp.types.governance.CheckGovernanceRequest` | `governance/check-governance-request.json#` | legacy_names |
| `CheckGovernanceRequestDeliveryMetrics` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetrics` | `governance/check-governance-request.json#/properties/delivery_metrics` | _flat |
| `CheckGovernanceRequestDeliveryMetricsAudienceDistribution` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetricsAudienceDistribution` | `governance/check-governance-request.json#/properties/delivery_metrics/properties/audience_distribution` | _flat |
| `CheckGovernanceRequestRuntimeAttestationsItem` | `adcp.types.governance.CheckGovernanceRequestRuntimeAttestationsItem` | `governance/check-governance-request.json#/properties/runtime_attestations/items` | _flat |
| `CheckGovernanceRequestRuntimeAttestationsItemSubject` | `adcp.types.governance.CheckGovernanceRequestRuntimeAttestationsItemSubject` | `governance/check-governance-request.json#/properties/runtime_attestations/items/allOf/1/properties/subject` | _flat |
| `CheckGovernanceResponse` | `adcp.types.governance.CheckGovernanceResponse` | `governance/check-governance-response.json#` | _adapter |
| `CheckGovernanceResponseConditionsItem` | `adcp.types.governance.CheckGovernanceResponseConditionsItem` | `governance/check-governance-response.json#/properties/conditions/items` | _flat |
| `CheckGovernanceResponseDeliveryStatement` | `adcp.types.governance.CheckGovernanceResponseDeliveryStatement` | `governance/check-governance-response.json#/properties/delivery_statement` | _flat |
| `CheckGovernanceResponseDeliveryStatementCanonicalPayload` | `adcp.types.governance.CheckGovernanceResponseDeliveryStatementCanonicalPayload` | `governance/check-governance-response.json#/properties/delivery_statement/properties/canonical_payload` | _flat |
| `CheckGovernanceResponseFindingsItem` | `adcp.types.governance.CheckGovernanceResponseFindingsItem` | `governance/check-governance-response.json#/properties/findings/items` | _flat |
| `CheckGovernanceResponseRuntimeAttestationEvaluationsItem` | `adcp.types.governance.CheckGovernanceResponseRuntimeAttestationEvaluationsItem` | `governance/check-governance-response.json#/properties/runtime_attestation_evaluations/items` | _flat |
| `CheckGovernanceResponseRuntimeAttestationEvaluationsItemActionBinding` | `adcp.types.governance.CheckGovernanceResponseRuntimeAttestationEvaluationsItemActionBinding` | `governance/check-governance-response.json#/properties/runtime_attestation_evaluations/items/allOf/1/properties/action_binding` | _flat |
| `ClaimEntry` | `adcp.types.brand.VerifyBrandClaimsRequestBulkClaimEntry` | `brand/verify-brand-claims-request.json#/definitions/claim_entry` | legacy_names |
| `ClaimEntry1` | `adcp.types.brand.ClaimEntrySubsidiary` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/0` | _flat |
| `ClaimEntry2` | `adcp.types.brand.ClaimEntryParent` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/1` | _flat |
| `ClaimEntry3` | `adcp.types.brand.ClaimEntryProperty` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/2` | _flat |
| `ClaimEntry4` | `adcp.types.brand.ClaimEntryTrademark` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/3` | _flat |
| `ClaimEntryParent` | `adcp.types.brand.ClaimEntryParent` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/1` | _flat |
| `ClaimEntryProperty` | `adcp.types.brand.ClaimEntryProperty` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/2` | _flat |
| `ClaimEntrySubsidiary` | `adcp.types.brand.ClaimEntrySubsidiary` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/0` | _flat |
| `ClaimEntryTrademark` | `adcp.types.brand.ClaimEntryTrademark` | `brand/verify-brand-claims-request.json#/definitions/claim_entry/oneOf/3` | _flat |
| `ClaimedValue` | `adcp.types.creative.CreativeAuditObservationDetailsClaimedValue` | `creative/audit-observation.json#/properties/details/properties/claimed_value` | legacy_names |
| `CloudStorageProtocol` | `adcp.types.enums.CloudStorageProtocol` | `enums/cloud-storage-protocol.json#` | _flat |
| `CoBranding` | `adcp.types.common.CoBrandingRequirement` | `enums/co-branding-requirement.json#` | _adapter |
| `CoBrandingRequirement` | `adcp.types.common.CoBrandingRequirement` | `enums/co-branding-requirement.json#` | _adapter |
| `Codes` | `adcp.types.error_details.VendorErrorCodeRegistryVendorsValueCodesValue` | `error-details/vendor-error-codes.json#/properties/vendors/additionalProperties/properties/codes/additionalProperties` | _flat |
| `Collection` | `adcp.types.core.Collection` | `core/collection.json#` | _flat |
| `CollectionCadence` | `adcp.types.enums.CollectionCadence` | `enums/collection-cadence.json#` | _flat |
| `CollectionCreatedCollection` | `adcp.types.core.CollectionCreatedCollection` | `core/registry-event.json#/oneOf/5` | _flat |
| `CollectionDeliveryMetrics` | `adcp.types.core.CollectionDeliveryMetrics` | `core/collection-delivery-metrics.json#` | _flat |
| `CollectionDistribution` | `adcp.types.core.CollectionDistribution` | `core/collection-distribution.json#` | _flat |
| `CollectionDistributionIdentifiersItem` | `adcp.types.core.CollectionDistributionIdentifiersItem` | `core/collection-distribution.json#/properties/identifiers/items` | _flat |
| `CollectionIdentifier` | `adcp.types.core.RegistryEventCollectionIdentifier` | `core/registry-event.json#/$defs/collectionIdentifier` | legacy_names |
| `CollectionInfo` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyIdCollectionInfo` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0/properties/collection_info` | legacy_names |
| `CollectionKind` | `adcp.types.enums.CollectionKind` | `enums/collection-kind.json#` | _flat |
| `CollectionList` | `adcp.types.collection.CollectionList` | `collection/collection-list.json#` | _adapter |
| `CollectionListApplication` | `adcp.types.core.CollectionListApplication` | `core/inventory-list-application.json#/oneOf/1` | _flat |
| `CollectionListApplicationSummary` | `adcp.types.core.CollectionListApplicationSummary` | `core/inventory-list-application.json#/oneOf/1/properties/summary` | _flat |
| `CollectionListChangedWebhook` | `adcp.types.collection.CollectionListChangedWebhook` | `collection/collection-list-changed-webhook.json#` | _adapter |
| `CollectionListChangedWebhookChangeSummary` | `adcp.types.collection.CollectionListChangedWebhookChangeSummary` | `collection/collection-list-changed-webhook.json#/properties/change_summary` | _flat |
| `CollectionListFilters` | `adcp.types.collection.CollectionListFilters` | `collection/collection-list-filters.json#` | _adapter |
| `CollectionListReference` | `adcp.types.core.CollectionListReference` | `core/collection-list-ref.json#` | _flat |
| `CollectionMergedCollection` | `adcp.types.core.CollectionMergedCollection` | `core/registry-event.json#/oneOf/7` | _flat |
| `CollectionPayload` | `adcp.types.core.RegistryEventCollectionPayload` | `core/registry-event.json#/$defs/collectionPayload` | legacy_names |
| `CollectionPropertyDeliveryMetrics` | `adcp.types.core.CollectionPropertyDeliveryMetrics` | `core/collection-property-delivery-metrics.json#` | _flat |
| `CollectionReference` | `adcp.types.core.CollectionReference` | `core/collection-ref.json#` | _flat |
| `CollectionRelatedCollectionsItem` | `adcp.types.core.CollectionRelatedCollectionsItem` | `core/collection.json#/properties/related_collections/items` | _flat |
| `CollectionRelationship` | `adcp.types.enums.CollectionRelationship` | `enums/collection-relationship.json#` | _flat |
| `CollectionRemovedCollection` | `adcp.types.core.CollectionRemovedCollection` | `core/registry-event.json#/oneOf/8` | _flat |
| `CollectionSelection` | `adcp.types.core.CollectionSelection` | `core/collection-selection.json#` | _flat |
| `CollectionSelection1` | `adcp.types.core.SelectedCollections` | `core/collection-selection.json#/oneOf/0` | _flat |
| `CollectionSelection2` | `adcp.types.core.ProductDefaultCollections` | `core/collection-selection.json#/oneOf/1` | _flat |
| `CollectionSelector` | `adcp.types.core.CollectionSelector` | `core/collection-selector.json#` | _flat |
| `CollectionStatus` | `adcp.types.enums.CollectionStatus` | `enums/collection-status.json#` | _flat |
| `CollectionUpdatedCollection` | `adcp.types.core.CollectionUpdatedCollection` | `core/registry-event.json#/oneOf/6` | _flat |
| `Collections` | `adcp.types.adagents.Collections` | `adagents.json#/oneOf/1/allOf/0/anyOf/4` | _flat |
| `Colors` | `adcp.types.brand.GetBrandIdentitySuccessColors` | `brand/get-brand-identity-response.json#/oneOf/0/properties/colors` | _adapter |
| `Commerce` | `adcp.types.sponsored_intelligence.SICapabilitiesCommerce` | `sponsored-intelligence/si-capabilities.json#/properties/commerce` | legacy_names |
| `CommercialTerms` | `adcp.types.media_buy.CommercialTerms` | `media-buy/commercial-terms.json#` | _adapter |
| `CommercialTermsCancellationTerms` | `adcp.types.media_buy.CommercialTermsCancellationTerms` | `media-buy/commercial-terms.json#/properties/cancellation_terms` | _flat |
| `CommercialTermsPurchasesItem` | `adcp.types.media_buy.CommercialTermsPurchasesItem` | `media-buy/commercial-terms.json#/properties/purchases/items` | _flat |
| `CommercialTermsReportingCommitmentsItem` | `adcp.types.media_buy.CommercialTermsReportingCommitmentsItem` | `media-buy/commercial-terms.json#/properties/reporting_commitments/items` | _flat |
| `CommitmentError` | `adcp.types.media_buy.CommitmentError` | `media-buy/media-buy-commitment-response.json#/oneOf/1` | _flat |
| `CommitmentSubmitted` | `adcp.types.media_buy.CommitmentSubmitted` | `media-buy/media-buy-commitment-response.json#/oneOf/2` | _flat |
| `CommittedMediaBuy` | `adcp.types.media_buy.CommittedMediaBuy` | `media-buy/media-buy-commitment-response.json#/oneOf/0` | _flat |
| `CommittedMediaBuyAcceptedProposal` | `adcp.types.media_buy.CommittedMediaBuyAcceptedProposal` | `media-buy/media-buy-commitment-response.json#/oneOf/0/properties/accepted_proposal` | _flat |
| `CommittedMediaBuyPurchaseBindingsItem` | `adcp.types.media_buy.CommittedMediaBuyPurchaseBindingsItem` | `media-buy/media-buy-commitment-response.json#/oneOf/0/properties/purchase_bindings/items` | _flat |
| `CommittedMediaBuyWarningsItem` | `adcp.types.media_buy.CommittedMediaBuyWarningsItem` | `media-buy/media-buy-commitment-response.json#/oneOf/0/properties/warnings/items` | _flat |
| `CommittedMetric` | `adcp.types.core.CommittedMetric` | `core/committed-metric.json#` | _flat |
| `CommittedMetric1` | `adcp.types.core.CommittedMetricStandard` | `core/committed-metric.json#/oneOf/0` | _flat |
| `CommittedMetric2` | `adcp.types.core.CommittedMetricVendor` | `core/committed-metric.json#/oneOf/1` | _flat |
| `CommittedMetricStandard` | `adcp.types.core.CommittedMetricStandard` | `core/committed-metric.json#/oneOf/0` | _flat |
| `CommittedMetricVendor` | `adcp.types.core.CommittedMetricVendor` | `core/committed-metric.json#/oneOf/1` | _flat |
| `CommittedMetricVendorQualifier` | `adcp.types.core.CommittedMetricVendorQualifier` | `core/committed-metric.json#/oneOf/1/properties/qualifier` | _flat |
| `CommittedMetrics` | `adcp.types.media_buy.PackageRequestCommittedMetricsItem` | `media-buy/package-request.json#/properties/committed_metrics/items` | _adapter |
| `CommittedMetrics1` | `adcp.types.media_buy.Standard` | `media-buy/package-request.json#/properties/committed_metrics/items/oneOf/0` | _flat |
| `CommittedMetrics2` | `adcp.types.media_buy.Vendor` | `media-buy/package-request.json#/properties/committed_metrics/items/oneOf/1` | _flat |
| `CommittedProposalExecution` | `adcp.types.media_buy.CommittedProposalExecution` | `media-buy/create-media-buy-request.json#/anyOf/2` | _flat |
| `CommunityFormatRegistry` | `adcp.types.adagents.CommunityFormatRegistry` | `adagents.json#/oneOf/1` | _flat |
| `CompactTaskInputRequired` | `adcp.types.core.CompactTaskInputRequired` | `core/compact-task-input-required.json#` | _flat |
| `CompactTaskSubmitted` | `adcp.types.core.CompactTaskSubmitted` | `core/compact-task-submitted.json#` | _flat |
| `CompactTaskWorking` | `adcp.types.core.CompactTaskWorking` | `core/compact-task-working.json#` | _flat |
| `CompatibilityPurchaseCoordinatorInput` | `adcp.types.media_buy.CompatibilityPurchaseCoordinatorInput` | `media-buy/legacy-purchase-continuation-input.json#` | _adapter |
| `CompletionSource` | `adcp.types.enums.CompletionSource` | `enums/completion-source.json#` | _flat |
| `Compliance` | `adcp.types.core.CreativeBriefCompliance` | `core/creative-brief.json#/properties/compliance` | legacy_names |
| `CompliancePayload` | `adcp.types.core.RegistryEventCompliancePayload` | `core/registry-event.json#/$defs/compliancePayload` | legacy_names |
| `ComplianceTaskCompletionData` | `adcp.types.compliance.ComplianceTaskCompletionData` | `compliance/task-completion-data.json#` | _flat |
| `ComplianceTesting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseComplianceTesting` | `protocol/get-adcp-capabilities-response.json#/properties/compliance_testing` | legacy_names |
| `ComplyErrorResponse` | `adcp.types.compliance.ForcedDirectiveSuccess` | `compliance/comply-test-controller-response.json#/oneOf/3` | _adapter |
| `ComplyListScenariosResponse` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | _adapter |
| `ComplySimulationResponse` | `adcp.types.compliance.SimulationSuccess` | `compliance/comply-test-controller-response.json#/oneOf/2` | _adapter |
| `ComplyStateTransitionResponse` | `adcp.types.compliance.StateTransitionSuccess` | `compliance/comply-test-controller-response.json#/oneOf/1` | _adapter |
| `ComplyTestControllerRequest` | `adcp.types.compliance.ComplyTestControllerRequest` | `compliance/comply-test-controller-request.json#` | _adapter |
| `ComplyTestControllerRequestAccount` | `adcp.types.compliance.ComplyTestControllerRequestAccount` | `compliance/comply-test-controller-request.json#/properties/account` | _flat |
| `ComplyTestControllerRequestParams` | `adcp.types.compliance.ComplyTestControllerRequestParams` | `compliance/comply-test-controller-request.json#/properties/params` | _flat |
| `ComplyTestControllerRequestParamsMetricsItem` | `adcp.types.compliance.ComplyTestControllerRequestParamsMetricsItem` | `compliance/comply-test-controller-request.json#/properties/params/properties/metrics/items` | _flat |
| `ComplyTestControllerResponse` | `adcp.types.compliance.ComplyTestControllerResponse` | `compliance/comply-test-controller-response.json#` | _adapter |
| `ComplyTestControllerResponse1` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | _adapter |
| `ComplyTestControllerResponse2` | `adcp.types.compliance.StateTransitionSuccess` | `compliance/comply-test-controller-response.json#/oneOf/1` | _adapter |
| `ComplyTestControllerResponse3` | `adcp.types.compliance.SimulationSuccess` | `compliance/comply-test-controller-response.json#/oneOf/2` | _adapter |
| `ComplyTestControllerResponse4` | `adcp.types.compliance.ForcedDirectiveSuccess` | `compliance/comply-test-controller-response.json#/oneOf/3` | _adapter |
| `ComplyTestControllerResponse5` | `adcp.types.compliance.SeedSuccess` | `compliance/comply-test-controller-response.json#/oneOf/4` | _flat |
| `ComplyTestControllerResponse6` | `adcp.types.compliance.ProvenanceAuditObservationsSuccess` | `compliance/comply-test-controller-response.json#/oneOf/5` | _flat |
| `ComplyTestControllerResponse7` | `adcp.types.compliance.UpstreamTrafficSuccess` | `compliance/comply-test-controller-response.json#/oneOf/6` | _flat |
| `Components` | `adcp.types.formats.FormatOptionRef` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/0` | _flat |
| `Components1` | `adcp.types.formats.Image` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/0` | _flat |
| `Components10` | `adcp.types.formats.NativeInFeed` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/9` | _flat |
| `Components11` | `adcp.types.formats.ResponsiveCreative` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/10` | _flat |
| `Components12` | `adcp.types.formats.AgentPlacement` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/11` | _flat |
| `Components13` | `adcp.types.formats.SellerRenderedStatefulDisplay` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/12` | _flat |
| `Components2` | `adcp.types.formats.Html5` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/1` | _flat |
| `Components3` | `adcp.types.formats.DisplayTag` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/2` | _flat |
| `Components4` | `adcp.types.formats.ImageCarousel` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/3` | _flat |
| `Components5` | `adcp.types.formats.VideoHosted` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/4` | _flat |
| `Components6` | `adcp.types.formats.VideoVast` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/5` | _flat |
| `Components7` | `adcp.types.formats.AudioHosted` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/6` | _flat |
| `Components8` | `adcp.types.formats.AudioDaast` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/7` | _flat |
| `Components9` | `adcp.types.formats.SponsoredPlacement` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1/oneOf/8` | _flat |
| `CompromiseNotification` | `adcp.types.protocol.GetAdCPCapabilitiesResponseIdentityCompromiseNotification` | `protocol/get-adcp-capabilities-response.json#/properties/identity/properties/compromise_notification` | legacy_names |
| `Condition` | `adcp.types.governance.CheckGovernanceResponseConditionsItem` | `governance/check-governance-response.json#/properties/conditions/items` | _flat |
| `ConfidenceInterval` | `adcp.types.core.PerformanceFeedbackAssertionEvidenceConfidenceInterval` | `core/performance-feedback-assertion.json#/properties/evidence/properties/confidence_interval` | legacy_names |
| `Configuration` | `adcp.types.protocol.SyncPrincipalRequestConfiguration` | `protocol/sync-principal-request.json#/properties/configuration` | _adapter |
| `ConflictDetails` | `adcp.types.error_details.ConflictDetails` | `error-details/conflict.json#` | _adapter |
| `Connection` | `adcp.types.core.DownstreamConnectionExecutionRequirementConnection` | `core/product-execution-requirement.json#/oneOf/2/properties/connection` | legacy_names |
| `Consent` | `adcp.types.trusted_match.IdentityMatchRequestConsent` | `trusted-match/identity-match-request.json#/properties/consent` | legacy_names |
| `ConsentBasis` | `adcp.types.enums.ConsentBasis` | `enums/consent-basis.json#` | _adapter |
| `Constraints` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints1` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints2` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints3` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints4` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints5` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints6` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `Constraints7` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | legacy_names |
| `ConsumerIdentity` | `adcp.types.core.DatasetQueryConsumerIdentitiesItem` | `core/audience-activation-method.json#/oneOf/3/properties/consumer_identities/items` | _flat |
| `Contact` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryContact` | `adagents.json#/oneOf/1/properties/contact` | _adapter |
| `Content` | `adcp.types.core.EventCustomDataContentsItem` | `core/event-custom-data.json#/properties/contents/items` | _flat |
| `ContentIDType` | `adcp.types.enums.ContentIDType` | `enums/content-id-type.json#` | _flat |
| `ContentIdType` | `adcp.types.enums.ContentIDType` | `enums/content-id-type.json#` | _adapter |
| `ContentRating` | `adcp.types.core.ContentRating` | `core/content-rating.json#` | _flat |
| `ContentRatingSystem` | `adcp.types.enums.ContentRatingSystem` | `enums/content-rating-system.json#` | _flat |
| `ContentStandards` | `adcp.types.content_standards.ContentStandards` | `content-standards/content-standards.json#` | _adapter |
| `ContentStandardsCalibrationExemplars` | `adcp.types.common.ContentStandardsCalibrationExemplars` | `content-standards/content-standards.json#/properties/calibration_exemplars` | _flat |
| `ContextForCheckout` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoffContextForCheckout` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff/properties/context_for_checkout` | legacy_names |
| `ContextMatch` | `adcp.types.trusted_match.ContextMatch` | `trusted-match/provider-registration.json#/anyOf/0` | _flat |
| `ContextMatchRequest` | `adcp.types.trusted_match.ContextMatchRequest` | `trusted-match/context-match-request.json#` | _adapter |
| `ContextMatchRequestArtifactRefsItem` | `adcp.types.trusted_match.ContextMatchRequestArtifactRefsItem` | `trusted-match/context-match-request.json#/properties/artifact_refs/items` | _flat |
| `ContextMatchRequestContextSignals` | `adcp.types.trusted_match.ContextMatchRequestContextSignals` | `trusted-match/context-match-request.json#/properties/context_signals` | _flat |
| `ContextMatchRequestGeo` | `adcp.types.trusted_match.ContextMatchRequestGeo` | `trusted-match/context-match-request.json#/properties/geo` | _flat |
| `ContextMatchRequestGeoMetro` | `adcp.types.trusted_match.ContextMatchRequestGeoMetro` | `trusted-match/context-match-request.json#/properties/geo/properties/metro` | _flat |
| `ContextMatchResponse` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisher` | `trusted-match/context-match-response.json#` | _adapter |
| `ContextMatchResponseProviderRouter` | `adcp.types.trusted_match.ContextMatchResponseProviderRouter` | `trusted-match/provider-context-match-response.json#` | _flat |
| `ContextMatchResponseProviderRouterSignals` | `adcp.types.trusted_match.ContextMatchResponseProviderRouterSignals` | `trusted-match/provider-context-match-response.json#/properties/signals` | _flat |
| `ContextMatchResponseRouterPublisher` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisher` | `trusted-match/context-match-response.json#` | _adapter |
| `ContextMatchResponseRouterPublisherSignals` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisherSignals` | `trusted-match/context-match-response.json#/properties/signals` | _flat |
| `ContextMatchResponseRouterPublisherSignalsByProviderValue` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisherSignalsByProviderValue` | `trusted-match/context-match-response.json#/properties/signals_by_provider/additionalProperties` | _flat |
| `ContextMatchResponseRouterPublisherTargetingKvsItem` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisherTargetingKvsItem` | `trusted-match/context-match-response.json#/definitions/targeting_kvs/items` | _flat |
| `ContextSignals` | `adcp.types.trusted_match.ContextMatchRequestContextSignals` | `trusted-match/context-match-request.json#/properties/context_signals` | legacy_names |
| `ContinuousBounds` | `adcp.types.core.ContinuousBounds` | `core/demographic-targeting-resolution.json#/properties/execution/oneOf/0` | _flat |
| `ContractualCutoff` | `adcp.types.core.ContractualCutoff` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/1` | _flat |
| `ControlApplied` | `adcp.types.media_buy.ControlApplied` | `media-buy/control-media-buy-response.json#/oneOf/0` | _flat |
| `ControlAppliedWarningsItem` | `adcp.types.media_buy.ControlAppliedWarningsItem` | `media-buy/control-media-buy-response.json#/oneOf/0/properties/warnings/items` | _flat |
| `ControlError` | `adcp.types.media_buy.ControlError` | `media-buy/control-media-buy-response.json#/oneOf/1` | _flat |
| `ControlMediaBuyInputRequired` | `adcp.types.media_buy.ControlMediaBuyInputRequired` | `media-buy/control-media-buy-async-response-input-required.json#` | _flat |
| `ControlMediaBuyRequest` | `adcp.types.media_buy.ControlMediaBuyRequest` | `media-buy/control-media-buy-request.json#` | _adapter |
| `ControlMediaBuyResponse` | `adcp.types.media_buy.ControlMediaBuyResponse` | `media-buy/control-media-buy-response.json#` | _adapter |
| `ControlMediaBuyResponse1` | `adcp.types.media_buy.ControlApplied` | `media-buy/control-media-buy-response.json#/oneOf/0` | _flat |
| `ControlMediaBuyResponse2` | `adcp.types.media_buy.ControlError` | `media-buy/control-media-buy-response.json#/oneOf/1` | _flat |
| `ControlMediaBuyResponse3` | `adcp.types.media_buy.ControlSubmitted` | `media-buy/control-media-buy-response.json#/oneOf/2` | _flat |
| `ControlMediaBuyResponseCompleted` | `adcp.types.core.ControlMediaBuyResponseCompleted` | `core/async-response-data.json#/anyOf/11` | _flat |
| `ControlMediaBuyResponseFailed` | `adcp.types.core.ControlMediaBuyResponseFailed` | `core/async-response-data.json#/anyOf/11` | _flat |
| `ControlMediaBuyResponseSubmitted` | `adcp.types.core.ControlMediaBuyResponseSubmitted` | `core/async-response-data.json#/anyOf/11` | _flat |
| `ControlMediaBuySubmitted` | `adcp.types.media_buy.ControlMediaBuySubmitted` | `media-buy/control-media-buy-async-response-submitted.json#` | _flat |
| `ControlMediaBuyWorking` | `adcp.types.media_buy.ControlMediaBuyWorking` | `media-buy/control-media-buy-async-response-working.json#` | _flat |
| `ControlSubmitted` | `adcp.types.media_buy.ControlSubmitted` | `media-buy/control-media-buy-response.json#/oneOf/2` | _flat |
| `ControllerError` | `adcp.types.compliance.ControllerError` | `compliance/comply-test-controller-response.json#/oneOf/7` | _flat |
| `CoordinatedPlacementsFormatDeclaration` | `adcp.types.core.CoordinatedPlacementsFormatDeclaration` | `core/product-format-declaration.json#/oneOf/14` | _flat |
| `CoreAccount` | `adcp.types.core.Account` | `core/account.json#` | _adapter |
| `CoreCreditLimit` | `adcp.types.common.AccountCreditLimit` | `core/account.json#/properties/credit_limit` | _adapter |
| `CoreGovernanceAgent` | `adcp.types.common.AccountGovernanceAgentsItem` | `core/account.json#/properties/governance_agents/items` | _adapter |
| `CoreMediaBuy` | `adcp.types.core.MediaBuy` | `core/media-buy.json#` | _adapter |
| `CoreSetup` | `adcp.types.common.AccountSetup` | `core/account.json#/properties/setup` | _adapter |
| `CostPer` | `adcp.types.core.BiddingPolicyCostPer` | `core/bidding-policy.json#/properties/cost_per` | legacy_names |
| `Countries1` | `adcp.types.core.ObjValues` | `core/geo-region-support.json#/properties/countries/additionalProperties/anyOf/1` | legacy_names |
| `Countries3` | `adcp.types.core.ObjValues` | `core/geo-region-support.json#/properties/countries/additionalProperties/anyOf/1` | _flat |
| `CountryFusedPostalCodeSystem` | `adcp.types.enums.CountryFusedPostalCodeSystem` | `enums/legacy-postal-system.json#` | _flat |
| `CountrySupport1` | `adcp.types.core.MaxValuesPerPackage` | `core/targeting-overlay-support.json#/definitions/countrySupport/anyOf/1` | _flat |
| `CountrySystem` | `adcp.types.core.CountrySystem` | `core/postal-country-system.json#/anyOf/9` | _flat |
| `CountrySystemValues` | `adcp.types.core.CountrySystemValues` | `core/postal-area.json#/anyOf/0` | _flat |
| `Cpa` | `adcp.types.core.Cpa` | `core/pricing-option.json#/oneOf/6` | _flat |
| `CpaPricingOption` | `adcp.types.pricing_options.CPAPricingOption` | `pricing-options/cpa-option.json#` | _adapter |
| `Cpc` | `adcp.types.core.Cpc` | `core/pricing-option.json#/oneOf/2` | _flat |
| `CpcPricingOption` | `adcp.types.pricing_options.CPCPricingOption` | `pricing-options/cpc-option.json#` | _adapter |
| `Cpcv` | `adcp.types.core.Cpcv` | `core/pricing-option.json#/oneOf/3` | _flat |
| `CpcvPricingOption` | `adcp.types.pricing_options.CPCVPricingOption` | `pricing-options/cpcv-option.json#` | _adapter |
| `Cpm` | `adcp.types.media_buy.ProposalRefinementConstraintsCpm` | `media-buy/proposal-refinement.json#/properties/constraints/properties/cpm` | legacy_names |
| `CpmAuctionPricingOption` | `adcp.types.pricing_options.CPMPricingOption` | `pricing-options/cpm-option.json#` | _adapter |
| `CpmFixedRatePricingOption` | `adcp.types.pricing_options.CPMPricingOption` | `pricing-options/cpm-option.json#` | _adapter |
| `CpmPricing` | `adcp.types.core.CpmPricing` | `core/signal-pricing.json#/oneOf/0` | _flat |
| `CpmPricingOption` | `adcp.types.pricing_options.CPMPricingOption` | `pricing-options/cpm-option.json#` | _adapter |
| `CpmVendorPricingOption` | `adcp.types.core.VendorPricingOptionCpm` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `Cpp` | `adcp.types.core.Cpp` | `core/pricing-option.json#/oneOf/5` | _flat |
| `CppPricingOption` | `adcp.types.pricing_options.CPPPricingOption` | `pricing-options/cpp-option.json#` | _adapter |
| `Cpv` | `adcp.types.core.Cpv` | `core/pricing-option.json#/oneOf/4` | _flat |
| `CpvPricingOption` | `adcp.types.pricing_options.CPVPricingOption` | `pricing-options/cpv-option.json#` | _adapter |
| `CreateCollectionListRequest` | `adcp.types.collection.CreateCollectionListRequest` | `collection/create-collection-list-request.json#` | _adapter |
| `CreateCollectionListResponse` | `adcp.types.collection.CreateCollectionListResponse` | `collection/create-collection-list-response.json#` | _adapter |
| `CreateContentStandardsErrorResponse` | `adcp.types.content_standards.CreateContentStandardsResponseErrors` | `content-standards/create-content-standards-response.json#/oneOf/1` | _adapter |
| `CreateContentStandardsRequest` | `adcp.types.content_standards.CreateContentStandardsRequest` | `content-standards/create-content-standards-request.json#` | _adapter |
| `CreateContentStandardsRequestCalibrationExemplars` | `adcp.types.content_standards.CreateContentStandardsRequestCalibrationExemplars` | `content-standards/create-content-standards-request.json#/properties/calibration_exemplars` | _flat |
| `CreateContentStandardsRequestScope` | `adcp.types.content_standards.CreateContentStandardsRequestScope` | `content-standards/create-content-standards-request.json#/properties/scope` | _flat |
| `CreateContentStandardsResponse` | `adcp.types.content_standards.CreateContentStandardsResponse` | `content-standards/create-content-standards-response.json#` | _adapter |
| `CreateContentStandardsResponse1` | `adcp.types.content_standards.StandardsId` | `content-standards/create-content-standards-response.json#/oneOf/0` | _adapter |
| `CreateContentStandardsResponse2` | `adcp.types.content_standards.CreateContentStandardsResponseErrors` | `content-standards/create-content-standards-response.json#/oneOf/1` | _adapter |
| `CreateContentStandardsResponseErrors` | `adcp.types.content_standards.CreateContentStandardsResponseErrors` | `content-standards/create-content-standards-response.json#/oneOf/1` | _flat |
| `CreateContentStandardsSuccessResponse` | `adcp.types.content_standards.StandardsId` | `content-standards/create-content-standards-response.json#/oneOf/0` | _adapter |
| `CreateMediaBuy` | `adcp.types.protocol.CreateMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/0` | _flat |
| `CreateMediaBuyAsyncInputRequired` | `adcp.types.core.CreateMediaBuyAsyncInputRequired` | `core/async-response-data.json#/anyOf/20` | _flat |
| `CreateMediaBuyAsyncSubmitted` | `adcp.types.core.CreateMediaBuyAsyncSubmitted` | `core/async-response-data.json#/anyOf/21` | _flat |
| `CreateMediaBuyAsyncWorking` | `adcp.types.core.CreateMediaBuyAsyncWorking` | `core/async-response-data.json#/anyOf/19` | _flat |
| `CreateMediaBuyAuthentication` | `adcp.types.common.PushNotificationConfigAuthentication` | `core/push-notification-config.json#/properties/authentication` | _adapter |
| `CreateMediaBuyCompletion` | `adcp.types.compliance.CreateMediaBuyCompletion` | `compliance/task-completion-data.json#/anyOf/2` | _flat |
| `CreateMediaBuyError` | `adcp.types.media_buy.CreateMediaBuyError` | `media-buy/create-media-buy-response.json#/oneOf/1` | _flat |
| `CreateMediaBuyErrorResponse` | `adcp.types.media_buy.CreateMediaBuyError` | `media-buy/create-media-buy-response.json#/oneOf/1` | _adapter |
| `CreateMediaBuyInputRequired` | `adcp.types.media_buy.CreateMediaBuyInputRequired` | `media-buy/create-media-buy-async-response-input-required.json#` | _flat |
| `CreateMediaBuyRequest` | `adcp.types.media_buy.CreateMediaBuyRequest` | `media-buy/create-media-buy-request.json#` | _adapter |
| `CreateMediaBuyRequestArtifactWebhook` | `adcp.types.media_buy.CreateMediaBuyRequestArtifactWebhook` | `media-buy/create-media-buy-request.json#/properties/artifact_webhook` | _flat |
| `CreateMediaBuyRequestIoAcceptance` | `adcp.types.media_buy.CreateMediaBuyRequestIoAcceptance` | `media-buy/create-media-buy-request.json#/properties/io_acceptance` | _flat |
| `CreateMediaBuyRequestOpportunity` | `adcp.types.media_buy.CreateMediaBuyRequestOpportunity` | `media-buy/create-media-buy-request.json#/properties/opportunity` | _flat |
| `CreateMediaBuyResponse` | `adcp.types.media_buy.CreateMediaBuyResponse` | `media-buy/create-media-buy-response.json#` | _adapter |
| `CreateMediaBuyResponse1` | `adcp.types.media_buy.CreateMediaBuySuccess` | `media-buy/create-media-buy-response.json#/oneOf/0` | _adapter |
| `CreateMediaBuyResponse2` | `adcp.types.media_buy.CreateMediaBuyError` | `media-buy/create-media-buy-response.json#/oneOf/1` | _adapter |
| `CreateMediaBuyResponse3` | `adcp.types.media_buy.CreateMediaBuyResponseSubmitted` | `media-buy/create-media-buy-response.json#/oneOf/2` | _adapter |
| `CreateMediaBuyResponseError` | `adcp.types.core.CreateMediaBuyResponseError` | `core/async-response-data.json#/anyOf/18` | _flat |
| `CreateMediaBuyResponseStatusTaskId` | `adcp.types.core.CreateMediaBuyResponseStatusTaskId` | `core/async-response-data.json#/anyOf/18` | _flat |
| `CreateMediaBuyResponseSubmitted` | `adcp.types.media_buy.CreateMediaBuyResponseSubmitted` | `media-buy/create-media-buy-response.json#/oneOf/2` | _flat |
| `CreateMediaBuyResponseSuccess` | `adcp.types.core.CreateMediaBuyResponseSuccess` | `core/async-response-data.json#/anyOf/18` | _flat |
| `CreateMediaBuySubmitted` | `adcp.types.media_buy.CreateMediaBuySubmitted` | `media-buy/create-media-buy-async-response-submitted.json#` | _flat |
| `CreateMediaBuySubmittedResponse` | `adcp.types.media_buy.CreateMediaBuyResponseSubmitted` | `media-buy/create-media-buy-response.json#/oneOf/2` | _adapter |
| `CreateMediaBuySuccess` | `adcp.types.media_buy.CreateMediaBuySuccess` | `media-buy/create-media-buy-response.json#/oneOf/0` | _flat |
| `CreateMediaBuySuccessResponse` | `adcp.types.media_buy.CreateMediaBuySuccess` | `media-buy/create-media-buy-response.json#/oneOf/0` | _adapter |
| `CreateMediaBuyWorking` | `adcp.types.media_buy.CreateMediaBuyWorking` | `media-buy/create-media-buy-async-response-working.json#` | _flat |
| `CreatePropertyListRequest` | `adcp.types.property.CreatePropertyListRequest` | `property/create-property-list-request.json#` | _adapter |
| `CreatePropertyListResponse` | `adcp.types.property.CreatePropertyListResponse` | `property/create-property-list-response.json#` | _adapter |
| `Creative` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `CreativeAction` | `adcp.types.enums.CreativeAction` | `enums/creative-action.json#` | _adapter |
| `CreativeActivationMethod` | `adcp.types.enums.CreativeActivationMethod` | `enums/activation-method.json#` | _flat |
| `CreativeAgent` | `adcp.types.common.ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem` | `creative/list-creative-formats-response.json#/properties/creative_agents/items` | _adapter |
| `CreativeAgentCapability` | `adcp.types.enums.CreativeAgentCapability` | `enums/creative-agent-capability.json#` | _adapter |
| `CreativeApproval` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItemCreativeApprovalsItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items` | _adapter |
| `CreativeApprovalError` | `adcp.types.brand.CreativeApprovalError` | `brand/creative-approval-response.json#/oneOf/3` | _flat |
| `CreativeApprovalRequest` | `adcp.types.brand.CreativeApprovalRequest` | `brand/creative-approval-request.json#` | _flat |
| `CreativeApprovalResponse` | `adcp.types.brand.CreativeApprovalResponse` | `brand/creative-approval-response.json#` | _flat |
| `CreativeApprovalResponse1` | `adcp.types.brand.CreativeApproved` | `brand/creative-approval-response.json#/oneOf/0` | _flat |
| `CreativeApprovalResponse3` | `adcp.types.brand.CreativePendingReview` | `brand/creative-approval-response.json#/oneOf/2` | _flat |
| `CreativeApprovalStatus` | `adcp.types.enums.CreativeApprovalStatus` | `enums/creative-approval-status.json#` | _adapter |
| `CreativeApproved` | `adcp.types.brand.CreativeApproved` | `brand/creative-approval-response.json#/oneOf/0` | _flat |
| `CreativeAsset` | `adcp.types.core.CreativeAsset` | `core/creative-asset.json#` | _adapter · **PAYLOAD** |
| `CreativeAssignment` | `adcp.types.core.CreativeAssignment` | `core/creative-assignment.json#` | _adapter |
| `CreativeAssignmentChangedWebhook` | `adcp.types.creative.CreativeAssignmentChangedWebhook` | `creative/creative-assignment-changed-webhook.json#` | _flat |
| `CreativeAuditObservation` | `adcp.types.creative.CreativeAuditObservation` | `creative/audit-observation.json#` | _flat |
| `CreativeAuditObservationDetails` | `adcp.types.creative.CreativeAuditObservationDetails` | `creative/audit-observation.json#/properties/details` | _flat |
| `CreativeAuditObservationDetailsClaimedValue` | `adcp.types.creative.CreativeAuditObservationDetailsClaimedValue` | `creative/audit-observation.json#/properties/details/properties/claimed_value` | _flat |
| `CreativeBrief` | `adcp.types.core.CreativeBrief` | `core/creative-brief.json#` | _flat |
| `CreativeBriefCompliance` | `adcp.types.core.CreativeBriefCompliance` | `core/creative-brief.json#/properties/compliance` | _flat |
| `CreativeBriefComplianceRequiredDisclosuresItem` | `adcp.types.core.CreativeBriefComplianceRequiredDisclosuresItem` | `core/creative-brief.json#/properties/compliance/properties/required_disclosures/items` | _flat |
| `CreativeBriefMessaging` | `adcp.types.core.CreativeBriefMessaging` | `core/creative-brief.json#/properties/messaging` | _flat |
| `CreativeCapabilityTarget` | `adcp.types.creative.CreativeCapabilityTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/3` | _flat |
| `CreativeConsumption` | `adcp.types.core.CreativeConsumption` | `core/creative-consumption.json#` | _flat |
| `CreativeDeliveryMetrics` | `adcp.types.core.CreativeDeliveryMetrics` | `core/creative-delivery-metrics.json#` | _flat |
| `CreativeEventReasonCode` | `adcp.types.enums.CreativeEventReasonCode` | `enums/creative-event-reason-code.json#` | _flat |
| `CreativeFeatureResult` | `adcp.types.creative.CreativeFeatureResult` | `creative/creative-feature-result.json#` | _flat |
| `CreativeFeaturesItemRange` | `adcp.types.protocol.CreativeFeaturesItemRange` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/property_features/items/properties/range` | _flat |
| `CreativeFilters` | `adcp.types.core.CreativeFilters` | `core/creative-filters.json#` | _adapter |
| `CreativeIdentifierType` | `adcp.types.enums.CreativeIdentifierType` | `enums/creative-identifier-type.json#` | _flat |
| `CreativeItem` | `adcp.types.core.CreativeItem` | `core/creative-item.json#` | _flat |
| `CreativeItem1` | `adcp.types.core.Media` | `core/creative-item.json#/oneOf/0` | _flat |
| `CreativeItem2` | `adcp.types.core.CreativeItemText` | `core/creative-item.json#/oneOf/1` | _flat |
| `CreativeItemText` | `adcp.types.core.CreativeItemText` | `core/creative-item.json#/oneOf/1` | _flat |
| `CreativeLocalePolicy` | `adcp.types.core.CreativeLocalePolicy` | `core/creative-locale-policy.json#` | _flat |
| `CreativeLocalization` | `adcp.types.core.CreativeLocalization` | `core/creative-localization.json#` | _flat |
| `CreativeLocalizationReadback` | `adcp.types.core.CreativeLocalizationReadback` | `core/creative-localization-readback.json#` | _flat |
| `CreativeLocalizationReadbackLocaleFallbacksItem` | `adcp.types.core.CreativeLocalizationReadbackLocaleFallbacksItem` | `core/creative-localization-readback.json#/properties/locale_fallbacks/items` | _flat |
| `CreativeLocalizationReadbackVariantsItem` | `adcp.types.core.CreativeLocalizationReadbackVariantsItem` | `core/creative-localization-readback.json#/properties/variants/items` | _flat |
| `CreativeLocalizationSource` | `adcp.types.core.CreativeLocalizationSource` | `core/creative-localization.json#/properties/source` | _flat |
| `CreativeLocalizationTargetVariantsItem` | `adcp.types.core.CreativeLocalizationTargetVariantsItem` | `core/creative-localization.json#/properties/target_variants/items` | _flat |
| `CreativeManifest` | `adcp.types.core.CreativeManifest` | `core/creative-manifest.json#` | _adapter · **PAYLOAD** |
| `CreativeMotionLevel` | `adcp.types.enums.CreativeMotionLevel` | `enums/motion-level.json#` | _flat |
| `CreativeOperationFormatDeclaration` | `adcp.types.core.CreativeOperationFormatDeclaration` | `core/creative-operation-format-declaration.json#` | _flat |
| `CreativePendingReview` | `adcp.types.brand.CreativePendingReview` | `brand/creative-approval-response.json#/oneOf/2` | _flat |
| `CreativePolicy` | `adcp.types.core.CreativePolicy` | `core/creative-policy.json#` | _adapter |
| `CreativePolicyAcceptedVerifiersItem` | `adcp.types.core.CreativePolicyAcceptedVerifiersItem` | `core/creative-policy.json#/properties/accepted_verifiers/items` | _flat |
| `CreativePolicyProvenanceRequirements` | `adcp.types.core.CreativePolicyProvenanceRequirements` | `core/creative-policy.json#/properties/provenance_requirements` | _flat |
| `CreativePurgedWebhook` | `adcp.types.creative.CreativePurgedWebhook` | `creative/creative-purged-webhook.json#` | _flat |
| `CreativeQuality` | `adcp.types.enums.CreativeQuality` | `enums/creative-quality.json#` | _flat |
| `CreativeRejected` | `adcp.types.brand.CreativeRejected` | `brand/creative-approval-response.json#/oneOf/1` | _flat |
| `CreativeRejectedDetails` | `adcp.types.error_details.CreativeRejectedDetails` | `error-details/creative-rejected.json#` | _adapter |
| `CreativeRepresentation` | `adcp.types.core.CreativeRepresentation` | `core/creative-representation.json#` | _flat |
| `CreativeRepresentationSet` | `adcp.types.core.CreativeRepresentationSet` | `core/creative-representation-set.json#` | _flat |
| `CreativeRepresentationSource` | `adcp.types.core.CreativeRepresentationSource` | `core/creative-representation.json#/properties/source` | _flat |
| `CreativeRepresentationUnresolvedDetails` | `adcp.types.error_details.CreativeRepresentationUnresolvedDetails` | `error-details/creative-representation-unresolved.json#` | _adapter |
| `CreativeRestriction` | `adcp.types.media_buy.CreativeRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/11` | _flat |
| `CreativeRevisionContentMismatchDetails` | `adcp.types.error_details.CreativeRevisionContentMismatchDetails` | `error-details/creative-revision-content-mismatch.json#` | _adapter |
| `CreativeSelectionStrategy` | `adcp.types.enums.CreativeSelectionStrategy` | `enums/creative-selection-strategy.json#` | _flat |
| `CreativeSlot` | `adcp.types.core.PlacementPresentationDocumentCreativeSlot` | `core/placement-presentation.json#/properties/creative_slot` | legacy_names |
| `CreativeSortField` | `adcp.types.enums.CreativeSortField` | `enums/creative-sort-field.json#` | _flat |
| `CreativeSpecs` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionCreativeSpecs` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/creative_specs` | legacy_names |
| `CreativeStatus` | `adcp.types.enums.CreativeStatus` | `enums/creative-status.json#` | _adapter |
| `CreativeStatusChangedWebhook` | `adcp.types.creative.CreativeStatusChangedWebhook` | `creative/creative-status-changed-webhook.json#` | _flat |
| `CreativeStatusChangedWebhookTransition` | `adcp.types.creative.CreativeStatusChangedWebhookTransition` | `creative/creative-status-changed-webhook.json#/properties/transition` | _flat |
| `CreativeVariable` | `adcp.types.core.CreativeVariable` | `core/creative-variable.json#` | _flat |
| `CreativeVariant` | `adcp.types.core.CreativeVariant` | `core/creative-variant.json#` | _adapter |
| `CreativeVariantGenerationContext` | `adcp.types.core.CreativeVariantGenerationContext` | `core/creative-variant.json#/allOf/1/properties/generation_context` | _flat |
| `CreativeVariantGenerationContextArtifact` | `adcp.types.core.CreativeVariantGenerationContextArtifact` | `core/creative-variant.json#/allOf/1/properties/generation_context/properties/artifact` | _flat |
| `Creatives` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `Creatives1` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `Credit` | `adcp.types.account.GetAccountFinancialsSuccessCredit` | `account/get-account-financials-response.json#/oneOf/0/properties/credit` | legacy_names |
| `Criteria` | `adcp.types.media_buy.Criteria` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/4` | _flat |
| `CssAsset` | `adcp.types.core.CSSAsset` | `core/assets/css-asset.json#` | _adapter |
| `CssAssetRequirements` | `adcp.types.core.CSSAssetRequirements` | `core/requirements/css-asset-requirements.json#` | _flat |
| `CssContent` | `adcp.types.core.CSSAsset` | `core/assets/css-asset.json#` | _adapter |
| `CssFormatAsset` | `adcp.types.core.IndividualCssAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/6` | _adapter |
| `CssFormatGroupAsset` | `adcp.types.core.GroupCssAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/6` | _adapter |
| `CtvAdExperience` | `adcp.types.enums.CTVAdExperience` | `enums/ctv-ad-experience.json#` | _flat |
| `CurrentPrincipalConfiguration` | `adcp.types.protocol.CurrentPrincipalConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/0` | _flat |
| `CustomFormatDeclaration` | `adcp.types.core.CustomFormatDeclaration` | `core/product-format-declaration.json#/oneOf/15` | _flat |
| `CustomPricing` | `adcp.types.core.CustomPricing` | `core/signal-pricing.json#/oneOf/4` | _flat |
| `CustomPricingMetadata` | `adcp.types.core.CustomPricingMetadata` | `core/signal-pricing.json#/oneOf/4/properties/metadata` | _flat |
| `CustomVendorPricingOption` | `adcp.types.core.VendorPricingOptionCustom` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `DAAST` | `adcp.types.core.DAAST` | `core/requirements/asset-requirements.json#/anyOf/9` | _flat |
| `DAASTAsset` | `adcp.types.core.DAASTAsset` | `core/assets/daast-asset.json#` | _flat |
| `DAASTAssetInline` | `adcp.types.core.DAASTAssetInline` | `core/assets/daast-asset.json#/oneOf/1` | _flat |
| `DAASTAssetInlineMacroDeclarationsItem` | `adcp.types.core.DAASTAssetInlineMacroDeclarationsItem` | `core/assets/daast-asset.json#/oneOf/1/properties/macro_declarations/items` | _flat |
| `DAASTAssetInlineMacroDeclarationsItemLocation` | `adcp.types.core.DAASTAssetInlineMacroDeclarationsItemLocation` | `core/assets/daast-asset.json#/oneOf/1/properties/macro_declarations/items/properties/location` | _flat |
| `DAASTAssetRequirements` | `adcp.types.core.DAASTAssetRequirements` | `core/requirements/daast-asset-requirements.json#` | _flat |
| `DAASTAssetUrl` | `adcp.types.core.DAASTAssetUrl` | `core/assets/daast-asset.json#/oneOf/0` | _flat |
| `DAASTAudioFormatDeclaration` | `adcp.types.core.DAASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/8` | _flat |
| `DAASTTrackerAsset` | `adcp.types.core.DAASTTrackerAsset` | `core/assets/daast-tracker-asset.json#` | _flat |
| `DAASTTrackerConstraints` | `adcp.types.core.DAASTTrackerConstraints` | `core/daast-tracker-constraints.json#` | _flat |
| `DAASTTrackingEvent` | `adcp.types.enums.DAASTTrackingEvent` | `enums/daast-tracking-event.json#` | _flat |
| `DAASTVersion` | `adcp.types.common.DAASTVersion` | `enums/daast-version.json#` | _flat |
| `DOOHMotionType` | `adcp.types.enums.DOOHMotionType` | `enums/dooh-motion-type.json#` | _flat |
| `DaastAsset` | `adcp.types.core.DAASTAsset` | `core/assets/daast-asset.json#` | _adapter |
| `DaastAsset1` | `adcp.types.core.AssetVariantDaastUrl` | `core/assets/asset-union.json#/oneOf/15` | _adapter |
| `DaastAsset2` | `adcp.types.core.AssetVariantDaastInline` | `core/assets/asset-union.json#/oneOf/16` | _adapter |
| `DaastAsset3` | `adcp.types.core.DAASTAssetUrl` | `core/assets/daast-asset.json#/oneOf/0` | _flat |
| `DaastAsset4` | `adcp.types.core.DAASTAssetInline` | `core/assets/daast-asset.json#/oneOf/1` | _flat |
| `DaastAssetRequirements` | `adcp.types.core.DAASTAssetRequirements` | `core/requirements/daast-asset-requirements.json#` | _flat |
| `DaastFormatAsset` | `adcp.types.core.IndividualDaastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/10` | _adapter |
| `DaastFormatGroupAsset` | `adcp.types.core.GroupDaastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/10` | _adapter |
| `DaastTrackerAsset` | `adcp.types.core.DAASTTrackerAsset` | `core/assets/daast-tracker-asset.json#` | _adapter |
| `DaastTrackerConstraints` | `adcp.types.core.DAASTTrackerConstraints` | `core/daast-tracker-constraints.json#` | _flat |
| `DaastTrackingEvent` | `adcp.types.enums.DAASTTrackingEvent` | `enums/daast-tracking-event.json#` | _adapter |
| `DaastVersion` | `adcp.types.common.DAASTVersion` | `enums/daast-version.json#` | _adapter |
| `DailyBreakdownItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemDailyBreakdownItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/daily_breakdown/items` | _adapter |
| `DataProvider` | `adcp.types.core.DataProvider` | `core/signal-ref.json#/oneOf/1` | _flat |
| `DataProviderSignalSelector` | `adcp.types.core.DataProviderSignalSelector` | `core/data-provider-signal-selector.json#` | _flat |
| `DataProviderSignalSelector1` | `adcp.types.core.DataProviderSignalSelectorAll` | `core/data-provider-signal-selector.json#/oneOf/0` | _flat |
| `DataProviderSignalSelector2` | `adcp.types.core.DataProviderSignalSelectorById` | `core/data-provider-signal-selector.json#/oneOf/1` | _flat |
| `DataProviderSignalSelector3` | `adcp.types.core.DataProviderSignalSelectorByTag` | `core/data-provider-signal-selector.json#/oneOf/2` | _flat |
| `DataProviderSignalSelectorAll` | `adcp.types.core.DataProviderSignalSelectorAll` | `core/data-provider-signal-selector.json#/oneOf/0` | _flat |
| `DataProviderSignalSelectorById` | `adcp.types.core.DataProviderSignalSelectorById` | `core/data-provider-signal-selector.json#/oneOf/1` | _flat |
| `DataProviderSignalSelectorByTag` | `adcp.types.core.DataProviderSignalSelectorByTag` | `core/data-provider-signal-selector.json#/oneOf/2` | _flat |
| `DataSubjectContestation` | `adcp.types.common.BrandReferenceDataSubjectContestation` | `core/brand-ref.json#/properties/data_subject_contestation` | legacy_names |
| `Dataset` | `adcp.types.core.Dataset` | `core/audience-source.json#/oneOf/0` | _flat |
| `DatasetQueryConsumerIdentitiesItem` | `adcp.types.core.DatasetQueryConsumerIdentitiesItem` | `core/audience-activation-method.json#/oneOf/3/properties/consumer_identities/items` | _flat |
| `DatasetShare` | `adcp.types.core.DatasetShare` | `core/reporting-delivery-method.json#/oneOf/1` | _flat |
| `DatasetShareRecipient` | `adcp.types.core.DatasetShareRecipient` | `core/agent-reporting-destination.json#/oneOf/2` | _flat |
| `DateRange` | `adcp.types.core.DateRange` | `core/date-range.json#` | _adapter |
| `DatetimeRange` | `adcp.types.core.DatetimeRange` | `core/datetime-range.json#` | _adapter |
| `DayOfWeek` | `adcp.types.common.DayOfWeek` | `enums/day-of-week.json#` | _adapter |
| `DaypartRequirement1` | `adcp.types.core.DaypartRequirementTimezoneModes` | `core/targeting-overlay-requirements.json#/definitions/daypartRequirement/anyOf/1` | _flat |
| `DaypartRequirementTimezoneModes` | `adcp.types.core.DaypartRequirementTimezoneModes` | `core/targeting-overlay-requirements.json#/definitions/daypartRequirement/anyOf/1` | _flat |
| `DaypartSupport1` | `adcp.types.core.DaypartSupportTimezoneModes` | `core/targeting-overlay-support.json#/definitions/daypartSupport/anyOf/1` | _flat |
| `DaypartSupportTimezoneModes` | `adcp.types.core.DaypartSupportTimezoneModes` | `core/targeting-overlay-support.json#/definitions/daypartSupport/anyOf/1` | _flat |
| `DaypartTarget` | `adcp.types.core.DaypartTarget` | `core/daypart-target.json#` | _adapter |
| `DaypartTimezoneMode` | `adcp.types.enums.DaypartTimezoneMode` | `enums/daypart-timezone-mode.json#` | _flat |
| `DeadlinePolicy` | `adcp.types.core.DeadlinePolicy` | `core/deadline-policy.json#` | _flat |
| `DeadlinePolicyMaterialStagesItem` | `adcp.types.core.DeadlinePolicyMaterialStagesItem` | `core/deadline-policy.json#/properties/material_stages/items` | _flat |
| `DecimalReportingControlTotal` | `adcp.types.core.DecimalReportingControlTotal` | `core/reporting-control-total.json#/oneOf/1` | _flat |
| `DeclaredBy` | `adcp.types.core.ProvenanceDeclaredBy` | `core/provenance.json#/properties/declared_by` | _adapter |
| `DeclineProposalsInputRequired` | `adcp.types.media_buy.DeclineProposalsInputRequired` | `media-buy/decline-proposals-async-response-input-required.json#` | _flat |
| `DeclineProposalsRequest` | `adcp.types.media_buy.DeclineProposalsRequest` | `media-buy/decline-proposals-request.json#` | _adapter |
| `DeclineProposalsResponse` | `adcp.types.media_buy.DeclineProposalsResponse` | `media-buy/decline-proposals-response.json#` | _adapter |
| `DeclineProposalsResponse1` | `adcp.types.media_buy.Results` | `media-buy/decline-proposals-response.json#/anyOf/0` | _flat |
| `DeclineProposalsResponse2` | `adcp.types.media_buy.Results` | `media-buy/decline-proposals-response.json#/anyOf/0` | legacy_names |
| `DeclineProposalsResponseCompactTaskSubmitted` | `adcp.types.core.DeclineProposalsResponseCompactTaskSubmitted` | `core/async-response-data.json#/anyOf/9` | _flat |
| `DeclineProposalsResponseResults` | `adcp.types.core.DeclineProposalsResponseResults` | `core/async-response-data.json#/anyOf/9` | _flat |
| `DeclineProposalsResponseResultsItem` | `adcp.types.media_buy.DeclineProposalsResponseResultsItem` | `media-buy/decline-proposals-response.json#/properties/results/items` | _flat |
| `DeclineProposalsResponseResultsItemUnable` | `adcp.types.media_buy.DeclineProposalsResponseResultsItemUnable` | `media-buy/decline-proposals-response.json#/properties/results/items/oneOf/1` | _flat |
| `DeclineProposalsResponseSubmitted` | `adcp.types.media_buy.DeclineProposalsResponseSubmitted` | `media-buy/decline-proposals-response.json#/anyOf/1` | _flat |
| `DeclineProposalsSubmitted` | `adcp.types.media_buy.DeclineProposalsSubmitted` | `media-buy/decline-proposals-async-response-submitted.json#` | _flat |
| `DeclineProposalsWorking` | `adcp.types.media_buy.DeclineProposalsWorking` | `media-buy/decline-proposals-async-response-working.json#` | _flat |
| `Declined` | `adcp.types.media_buy.Declined` | `media-buy/decline-proposals-response.json#/properties/results/items/oneOf/0` | _flat |
| `Delegation` | `adcp.types.governance.SyncPlansRequestPlansItemDelegationsItem` | `governance/sync-plans-request.json#/properties/plans/items/properties/delegations/items` | _flat |
| `DelegationAuthority` | `adcp.types.enums.DelegationAuthority` | `enums/delegation-authority.json#` | _flat |
| `DeleteCollectionListRequest` | `adcp.types.collection.DeleteCollectionListRequest` | `collection/delete-collection-list-request.json#` | _adapter |
| `DeleteCollectionListResponse` | `adcp.types.collection.DeleteCollectionListResponse` | `collection/delete-collection-list-response.json#` | _adapter |
| `DeletePropertyListRequest` | `adcp.types.property.DeletePropertyListRequest` | `property/delete-property-list-request.json#` | _adapter |
| `DeletePropertyListResponse` | `adcp.types.property.DeletePropertyListResponse` | `property/delete-property-list-response.json#` | _adapter |
| `DeliveryAuth` | `adcp.types.core.AgentWebhookChallengeDeliveryAuth` | `core/agent-webhook-challenge.json#/properties/delivery_auth` | _flat |
| `DeliveryBreakdownControls` | `adcp.types.common.DeliveryBreakdownControls` | `core/delivery-breakdown-controls.json#` | _flat |
| `DeliveryConfigGeneration` | `adcp.types.media_buy.SuccessfulLookupScopeDeliveryConfigGenerationsItem` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/scope/properties/delivery_config_generations/items` | _flat |
| `DeliveryCreative` | `adcp.types.creative.GetCreativeDeliveryResponseCreativesItem` | `creative/get-creative-delivery-response.json#/properties/creatives/items` | _adapter |
| `DeliveryForecast` | `adcp.types.core.DeliveryForecast` | `core/delivery-forecast.json#` | _adapter |
| `DeliveryMeasurement` | `adcp.types.core.ProductDeliveryMeasurement` | `core/product.json#/properties/delivery_measurement` | _adapter |
| `DeliveryMetricAggregate` | `adcp.types.core.DeliveryMetricAggregate` | `core/delivery-metric-aggregate.json#` | _flat |
| `DeliveryMetricAggregate1` | `adcp.types.core.DeliveryMetricAggregateStandard` | `core/delivery-metric-aggregate.json#/oneOf/0` | legacy_names |
| `DeliveryMetricAggregate2` | `adcp.types.core.DeliveryMetricAggregateVendor` | `core/delivery-metric-aggregate.json#/oneOf/1` | _flat |
| `DeliveryMetricAggregateStandard` | `adcp.types.core.DeliveryMetricAggregateStandard` | `core/delivery-metric-aggregate.json#/oneOf/0` | _flat |
| `DeliveryMetricAggregateVendor` | `adcp.types.core.DeliveryMetricAggregateVendor` | `core/delivery-metric-aggregate.json#/oneOf/1` | _flat |
| `DeliveryMetrics` | `adcp.types.core.DeliveryMetrics` | `core/delivery-metrics.json#` | _adapter |
| `DeliveryMetrics2` | `adcp.types.governance.CheckGovernanceRequestDeliveryMetrics` | `governance/check-governance-request.json#/properties/delivery_metrics` | legacy_names |
| `DeliveryMetricsByActionSourceItem` | `adcp.types.core.DeliveryMetricsByActionSourceItem` | `core/delivery-metrics.json#/properties/by_action_source/items` | _flat |
| `DeliveryMetricsByEventTypeItem` | `adcp.types.core.DeliveryMetricsByEventTypeItem` | `core/delivery-metrics.json#/properties/by_event_type/items` | _flat |
| `DeliveryMetricsDoohMetrics` | `adcp.types.core.DeliveryMetricsDoohMetrics` | `core/delivery-metrics.json#/properties/dooh_metrics` | _flat |
| `DeliveryMetricsDoohMetricsVenueBreakdownItem` | `adcp.types.core.DeliveryMetricsDoohMetricsVenueBreakdownItem` | `core/delivery-metrics.json#/properties/dooh_metrics/properties/venue_breakdown/items` | _flat |
| `DeliveryMetricsOohMetrics` | `adcp.types.core.DeliveryMetricsOohMetrics` | `core/delivery-metrics.json#/properties/ooh_metrics` | _flat |
| `DeliveryMetricsOohMetricsPanelsItem` | `adcp.types.core.DeliveryMetricsOohMetricsPanelsItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/panels/items` | _flat |
| `DeliveryMetricsOohMetricsPanelsItemIdentifiersItem` | `adcp.types.core.DeliveryMetricsOohMetricsPanelsItemIdentifiersItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/panels/items/properties/identifiers/items` | _flat |
| `DeliveryMetricsOohMetricsPostingsItem` | `adcp.types.core.DeliveryMetricsOohMetricsPostingsItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/postings/items` | _flat |
| `DeliveryMetricsQuartileData` | `adcp.types.core.DeliveryMetricsQuartileData` | `core/delivery-metrics.json#/properties/quartile_data` | _flat |
| `DeliveryMetricsReachWindow` | `adcp.types.common.DeliveryMetricsReachWindow` | `core/delivery-metrics.json#/properties/reach_window` | _flat |
| `DeliveryMetricsTimeBasedViewsItem` | `adcp.types.core.DeliveryMetricsTimeBasedViewsItem` | `core/delivery-metrics.json#/properties/time_based_views/items` | _flat |
| `DeliveryMetricsViewability` | `adcp.types.core.DeliveryMetricsViewability` | `core/delivery-metrics.json#/properties/viewability` | _flat |
| `DeliveryMetricsViewabilityViewedSecondsHistogramItem` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsHistogramItem` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_histogram/items` | _flat |
| `DeliveryMetricsViewabilityViewedSecondsPercentiles` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsPercentiles` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_percentiles` | _flat |
| `DeliveryProvider` | `adcp.types.core.DeliveryProvider` | `core/delivery-provider.json#` | _flat |
| `DeliveryRecipient` | `adcp.types.core.DeliveryRecipient` | `core/delivery-recipient.json#` | _flat |
| `DeliveryRecipientCloud` | `adcp.types.common.DeliveryRecipientCloud` | `enums/delivery-recipient-cloud.json#` | _flat |
| `DeliveryRecord` | `adcp.types.property.DeliveryRecord` | `property/delivery-record.json#` | _flat |
| `DeliveryReportingPeriod` | `adcp.types.common.ReportingAdjustmentAccountingPeriod` | `core/reporting-adjustment.json#/properties/accounting_period` | legacy_names |
| `DeliveryStatus` | `adcp.types.enums.DeliveryStatus` | `enums/delivery-status.json#` | _adapter |
| `DeliveryType` | `adcp.types.enums.DeliveryType` | `enums/delivery-type.json#` | _adapter |
| `Demographic` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsDemographic` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/demographic` | legacy_names |
| `DemographicAgeRange` | `adcp.types.core.DemographicAgeRange` | `core/demographic-age-range.json#` | _flat |
| `DemographicPredicate` | `adcp.types.core.DemographicPredicate` | `core/demographic-predicate.json#` | _flat |
| `DemographicReportingCapability` | `adcp.types.core.DemographicReportingCapability` | `core/demographic-reporting-capability.json#` | _flat |
| `DemographicReportingCapabilityAge` | `adcp.types.core.DemographicReportingCapabilityAge` | `core/demographic-reporting-capability.json#/properties/age` | _flat |
| `DemographicReportingCapabilityAgeIntervalsItem` | `adcp.types.core.DemographicReportingCapabilityAgeIntervalsItem` | `core/demographic-reporting-capability.json#/properties/age/properties/intervals/items` | _flat |
| `DemographicSystem` | `adcp.types.enums.DemographicSystem` | `enums/demographic-system.json#` | _adapter |
| `DemographicTargetingCapability` | `adcp.types.core.DemographicTargetingCapability` | `core/demographic-targeting-capability.json#` | _flat |
| `DemographicTargetingCapabilityAge` | `adcp.types.core.DemographicTargetingCapabilityAge` | `core/demographic-targeting-capability.json#/properties/age` | _flat |
| `DemographicTargetingCapabilityAgeIntervalsItem` | `adcp.types.core.DemographicTargetingCapabilityAgeIntervalsItem` | `core/demographic-targeting-capability.json#/properties/age/properties/intervals/items` | _flat |
| `DemographicTargetingIntent` | `adcp.types.core.DemographicTargetingIntent` | `core/demographic-targeting-intent.json#` | _flat |
| `DemographicTargetingIntentAge` | `adcp.types.core.DemographicTargetingIntentAge` | `core/demographic-targeting-intent.json#/properties/age` | _flat |
| `DemographicTargetingResolution` | `adcp.types.core.DemographicTargetingResolution` | `core/demographic-targeting-resolution.json#` | _flat |
| `DemographicTargetingResolutionExecution` | `adcp.types.core.DemographicTargetingResolutionExecution` | `core/demographic-targeting-resolution.json#/properties/execution` | _flat |
| `Deployment` | `adcp.types.core.Deployment` | `core/deployment.json#` | _adapter |
| `Deployment1` | `adcp.types.core.DeploymentPlatform` | `core/deployment.json#/oneOf/0` | _adapter |
| `Deployment2` | `adcp.types.core.DeploymentAgent` | `core/deployment.json#/oneOf/1` | _adapter |
| `DeploymentAgent` | `adcp.types.core.DeploymentAgent` | `core/deployment.json#/oneOf/1` | _flat |
| `DeploymentPlatform` | `adcp.types.core.DeploymentPlatform` | `core/deployment.json#/oneOf/0` | _flat |
| `DerivativeOf` | `adcp.types.core.InstallmentDerivativeOf` | `core/installment.json#/properties/derivative_of` | legacy_names |
| `DerivativeType` | `adcp.types.enums.DerivativeType` | `enums/derivative-type.json#` | _flat |
| `Description` | `adcp.types.core.Description` | `core/audience-selector.json#/oneOf/3` | _flat |
| `Destination` | `adcp.types.core.Destination` | `core/destination.json#` | _adapter |
| `Destination1` | `adcp.types.core.DestinationPlatform` | `core/destination.json#/oneOf/0` | _adapter |
| `Destination2` | `adcp.types.core.DestinationAgent` | `core/destination.json#/oneOf/1` | _adapter |
| `DestinationAgent` | `adcp.types.core.DestinationAgent` | `core/destination.json#/oneOf/1` | _flat |
| `DestinationItem` | `adcp.types.core.DestinationItem` | `core/destination-item.json#` | _flat |
| `DestinationItemLocation` | `adcp.types.core.DestinationItemLocation` | `core/destination-item.json#/properties/location` | _flat |
| `DestinationPlatform` | `adcp.types.core.DestinationPlatform` | `core/destination.json#/oneOf/0` | _flat |
| `DestinationRestriction` | `adcp.types.media_buy.DestinationRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/12` | _flat |
| `Detail` | `adcp.types.core.EventSourceHealthDetail` | `core/event-source-health.json#/properties/detail` | legacy_names |
| `DevicePlatform` | `adcp.types.enums.DevicePlatform` | `enums/device-platform.json#` | _adapter |
| `DevicePlatformForecastDimension` | `adcp.types.core.DevicePlatformForecastDimension` | `core/forecast-dimension-device-platform.json#` | _flat |
| `DeviceType` | `adcp.types.enums.DeviceType` | `enums/device-type.json#` | _adapter |
| `DeviceTypeForecastDimension` | `adcp.types.core.DeviceTypeForecastDimension` | `core/forecast-dimension-device-type.json#` | _flat |
| `DiagnosticIssue` | `adcp.types.core.DiagnosticIssue` | `core/diagnostic-issue.json#` | _flat |
| `DigestAttestation` | `adcp.types.compliance.DigestAttestation` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items/oneOf/1` | _flat |
| `DigitalSourceType` | `adcp.types.enums.DigitalSourceType` | `enums/digital-source-type.json#` | _flat |
| `DimensionUnit` | `adcp.types.enums.DimensionUnit` | `enums/dimension-unit.json#` | _adapter |
| `Dimensions` | `adcp.types.core.LegacyFormatRendersItemDimensions` | `core/format.json#/properties/renders/items/properties/dimensions` | _adapter |
| `Dimensions1` | `adcp.types.core.LegacyFormatRendersItemDimensions` | `core/format.json#/properties/renders/items/properties/dimensions` | legacy_names |
| `DirectIdentifiersSource` | `adcp.types.property.DirectIdentifiersSource` | `property/base-property-source.json#/oneOf/2` | _flat |
| `Disclosed` | `adcp.types.error_details.Disclosed` | `error-details/governance-agent-not-accepted.json#/oneOf/0` | _flat |
| `Disclosure` | `adcp.types.media_buy.Disclosure` | `media-buy/acceptance-policy-requirement.json#/oneOf/9` | _flat |
| `DisclosureCapability` | `adcp.types.core.LegacyFormatDisclosureCapabilitiesItem` | `core/format.json#/properties/disclosure_capabilities/items` | _flat |
| `DisclosureCommitment` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceiptDisclosureCommitment` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt/properties/disclosure_commitment` | legacy_names |
| `DisclosureObligation` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligation` | `sponsored-intelligence/si-sponsored-context.json#/properties/disclosure_obligation` | legacy_names |
| `DisclosurePersistence` | `adcp.types.enums.DisclosurePersistence` | `enums/disclosure-persistence.json#` | _flat |
| `DisclosurePosition` | `adcp.types.enums.DisclosurePosition` | `enums/disclosure-position.json#` | _flat |
| `DiscriminatorItem` | `adcp.types.core.ErrorIssuesItemDiscriminatorItem` | `core/error.json#/properties/issues/items/properties/discriminator/items` | legacy_names |
| `DisplayTagAsset` | `adcp.types.core.DisplayTagAsset` | `core/assets/display-tag-asset.json#` | _flat |
| `DisplayTagAsset1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `DisplayTagAsset2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `DisplayTagAsset3` | `adcp.types.core.AssetVariantAudio` | `core/assets/asset-union.json#/oneOf/2` | legacy_names |
| `DisplayTagAsset4` | `adcp.types.core.TagURL` | `core/assets/display-tag-asset.json#/oneOf/0` | _flat |
| `DisplayTagAsset5` | `adcp.types.core.InlineMarkup` | `core/assets/display-tag-asset.json#/oneOf/1` | _flat |
| `DisplayTagAsset6` | `adcp.types.core.PairedRedirect` | `core/assets/display-tag-asset.json#/oneOf/2` | _flat |
| `DisplayTagFormatDeclaration` | `adcp.types.core.DisplayTagFormatDeclaration` | `core/product-format-declaration.json#/oneOf/2` | _flat |
| `DisplayTagInlineMarkup` | `adcp.types.core.DisplayTagInlineMarkup` | `core/assets/asset-union.json#/oneOf/6` | _flat |
| `DisplayTagPairedRedirect` | `adcp.types.core.DisplayTagPairedRedirect` | `core/assets/asset-union.json#/oneOf/7` | _flat |
| `DisplayTagTagUrl` | `adcp.types.core.DisplayTagTagUrl` | `core/assets/asset-union.json#/oneOf/5` | _flat |
| `DistanceUnit` | `adcp.types.enums.DistanceUnit` | `enums/distance-unit.json#` | _flat |
| `DistributionIDsSource` | `adcp.types.collection.DistributionIDsSource` | `collection/base-collection-source.json#/oneOf/0` | _flat |
| `DistributionIDsSourceIdentifiersItem` | `adcp.types.collection.DistributionIDsSourceIdentifiersItem` | `collection/base-collection-source.json#/oneOf/0/properties/identifiers/items` | _flat |
| `DistributionIdentifierType` | `adcp.types.enums.DistributionIdentifierType` | `enums/distribution-identifier-type.json#` | _flat |
| `DomainBreakdown` | `adcp.types.common.TasksListResponseQuerySummaryDomainBreakdown` | `core/tasks-list-response.json#/properties/query_summary/properties/domain_breakdown` | _flat |
| `DoohMetrics` | `adcp.types.core.DeliveryMetricsDoohMetrics` | `core/delivery-metrics.json#/properties/dooh_metrics` | _adapter |
| `DoohMetrics1` | `adcp.types.core.DeliveryMetricsDoohMetrics` | `core/delivery-metrics.json#/properties/dooh_metrics` | legacy_names |
| `DoohMotionType` | `adcp.types.enums.DOOHMotionType` | `enums/dooh-motion-type.json#` | _flat |
| `DownstreamConnectionExecutionRequirement` | `adcp.types.core.DownstreamConnectionExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/2` | _flat |
| `DownstreamConnectionExecutionRequirementConnection` | `adcp.types.core.DownstreamConnectionExecutionRequirementConnection` | `core/product-execution-requirement.json#/oneOf/2/properties/connection` | _flat |
| `DownstreamConnectionRequirement` | `adcp.types.core.DownstreamConnectionRequirement` | `core/downstream-connection-requirement.json#` | _adapter |
| `DownstreamConnectionRequirementResourceRef` | `adcp.types.core.DownstreamConnectionRequirementResourceRef` | `core/downstream-connection-requirement.json#/properties/resource_ref` | _flat |
| `DriftMetrics` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetrics` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics` | legacy_names |
| `Duration` | `adcp.types.core.Duration` | `core/duration.json#` | _adapter |
| `DurationSeconds` | `adcp.types.pricing_options.DurationSeconds` | `pricing-options/cpv-option.json#/properties/parameters/properties/view_threshold/oneOf/1` | _flat |
| `EducationItem` | `adcp.types.core.EducationItem` | `core/education-item.json#` | _flat |
| `EffectiveTimingChangeConstraints` | `adcp.types.media_buy.EffectiveTimingConstraints` | `media-buy/change-term-constraints.json#/oneOf/3` | _adapter |
| `EffectiveTimingConstraints` | `adcp.types.media_buy.EffectiveTimingConstraints` | `media-buy/change-term-constraints.json#/oneOf/3` | _flat |
| `EmbeddedCredential` | `adcp.types.core.AttestationReferenceEmbeddedCredential` | `core/attestation-reference.json#/properties/embedded_credential` | legacy_names |
| `EmbeddedProvenanceItem` | `adcp.types.core.ProvenanceEmbeddedProvenanceItem` | `core/provenance.json#/properties/embedded_provenance/items` | legacy_names |
| `EmbeddedProvenanceMethod` | `adcp.types.enums.EmbeddedProvenanceMethod` | `enums/embedded-provenance-method.json#` | _flat |
| `EmptyReport` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsEmptyReport` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/empty_report` | legacy_names |
| `Endpoint` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpoint` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence/properties/endpoint` | legacy_names |
| `Entry` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items` | _flat |
| `EnumeratedIntervals` | `adcp.types.core.EnumeratedIntervals` | `core/demographic-targeting-resolution.json#/properties/execution/oneOf/1` | _flat |
| `Error` | `adcp.types.core.Error` | `core/error.json#` | _adapter |
| `ErrorBuyerReason` | `adcp.types.core.ErrorBuyerReason` | `core/error.json#/properties/buyer_reason` | _flat |
| `ErrorCode` | `adcp.types.enums.ErrorCode` | `enums/error-code.json#` | _adapter |
| `ErrorIssuesItem` | `adcp.types.core.ErrorIssuesItem` | `core/error.json#/properties/issues/items` | _flat |
| `ErrorIssuesItemDiscriminatorItem` | `adcp.types.core.ErrorIssuesItemDiscriminatorItem` | `core/error.json#/properties/issues/items/properties/discriminator/items` | _flat |
| `ErrorScope` | `adcp.types.enums.ErrorScope` | `enums/error-scope.json#` | _flat |
| `Escalation` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryEscalationsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/escalations/items` | _flat |
| `EscalationSeverity` | `adcp.types.enums.EscalationSeverity` | `enums/escalation-severity.json#` | _flat |
| `Estimate` | `adcp.types.core.Estimate` | `core/async-response-data.json#/anyOf/27` | _flat |
| `Eval` | `adcp.types.media_buy.BuildCreativeVariantSuccessCreativesItemVariantsItemEval` | `media-buy/build-creative-response.json#/oneOf/2/properties/creatives/items/properties/variants/items/properties/eval` | legacy_names |
| `EvalBudget` | `adcp.types.core.EvaluatorSpecEvalBudget` | `core/evaluator-spec.json#/properties/eval_budget` | legacy_names |
| `EvaluatorId` | `adcp.types.core.EvaluatorId` | `core/evaluator-spec.json#/oneOf/1` | _flat |
| `EvaluatorSpec` | `adcp.types.core.EvaluatorSpec` | `core/evaluator-spec.json#` | _flat |
| `EvaluatorSpec1` | `adcp.types.core.Exemplars` | `core/evaluator-spec.json#/oneOf/0` | _flat |
| `EvaluatorSpec2` | `adcp.types.core.EvaluatorId` | `core/evaluator-spec.json#/oneOf/1` | _flat |
| `EvaluatorSpec3` | `adcp.types.core.AgentUrl` | `core/evaluator-spec.json#/oneOf/2` | _flat |
| `EvaluatorSpecEvalBudget` | `adcp.types.core.EvaluatorSpecEvalBudget` | `core/evaluator-spec.json#/properties/eval_budget` | _flat |
| `EvaluatorSpecRankByItem` | `adcp.types.core.EvaluatorSpecRankByItem` | `core/evaluator-spec.json#/properties/rank_by/items` | _flat |
| `Event` | `adcp.types.core.Event` | `core/event.json#` | _flat |
| `EventCustomData` | `adcp.types.core.EventCustomData` | `core/event-custom-data.json#` | _flat |
| `EventCustomDataContentsItem` | `adcp.types.core.EventCustomDataContentsItem` | `core/event-custom-data.json#/properties/contents/items` | _flat |
| `EventSourceExecutionRequirement` | `adcp.types.core.EventSourceExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/0` | _flat |
| `EventSourceHealth` | `adcp.types.core.EventSourceHealth` | `core/event-source-health.json#` | _flat |
| `EventSourceHealthDetail` | `adcp.types.core.EventSourceHealthDetail` | `core/event-source-health.json#/properties/detail` | _flat |
| `EventSurface` | `adcp.types.core.EventSurface` | `core/event-surface.json#` | _flat |
| `EventTargetCostPer` | `adcp.types.core.EventTargetCostPer` | `core/optimization-goal.json#/oneOf/1/properties/target/oneOf/0` | _flat |
| `EventType` | `adcp.types.enums.EventType` | `enums/event-type.json#` | _adapter |
| `Excluded` | `adcp.types.brand.GetRightsSuccessExcludedItem` | `brand/get-rights-response.json#/oneOf/0/properties/excluded/items` | _flat |
| `ExcludedBy` | `adcp.types.media_buy.GetProductsResponseFilterDiagnosticsExcludedByValue` | `media-buy/get-products-response.json#/properties/filter_diagnostics/properties/excluded_by/additionalProperties` | _flat |
| `Exclusion` | `adcp.types.core.PrincipalDeclarationsStateExclusionsItem` | `core/principal-declarations-state.json#/properties/exclusions/items` | _flat |
| `Exclusivity` | `adcp.types.enums.Exclusivity` | `enums/exclusivity.json#` | _flat |
| `ExclusivityStatus` | `adcp.types.brand.GetRightsSuccessRightsItemExclusivityStatus` | `brand/get-rights-response.json#/oneOf/0/properties/rights/items/properties/exclusivity_status` | legacy_names |
| `Execution1` | `adcp.types.core.EnumeratedIntervals` | `core/demographic-targeting-resolution.json#/properties/execution/oneOf/1` | _flat |
| `Execution2` | `adcp.types.core.Signals` | `core/demographic-targeting-resolution.json#/properties/execution/oneOf/2` | _flat |
| `ExecutionCommitment` | `adcp.types.common.MediaBuyChangeTermConstraintsMoney` | `media-buy/change-term-constraints.json#/definitions/money` | legacy_names |
| `ExecutionRequirementUnmetDetails` | `adcp.types.error_details.ExecutionRequirementUnmetDetails` | `error-details/execution-requirement-unmet.json#` | _adapter |
| `ExecutionRequirementUnmetDetailsUnmetRequirementsItem` | `adcp.types.error_details.ExecutionRequirementUnmetDetailsUnmetRequirementsItem` | `error-details/execution-requirement-unmet.json#/properties/unmet_requirements/items` | _flat |
| `Exemplar` | `adcp.types.governance.PolicyEntryExemplar` | `governance/policy-entry.json#/$defs/exemplar` | legacy_names |
| `Exemplars` | `adcp.types.core.Exemplars` | `core/evaluator-spec.json#/oneOf/0` | _flat |
| `ExpandPaginationItem` | `adcp.types.creative.ListTransformersRequestCreativeAgentExpandPaginationItem` | `creative/list-transformers-request.json#/properties/expand_pagination/items` | _flat |
| `ExplicitPackagesWithFixedAllocation` | `adcp.types.media_buy.ExplicitPackagesWithFixedAllocation` | `media-buy/create-media-buy-request.json#/anyOf/0` | _flat |
| `ExplicitPackagesWithFixedAllocationPackagesItem` | `adcp.types.media_buy.ExplicitPackagesWithFixedAllocationPackagesItem` | `media-buy/create-media-buy-request.json#/anyOf/0/properties/packages/items` | _flat |
| `ExplicitPackagesWithSellerOptimizedAllocation` | `adcp.types.media_buy.ExplicitPackagesWithSellerOptimizedAllocation` | `media-buy/create-media-buy-request.json#/anyOf/1` | _flat |
| `Extensions` | `adcp.types.media_buy.GetProductsResponseExtensionsValue` | `media-buy/get-products-response.json#/properties/extensions/patternProperties/^https?:~1~1[^@]+@sha256:[a-f0-9]{64}$` | _flat |
| `FRCodePostal` | `adcp.types.core.FRCodePostal` | `core/postal-country-system.json#/anyOf/4` | _flat |
| `Facet` | `adcp.types.governance.PolicyCategoryDefinitionFacetsItem` | `governance/policy-category-definition.json#/properties/facets/items` | _flat |
| `FailedLookup` | `adcp.types.media_buy.FailedLookup` | `media-buy/get-reporting-status-response.json#/oneOf/1` | _flat |
| `FailedPrincipalRead` | `adcp.types.protocol.FailedPrincipalRead` | `protocol/get-principal-response.json#/properties/result/oneOf/3` | _flat |
| `FailedPrincipalSync` | `adcp.types.protocol.FailedPrincipalSync` | `protocol/sync-principal-response.json#/properties/result/oneOf/2` | _flat |
| `FailedReportingConsumerStatus` | `adcp.types.media_buy.FailedReportingConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/2` | _flat |
| `FailedReportingReceipt` | `adcp.types.media_buy.FailedReportingReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/4` | _flat |
| `FeatureAgent` | `adcp.types.core.ProvenanceEmbeddedProvenanceItemVerifyAgent` | `core/provenance.json#/properties/embedded_provenance/items/properties/verify_agent` | legacy_names |
| `FeatureCheckStatus` | `adcp.types.enums.FeatureCheckStatus` | `enums/feature-check-status.json#` | _flat |
| `FeatureRequirement` | `adcp.types.core.FeatureRequirement` | `core/feature-requirement.json#` | _flat |
| `Features` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSignalsFeatures` | `protocol/get-adcp-capabilities-response.json#/properties/signals/properties/features` | _flat |
| `Fee` | `adcp.types.common.MediaBuyChangeTermConstraintsMoney` | `media-buy/change-term-constraints.json#/definitions/money` | legacy_names |
| `FeedFormat` | `adcp.types.enums.FeedFormat` | `enums/feed-format.json#` | _adapter |
| `FeedPage` | `adcp.types.core.RegistryFeedResponse` | `core/registry-feed-response.json#` | unattributed |
| `FeedbackSource` | `adcp.types.enums.FeedbackSource` | `enums/feedback-source.json#` | _adapter |
| `FieldTruncation` | `adcp.types.core.TruncationSentinelTruncation` | `core/truncation-sentinel.json#/properties/_truncation` | _flat |
| `FileTransferDestination` | `adcp.types.core.FileTransferDestination` | `core/agent-reporting-destination.json#/oneOf/0` | _flat |
| `FilterDiagnostics` | `adcp.types.media_buy.GetProductsResponseFilterDiagnostics` | `media-buy/get-products-response.json#/properties/filter_diagnostics` | legacy_names |
| `FinalityPolicies` | `adcp.types.core.SourceFinal` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/0` | _flat |
| `FinalityPolicies1` | `adcp.types.core.ContractualCutoff` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/1` | _flat |
| `FinalityPolicies2` | `adcp.types.core.Stabilized` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/2` | _flat |
| `Finalize` | `adcp.types.media_buy.Finalize` | `media-buy/proposal-refinement.json#/oneOf/0` | _flat |
| `Finalized` | `adcp.types.media_buy.Finalized` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/2` | _flat |
| `FlatFee` | `adcp.types.core.FlatFee` | `core/vendor-pricing-option.json#/allOf/1` | _flat |
| `FlatFeePricing` | `adcp.types.core.FlatFeePricing` | `core/signal-pricing.json#/oneOf/2` | _flat |
| `FlatFeeVendorPricingOption` | `adcp.types.core.FlatFee` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `FlatRate` | `adcp.types.core.FlatRate` | `core/pricing-option.json#/oneOf/8` | _flat |
| `FlatRatePricingOption` | `adcp.types.pricing_options.FlatRatePricingOption` | `pricing-options/flat-rate-option.json#` | _adapter |
| `FlatRatePricingOptionParameters` | `adcp.types.pricing_options.FlatRatePricingOptionParameters` | `pricing-options/flat-rate-option.json#/properties/parameters` | _flat |
| `FlightChangeConstraints` | `adcp.types.media_buy.FlightChangeConstraints` | `media-buy/change-term-constraints.json#/oneOf/1` | _adapter |
| `FlightItem` | `adcp.types.core.FlightItem` | `core/flight-item.json#` | _flat |
| `FlightItemDestination` | `adcp.types.core.FlightItemDestination` | `core/flight-item.json#/properties/destination` | _flat |
| `FlightItemOrigin` | `adcp.types.core.FlightItemOrigin` | `core/flight-item.json#/properties/origin` | _flat |
| `FollowUp` | `adcp.types.sponsored_intelligence.SITerminateSessionResponseFollowUp` | `sponsored-intelligence/si-terminate-session-response.json#/properties/follow_up` | legacy_names |
| `FontRole2` | `adcp.types.brand.GetBrandIdentityResponseFontRoleFamily` | `brand/get-brand-identity-response.json#/oneOf/0/properties/fonts/definitions/font_role/oneOf/1` | _flat |
| `Fonts` | `adcp.types.brand.GetBrandIdentitySuccessFonts` | `brand/get-brand-identity-response.json#/oneOf/0/properties/fonts` | _adapter |
| `Forced` | `adcp.types.compliance.ForcedDirectiveSuccessForced` | `compliance/comply-test-controller-response.json#/oneOf/3/properties/forced` | legacy_names |
| `ForcedDirectiveSuccess` | `adcp.types.compliance.ForcedDirectiveSuccess` | `compliance/comply-test-controller-response.json#/oneOf/3` | _flat |
| `ForcedDirectiveSuccessForced` | `adcp.types.compliance.ForcedDirectiveSuccessForced` | `compliance/comply-test-controller-response.json#/oneOf/3/properties/forced` | _flat |
| `ForecastMethod` | `adcp.types.enums.ForecastMethod` | `enums/forecast-method.json#` | _adapter |
| `ForecastPoint` | `adcp.types.core.ForecastPoint` | `core/forecast-point.json#` | _adapter |
| `ForecastPointDimensions` | `adcp.types.core.ForecastPointDimensions` | `core/forecast-point-dimensions.json#` | _flat |
| `ForecastPointDimensionsItem` | `adcp.types.core.ForecastPointDimensionsItem` | `core/forecast-point-dimensions.json#/items` | _flat |
| `ForecastPointMetrics` | `adcp.types.core.ForecastPointMetrics` | `core/forecast-point.json#/properties/metrics` | _flat |
| `ForecastPointViewability` | `adcp.types.core.ForecastPointViewability` | `core/forecast-point.json#/properties/viewability` | _flat |
| `ForecastRange` | `adcp.types.core.ForecastRange` | `core/forecast-range.json#` | _adapter |
| `ForecastRangeUnit` | `adcp.types.enums.ForecastRangeUnit` | `enums/forecast-range-unit.json#` | _adapter |
| `ForecastRateRange` | `adcp.types.core.ForecastRateRange` | `core/forecast-rate-range.json#` | _flat |
| `ForecastVendorMetricValue` | `adcp.types.core.ForecastVendorMetricValue` | `core/forecast-vendor-metric-value.json#` | _flat |
| `ForecastableMetric` | `adcp.types.enums.ForecastableMetric` | `enums/forecastable-metric.json#` | _adapter |
| `Format` | `adcp.types.core.ProductFormatDeclaration` | `core/product-format-declaration.json#` | _adapter |
| `FormatCard` | `adcp.types.core.LegacyFormatFormatCard` | `core/format.json#/properties/format_card` | _adapter |
| `FormatCardDetailed` | `adcp.types.core.LegacyFormatFormatCardDetailed` | `core/format.json#/properties/format_card_detailed` | _adapter |
| `FormatIDParameter` | `adcp.types.enums.FormatIDParameter` | `enums/format-id-parameter.json#` | _flat |
| `FormatId` | `adcp.types.creative.FormatId` | `creative/sync-creatives-request.json#/properties/creatives/items/allOf/0` | _flat |
| `FormatIdGlob` | `adcp.types.registries.FormatIdGlob` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/0` | _flat |
| `FormatIdParameter` | `adcp.types.enums.FormatIDParameter` | `enums/format-id-parameter.json#` | _adapter |
| `FormatKindParams` | `adcp.types.formats.FormatKindParams` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/1` | _flat |
| `FormatOptionId` | `adcp.types.core.FormatOptionId` | `core/placement-definition.json#/properties/format_options/items/anyOf/0` | _flat |
| `FormatOptionRef` | `adcp.types.formats.FormatOptionRef` | `formats/canonical/coordinated_placements.json#/properties/components/items/anyOf/0` | _flat |
| `FormatOptionReference` | `adcp.types.core.FormatOptionReference` | `core/format-option-ref.json#` | _adapter |
| `FormatOptionReference1` | `adcp.types.core.PublisherCatalogFormatOptionReference` | `core/format-option-ref.json#/oneOf/0` | _flat |
| `FormatOptionReference2` | `adcp.types.core.PublisherCatalogFormatOptionReference` | `core/format-option-ref.json#/oneOf/0` | legacy_names |
| `FormatOptions` | `adcp.types.core.FormatOptionId` | `core/placement-definition.json#/properties/format_options/items/anyOf/0` | _flat |
| `FormatReferenceStructuredObject` | `adcp.types.core.FormatReferenceStructuredObject` | `core/format-id.json#` | _adapter |
| `FormatRestriction` | `adcp.types.media_buy.FormatRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/13` | _flat |
| `Formats` | `adcp.types.adagents.Formats` | `adagents.json#/oneOf/1/allOf/0/anyOf/1` | _flat |
| `FrameRateType` | `adcp.types.enums.FrameRateType` | `enums/frame-rate-type.json#` | _flat |
| `FrequencyCap` | `adcp.types.core.FrequencyCap` | `core/frequency-cap.json#` | _adapter |
| `FrequencyCapConstraints` | `adcp.types.core.FrequencyCapConstraints` | `core/frequency-cap-constraints.json#` | _flat |
| `FrequencyCapControlMode` | `adcp.types.enums.FrequencyCapControlMode` | `enums/frequency-cap-control-mode.json#` | _flat |
| `FrequencyCapDurationUnit` | `adcp.types.core.FrequencyCapDurationUnit` | `core/frequency-cap-duration-unit.json#` | _flat |
| `FrequencyCapImpressionConstraints` | `adcp.types.core.FrequencyCapImpressionConstraints` | `core/frequency-cap-impression-constraints.json#` | _flat · **PAYLOAD** |
| `FrequencyCapIntervalConstraints` | `adcp.types.core.FrequencyCapIntervalConstraints` | `core/frequency-cap-interval-constraints.json#` | _flat · **PAYLOAD** |
| `FrequencyCapMutableField` | `adcp.types.enums.FrequencyCapMutableField` | `enums/frequency-cap-mutable-field.json#` | _flat |
| `FrequencyCapRequirements` | `adcp.types.core.FrequencyCapRequirements` | `core/frequency-cap-requirements.json#` | _flat |
| `FrequencyCapScope` | `adcp.types.enums.FrequencyCapScope` | `enums/frequency-cap-scope.json#` | _adapter |
| `FrequencyCapping` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyFrequencyCapping` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/frequency_capping` | legacy_names |
| `Freshness` | `adcp.types.core.RegistryFeedResponseFreshness` | `core/registry-feed-response.json#/properties/freshness` | legacy_names |
| `FundingRestriction` | `adcp.types.media_buy.FundingRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/3` | _flat |
| `GB` | `adcp.types.core.GB` | `core/postal-country-system.json#/anyOf/1` | _flat |
| `GOPType` | `adcp.types.enums.GOPType` | `enums/gop-type.json#` | _flat |
| `GeneratedTaskStatus` | `adcp.types.enums.TaskStatus` | `enums/task-status.json#` | _adapter |
| `GenerationContext` | `adcp.types.core.CreativeVariantGenerationContext` | `core/creative-variant.json#/allOf/1/properties/generation_context` | legacy_names |
| `GenerationCredential` | `adcp.types.core.GenerationCredential` | `core/generation-credential.json#` | _flat |
| `GenreTaxonomy` | `adcp.types.enums.GenreTaxonomy` | `enums/genre-taxonomy.json#` | _flat |
| `Geo` | `adcp.types.core.Geo` | `core/forecast-point-dimensions.json#/items/oneOf/0` | _flat |
| `GeoDeliveryMetrics` | `adcp.types.core.GeoDeliveryMetrics` | `core/geo-delivery-metrics.json#` | _flat |
| `GeoForecastDimension` | `adcp.types.core.GeoForecastDimension` | `core/forecast-dimension-geo.json#` | _flat |
| `GeoMetro` | `adcp.types.core.GeoMetro` | `core/geo-metro.json#` | _adapter |
| `GeoMetros` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingGeoMetros` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/geo_metros` | legacy_names |
| `GeoTargets` | `adcp.types.core.OfferingGeoTargets` | `core/offering.json#/properties/geo_targets` | legacy_names |
| `GeographicBreakdownSupport` | `adcp.types.core.GeographicBreakdownSupport` | `core/geo-breakdown-support.json#` | _flat |
| `GeographicPlaceArea` | `adcp.types.core.GeographicPlaceArea` | `core/geo-place-area.json#` | _flat |
| `GeographicPlaceCatalogCapability` | `adcp.types.core.GeographicPlaceCatalogCapability` | `core/geo-place-catalog-capability.json#` | _flat |
| `GeographicPlaceCatalogEntry` | `adcp.types.core.GeographicPlaceCatalogEntry` | `core/geo-place-catalog-entry.json#` | _flat |
| `GeographicPlaceRequirement` | `adcp.types.core.GeographicPlaceRequirement` | `core/geo-place-requirement.json#` | _flat |
| `GeographicPlaceRequirementCatalogRequirement` | `adcp.types.core.GeographicPlaceRequirementCatalogRequirement` | `core/geo-place-requirement.json#/definitions/catalogRequirement` | _flat |
| `GeographicPlaceResolver` | `adcp.types.core.GeographicPlaceResolver` | `core/geo-place-resolver.json#` | _flat |
| `GeographicPlaceSystemSupport` | `adcp.types.core.GeographicPlaceSystemSupport` | `core/geo-place-support.json#` | _flat |
| `GeographicRegionRequirement` | `adcp.types.core.GeographicRegionRequirement` | `core/geo-region-requirement.json#` | _flat |
| `GeographicRegionSupport` | `adcp.types.core.GeographicRegionSupport` | `core/geo-region-support.json#` | _flat |
| `GeographicTargetingLevel` | `adcp.types.enums.GeographicTargetingLevel` | `enums/geo-level.json#` | _flat |
| `Geometry` | `adcp.types.core.TargetingOverlayGeoProximityItemGeometry` | `core/targeting.json#/properties/geo_proximity/items/properties/geometry` | _flat |
| `GetAccountFinancialsError` | `adcp.types.account.GetAccountFinancialsError` | `account/get-account-financials-response.json#/oneOf/1` | _flat |
| `GetAccountFinancialsErrorResponse` | `adcp.types.account.GetAccountFinancialsError` | `account/get-account-financials-response.json#/oneOf/1` | _adapter |
| `GetAccountFinancialsRequest` | `adcp.types.account.GetAccountFinancialsRequest` | `account/get-account-financials-request.json#` | _adapter |
| `GetAccountFinancialsResponse` | `adcp.types.account.GetAccountFinancialsResponse` | `account/get-account-financials-response.json#` | _adapter |
| `GetAccountFinancialsResponse1` | `adcp.types.account.GetAccountFinancialsSuccess` | `account/get-account-financials-response.json#/oneOf/0` | _adapter |
| `GetAccountFinancialsResponse2` | `adcp.types.account.GetAccountFinancialsError` | `account/get-account-financials-response.json#/oneOf/1` | _adapter |
| `GetAccountFinancialsSuccess` | `adcp.types.account.GetAccountFinancialsSuccess` | `account/get-account-financials-response.json#/oneOf/0` | _flat |
| `GetAccountFinancialsSuccessBalance` | `adcp.types.account.GetAccountFinancialsSuccessBalance` | `account/get-account-financials-response.json#/oneOf/0/properties/balance` | _flat |
| `GetAccountFinancialsSuccessBalanceLastTopUp` | `adcp.types.account.GetAccountFinancialsSuccessBalanceLastTopUp` | `account/get-account-financials-response.json#/oneOf/0/properties/balance/properties/last_top_up` | _flat |
| `GetAccountFinancialsSuccessCredit` | `adcp.types.account.GetAccountFinancialsSuccessCredit` | `account/get-account-financials-response.json#/oneOf/0/properties/credit` | _flat |
| `GetAccountFinancialsSuccessInvoicesItem` | `adcp.types.account.GetAccountFinancialsSuccessInvoicesItem` | `account/get-account-financials-response.json#/oneOf/0/properties/invoices/items` | _flat |
| `GetAccountFinancialsSuccessResponse` | `adcp.types.account.GetAccountFinancialsSuccess` | `account/get-account-financials-response.json#/oneOf/0` | _adapter |
| `GetAccountFinancialsSuccessSpend` | `adcp.types.account.GetAccountFinancialsSuccessSpend` | `account/get-account-financials-response.json#/oneOf/0/properties/spend` | _flat |
| `GetAdCPCapabilitiesRequest` | `adcp.types.protocol.GetAdCPCapabilitiesRequest` | `protocol/get-adcp-capabilities-request.json#` | _flat |
| `GetAdCPCapabilitiesResponse` | `adcp.types.protocol.GetAdCPCapabilitiesResponse` | `protocol/get-adcp-capabilities-response.json#` | _flat |
| `GetAdCPCapabilitiesResponseAccount` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccount` | `protocol/get-adcp-capabilities-response.json#/properties/account` | _flat |
| `GetAdCPCapabilitiesResponseAccountChangeFeed` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccountChangeFeed` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/change_feed` | _flat |
| `GetAdCPCapabilitiesResponseAccountIdentityUpdates` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccountIdentityUpdates` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates` | _flat |
| `GetAdCPCapabilitiesResponseAccountNotifications` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccountNotifications` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/notifications` | _flat |
| `GetAdCPCapabilitiesResponseAdcp` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcp` | `protocol/get-adcp-capabilities-response.json#/properties/adcp` | _flat |
| `GetAdCPCapabilitiesResponseAdcpCapabilityChanges` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpCapabilityChanges` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes` | _flat |
| `GetAdCPCapabilitiesResponseAdcpCapabilityChangesNotifications` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpCapabilityChangesNotifications` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes/properties/notifications` | _flat |
| `GetAdCPCapabilitiesResponseAdcpGovernanceEnforcement` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpGovernanceEnforcement` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement` | _flat |
| `GetAdCPCapabilitiesResponseAdcpGovernanceEnforcementTasksItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpGovernanceEnforcementTasksItem` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items` | _flat |
| `GetAdCPCapabilitiesResponseAdcpIdempotency` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpIdempotency` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/idempotency` | _flat |
| `GetAdCPCapabilitiesResponseAdcpPrincipal` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpPrincipal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/principal` | _flat |
| `GetAdCPCapabilitiesResponseAdcpPrincipalReportingDestinationOfferingsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpPrincipalReportingDestinationOfferingsItem` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/principal/properties/reporting_destination_offerings/items` | _flat |
| `GetAdCPCapabilitiesResponseBrand` | `adcp.types.protocol.GetAdCPCapabilitiesResponseBrand` | `protocol/get-adcp-capabilities-response.json#/properties/brand` | _flat |
| `GetAdCPCapabilitiesResponseComplianceTesting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseComplianceTesting` | `protocol/get-adcp-capabilities-response.json#/properties/compliance_testing` | _flat |
| `GetAdCPCapabilitiesResponseCreative` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreative` | `protocol/get-adcp-capabilities-response.json#/properties/creative` | _flat |
| `GetAdCPCapabilitiesResponseCreativeLocalization` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeLocalization` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/localization` | _flat |
| `GetAdCPCapabilitiesResponseCreativeMultiplicity` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeMultiplicity` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/multiplicity` | _flat |
| `GetAdCPCapabilitiesResponseCreativePreview` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativePreview` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/preview` | _flat |
| `GetAdCPCapabilitiesResponseCreativePreviewRoutesItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativePreviewRoutesItem` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/preview/properties/routes/items` | _flat |
| `GetAdCPCapabilitiesResponseCreativeRepresentationResolution` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeRepresentationResolution` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/representation_resolution` | _flat |
| `GetAdCPCapabilitiesResponseCreativeSupportedFormatsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeSupportedFormatsItem` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/supported_formats/items` | _flat |
| `GetAdCPCapabilitiesResponseGovernance` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernance` | `protocol/get-adcp-capabilities-response.json#/properties/governance` | _flat |
| `GetAdCPCapabilitiesResponseGovernanceCreativeFeaturesItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernanceCreativeFeaturesItem` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/creative_features/items` | _flat |
| `GetAdCPCapabilitiesResponseGovernancePropertyFeaturesItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernancePropertyFeaturesItem` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/property_features/items` | _flat |
| `GetAdCPCapabilitiesResponseGovernanceRuntimeAttestations` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernanceRuntimeAttestations` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/runtime_attestations` | _flat |
| `GetAdCPCapabilitiesResponseGovernanceRuntimeAttestationsSignalActivation` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernanceRuntimeAttestationsSignalActivation` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/runtime_attestations/properties/signal_activation` | _flat |
| `GetAdCPCapabilitiesResponseIdentity` | `adcp.types.protocol.GetAdCPCapabilitiesResponseIdentity` | `protocol/get-adcp-capabilities-response.json#/properties/identity` | _flat |
| `GetAdCPCapabilitiesResponseIdentityCompromiseNotification` | `adcp.types.protocol.GetAdCPCapabilitiesResponseIdentityCompromiseNotification` | `protocol/get-adcp-capabilities-response.json#/properties/identity/properties/compromise_notification` | _flat |
| `GetAdCPCapabilitiesResponseIdentityKeyOrigins` | `adcp.types.protocol.GetAdCPCapabilitiesResponseIdentityKeyOrigins` | `protocol/get-adcp-capabilities-response.json#/properties/identity/properties/key_origins` | _flat |
| `GetAdCPCapabilitiesResponseMeasurement` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurement` | `protocol/get-adcp-capabilities-response.json#/properties/measurement` | _flat |
| `GetAdCPCapabilitiesResponseMeasurementGateway` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurementGateway` | `protocol/get-adcp-capabilities-response.json#/properties/measurement_gateway` | _flat |
| `GetAdCPCapabilitiesResponseMeasurementMetricsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurementMetricsItem` | `protocol/get-adcp-capabilities-response.json#/properties/measurement/properties/metrics/items` | _flat |
| `GetAdCPCapabilitiesResponseMeasurementMetricsItemAccreditationsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurementMetricsItemAccreditationsItem` | `protocol/get-adcp-capabilities-response.json#/properties/measurement/properties/metrics/items/properties/accreditations/items` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuy` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyAcceptancePolicyDiscovery` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAcceptancePolicyDiscovery` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/acceptance_policy_discovery` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyAudienceEvidence` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAudienceEvidence` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/audience_evidence` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyAudienceTargeting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAudienceTargeting` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/audience_targeting` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyAudienceTargetingMatchingLatencyHours` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAudienceTargetingMatchingLatencyHours` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/audience_targeting/properties/matching_latency_hours` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyBudgetCapping` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyBudgetCapping` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/budget_capping` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyContentStandards` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyContentStandards` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/content_standards` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyConversionTracking` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyConversionTracking` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/conversion_tracking` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyConversionTrackingAttributionWindowsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyConversionTrackingAttributionWindowsItem` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/conversion_tracking/properties/attribution_windows/items` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecution` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecution` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionCreativeSpecs` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionCreativeSpecs` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/creative_specs` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargeting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargeting` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingAgeRestriction` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingAgeRestriction` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/age_restriction` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingDemographics` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingDemographics` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/demographics` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingGeoMetros` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingGeoMetros` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/geo_metros` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingGeoProximity` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingGeoProximity` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/geo_proximity` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingKeywordTargets` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingKeywordTargets` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/keyword_targets` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingNegativeKeywords` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingNegativeKeywords` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/negative_keywords` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyExecutionTrustedMatch` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTrustedMatch` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/trusted_match` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyFeatures` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyFeatures` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/features` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyFrequencyCapping` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyFrequencyCapping` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/frequency_capping` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyPerformanceFeedback` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyPerformanceFeedback` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/performance_feedback` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyPortfolio` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyPortfolio` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/portfolio` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyProposalRefinement` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyProposalRefinement` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/proposal_refinement` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyRelationshipNotifications` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyRelationshipNotifications` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/relationship_notifications` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyRightsAttestations` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyRightsAttestations` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/rights_attestations` | _flat |
| `GetAdCPCapabilitiesResponseMediaBuyVendorMetricOptimization` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyVendorMetricOptimization` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/vendor_metric_optimization` | _flat |
| `GetAdCPCapabilitiesResponseOauth` | `adcp.types.protocol.GetAdCPCapabilitiesResponseOauth` | `protocol/get-adcp-capabilities-response.json#/properties/oauth` | _flat |
| `GetAdCPCapabilitiesResponseRequestSigning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseRequestSigning` | `protocol/get-adcp-capabilities-response.json#/properties/request_signing` | _flat |
| `GetAdCPCapabilitiesResponseSignals` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSignals` | `protocol/get-adcp-capabilities-response.json#/properties/signals` | _flat |
| `GetAdCPCapabilitiesResponseSignalsFeatures` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSignalsFeatures` | `protocol/get-adcp-capabilities-response.json#/properties/signals/properties/features` | _flat |
| `GetAdCPCapabilitiesResponseSponsoredIntelligence` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligence` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence` | _flat |
| `GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpoint` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpoint` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence/properties/endpoint` | _flat |
| `GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointTransportsItem` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointTransportsItem` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items` | _flat |
| `GetAdCPCapabilitiesResponseWebhookSigning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWebhookSigning` | `protocol/get-adcp-capabilities-response.json#/properties/webhook_signing` | _flat |
| `GetAdCPCapabilitiesResponseWholesaleFeedVersioning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWholesaleFeedVersioning` | `protocol/get-adcp-capabilities-response.json#/properties/wholesale_feed_versioning` | _flat |
| `GetAdCPCapabilitiesResponseWholesaleFeedWebhooks` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWholesaleFeedWebhooks` | `protocol/get-adcp-capabilities-response.json#/properties/wholesale_feed_webhooks` | _flat |
| `GetAdcpCapabilitiesRequest` | `adcp.types.protocol.GetAdCPCapabilitiesRequest` | `protocol/get-adcp-capabilities-request.json#` | _adapter |
| `GetAdcpCapabilitiesResponse` | `adcp.types.protocol.GetAdCPCapabilitiesResponse` | `protocol/get-adcp-capabilities-response.json#` | _adapter |
| `GetBrandIdentityError` | `adcp.types.brand.GetBrandIdentityError` | `brand/get-brand-identity-response.json#/oneOf/1` | _flat |
| `GetBrandIdentityErrorResponse` | `adcp.types.brand.GetBrandIdentityError` | `brand/get-brand-identity-response.json#/oneOf/1` | _adapter |
| `GetBrandIdentityRequest` | `adcp.types.brand.GetBrandIdentityRequest` | `brand/get-brand-identity-request.json#` | _adapter |
| `GetBrandIdentityResponse` | `adcp.types.brand.GetBrandIdentityResponse` | `brand/get-brand-identity-response.json#` | _adapter |
| `GetBrandIdentityResponse1` | `adcp.types.brand.GetBrandIdentitySuccess` | `brand/get-brand-identity-response.json#/oneOf/0` | _adapter |
| `GetBrandIdentityResponse2` | `adcp.types.brand.GetBrandIdentityError` | `brand/get-brand-identity-response.json#/oneOf/1` | _adapter |
| `GetBrandIdentityResponseFontRoleFamily` | `adcp.types.brand.GetBrandIdentityResponseFontRoleFamily` | `brand/get-brand-identity-response.json#/oneOf/0/properties/fonts/definitions/font_role/oneOf/1` | _flat |
| `GetBrandIdentitySuccess` | `adcp.types.brand.GetBrandIdentitySuccess` | `brand/get-brand-identity-response.json#/oneOf/0` | _flat |
| `GetBrandIdentitySuccessAssetsItem` | `adcp.types.brand.GetBrandIdentitySuccessAssetsItem` | `brand/get-brand-identity-response.json#/oneOf/0/properties/assets/items` | _flat |
| `GetBrandIdentitySuccessColors` | `adcp.types.brand.GetBrandIdentitySuccessColors` | `brand/get-brand-identity-response.json#/oneOf/0/properties/colors` | _flat |
| `GetBrandIdentitySuccessFonts` | `adcp.types.brand.GetBrandIdentitySuccessFonts` | `brand/get-brand-identity-response.json#/oneOf/0/properties/fonts` | _flat |
| `GetBrandIdentitySuccessHouse` | `adcp.types.brand.GetBrandIdentitySuccessHouse` | `brand/get-brand-identity-response.json#/oneOf/0/properties/house` | _flat |
| `GetBrandIdentitySuccessLogosItem` | `adcp.types.brand.GetBrandIdentitySuccessLogosItem` | `brand/get-brand-identity-response.json#/oneOf/0/properties/logos/items` | _flat |
| `GetBrandIdentitySuccessResponse` | `adcp.types.brand.GetBrandIdentitySuccess` | `brand/get-brand-identity-response.json#/oneOf/0` | _adapter |
| `GetBrandIdentitySuccessRights` | `adcp.types.brand.GetBrandIdentitySuccessRights` | `brand/get-brand-identity-response.json#/oneOf/0/properties/rights` | _flat |
| `GetBrandIdentitySuccessTone` | `adcp.types.brand.GetBrandIdentitySuccessTone` | `brand/get-brand-identity-response.json#/oneOf/0/properties/tone` | _flat |
| `GetBrandIdentitySuccessVoiceSynthesis` | `adcp.types.brand.GetBrandIdentitySuccessVoiceSynthesis` | `brand/get-brand-identity-response.json#/oneOf/0/properties/voice_synthesis` | _flat |
| `GetCollectionListRequest` | `adcp.types.collection.GetCollectionListRequest` | `collection/get-collection-list-request.json#` | _adapter |
| `GetCollectionListRequestPagination` | `adcp.types.common.GetCollectionListRequestPagination` | `collection/get-collection-list-request.json#/properties/pagination` | _flat |
| `GetCollectionListResponse` | `adcp.types.collection.GetCollectionListResponse` | `collection/get-collection-list-response.json#` | _adapter |
| `GetCollectionListResponseCollectionsItem` | `adcp.types.collection.GetCollectionListResponseCollectionsItem` | `collection/get-collection-list-response.json#/properties/collections/items` | _flat |
| `GetContentStandardsErrorResponse` | `adcp.types.content_standards.GetContentStandardsResponseErrors` | `content-standards/get-content-standards-response.json#/oneOf/1` | _adapter |
| `GetContentStandardsRequest` | `adcp.types.content_standards.GetContentStandardsRequest` | `content-standards/get-content-standards-request.json#` | _adapter |
| `GetContentStandardsResponse` | `adcp.types.content_standards.GetContentStandardsResponse` | `content-standards/get-content-standards-response.json#` | _adapter |
| `GetContentStandardsResponse1` | `adcp.types.content_standards.GetContentStandardsResponseErrors` | `content-standards/get-content-standards-response.json#/oneOf/1` | _adapter |
| `GetContentStandardsResponse2` | `adcp.types.content_standards.GetContentStandardsResponseErrors` | `content-standards/get-content-standards-response.json#/oneOf/1` | _adapter |
| `GetContentStandardsResponseErrors` | `adcp.types.content_standards.GetContentStandardsResponseErrors` | `content-standards/get-content-standards-response.json#/oneOf/1` | _flat |
| `GetContentStandardsSuccessResponse` | `adcp.types.content_standards.GetContentStandardsResponseErrors` | `content-standards/get-content-standards-response.json#/oneOf/1` | _adapter |
| `GetCreativeDeliveryByBuyerRefRequest` | `adcp.types.creative.GetCreativeDeliveryRequest` | `creative/get-creative-delivery-request.json#` | _adapter |
| `GetCreativeDeliveryByCreativeRequest` | `adcp.types.creative.GetCreativeDeliveryRequest` | `creative/get-creative-delivery-request.json#` | _adapter |
| `GetCreativeDeliveryByMediaBuyRequest` | `adcp.types.creative.GetCreativeDeliveryRequest` | `creative/get-creative-delivery-request.json#` | _adapter |
| `GetCreativeDeliveryRequest` | `adcp.types.creative.GetCreativeDeliveryRequest` | `creative/get-creative-delivery-request.json#` | _adapter |
| `GetCreativeDeliveryResponse` | `adcp.types.creative.GetCreativeDeliveryResponse` | `creative/get-creative-delivery-response.json#` | _adapter |
| `GetCreativeDeliveryResponseCreativesItem` | `adcp.types.creative.GetCreativeDeliveryResponseCreativesItem` | `creative/get-creative-delivery-response.json#/properties/creatives/items` | _flat |
| `GetCreativeDeliveryResponsePagination` | `adcp.types.creative.GetCreativeDeliveryResponsePagination` | `creative/get-creative-delivery-response.json#/properties/pagination` | _flat |
| `GetCreativeDeliveryResponseReportingPeriod` | `adcp.types.creative.GetCreativeDeliveryResponseReportingPeriod` | `creative/get-creative-delivery-response.json#/properties/reporting_period` | _flat |
| `GetCreativeFeaturesAsyncSubmitted` | `adcp.types.core.GetCreativeFeaturesAsyncSubmitted` | `core/async-response-data.json#/anyOf/33` | _flat |
| `GetCreativeFeaturesCompletion` | `adcp.types.compliance.GetCreativeFeaturesCompletion` | `compliance/task-completion-data.json#/anyOf/3` | _flat |
| `GetCreativeFeaturesComplianceCompletion` | `adcp.types.compliance.GetCreativeFeaturesComplianceCompletion` | `compliance/get-creative-features-completion.json#` | _flat |
| `GetCreativeFeaturesError` | `adcp.types.creative.GetCreativeFeaturesError` | `creative/get-creative-features-response.json#/oneOf/1` | _flat |
| `GetCreativeFeaturesErrorResponse` | `adcp.types.creative.GetCreativeFeaturesError` | `creative/get-creative-features-response.json#/oneOf/1` | _adapter |
| `GetCreativeFeaturesRequest` | `adcp.types.creative.GetCreativeFeaturesRequest` | `creative/get-creative-features-request.json#` | _adapter |
| `GetCreativeFeaturesResponse` | `adcp.types.creative.GetCreativeFeaturesResponse` | `creative/get-creative-features-response.json#` | _adapter |
| `GetCreativeFeaturesResponse1` | `adcp.types.creative.GetCreativeFeaturesResponseSubmitted` | `creative/get-creative-features-response.json#/oneOf/2` | _adapter |
| `GetCreativeFeaturesResponse2` | `adcp.types.creative.GetCreativeFeaturesError` | `creative/get-creative-features-response.json#/oneOf/1` | _adapter |
| `GetCreativeFeaturesResponse3` | `adcp.types.creative.GetCreativeFeaturesResponseSubmitted` | `creative/get-creative-features-response.json#/oneOf/2` | _flat |
| `GetCreativeFeaturesResponseCompleted` | `adcp.types.core.GetCreativeFeaturesResponseCompleted` | `core/async-response-data.json#/anyOf/32` | _flat |
| `GetCreativeFeaturesResponseError` | `adcp.types.core.GetCreativeFeaturesResponseError` | `core/async-response-data.json#/anyOf/32` | _flat |
| `GetCreativeFeaturesResponseStatusTaskId` | `adcp.types.core.GetCreativeFeaturesResponseStatusTaskId` | `core/async-response-data.json#/anyOf/32` | _flat |
| `GetCreativeFeaturesResponseSubmitted` | `adcp.types.creative.GetCreativeFeaturesResponseSubmitted` | `creative/get-creative-features-response.json#/oneOf/2` | _flat |
| `GetCreativeFeaturesSubmitted` | `adcp.types.creative.GetCreativeFeaturesSubmitted` | `creative/get-creative-features-async-response-submitted.json#` | _flat |
| `GetCreativeFeaturesSuccess` | `adcp.types.creative.GetCreativeFeaturesSuccess` | `creative/get-creative-features-terminal-success.json#` | _flat |
| `GetCreativeFeaturesSuccessResponse` | `adcp.types.creative.GetCreativeFeaturesResponseSubmitted` | `creative/get-creative-features-response.json#/oneOf/2` | _adapter |
| `GetGeographicPlaceResolutionRequest` | `adcp.types.core.GetGeographicPlaceResolutionRequest` | `core/get-geo-place-resolution-request.json#` | _flat |
| `GetGeographicPlaceResolutionResponse` | `adcp.types.core.GetGeographicPlaceResolutionResponse` | `core/get-geo-place-resolution-response.json#` | _flat |
| `GetMediaBuyArtifactsErrorResponse` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseErrors` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/1` | _adapter |
| `GetMediaBuyArtifactsRequest` | `adcp.types.content_standards.GetMediaBuyArtifactsRequest` | `content-standards/get-media-buy-artifacts-request.json#` | _adapter |
| `GetMediaBuyArtifactsRequestTimeRange` | `adcp.types.content_standards.GetMediaBuyArtifactsRequestTimeRange` | `content-standards/get-media-buy-artifacts-request.json#/properties/time_range` | _flat |
| `GetMediaBuyArtifactsResponse` | `adcp.types.content_standards.GetMediaBuyArtifactsResponse` | `content-standards/get-media-buy-artifacts-response.json#` | _adapter |
| `GetMediaBuyArtifactsResponse1` | `adcp.types.content_standards.ArtifactsMediaBuyId` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0` | _adapter |
| `GetMediaBuyArtifactsResponse2` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseErrors` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/1` | _adapter |
| `GetMediaBuyArtifactsResponseArtifactsMediaBuyIdArtifactsItem` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyIdArtifactsItem` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0/properties/artifacts/items` | _flat |
| `GetMediaBuyArtifactsResponseArtifactsMediaBuyIdArtifactsItemBrandContext` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyIdArtifactsItemBrandContext` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0/properties/artifacts/items/properties/brand_context` | _flat |
| `GetMediaBuyArtifactsResponseArtifactsMediaBuyIdCollectionInfo` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseArtifactsMediaBuyIdCollectionInfo` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0/properties/collection_info` | _flat |
| `GetMediaBuyArtifactsResponseErrors` | `adcp.types.content_standards.GetMediaBuyArtifactsResponseErrors` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/1` | _flat |
| `GetMediaBuyArtifactsSuccessResponse` | `adcp.types.content_standards.ArtifactsMediaBuyId` | `content-standards/get-media-buy-artifacts-response.json#/oneOf/0` | _adapter |
| `GetMediaBuyDeliveryRequest` | `adcp.types.media_buy.GetMediaBuyDeliveryRequest` | `media-buy/get-media-buy-delivery-request.json#` | _adapter |
| `GetMediaBuyDeliveryRequestReportingDimensions` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensions` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsAudience` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsAudience` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/audience` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsDemographic` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsDemographic` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/demographic` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsDevicePlatform` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsDevicePlatform` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/device_platform` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsDeviceType` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsDeviceType` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/device_type` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsGeo` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsGeo` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/geo` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsPlacement` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsPlacement` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/placement` | _flat |
| `GetMediaBuyDeliveryRequestReportingDimensionsSpot` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsSpot` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/spot` | _flat |
| `GetMediaBuyDeliveryResponse` | `adcp.types.media_buy.GetMediaBuyDeliveryResponse` | `media-buy/get-media-buy-delivery-response.json#` | _adapter |
| `GetMediaBuyDeliveryResponseAggregatedTotals` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseAggregatedTotals` | `media-buy/get-media-buy-delivery-response.json#/properties/aggregated_totals` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByAudienceItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByAudienceItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_audience/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDemographicItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDemographicItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_demographic/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDevicePlatformItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDevicePlatformItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_device_platform/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDeviceTypeItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByDeviceTypeItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_device_type/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByFormatItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemByFormatItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_format/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemBySpotItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemBySpotItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/by_spot/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemDailyBreakdownItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemByPackageItemDailyBreakdownItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/by_package/items/allOf/1/properties/daily_breakdown/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemDailyBreakdownItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemDailyBreakdownItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/daily_breakdown/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemTotals` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemTotals` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/totals` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/windows/items` | _flat |
| `GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItemByPackageItem` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItemByPackageItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/windows/items/properties/by_package/items` | _flat |
| `GetMediaBuyDeliveryResponseReportingRevisionBinding` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseReportingRevisionBinding` | `media-buy/get-media-buy-delivery-response.json#/properties/reporting_revision_binding` | _flat |
| `GetMediaBuysMediaBuy` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items` | _adapter |
| `GetMediaBuysRequest` | `adcp.types.media_buy.GetMediaBuysRequest` | `media-buy/get-media-buys-request.json#` | _adapter |
| `GetMediaBuysResponse` | `adcp.types.media_buy.GetMediaBuysResponse` | `media-buy/get-media-buys-response.json#` | _adapter |
| `GetMediaBuysResponseMediaBuysItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemAcceptedProposal` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemAcceptedProposal` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/accepted_proposal` | _flat |
| `GetMediaBuysResponseMediaBuysItemHistoryItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemHistoryItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/history/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemIndicatorsItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemIndicatorsItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/allOf/2/properties/indicators/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemPackagesItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemPackagesItemCreativeApprovalsItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItemCreativeApprovalsItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items/properties/creative_approvals/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemPackagesItemIndicatorsItem` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItemIndicatorsItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items/allOf/1/properties/indicators/items` | _flat |
| `GetMediaBuysResponseMediaBuysItemPackagesItemSnapshot` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItemSnapshot` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items/properties/snapshot` | _flat |
| `GetPlanAuditLogsRequest` | `adcp.types.governance.GetPlanAuditLogsRequest` | `governance/get-plan-audit-logs-request.json#` | _adapter |
| `GetPlanAuditLogsResponse` | `adcp.types.governance.GetPlanAuditLogsResponse` | `governance/get-plan-audit-logs-response.json#` | _adapter |
| `GetPlanAuditLogsResponsePlansItem` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items` | _flat |
| `GetPlanAuditLogsResponsePlansItemBudget` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemBudget` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/budget` | _flat |
| `GetPlanAuditLogsResponsePlansItemChannelAllocationValue` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemChannelAllocationValue` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/channel_allocation/additionalProperties` | _flat |
| `GetPlanAuditLogsResponsePlansItemEntriesItem` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items` | _flat |
| `GetPlanAuditLogsResponsePlansItemEntriesItemAmount` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItemAmount` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items/properties/amount` | _flat |
| `GetPlanAuditLogsResponsePlansItemEntriesItemDelivery` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItemDelivery` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items/properties/delivery` | _flat |
| `GetPlanAuditLogsResponsePlansItemEntriesItemEvidence` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItemEvidence` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items/properties/evidence` | _flat |
| `GetPlanAuditLogsResponsePlansItemEntriesItemRuntimeAttestationsItem` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItemRuntimeAttestationsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items/properties/runtime_attestations/items` | _flat |
| `GetPlanAuditLogsResponsePlansItemGovernedActionsItem` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemGovernedActionsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/governed_actions/items` | _flat |
| `GetPlanAuditLogsResponsePlansItemSummary` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummary` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary` | _flat |
| `GetPlanAuditLogsResponsePlansItemSummaryDriftMetrics` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetrics` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics` | _flat |
| `GetPlanAuditLogsResponsePlansItemSummaryDriftMetricsThresholds` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetricsThresholds` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics/properties/thresholds` | _flat |
| `GetPlanAuditLogsResponsePlansItemSummaryEscalationsItem` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryEscalationsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/escalations/items` | _flat |
| `GetPlanAuditLogsResponsePlansItemSummaryStatuses` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryStatuses` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/statuses` | _flat |
| `GetPrincipalRequest` | `adcp.types.protocol.GetPrincipalRequest` | `protocol/get-principal-request.json#` | _adapter |
| `GetPrincipalResponse` | `adcp.types.protocol.GetPrincipalResponse` | `protocol/get-principal-response.json#` | _adapter |
| `GetPrincipalResponseResult` | `adcp.types.protocol.GetPrincipalResponseResult` | `protocol/get-principal-response.json#/properties/result` | _flat |
| `GetProductsAsyncInputRequired` | `adcp.types.core.GetProductsAsyncInputRequired` | `core/async-response-data.json#/anyOf/3` | _flat |
| `GetProductsAsyncSubmitted` | `adcp.types.core.GetProductsAsyncSubmitted` | `core/async-response-data.json#/anyOf/4` | _flat |
| `GetProductsAsyncWorking` | `adcp.types.core.GetProductsAsyncWorking` | `core/async-response-data.json#/anyOf/2` | _flat |
| `GetProductsBriefRequest` | `adcp.types.media_buy.GetProductsRequest` | `media-buy/get-products-request.json#` | _adapter |
| `GetProductsFailed` | `adcp.types.media_buy.GetProductsFailed` | `media-buy/get-products-response.json#/oneOf/2` | _flat |
| `GetProductsInFlight` | `adcp.types.media_buy.GetProductsInFlight` | `media-buy/get-products-response.json#/oneOf/5` | _flat |
| `GetProductsInputRequired` | `adcp.types.media_buy.GetProductsInputRequired` | `media-buy/get-products-async-response-input-required.json#` | _adapter |
| `GetProductsInputRequiredResponse` | `adcp.types.media_buy.GetProductsInputRequired` | `media-buy/get-products-async-response-input-required.json#` | _adapter |
| `GetProductsRefineRequest` | `adcp.types.media_buy.GetProductsRequest` | `media-buy/get-products-request.json#` | _adapter |
| `GetProductsRejected` | `adcp.types.media_buy.GetProductsRejected` | `media-buy/get-products-rejected.json#` | _flat |
| `GetProductsRejectedResponse` | `adcp.types.media_buy.GetProductsRejectedResponse` | `media-buy/get-products-response.json#/oneOf/1` | _flat |
| `GetProductsRequest` | `adcp.types.media_buy.GetProductsRequest` | `media-buy/get-products-request.json#` | _adapter |
| `GetProductsRequestRefineItem` | `adcp.types.media_buy.GetProductsRequestRefineItem` | `media-buy/get-products-request.json#/properties/refine/items` | _flat |
| `GetProductsResponse` | `adcp.types.media_buy.GetProductsResponse` | `media-buy/get-products-response.json#` | _adapter |
| `GetProductsResponseCompleted` | `adcp.types.core.GetProductsResponseCompleted` | `core/async-response-data.json#/anyOf/0` | _flat |
| `GetProductsResponseExtensionsValue` | `adcp.types.media_buy.GetProductsResponseExtensionsValue` | `media-buy/get-products-response.json#/properties/extensions/patternProperties/^https?:~1~1[^@]+@sha256:[a-f0-9]{64}$` | _flat |
| `GetProductsResponseFailed` | `adcp.types.core.GetProductsResponseFailed` | `core/async-response-data.json#/anyOf/0` | _flat |
| `GetProductsResponseFilterDiagnostics` | `adcp.types.media_buy.GetProductsResponseFilterDiagnostics` | `media-buy/get-products-response.json#/properties/filter_diagnostics` | _flat |
| `GetProductsResponseFilterDiagnosticsExcludedByValue` | `adcp.types.media_buy.GetProductsResponseFilterDiagnosticsExcludedByValue` | `media-buy/get-products-response.json#/properties/filter_diagnostics/properties/excluded_by/additionalProperties` | _flat |
| `GetProductsResponseIncompleteItem` | `adcp.types.media_buy.GetProductsResponseIncompleteItem` | `media-buy/get-products-response.json#/properties/incomplete/items` | _flat |
| `GetProductsResponseRefinementAppliedItem` | `adcp.types.media_buy.GetProductsResponseRefinementAppliedItem` | `media-buy/get-products-response.json#/properties/refinement_applied/items` | _flat |
| `GetProductsResponseRejected` | `adcp.types.core.GetProductsResponseRejected` | `core/async-response-data.json#/anyOf/0` | _flat |
| `GetProductsSubmitted` | `adcp.types.media_buy.GetProductsSubmitted` | `media-buy/get-products-async-response-submitted.json#` | _adapter |
| `GetProductsSubmittedResponse` | `adcp.types.media_buy.GetProductsSubmitted` | `media-buy/get-products-async-response-submitted.json#` | _adapter |
| `GetProductsSuccess` | `adcp.types.media_buy.GetProductsSuccess` | `media-buy/get-products-response.json#/oneOf/3` | _flat |
| `GetProductsSuccessResponse` | `adcp.types.media_buy.GetProductsResponse` | `media-buy/get-products-response.json#` | _adapter |
| `GetProductsUnchanged` | `adcp.types.media_buy.GetProductsUnchanged` | `media-buy/get-products-response.json#/oneOf/0` | _flat |
| `GetProductsWholesaleRequest` | `adcp.types.media_buy.GetProductsRequest` | `media-buy/get-products-request.json#` | _adapter |
| `GetProductsWorking` | `adcp.types.media_buy.GetProductsWorking` | `media-buy/get-products-async-response-working.json#` | _adapter |
| `GetProductsWorkingResponse` | `adcp.types.media_buy.GetProductsWorking` | `media-buy/get-products-async-response-working.json#` | _adapter |
| `GetPropertyListRequest` | `adcp.types.property.GetPropertyListRequest` | `property/get-property-list-request.json#` | _adapter |
| `GetPropertyListResponse` | `adcp.types.property.GetPropertyListResponse` | `property/get-property-list-response.json#` | _adapter |
| `GetReportingStatusRequest` | `adcp.types.media_buy.GetReportingStatusRequest` | `media-buy/get-reporting-status-request.json#` | _adapter |
| `GetReportingStatusResponse` | `adcp.types.media_buy.GetReportingStatusResponse` | `media-buy/get-reporting-status-response.json#` | _adapter |
| `GetRightsError` | `adcp.types.brand.GetRightsError` | `brand/get-rights-response.json#/oneOf/1` | _flat |
| `GetRightsErrorResponse` | `adcp.types.brand.GetRightsError` | `brand/get-rights-response.json#/oneOf/1` | _adapter |
| `GetRightsRequest` | `adcp.types.brand.GetRightsRequest` | `brand/get-rights-request.json#` | _adapter |
| `GetRightsResponse` | `adcp.types.brand.GetRightsResponse` | `brand/get-rights-response.json#` | _adapter |
| `GetRightsResponse1` | `adcp.types.brand.GetRightsSuccess` | `brand/get-rights-response.json#/oneOf/0` | _adapter |
| `GetRightsResponse2` | `adcp.types.brand.GetRightsError` | `brand/get-rights-response.json#/oneOf/1` | _adapter |
| `GetRightsSuccess` | `adcp.types.brand.GetRightsSuccess` | `brand/get-rights-response.json#/oneOf/0` | _flat |
| `GetRightsSuccessExcludedItem` | `adcp.types.brand.GetRightsSuccessExcludedItem` | `brand/get-rights-response.json#/oneOf/0/properties/excluded/items` | _flat |
| `GetRightsSuccessResponse` | `adcp.types.brand.GetRightsSuccess` | `brand/get-rights-response.json#/oneOf/0` | _adapter |
| `GetRightsSuccessRightsItem` | `adcp.types.brand.GetRightsSuccessRightsItem` | `brand/get-rights-response.json#/oneOf/0/properties/rights/items` | _flat |
| `GetRightsSuccessRightsItemExclusivityStatus` | `adcp.types.brand.GetRightsSuccessRightsItemExclusivityStatus` | `brand/get-rights-response.json#/oneOf/0/properties/rights/items/properties/exclusivity_status` | _flat |
| `GetRightsSuccessRightsItemPreviewAssetsItem` | `adcp.types.brand.GetRightsSuccessRightsItemPreviewAssetsItem` | `brand/get-rights-response.json#/oneOf/0/properties/rights/items/properties/preview_assets/items` | _flat |
| `GetSignalsAsyncSubmitted` | `adcp.types.core.GetSignalsAsyncSubmitted` | `core/async-response-data.json#/anyOf/17` | _flat |
| `GetSignalsAsyncWorking` | `adcp.types.core.GetSignalsAsyncWorking` | `core/async-response-data.json#/anyOf/16` | _flat |
| `GetSignalsCompletion` | `adcp.types.compliance.GetSignalsCompletion` | `compliance/task-completion-data.json#/anyOf/1` | _flat |
| `GetSignalsDiscoveryRequest` | `adcp.types.signals.GetSignalsRequest` | `signals/get-signals-request.json#` | _adapter |
| `GetSignalsLookupRequest` | `adcp.types.signals.GetSignalsRequest` | `signals/get-signals-request.json#` | _adapter |
| `GetSignalsRequest` | `adcp.types.signals.GetSignalsRequest` | `signals/get-signals-request.json#` | _adapter |
| `GetSignalsResponse` | `adcp.types.signals.GetSignalsResponse` | `signals/get-signals-response.json#` | _adapter |
| `GetSignalsResponseIncompleteItem` | `adcp.types.signals.GetSignalsResponseIncompleteItem` | `signals/get-signals-response.json#/properties/incomplete/items` | _flat |
| `GetSignalsResponseSignalsItem` | `adcp.types.signals.GetSignalsResponseSignalsItem` | `signals/get-signals-response.json#/properties/signals/items` | _flat |
| `GetSignalsSignal` | `adcp.types.signals.GetSignalsResponseSignalsItem` | `signals/get-signals-response.json#/properties/signals/items` | _adapter |
| `GetSignalsSubmitted` | `adcp.types.signals.GetSignalsSubmitted` | `signals/get-signals-async-response-submitted.json#` | _adapter |
| `GetSignalsSubmittedResponse` | `adcp.types.signals.GetSignalsSubmitted` | `signals/get-signals-async-response-submitted.json#` | _adapter |
| `GetSignalsSuccessResponse` | `adcp.types.signals.GetSignalsResponse` | `signals/get-signals-response.json#` | _adapter |
| `GetSignalsWorking` | `adcp.types.signals.GetSignalsWorking` | `signals/get-signals-async-response-working.json#` | _adapter |
| `GetSignalsWorkingResponse` | `adcp.types.signals.GetSignalsWorking` | `signals/get-signals-async-response-working.json#` | _adapter |
| `GetTaskStatusRequest` | `adcp.types.protocol.GetTaskStatusRequest` | `protocol/get-task-status-request.json#` | _adapter |
| `GetTaskStatusResponse` | `adcp.types.protocol.GetTaskStatusResponse` | `protocol/get-task-status-response.json#` | _adapter |
| `Goal` | `adcp.types.media_buy.OutcomeTargetGoal` | `media-buy/outcome-target.json#/properties/goal` | legacy_names |
| `Goal1` | `adcp.types.media_buy.GoalEvent` | `media-buy/outcome-target.json#/properties/goal/oneOf/1` | _flat |
| `GoalEvent` | `adcp.types.media_buy.GoalEvent` | `media-buy/outcome-target.json#/properties/goal/oneOf/1` | _flat |
| `GoldenVectors` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectors` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors` | legacy_names |
| `GopType` | `adcp.types.enums.GOPType` | `enums/gop-type.json#` | _flat |
| `Governance` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernance` | `protocol/get-adcp-capabilities-response.json#/properties/governance` | legacy_names |
| `GovernanceAgent` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItem` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items` | _adapter |
| `GovernanceAgentNotAcceptedDetails` | `adcp.types.error_details.GovernanceAgentNotAcceptedDetails` | `error-details/governance-agent-not-accepted.json#` | _adapter |
| `GovernanceAgentNotAcceptedDetails1` | `adcp.types.error_details.Disclosed` | `error-details/governance-agent-not-accepted.json#/oneOf/0` | _flat |
| `GovernanceAgentNotAcceptedDetails2` | `adcp.types.error_details.Opaque` | `error-details/governance-agent-not-accepted.json#/oneOf/1` | _flat |
| `GovernanceAuthentication` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItemAuthentication` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items/properties/authentication` | _adapter |
| `GovernanceDecision` | `adcp.types.enums.GovernanceDecision` | `enums/governance-decision.json#` | _flat |
| `GovernanceDomain` | `adcp.types.enums.GovernanceDomain` | `enums/governance-domain.json#` | _flat |
| `GovernanceEnforcement` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpGovernanceEnforcement` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement` | legacy_names |
| `GovernanceMode` | `adcp.types.enums.GovernanceMode` | `enums/governance-mode.json#` | _flat |
| `GovernancePhase` | `adcp.types.enums.GovernancePhase` | `enums/governance-phase.json#` | _flat |
| `GovernedAction` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemGovernedActionsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/governed_actions/items` | _flat |
| `GroupAudioAsset` | `adcp.types.core.GroupAudioAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/2` | _flat |
| `GroupBriefAsset` | `adcp.types.core.GroupBriefAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/13` | _flat |
| `GroupCardAsset` | `adcp.types.core.GroupCardAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/17` | _flat |
| `GroupCatalogAsset` | `adcp.types.core.GroupCatalogAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/14` | _flat |
| `GroupCssAsset` | `adcp.types.core.GroupCssAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/6` | _flat |
| `GroupDaastAsset` | `adcp.types.core.GroupDaastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/10` | _flat |
| `GroupDaastTrackerAsset` | `adcp.types.core.GroupDaastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/20` | _flat |
| `GroupDisplayTagAsset` | `adcp.types.core.GroupDisplayTagAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/15` | _flat |
| `GroupHtmlAsset` | `adcp.types.core.GroupHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/5` | _flat |
| `GroupImageAsset` | `adcp.types.core.GroupImageAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/0` | _flat |
| `GroupJavaScriptAsset` | `adcp.types.core.GroupJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/7` | _flat |
| `GroupMarkdownAsset` | `adcp.types.core.GroupMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/4` | _flat |
| `GroupPixelTrackerAsset` | `adcp.types.core.GroupPixelTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/18` | _flat |
| `GroupPublishedPostAsset` | `adcp.types.core.GroupPublishedPostAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/16` | _flat |
| `GroupTextAsset` | `adcp.types.core.GroupTextAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/3` | _flat |
| `GroupUrlAsset` | `adcp.types.core.GroupUrlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/11` | _flat |
| `GroupVastAsset` | `adcp.types.core.GroupVastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/9` | _flat |
| `GroupVastTrackerAsset` | `adcp.types.core.GroupVastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/19` | _flat |
| `GroupVideoAsset` | `adcp.types.core.GroupVideoAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/1` | _flat |
| `GroupWebhookAsset` | `adcp.types.core.GroupWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/12` | _flat |
| `GroupZipAsset` | `adcp.types.core.GroupZipAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/8` | _flat |
| `HTML` | `adcp.types.core.HTML` | `core/requirements/asset-requirements.json#/anyOf/5` | _flat |
| `HTML5FormatDeclaration` | `adcp.types.core.HTML5FormatDeclaration` | `core/product-format-declaration.json#/oneOf/1` | _flat |
| `HTMLAsset` | `adcp.types.core.HTMLAsset` | `core/assets/html-asset.json#` | _flat |
| `HTMLAssetAccessibility` | `adcp.types.core.HTMLAssetAccessibility` | `core/assets/html-asset.json#/properties/accessibility` | _flat |
| `HTMLAssetRequirements` | `adcp.types.core.HTMLAssetRequirements` | `core/requirements/html-asset-requirements.json#` | _flat |
| `HTTPMethod` | `adcp.types.common.HTTPMethod` | `enums/http-method.json#` | _flat |
| `Handoff` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoff` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff` | legacy_names |
| `HistoryEntryType` | `adcp.types.common.HistoryEntryType` | `enums/history-entry-type.json#` | _flat |
| `HistoryItem` | `adcp.types.common.TasksGetResponseHistoryItem` | `core/tasks-get-response.json#/properties/history/items` | _flat |
| `HostReceipt` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceipt` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt` | legacy_names |
| `HostedAudioFormatDeclaration` | `adcp.types.core.HostedAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/6` | _flat |
| `HostedVideoFormatDeclaration` | `adcp.types.core.HostedVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/4` | _flat |
| `HotelItem` | `adcp.types.core.HotelItem` | `core/hotel-item.json#` | _flat |
| `HotelItemAddress` | `adcp.types.core.HotelItemAddress` | `core/hotel-item.json#/properties/address` | _flat |
| `House` | `adcp.types.brand.GetBrandIdentitySuccessHouse` | `brand/get-brand-identity-response.json#/oneOf/0/properties/house` | _flat |
| `HousePortfolio` | `adcp.types.brand.HousePortfolio` | `brand.json#/oneOf/3` | _flat |
| `HouseRedirect` | `adcp.types.brand.HouseRedirect` | `brand.json#/oneOf/1` | _flat |
| `Html` | `adcp.types.creative.Html` | `creative/preview-render.json#/oneOf/1` | _flat |
| `HtmlAsset` | `adcp.types.core.HTMLAsset` | `core/assets/html-asset.json#` | _adapter |
| `HtmlAssetRequirements` | `adcp.types.core.HTMLAssetRequirements` | `core/requirements/html-asset-requirements.json#` | _flat |
| `HtmlContent` | `adcp.types.core.HTMLAsset` | `core/assets/html-asset.json#` | _adapter |
| `HtmlFormatAsset` | `adcp.types.core.IndividualHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/5` | _adapter |
| `HtmlFormatGroupAsset` | `adcp.types.core.GroupHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/5` | _adapter |
| `HtmlPreviewRender` | `adcp.types.creative.Html` | `creative/preview-render.json#/oneOf/1` | _adapter |
| `HttpMethod` | `adcp.types.common.HTTPMethod` | `enums/http-method.json#` | _adapter |
| `INPin` | `adcp.types.core.INPin` | `core/postal-country-system.json#/anyOf/7` | _flat |
| `IconSize` | `adcp.types.formats.CanonicalFormatNativeInFeedIconSize` | `formats/canonical/native_in_feed.json#/properties/icon_size` | legacy_names |
| `Idempotency` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpIdempotency` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/idempotency` | legacy_names |
| `IdempotencySupported` | `adcp.types.protocol.IdempotencySupported` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/idempotency/oneOf/0` | _flat |
| `IdempotencyUnsupported` | `adcp.types.protocol.IdempotencyUnsupported` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/idempotency/oneOf/1` | _flat |
| `Identifier` | `adcp.types.core.Identifier` | `core/identifier.json#` | _adapter |
| `IdentifierMatchProof` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItemIdentifierMatchProofsItem` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items/properties/identifier_match_proofs/items` | _flat |
| `Identifiers` | `adcp.types.content_standards.ArtifactIdentifiers` | `content-standards/artifact.json#/properties/identifiers` | legacy_names |
| `Identity` | `adcp.types.trusted_match.IdentityMatchRequestIdentitiesItem` | `trusted-match/identity-match-request.json#/properties/identities/items` | _flat |
| `IdentityMatch` | `adcp.types.trusted_match.IdentityMatch` | `trusted-match/provider-registration.json#/anyOf/1` | _flat |
| `IdentityMatchRequest` | `adcp.types.trusted_match.IdentityMatchRequest` | `trusted-match/identity-match-request.json#` | _adapter |
| `IdentityMatchRequestConsent` | `adcp.types.trusted_match.IdentityMatchRequestConsent` | `trusted-match/identity-match-request.json#/properties/consent` | _flat |
| `IdentityMatchRequestIdentitiesItem` | `adcp.types.trusted_match.IdentityMatchRequestIdentitiesItem` | `trusted-match/identity-match-request.json#/properties/identities/items` | _flat |
| `IdentityMatchRequestIdentitiesItemAttestation` | `adcp.types.trusted_match.IdentityMatchRequestIdentitiesItemAttestation` | `trusted-match/identity-match-request.json#/properties/identities/items/properties/attestation` | _flat |
| `IdentityMatchRequestSealedCredentialsItem` | `adcp.types.trusted_match.IdentityMatchRequestSealedCredentialsItem` | `trusted-match/identity-match-request.json#/properties/sealed_credentials/items` | _flat |
| `IdentityMatchResponse` | `adcp.types.trusted_match.IdentityMatchResponseRouterPublisher` | `trusted-match/identity-match-response.json#` | _adapter |
| `IdentityMatchResponseProviderRouter` | `adcp.types.trusted_match.IdentityMatchResponseProviderRouter` | `trusted-match/provider-identity-match-response.json#` | _flat |
| `IdentityMatchResponseRouterPublisher` | `adcp.types.trusted_match.IdentityMatchResponseRouterPublisher` | `trusted-match/identity-match-response.json#` | _adapter |
| `IdentityMatchResponseRouterPublisherTmpxProvidersValue` | `adcp.types.trusted_match.IdentityMatchResponseRouterPublisherTmpxProvidersValue` | `trusted-match/identity-match-response.json#/properties/tmpx_providers/additionalProperties` | _flat |
| `IdentityRef` | `adcp.types.core.PublishedPostAssetIdentityRef` | `core/assets/published-post-asset.json#/properties/identity_ref` | legacy_names |
| `IdentityUpdates` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAccountIdentityUpdates` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/identity_updates` | legacy_names |
| `ImageAsset` | `adcp.types.core.ImageAsset` | `core/assets/image-asset.json#` | _adapter |
| `ImageAssetRequirements` | `adcp.types.core.ImageAssetRequirements` | `core/requirements/image-asset-requirements.json#` | _flat |
| `ImageCarouselFormatDeclaration` | `adcp.types.core.ImageCarouselFormatDeclaration` | `core/product-format-declaration.json#/oneOf/3` | _flat |
| `ImageContent` | `adcp.types.core.ImageAsset` | `core/assets/image-asset.json#` | _adapter |
| `ImageDecoration` | `adcp.types.core.PlacementPresentationDocumentImageDecoration` | `core/placement-presentation.json#/definitions/image_decoration` | legacy_names |
| `ImageFormatAsset` | `adcp.types.core.IndividualImageAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/0` | _adapter |
| `ImageFormatDeclaration` | `adcp.types.core.ImageFormatDeclaration` | `core/product-format-declaration.json#/oneOf/0` | _flat |
| `ImageFormatGroupAsset` | `adcp.types.core.GroupImageAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/0` | _adapter |
| `ImageRef` | `adcp.types.core.PlacementPresentationDocumentImageDecorationImageRef` | `core/placement-presentation.json#/definitions/image_decoration/properties/image_ref` | legacy_names |
| `Impact` | `adcp.types.core.AccountIdentityChangePreviewImpact` | `core/account-identity-change-preview.json#/definitions/impact` | legacy_names |
| `Impairment` | `adcp.types.core.Impairment` | `core/impairment.json#` | _flat |
| `ImpairmentOfflineState` | `adcp.types.enums.ImpairmentOfflineState` | `enums/impairment-offline-state.json#` | _flat |
| `ImpairmentReasonCode` | `adcp.types.enums.ImpairmentReasonCode` | `enums/impairment-reason-code.json#` | _flat |
| `ImpairmentTransition` | `adcp.types.core.ImpairmentTransition` | `core/impairment.json#/properties/transition` | _flat |
| `Impressions` | `adcp.types.media_buy.ProposalRefinementConstraintsImpressions` | `media-buy/proposal-refinement.json#/properties/constraints/properties/impressions` | legacy_names |
| `InViewTimer` | `adcp.types.formats.InViewTimer` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/1` | _flat |
| `IncompleteItem3` | `adcp.types.media_buy.ListProductsResponseIncompleteItem` | `media-buy/list-products-response.json#/properties/incomplete/items` | legacy_names |
| `IncompleteItem5` | `adcp.types.media_buy.RequestProposalsResponseIncompleteItem` | `media-buy/request-proposals-response.json#/properties/incomplete/items` | legacy_names |
| `IncompleteItem6` | `adcp.types.media_buy.RequestProposalsResponseIncompleteItem` | `media-buy/request-proposals-response.json#/properties/incomplete/items` | legacy_names |
| `IncompleteItem7` | `adcp.types.media_buy.RequestProposalsResponseIncompleteItem` | `media-buy/request-proposals-response.json#/properties/incomplete/items` | legacy_names |
| `Indicator` | `adcp.types.core.Indicator` | `core/indicator.json#` | _flat |
| `IndicatorBearingResourceState` | `adcp.types.core.IndicatorBearingResourceState` | `core/indicator-bearing.json#` | _flat |
| `IndicatorScope` | `adcp.types.core.IndicatorScope` | `core/indicator-scope.json#` | _flat |
| `IndicatorType` | `adcp.types.enums.IndicatorType` | `enums/indicator-type.json#` | _flat |
| `IndicatorsChangedWebhook` | `adcp.types.core.IndicatorsChangedWebhook` | `core/indicators-changed-webhook.json#` | _flat |
| `Individual` | `adcp.types.core.Individual` | `core/format.json#/properties/assets/items/oneOf/0` | _flat |
| `IndividualAudioAsset` | `adcp.types.core.IndividualAudioAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/2` | _flat |
| `IndividualBriefAsset` | `adcp.types.core.IndividualBriefAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/13` | _flat |
| `IndividualCardAsset` | `adcp.types.core.IndividualCardAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/17` | _flat |
| `IndividualCatalogAsset` | `adcp.types.core.IndividualCatalogAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/14` | _flat |
| `IndividualCssAsset` | `adcp.types.core.IndividualCssAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/6` | _flat |
| `IndividualDaastAsset` | `adcp.types.core.IndividualDaastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/10` | _flat |
| `IndividualDaastTrackerAsset` | `adcp.types.core.IndividualDaastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/20` | _flat |
| `IndividualDisplayTagAsset` | `adcp.types.core.IndividualDisplayTagAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/15` | _flat |
| `IndividualHtmlAsset` | `adcp.types.core.IndividualHtmlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/5` | _flat |
| `IndividualImageAsset` | `adcp.types.core.IndividualImageAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/0` | _flat |
| `IndividualJavaScriptAsset` | `adcp.types.core.IndividualJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/7` | _flat |
| `IndividualMarkdownAsset` | `adcp.types.core.IndividualMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/4` | _flat |
| `IndividualPixelTrackerAsset` | `adcp.types.core.IndividualPixelTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/18` | _flat |
| `IndividualPublishedPostAsset` | `adcp.types.core.IndividualPublishedPostAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/16` | _flat |
| `IndividualTextAsset` | `adcp.types.core.IndividualTextAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/3` | _flat |
| `IndividualUrlAsset` | `adcp.types.core.IndividualUrlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/11` | _flat |
| `IndividualVastAsset` | `adcp.types.core.IndividualVastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/9` | _flat |
| `IndividualVastTrackerAsset` | `adcp.types.core.IndividualVastTrackerAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/19` | _flat |
| `IndividualVideoAsset` | `adcp.types.core.IndividualVideoAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/1` | _flat |
| `IndividualWebhookAsset` | `adcp.types.core.IndividualWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/12` | _flat |
| `IndividualZipAsset` | `adcp.types.core.IndividualZipAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/8` | _flat |
| `IndustryIdentifier` | `adcp.types.core.IndustryIdentifier` | `core/industry-identifier.json#` | _flat |
| `InlineAccountReference` | `adcp.types.core.AccountReferenceBrandOperator` | `core/account-ref.json#/oneOf/1` | _adapter |
| `InlineDaastAsset` | `adcp.types.core.DAASTAssetInline` | `core/assets/daast-asset.json#/oneOf/1` | _adapter |
| `InlineMarkup` | `adcp.types.core.InlineMarkup` | `core/assets/display-tag-asset.json#/oneOf/1` | _flat |
| `InlineMarkupMacroDeclarationsItem` | `adcp.types.core.InlineMarkupMacroDeclarationsItem` | `core/assets/display-tag-asset.json#/oneOf/1/properties/macro_declarations/items` | _flat |
| `InlineMarkupMacroDeclarationsItemLocation` | `adcp.types.core.InlineMarkupMacroDeclarationsItemLocation` | `core/assets/display-tag-asset.json#/oneOf/1/properties/macro_declarations/items/allOf/1/properties/location` | _flat |
| `InlineProperties` | `adcp.types.adagents.InlineProperties` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/2` | _flat |
| `InlineVastAsset` | `adcp.types.core.VASTAssetInline` | `core/assets/vast-asset.json#/oneOf/1` | _adapter |
| `Input` | `adcp.types.common.BuildCreativeSuccessPreviewPreviewsItemInput` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items/properties/input` | _adapter |
| `Input10` | `adcp.types.common.BuildCreativeSuccessPreviewPreviewsItemInput` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items/properties/input` | legacy_names |
| `InsertionOrder` | `adcp.types.core.InsertionOrder` | `core/insertion-order.json#` | _flat |
| `InsertionOrderTerms` | `adcp.types.core.InsertionOrderTerms` | `core/insertion-order.json#/properties/terms` | _flat |
| `InsertionOrderTermsTotalBudget` | `adcp.types.core.InsertionOrderTermsTotalBudget` | `core/insertion-order.json#/properties/terms/properties/total_budget` | _flat |
| `InspectedDocumentVersionMismatch` | `adcp.types.error_details.InspectedDocumentVersionMismatch` | `error-details/vast-version-mismatch.json#/anyOf/1` | _flat |
| `Installment` | `adcp.types.core.Installment` | `core/installment.json#` | _flat |
| `InstallmentDeadlines` | `adcp.types.core.InstallmentDeadlines` | `core/installment-deadlines.json#` | _flat |
| `InstallmentDeliveryMetrics` | `adcp.types.core.InstallmentDeliveryMetrics` | `core/installment-delivery-metrics.json#` | _flat |
| `InstallmentDerivativeOf` | `adcp.types.core.InstallmentDerivativeOf` | `core/installment.json#/properties/derivative_of` | _flat |
| `InstallmentPropertyDeliveryMetrics` | `adcp.types.core.InstallmentPropertyDeliveryMetrics` | `core/installment-property-delivery-metrics.json#` | _flat |
| `InstallmentReference` | `adcp.types.core.InstallmentReference` | `core/installment-ref.json#` | _flat |
| `InstallmentStatus` | `adcp.types.enums.InstallmentStatus` | `enums/installment-status.json#` | _flat |
| `IntegerReportingControlTotal` | `adcp.types.core.IntegerReportingControlTotal` | `core/reporting-control-total.json#/oneOf/0` | _flat |
| `InventoryListApplication` | `adcp.types.core.InventoryListApplication` | `core/inventory-list-application.json#` | _flat |
| `InventoryListApplication1` | `adcp.types.core.PropertyListApplication` | `core/inventory-list-application.json#/oneOf/0` | _flat |
| `InventoryListApplication2` | `adcp.types.core.CollectionListApplication` | `core/inventory-list-application.json#/oneOf/1` | _flat |
| `Issue` | `adcp.types.core.ErrorIssuesItem` | `core/error.json#/properties/issues/items` | _adapter |
| `Issuer` | `adcp.types.governance.PolicyEntryIssuer` | `governance/policy-entry.json#/properties/issuer` | legacy_names |
| `ItemAgent` | `adcp.types.core.ItemAgent` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/1` | _flat |
| `ItemAssetPool` | `adcp.types.core.ItemAssetPool` | `core/requirements/catalog-field-binding.json#/oneOf/2/properties/per_item_bindings/items/oneOf/1` | _flat |
| `ItemAudio` | `adcp.types.core.ItemAudio` | `core/offering-asset-group.json#/properties/items/items/oneOf/3` | _flat |
| `ItemBinary` | `adcp.types.core.ItemBinary` | `core/product-filters.json#/properties/signal_targeting/items/allOf/0` | _flat |
| `ItemCategorical` | `adcp.types.core.ItemCategorical` | `core/product-filters.json#/properties/signal_targeting/items/allOf/0` | _flat |
| `ItemCleanRoom` | `adcp.types.core.ItemCleanRoom` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/4` | _flat |
| `ItemCss` | `adcp.types.core.ItemCss` | `core/offering-asset-group.json#/properties/items/items/oneOf/9` | _flat |
| `ItemDaastInline` | `adcp.types.core.ItemDaastInline` | `core/offering-asset-group.json#/properties/items/items/oneOf/8` | _flat |
| `ItemDaastUrl` | `adcp.types.core.ItemDaastUrl` | `core/offering-asset-group.json#/properties/items/items/oneOf/8` | _flat |
| `ItemDatasetQuery` | `adcp.types.core.ItemDatasetQuery` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/3` | _flat |
| `ItemDevicePlatform` | `adcp.types.core.ItemDevicePlatform` | `core/forecast-point-dimensions.json#/items/oneOf/3` | _flat |
| `ItemDeviceType` | `adcp.types.core.ItemDeviceType` | `core/forecast-point-dimensions.json#/items/oneOf/2` | _flat |
| `ItemFileTransfer` | `adcp.types.core.ItemFileTransfer` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/2` | _flat |
| `ItemHtml` | `adcp.types.core.ItemHtml` | `core/offering-asset-group.json#/properties/items/items/oneOf/5` | _flat |
| `ItemImage` | `adcp.types.core.ItemImage` | `core/offering-asset-group.json#/properties/items/items/oneOf/1` | _flat |
| `ItemIssue` | `adcp.types.media_buy.SyncCatalogsSuccessCatalogsItemItemIssuesItem` | `media-buy/sync-catalogs-response.json#/oneOf/0/properties/catalogs/items/properties/item_issues/items` | _flat |
| `ItemJavascript` | `adcp.types.core.ItemJavascript` | `core/offering-asset-group.json#/properties/items/items/oneOf/10` | _flat |
| `ItemMarkdown` | `adcp.types.core.ItemMarkdown` | `core/offering-asset-group.json#/properties/items/items/oneOf/6` | _flat |
| `ItemNumeric` | `adcp.types.core.ItemNumeric` | `core/product-filters.json#/properties/signal_targeting/items/allOf/0` | _flat |
| `ItemPlacement` | `adcp.types.core.ItemPlacement` | `core/forecast-point-dimensions.json#/items/oneOf/1` | _flat |
| `ItemPlatformDistribution` | `adcp.types.core.ItemPlatformDistribution` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/5` | _flat |
| `ItemScalar` | `adcp.types.core.ItemScalar` | `core/requirements/catalog-field-binding.json#/oneOf/2/properties/per_item_bindings/items/oneOf/0` | _flat |
| `ItemTime` | `adcp.types.core.ItemTime` | `core/forecast-point-dimensions.json#/items/oneOf/6` | _flat |
| `ItemUrl` | `adcp.types.core.ItemUrl` | `core/offering-asset-group.json#/properties/items/items/oneOf/4` | _flat |
| `ItemVastInline` | `adcp.types.core.ItemVastInline` | `core/offering-asset-group.json#/properties/items/items/oneOf/7` | _flat |
| `ItemVastUrl` | `adcp.types.core.ItemVastUrl` | `core/offering-asset-group.json#/properties/items/items/oneOf/7` | _flat |
| `ItemVideo` | `adcp.types.core.ItemVideo` | `core/offering-asset-group.json#/properties/items/items/oneOf/2` | _flat |
| `ItemWebhook` | `adcp.types.core.ItemWebhook` | `core/offering-asset-group.json#/properties/items/items/oneOf/12` | _flat |
| `ItemZip` | `adcp.types.core.ItemZip` | `core/offering-asset-group.json#/properties/items/items/oneOf/11` | _flat |
| `JavaScript` | `adcp.types.core.JavaScript` | `core/requirements/asset-requirements.json#/anyOf/7` | _flat |
| `JavaScriptAsset` | `adcp.types.core.JavaScriptAsset` | `core/assets/javascript-asset.json#` | _flat |
| `JavaScriptAssetRequirements` | `adcp.types.core.JavaScriptAssetRequirements` | `core/requirements/javascript-asset-requirements.json#` | _flat |
| `JavaScriptModuleType` | `adcp.types.enums.JavaScriptModuleType` | `enums/javascript-module-type.json#` | _flat |
| `JavascriptAsset` | `adcp.types.core.JavaScriptAsset` | `core/assets/javascript-asset.json#` | _adapter |
| `JavascriptAssetRequirements` | `adcp.types.core.JavaScriptAssetRequirements` | `core/requirements/javascript-asset-requirements.json#` | _flat |
| `JavascriptContent` | `adcp.types.core.JavaScriptAsset` | `core/assets/javascript-asset.json#` | _adapter |
| `JavascriptFormatAsset` | `adcp.types.core.IndividualJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/7` | _adapter |
| `JavascriptFormatGroupAsset` | `adcp.types.core.GroupJavaScriptAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/7` | _adapter |
| `JavascriptModuleType` | `adcp.types.enums.JavaScriptModuleType` | `enums/javascript-module-type.json#` | _adapter |
| `JobItem` | `adcp.types.core.JobItem` | `core/job-item.json#` | _flat |
| `JobItemSalary` | `adcp.types.core.JobItemSalary` | `core/job-item.json#/properties/salary` | _flat |
| `Jurisdiction2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `KeyOrigins` | `adcp.types.protocol.GetAdCPCapabilitiesResponseIdentityKeyOrigins` | `protocol/get-adcp-capabilities-response.json#/properties/identity/properties/key_origins` | legacy_names |
| `KeyValue` | `adcp.types.core.KeyValue` | `core/activation-key.json#/oneOf/1` | _flat |
| `KeyValueActivationKey` | `adcp.types.core.KeyValue` | `core/activation-key.json#/oneOf/1` | _adapter |
| `Keyword` | `adcp.types.core.ProductFiltersKeywordsItem` | `core/product-filters.json#/properties/keywords/items` | _flat |
| `KeywordDeliveryMetrics` | `adcp.types.core.KeywordDeliveryMetrics` | `core/keyword-delivery-metrics.json#` | _flat |
| `KeywordRequirement1` | `adcp.types.core.KeywordRequirementSupportedMatchTypes` | `core/targeting-overlay-requirements.json#/definitions/keywordRequirement/anyOf/1` | _flat |
| `KeywordRequirementSupportedMatchTypes` | `adcp.types.core.KeywordRequirementSupportedMatchTypes` | `core/targeting-overlay-requirements.json#/definitions/keywordRequirement/anyOf/1` | _flat |
| `KeywordSupport1` | `adcp.types.core.KeywordSupportSupportedMatchTypes` | `core/targeting-overlay-support.json#/definitions/keywordSupport/anyOf/1` | _flat |
| `KeywordSupportSupportedMatchTypes` | `adcp.types.core.KeywordSupportSupportedMatchTypes` | `core/targeting-overlay-support.json#/definitions/keywordSupport/anyOf/1` | _flat |
| `KeywordTarget` | `adcp.types.common.KeywordTarget` | `core/keyword-target.json#` | _flat |
| `KeywordTargets` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingKeywordTargets` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/keyword_targets` | legacy_names |
| `KeywordTargetsAddItem` | `adcp.types.common.KeywordTarget` | `core/keyword-target.json#` | legacy_names |
| `KeywordTargetsRemoveItem` | `adcp.types.common.NegativeKeyword` | `core/negative-keyword.json#` | legacy_names |
| `KindSurface` | `adcp.types.brand.KindSurface` | `brand.json#/definitions/color_ref/oneOf/2` | _flat |
| `LandingPage` | `adcp.types.enums.LandingPageRequirement` | `enums/landing-page-requirement.json#` | _adapter |
| `LandingPageRequirement` | `adcp.types.enums.LandingPageRequirement` | `enums/landing-page-requirement.json#` | _adapter |
| `Language` | `adcp.types.protocol.Language` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/language/oneOf/1` | _flat |
| `LastTopUp` | `adcp.types.account.GetAccountFinancialsSuccessBalanceLastTopUp` | `account/get-account-financials-response.json#/oneOf/0/properties/balance/properties/last_top_up` | legacy_names |
| `LatencyPercentiles` | `adcp.types.core.ReportingReliabilityStatisticsLatencyPercentiles` | `core/reporting-reliability-statistics.json#/definitions/LatencyPercentiles` | legacy_names |
| `LegacyBuildCreativeErrorResponse` | `adcp.types.media_buy.BuildCreativeError` | `media-buy/build-creative-response.json#/oneOf/4` | _adapter |
| `LegacyBuildCreativeRequest` | `adcp.types.media_buy.BuildCreativeRequest` | `media-buy/build-creative-request.json#` | _adapter |
| `LegacyBuildCreativeResponse` | `adcp.types.media_buy.BuildCreativeResponse` | `media-buy/build-creative-response.json#` | _adapter |
| `LegacyBuildCreativeResponse1` | `adcp.types.media_buy.BuildCreativeSuccess` | `media-buy/build-creative-response.json#/oneOf/0` | _adapter |
| `LegacyBuildCreativeResponse2` | `adcp.types.media_buy.BuildCreativeError` | `media-buy/build-creative-response.json#/oneOf/4` | _adapter |
| `LegacyBuildCreativeResponse3` | `adcp.types.media_buy.BuildCreativeMultiSuccess` | `media-buy/build-creative-response.json#/oneOf/1` | _adapter |
| `LegacyBuildCreativeResponse4` | `adcp.types.media_buy.BuildCreativeVariantSuccess` | `media-buy/build-creative-response.json#/oneOf/2` | _adapter |
| `LegacyBuildCreativeResponse5` | `adcp.types.media_buy.BuildCreativeEstimate` | `media-buy/build-creative-response.json#/oneOf/3` | _adapter |
| `LegacyBuildCreativeResponse6` | `adcp.types.media_buy.BuildCreativeResponseSubmitted` | `media-buy/build-creative-response.json#/oneOf/5` | _adapter |
| `LegacyBuildCreativeSubmittedResponse` | `adcp.types.media_buy.BuildCreativeResponseSubmitted` | `media-buy/build-creative-response.json#/oneOf/5` | _adapter |
| `LegacyBuildCreativeSuccessResponse` | `adcp.types.media_buy.BuildCreativeSuccess` | `media-buy/build-creative-response.json#/oneOf/0` | _adapter |
| `LegacyCreate` | `adcp.types.media_buy.LegacyCreate` | `media-buy/request-proposals-response.json#/properties/purchase_continuation/oneOf/1` | _flat |
| `LegacyCreateMediaBuyErrorResponse` | `adcp.types.media_buy.CreateMediaBuyError` | `media-buy/create-media-buy-response.json#/oneOf/1` | _adapter |
| `LegacyCreateMediaBuyRequest` | `adcp.types.media_buy.CreateMediaBuyRequest` | `media-buy/create-media-buy-request.json#` | _adapter |
| `LegacyCreateMediaBuyResponse1` | `adcp.types.media_buy.CreateMediaBuySuccess` | `media-buy/create-media-buy-response.json#/oneOf/0` | _adapter |
| `LegacyCreateMediaBuyResponse2` | `adcp.types.media_buy.CreateMediaBuyError` | `media-buy/create-media-buy-response.json#/oneOf/1` | _adapter |
| `LegacyCreateMediaBuyResponse3` | `adcp.types.media_buy.CreateMediaBuyResponseSubmitted` | `media-buy/create-media-buy-response.json#/oneOf/2` | _adapter |
| `LegacyCreateMediaBuySubmittedResponse` | `adcp.types.media_buy.CreateMediaBuyResponseSubmitted` | `media-buy/create-media-buy-response.json#/oneOf/2` | _adapter |
| `LegacyCreateMediaBuySuccessResponse` | `adcp.types.media_buy.CreateMediaBuySuccess` | `media-buy/create-media-buy-response.json#/oneOf/0` | _adapter |
| `LegacyCreativeAsset` | `adcp.types.core.CreativeAsset` | `core/creative-asset.json#` | _adapter · **PAYLOAD** |
| `LegacyCreativeFilters` | `adcp.types.core.CreativeFilters` | `core/creative-filters.json#` | _adapter |
| `LegacyFormat` | `adcp.types.core.LegacyFormat` | `core/format.json#` | _adapter |
| `LegacyFormatAccessibility` | `adcp.types.core.LegacyFormatAccessibility` | `core/format.json#/properties/accessibility` | _flat |
| `LegacyFormatAssetsItem` | `adcp.types.core.LegacyFormatAssetsItem` | `core/format.json#/properties/assets/items` | _flat |
| `LegacyFormatBaseGroupAsset` | `adcp.types.core.LegacyFormatBaseGroupAsset` | `core/format.json#/$defs/baseGroupAsset` | _flat |
| `LegacyFormatBaseIndividualAsset` | `adcp.types.core.LegacyFormatBaseIndividualAsset` | `core/format.json#/$defs/baseIndividualAsset` | _flat |
| `LegacyFormatDisclosureCapabilitiesItem` | `adcp.types.core.LegacyFormatDisclosureCapabilitiesItem` | `core/format.json#/properties/disclosure_capabilities/items` | _flat |
| `LegacyFormatFormatCard` | `adcp.types.core.LegacyFormatFormatCard` | `core/format.json#/properties/format_card` | _flat |
| `LegacyFormatFormatCardDetailed` | `adcp.types.core.LegacyFormatFormatCardDetailed` | `core/format.json#/properties/format_card_detailed` | _flat |
| `LegacyFormatId` | `adcp.types.core.FormatReferenceStructuredObject` | `core/format-id.json#` | _adapter |
| `LegacyFormatReferenceStructuredObject` | `adcp.types.core.FormatReferenceStructuredObject` | `core/format-id.json#` | _adapter |
| `LegacyFormatRendersItem` | `adcp.types.core.LegacyFormatRendersItem` | `core/format.json#/properties/renders/items` | _flat |
| `LegacyFormatRendersItemDimensions` | `adcp.types.core.LegacyFormatRendersItemDimensions` | `core/format.json#/properties/renders/items/properties/dimensions` | _flat |
| `LegacyFormatRendersItemDimensionsResponsive` | `adcp.types.core.LegacyFormatRendersItemDimensionsResponsive` | `core/format.json#/properties/renders/items/properties/dimensions/properties/responsive` | _flat |
| `LegacyGetCreativeDeliveryResponse` | `adcp.types.creative.GetCreativeDeliveryResponse` | `creative/get-creative-delivery-response.json#` | _adapter |
| `LegacyGetMediaBuyDeliveryResponse` | `adcp.types.media_buy.GetMediaBuyDeliveryResponse` | `media-buy/get-media-buy-delivery-response.json#` | _adapter |
| `LegacyGetMediaBuysResponse` | `adcp.types.media_buy.GetMediaBuysResponse` | `media-buy/get-media-buys-response.json#` | _adapter |
| `LegacyGetProductsRequest` | `adcp.types.media_buy.GetProductsRequest` | `media-buy/get-products-request.json#` | _adapter |
| `LegacyGetProductsResponse` | `adcp.types.media_buy.GetProductsResponse` | `media-buy/get-products-response.json#` | _adapter |
| `LegacyListCreativeFormatsRequest` | `adcp.types.media_buy.ListCreativeFormatsRequest` | `media-buy/list-creative-formats-request.json#` | _adapter |
| `LegacyListCreativeFormatsResponse` | `adcp.types.media_buy.ListCreativeFormatsResponse` | `media-buy/list-creative-formats-response.json#` | _adapter |
| `LegacyListCreativesRequest` | `adcp.types.creative.ListCreativesRequest` | `creative/list-creatives-request.json#` | _adapter |
| `LegacyListCreativesResponse` | `adcp.types.creative.ListCreativesResponse` | `creative/list-creatives-response.json#` | _adapter |
| `LegacyPackage` | `adcp.types.core.Package` | `core/package.json#` | _adapter |
| `LegacyPackageRequest` | `adcp.types.media_buy.PackageRequest` | `media-buy/package-request.json#` | _adapter |
| `LegacyPackageUpdate` | `adcp.types.media_buy.PackageUpdate` | `media-buy/package-update.json#` | _adapter |
| `LegacyPlacement` | `adcp.types.core.Placement` | `core/placement.json#` | _adapter |
| `LegacyPostalCodeSystem` | `adcp.types.enums.CountryFusedPostalCodeSystem` | `enums/legacy-postal-system.json#` | legacy_names |
| `LegacyPreviewCreativeBatchResponse` | `adcp.types.creative.PreviewCreativeBatchResponse` | `creative/preview-creative-response.json#/oneOf/1` | _adapter |
| `LegacyPreviewCreativeRequest` | `adcp.types.creative.PreviewCreativeRequest` | `creative/preview-creative-request.json#` | _adapter |
| `LegacyPreviewCreativeResponse` | `adcp.types.creative.PreviewCreativeResponse` | `creative/preview-creative-response.json#` | _adapter |
| `LegacyPreviewCreativeResponse1` | `adcp.types.creative.PreviewCreativeSingleResponse` | `creative/preview-creative-response.json#/oneOf/0` | _adapter |
| `LegacyPreviewCreativeResponse2` | `adcp.types.creative.PreviewCreativeBatchResponse` | `creative/preview-creative-response.json#/oneOf/1` | _adapter |
| `LegacyPreviewCreativeResponse3` | `adcp.types.creative.PreviewCreativeVariantResponse` | `creative/preview-creative-response.json#/oneOf/2` | _adapter |
| `LegacyPreviewCreativeResponse4` | `adcp.types.creative.PreviewCreativeSubmitted` | `creative/preview-creative-response.json#/oneOf/3` | _adapter |
| `LegacyPreviewCreativeSingleResponse` | `adcp.types.creative.PreviewCreativeSingleResponse` | `creative/preview-creative-response.json#/oneOf/0` | _adapter |
| `LegacyPreviewCreativeSubmittedResponse` | `adcp.types.creative.PreviewCreativeSubmitted` | `creative/preview-creative-response.json#/oneOf/3` | _adapter |
| `LegacyPreviewCreativeVariantResponse` | `adcp.types.creative.PreviewCreativeVariantResponse` | `creative/preview-creative-response.json#/oneOf/2` | _adapter |
| `LegacyProduct` | `adcp.types.core.Product` | `core/product.json#` | _adapter |
| `LegacyProductFilters` | `adcp.types.core.ProductFilters` | `core/product-filters.json#` | _adapter |
| `LegacyProductFormatDeclaration` | `adcp.types.core.ProductFormatDeclaration` | `core/product-format-declaration.json#` | _adapter |
| `LegacyProposalTotalBudgetGuidance` | `adcp.types.core.ProposalTotalBudgetGuidance` | `core/proposal.json#/properties/total_budget_guidance` | _adapter |
| `LegacySyncCreativesRequest` | `adcp.types.creative.SyncCreativesRequest` | `creative/sync-creatives-request.json#` | _adapter |
| `LegacyUpdateMediaBuyErrorResponse` | `adcp.types.media_buy.UpdateMediaBuyError` | `media-buy/update-media-buy-response.json#/oneOf/1` | _adapter |
| `LegacyUpdateMediaBuyRequest` | `adcp.types.media_buy.UpdateMediaBuyRequest` | `media-buy/update-media-buy-request.json#` | _adapter |
| `LegacyUpdateMediaBuyResponse1` | `adcp.types.media_buy.UpdateMediaBuySuccess` | `media-buy/update-media-buy-response.json#/oneOf/0` | _adapter |
| `LegacyUpdateMediaBuyResponse2` | `adcp.types.media_buy.UpdateMediaBuyError` | `media-buy/update-media-buy-response.json#/oneOf/1` | _adapter |
| `LegacyUpdateMediaBuyResponse3` | `adcp.types.media_buy.UpdateMediaBuyResponseSubmitted` | `media-buy/update-media-buy-response.json#/oneOf/2` | _adapter |
| `LegacyUpdateMediaBuySubmittedResponse` | `adcp.types.media_buy.UpdateMediaBuyResponseSubmitted` | `media-buy/update-media-buy-response.json#/oneOf/2` | _adapter |
| `LegacyUpdateMediaBuySuccessResponse` | `adcp.types.media_buy.UpdateMediaBuySuccess` | `media-buy/update-media-buy-response.json#/oneOf/0` | _adapter |
| `License` | `adcp.types.media_buy.License` | `media-buy/acceptance-policy-requirement.json#/oneOf/5` | _flat |
| `LiftDimension` | `adcp.types.enums.LiftDimension` | `enums/lift-dimension.json#` | _flat |
| `Limitation` | `adcp.types.core.ReportingCoverageLimitationsItem` | `core/reporting-coverage.json#/properties/limitations/items` | _flat |
| `LimitedSeries` | `adcp.types.core.LimitedSeries` | `core/limited-series.json#` | _flat |
| `ListAccountChangesRequest` | `adcp.types.account.ListAccountChangesRequest` | `account/list-account-changes-request.json#` | _adapter |
| `ListAccountChangesResponse` | `adcp.types.account.ListAccountChangesResponse` | `account/list-account-changes-response.json#` | _adapter |
| `ListAccountChangesResponseSourceCoverageItem` | `adcp.types.account.ListAccountChangesResponseSourceCoverageItem` | `account/list-account-changes-response.json#/properties/source_coverage/items` | _flat |
| `ListAccountsRequest` | `adcp.types.account.ListAccountsRequest` | `account/list-accounts-request.json#` | _adapter |
| `ListAccountsResponse` | `adcp.types.account.ListAccountsResponse` | `account/list-accounts-response.json#` | _adapter |
| `ListCollectionListsRequest` | `adcp.types.collection.ListCollectionListsRequest` | `collection/list-collection-lists-request.json#` | _adapter |
| `ListCollectionListsResponse` | `adcp.types.collection.ListCollectionListsResponse` | `collection/list-collection-lists-response.json#` | _adapter |
| `ListContentStandardsErrorResponse` | `adcp.types.content_standards.ListContentStandardsResponseErrors` | `content-standards/list-content-standards-response.json#/oneOf/1` | _adapter |
| `ListContentStandardsRequest` | `adcp.types.content_standards.ListContentStandardsRequest` | `content-standards/list-content-standards-request.json#` | _adapter |
| `ListContentStandardsResponse` | `adcp.types.content_standards.ListContentStandardsResponse` | `content-standards/list-content-standards-response.json#` | _adapter |
| `ListContentStandardsResponse1` | `adcp.types.content_standards.Standards` | `content-standards/list-content-standards-response.json#/oneOf/0` | _adapter |
| `ListContentStandardsResponse2` | `adcp.types.content_standards.ListContentStandardsResponseErrors` | `content-standards/list-content-standards-response.json#/oneOf/1` | _adapter |
| `ListContentStandardsResponseErrors` | `adcp.types.content_standards.ListContentStandardsResponseErrors` | `content-standards/list-content-standards-response.json#/oneOf/1` | _flat |
| `ListContentStandardsSuccessResponse` | `adcp.types.content_standards.Standards` | `content-standards/list-content-standards-response.json#/oneOf/0` | _adapter |
| `ListCreativeFormatsRequest` | `adcp.types.media_buy.ListCreativeFormatsRequest` | `media-buy/list-creative-formats-request.json#` | _adapter |
| `ListCreativeFormatsRequestCreativeAgent` | `adcp.types.creative.ListCreativeFormatsRequestCreativeAgent` | `creative/list-creative-formats-request.json#` | _flat |
| `ListCreativeFormatsResponse` | `adcp.types.media_buy.ListCreativeFormatsResponse` | `media-buy/list-creative-formats-response.json#` | _adapter |
| `ListCreativeFormatsResponseCreativeAgent` | `adcp.types.creative.ListCreativeFormatsResponseCreativeAgent` | `creative/list-creative-formats-response.json#` | _flat |
| `ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem` | `adcp.types.common.ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem` | `creative/list-creative-formats-response.json#/properties/creative_agents/items` | _flat |
| `ListCreativesCanonicalCreative` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `ListCreativesCreative` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `ListCreativesCreativeItem` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `ListCreativesLegacyCreative` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _adapter · **PAYLOAD** |
| `ListCreativesRequest` | `adcp.types.creative.ListCreativesRequest` | `creative/list-creatives-request.json#` | _adapter |
| `ListCreativesRequestSort` | `adcp.types.creative.ListCreativesRequestSort` | `creative/list-creatives-request.json#/properties/sort` | _flat |
| `ListCreativesResponse` | `adcp.types.creative.ListCreativesResponse` | `creative/list-creatives-response.json#` | _adapter |
| `ListCreativesResponseCreativesItem` | `adcp.types.creative.ListCreativesResponseCreativesItem` | `creative/list-creatives-response.json#/properties/creatives/items` | _flat · **PAYLOAD** |
| `ListCreativesResponseCreativesItemAssignments` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignments` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments` | _flat |
| `ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItem` | `adcp.types.creative.ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItem` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments/properties/assigned_packages/items` | _flat |
| `ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorsItem` | `adcp.types.common.ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorsItem` | `creative/list-creatives-response.json#/properties/creatives/items/properties/assignments/properties/assigned_packages/items/allOf/1/properties/indicators/items` | _flat |
| `ListCreativesResponseCreativesItemLocalizationUnavailable` | `adcp.types.creative.ListCreativesResponseCreativesItemLocalizationUnavailable` | `creative/list-creatives-response.json#/properties/creatives/items/properties/localization_unavailable` | _flat |
| `ListCreativesResponseCreativesItemPurge` | `adcp.types.creative.ListCreativesResponseCreativesItemPurge` | `creative/list-creatives-response.json#/properties/creatives/items/properties/purge` | _flat |
| `ListCreativesResponseCreativesItemSnapshot` | `adcp.types.creative.ListCreativesResponseCreativesItemSnapshot` | `creative/list-creatives-response.json#/properties/creatives/items/properties/snapshot` | _flat |
| `ListCreativesResponseQuerySummary` | `adcp.types.creative.ListCreativesResponseQuerySummary` | `creative/list-creatives-response.json#/properties/query_summary` | _flat |
| `ListCreativesResponseQuerySummarySortApplied` | `adcp.types.creative.ListCreativesResponseQuerySummarySortApplied` | `creative/list-creatives-response.json#/properties/query_summary/properties/sort_applied` | _flat |
| `ListCreativesResponseStatusSummary` | `adcp.types.creative.ListCreativesResponseStatusSummary` | `creative/list-creatives-response.json#/properties/status_summary` | _flat |
| `ListCreativesSort` | `adcp.types.creative.ListCreativesRequestSort` | `creative/list-creatives-request.json#/properties/sort` | _adapter |
| `ListProductsRequest` | `adcp.types.media_buy.ListProductsRequest` | `media-buy/list-products-request.json#` | _adapter |
| `ListProductsResponse` | `adcp.types.media_buy.ListProductsResponse` | `media-buy/list-products-response.json#` | _adapter |
| `ListProductsResponse1` | `adcp.types.media_buy.Listed` | `media-buy/list-products-response.json#/oneOf/0` | legacy_names |
| `ListProductsResponse2` | `adcp.types.media_buy.Unchanged` | `media-buy/list-products-response.json#/oneOf/1` | legacy_names |
| `ListProductsResponseIncompleteItem` | `adcp.types.media_buy.ListProductsResponseIncompleteItem` | `media-buy/list-products-response.json#/properties/incomplete/items` | _flat |
| `ListPropertyListsRequest` | `adcp.types.property.ListPropertyListsRequest` | `property/list-property-lists-request.json#` | _adapter |
| `ListPropertyListsResponse` | `adcp.types.property.ListPropertyListsResponse` | `property/list-property-lists-response.json#` | _adapter |
| `ListScenariosSuccess` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | _flat |
| `ListTasksRequest` | `adcp.types.protocol.ListTasksRequest` | `protocol/list-tasks-request.json#` | _adapter |
| `ListTasksResponse` | `adcp.types.protocol.ListTasksResponse` | `protocol/list-tasks-response.json#` | _adapter |
| `ListTasksSort` | `adcp.types.common.TasksListRequestSort` | `core/tasks-list-request.json#/properties/sort` | _adapter |
| `ListTransformersRequest` | `adcp.types.creative.ListTransformersRequestCreativeAgent` | `creative/list-transformers-request.json#` | _adapter |
| `ListTransformersRequestCreativeAgent` | `adcp.types.creative.ListTransformersRequestCreativeAgent` | `creative/list-transformers-request.json#` | _adapter |
| `ListTransformersRequestCreativeAgentExpandPaginationItem` | `adcp.types.creative.ListTransformersRequestCreativeAgentExpandPaginationItem` | `creative/list-transformers-request.json#/properties/expand_pagination/items` | _flat |
| `ListTransformersResponse` | `adcp.types.creative.ListTransformersResponseCreativeAgent` | `creative/list-transformers-response.json#` | _adapter |
| `ListTransformersResponseCreativeAgent` | `adcp.types.creative.ListTransformersResponseCreativeAgent` | `creative/list-transformers-response.json#` | _adapter |
| `Listed` | `adcp.types.media_buy.Listed` | `media-buy/list-products-response.json#/oneOf/0` | _flat |
| `ListedCreativeCanonicalFormatKind` | `adcp.types.creative.ListedCreativeCanonicalFormatKind` | `creative/list-creatives-response.json#/properties/creatives/items/oneOf/1` | _flat · **BRANCH** |
| `ListedCreativeNamedFormatReference` | `adcp.types.creative.ListedCreativeNamedFormatReference` | `creative/list-creatives-response.json#/properties/creatives/items/oneOf/0` | _flat · **BRANCH** |
| `ListedPurchaseAccount` | `adcp.types.media_buy.ListedPurchaseAccount` | `media-buy/request-proposals-response.json#/properties/purchase_continuation/oneOf/0` | _flat |
| `LiteralBoolean` | `adcp.types.a2ui.LiteralBoolean` | `a2ui/bound-value.json#/oneOf/2` | _flat |
| `LiteralNumber` | `adcp.types.a2ui.LiteralNumber` | `a2ui/bound-value.json#/oneOf/1` | _flat |
| `LiteralStringPath` | `adcp.types.a2ui.LiteralStringPath` | `a2ui/bound-value.json#/oneOf/4` | _flat |
| `LocaleFallback` | `adcp.types.core.CreativeLocalizationReadbackLocaleFallbacksItem` | `core/creative-localization-readback.json#/properties/locale_fallbacks/items` | _flat |
| `Localization` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeLocalization` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/localization` | legacy_names |
| `LocalizationUnavailable` | `adcp.types.creative.ListCreativesResponseCreativesItemLocalizationUnavailable` | `creative/list-creatives-response.json#/properties/creatives/items/properties/localization_unavailable` | legacy_names |
| `Location` | `adcp.types.core.DestinationItemLocation` | `core/destination-item.json#/properties/location` | _flat |
| `Location1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `Location13` | `adcp.types.core.DAASTAssetInlineMacroDeclarationsItemLocation` | `core/assets/daast-asset.json#/oneOf/1/properties/macro_declarations/items/properties/location` | _flat |
| `Location2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `Location6` | `adcp.types.core.AssetVariantText` | `core/assets/asset-union.json#/oneOf/8` | legacy_names |
| `Location8` | `adcp.types.core.AssetVariantHtml` | `core/assets/asset-union.json#/oneOf/10` | legacy_names |
| `Location9` | `adcp.types.core.AssetVariantJavascript` | `core/assets/asset-union.json#/oneOf/11` | legacy_names |
| `Locator` | `adcp.types.core.AttestationReferenceLocator` | `core/attestation-reference.json#/properties/locator` | legacy_names |
| `Locator1` | `adcp.types.core.AttestationIssuerCredentialIdLocator` | `core/attestation-reference.json#/properties/locator/oneOf/1` | _flat |
| `LogEventError` | `adcp.types.media_buy.LogEventError` | `media-buy/log-event-response.json#/oneOf/1` | _flat |
| `LogEventErrorResponse` | `adcp.types.media_buy.LogEventError` | `media-buy/log-event-response.json#/oneOf/1` | _adapter |
| `LogEventRequest` | `adcp.types.media_buy.LogEventRequest` | `media-buy/log-event-request.json#` | _adapter |
| `LogEventResponse` | `adcp.types.media_buy.LogEventResponse` | `media-buy/log-event-response.json#` | _adapter |
| `LogEventResponse1` | `adcp.types.media_buy.LogEventSuccess` | `media-buy/log-event-response.json#/oneOf/0` | _adapter |
| `LogEventResponse2` | `adcp.types.media_buy.LogEventError` | `media-buy/log-event-response.json#/oneOf/1` | _adapter |
| `LogEventSuccess` | `adcp.types.media_buy.LogEventSuccess` | `media-buy/log-event-response.json#/oneOf/0` | _flat |
| `LogEventSuccessPartialFailuresItem` | `adcp.types.media_buy.LogEventSuccessPartialFailuresItem` | `media-buy/log-event-response.json#/oneOf/0/properties/partial_failures/items` | _flat |
| `LogEventSuccessResponse` | `adcp.types.media_buy.LogEventSuccess` | `media-buy/log-event-response.json#/oneOf/0` | _adapter |
| `Logo` | `adcp.types.brand.GetBrandIdentitySuccessLogosItem` | `brand/get-brand-identity-response.json#/oneOf/0/properties/logos/items` | _adapter |
| `LogoSlot` | `adcp.types.enums.LogoSlot` | `enums/logo-slot.json#` | _flat |
| `MCPWebhookPayload` | `adcp.types.core.MCPWebhookPayload` | `core/mcp-webhook-payload.json#` | _flat |
| `MacroBearingUrl1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `MacroBearingUrl2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `MacroDeclaration` | `adcp.types.core.MacroDeclaration` | `core/macro-declaration.json#` | _flat |
| `MacroDeclaration1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `MacroDeclaration10` | `adcp.types.core.AssetVariantZip` | `core/assets/asset-union.json#/oneOf/12` | legacy_names |
| `MacroDeclaration2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `MacroDeclaration3` | `adcp.types.core.AssetVariantAudio` | `core/assets/asset-union.json#/oneOf/2` | legacy_names |
| `MacroDeclaration6` | `adcp.types.core.AssetVariantText` | `core/assets/asset-union.json#/oneOf/8` | legacy_names |
| `MacroDeclaration7` | `adcp.types.core.AssetVariantUrl` | `core/assets/asset-union.json#/oneOf/9` | legacy_names |
| `MacroDeclaration8` | `adcp.types.core.AssetVariantHtml` | `core/assets/asset-union.json#/oneOf/10` | legacy_names |
| `MacroDeclaration9` | `adcp.types.core.AssetVariantJavascript` | `core/assets/asset-union.json#/oneOf/11` | legacy_names |
| `MacroDeclarationLocation` | `adcp.types.core.MacroDeclarationLocation` | `core/macro-declaration.json#/properties/location` | _flat |
| `MacroDialect` | `adcp.types.enums.MacroDialectFamily` | `enums/macro-dialect.json#` | legacy_names |
| `MacroDialectFamily` | `adcp.types.enums.MacroDialectFamily` | `enums/macro-dialect.json#` | _flat |
| `MacroEncoding` | `adcp.types.core.MacroEncoding` | `core/macro-encoding.json#` | _flat |
| `MacroMappingStatus` | `adcp.types.enums.MacroMappingStatus` | `enums/macro-mapping-status.json#` | _flat |
| `MacroProcessingActor` | `adcp.types.enums.MacroProcessingActor` | `enums/macro-resolver.json#` | _flat |
| `MacroProcessingCapability` | `adcp.types.core.MacroProcessingCapability` | `core/macro-resolution-capability.json#` | _flat |
| `MacroProcessingOperation` | `adcp.types.enums.MacroProcessingOperation` | `enums/macro-processing-operation.json#` | _flat |
| `MacroResolutionCapability` | `adcp.types.core.MacroProcessingCapability` | `core/macro-resolution-capability.json#` | legacy_names |
| `MacroResolutionFailedDetails` | `adcp.types.error_details.MacroResolutionFailedDetails` | `error-details/macro-resolution-failed.json#` | _adapter |
| `MacroResolutionReason` | `adcp.types.enums.MacroResolutionReason` | `enums/macro-resolution-reason.json#` | _flat |
| `MacroResolutionResult` | `adcp.types.core.MacroResolutionResult` | `core/macro-resolution-result.json#` | _flat |
| `MacroResolver` | `adcp.types.enums.MacroProcessingActor` | `enums/macro-resolver.json#` | legacy_names |
| `MacroTranslationTarget` | `adcp.types.core.MacroTranslationTarget` | `core/macro-translation-target.json#` | _flat |
| `MacroValueContext` | `adcp.types.enums.MacroValueContext` | `enums/macro-value-context.json#` | _flat |
| `MakegoodRemedy` | `adcp.types.enums.MakegoodRemedy` | `enums/makegood-remedy.json#` | _flat |
| `Mapping` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItem` | `registries/v1-canonical-mapping.json#/properties/mappings/items` | _adapter |
| `MarkdownAsset` | `adcp.types.core.MarkdownAsset` | `core/assets/markdown-asset.json#` | _adapter |
| `MarkdownAssetRequirements` | `adcp.types.core.MarkdownAssetRequirements` | `core/requirements/markdown-asset-requirements.json#` | _flat |
| `MarkdownFlavor` | `adcp.types.enums.MarkdownFlavor` | `enums/markdown-flavor.json#` | _adapter |
| `MarkdownFormatAsset` | `adcp.types.core.IndividualMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/4` | _adapter |
| `MarkdownFormatGroupAsset` | `adcp.types.core.GroupMarkdownAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/4` | _adapter |
| `MatchBreakdown` | `adcp.types.media_buy.SyncAudiencesSuccessAudiencesItemMatchBreakdownItem` | `media-buy/sync-audiences-response.json#/oneOf/0/properties/audiences/items/properties/match_breakdown/items` | _flat |
| `MatchIDType` | `adcp.types.enums.MatchIDType` | `enums/match-id-type.json#` | _flat |
| `MatchIdType` | `adcp.types.enums.MatchIDType` | `enums/match-id-type.json#` | _flat |
| `MatchType` | `adcp.types.enums.MatchType` | `enums/match-type.json#` | _flat |
| `MatchingLatencyHours` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyAudienceTargetingMatchingLatencyHours` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/audience_targeting/properties/matching_latency_hours` | legacy_names |
| `MatchingProduct` | `adcp.types.sponsored_intelligence.SIGetOfferingResponseMatchingProductsItem` | `sponsored-intelligence/si-get-offering-response.json#/properties/matching_products/items` | _flat |
| `MaterialDeadline` | `adcp.types.core.MaterialDeadline` | `core/material-deadline.json#` | _flat |
| `MaterialStage` | `adcp.types.core.DeadlinePolicyMaterialStagesItem` | `core/deadline-policy.json#/properties/material_stages/items` | _flat |
| `MaterialSubmission` | `adcp.types.core.ProductMaterialSubmission` | `core/product.json#/properties/material_submission` | legacy_names |
| `MaxBidWithCostPer` | `adcp.types.core.BiddingPolicyCapabilityMaxBidWithCostPer` | `core/bidding-policy-capability.json#/definitions/max_bid_with_cost_per` | legacy_names |
| `MaxBidWithRoas` | `adcp.types.core.BiddingPolicyCapabilityMaxBidWithRoas` | `core/bidding-policy-capability.json#/definitions/max_bid_with_roas` | legacy_names |
| `MaxSpend` | `adcp.types.media_buy.BuildCreativeRequestMaxSpend` | `media-buy/build-creative-request.json#/properties/max_spend` | legacy_names |
| `MaxValuesPerPackage` | `adcp.types.core.MaxValuesPerPackage` | `core/targeting-overlay-support.json#/definitions/countrySupport/anyOf/1` | _flat |
| `MaximizeValue` | `adcp.types.core.MaximizeValue` | `core/optimization-goal.json#/oneOf/1/properties/target/oneOf/2` | _flat |
| `MaximumIntervalMinimumInterval` | `adcp.types.core.MaximumIntervalMinimumInterval` | `core/frequency-cap-interval-constraints.json#/oneOf/1` | _flat · **BRANCH** |
| `MaximumMinimum` | `adcp.types.core.MaximumMinimum` | `core/frequency-cap-impression-constraints.json#/oneOf/1` | _flat · **BRANCH** |
| `McpWebhookPayload` | `adcp.types.core.MCPWebhookPayload` | `core/mcp-webhook-payload.json#` | _adapter |
| `Measurement` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurement` | `protocol/get-adcp-capabilities-response.json#/properties/measurement` | legacy_names |
| `MeasurementGateway` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMeasurementGateway` | `protocol/get-adcp-capabilities-response.json#/properties/measurement_gateway` | legacy_names |
| `MeasurementPeriod` | `adcp.types.core.DatetimeRange` | `core/datetime-range.json#` | _adapter |
| `MeasurementReadiness` | `adcp.types.core.MeasurementReadiness` | `core/measurement-readiness.json#` | _flat |
| `MeasurementTerms` | `adcp.types.core.MeasurementTerms` | `core/measurement-terms.json#` | _flat |
| `MeasurementTermsBillingMeasurement` | `adcp.types.core.MeasurementTermsBillingMeasurement` | `core/measurement-terms.json#/properties/billing_measurement` | _flat |
| `MeasurementTermsMakegoodPolicy` | `adcp.types.core.MeasurementTermsMakegoodPolicy` | `core/measurement-terms.json#/properties/makegood_policy` | _flat |
| `MeasurementWindow` | `adcp.types.core.MeasurementWindow` | `core/measurement-window.json#` | _flat |
| `Media` | `adcp.types.core.Media` | `core/creative-item.json#/oneOf/0` | _flat |
| `MediaBuy` | `adcp.types.core.MediaBuy` | `core/media-buy.json#` | _adapter |
| `MediaBuyActionMode` | `adcp.types.enums.MediaBuyActionMode` | `enums/media-buy-action-mode.json#` | _adapter |
| `MediaBuyAvailableAction` | `adcp.types.core.MediaBuyAvailableAction` | `core/media-buy-available-action.json#` | _adapter |
| `MediaBuyCancellation` | `adcp.types.common.MediaBuyCancellation` | `core/media-buy.json#/properties/cancellation` | _flat |
| `MediaBuyChangeTerm` | `adcp.types.media_buy.MediaBuyChangeTerm` | `media-buy/change-term.json#` | _adapter |
| `MediaBuyChangeTermConstraints` | `adcp.types.media_buy.MediaBuyChangeTermConstraints` | `media-buy/change-term-constraints.json#` | _adapter |
| `MediaBuyChangeTermConstraints1` | `adcp.types.media_buy.BudgetChangeConstraints` | `media-buy/change-term-constraints.json#/oneOf/0` | _adapter |
| `MediaBuyChangeTermConstraints2` | `adcp.types.media_buy.FlightChangeConstraints` | `media-buy/change-term-constraints.json#/oneOf/1` | _adapter |
| `MediaBuyChangeTermConstraints3` | `adcp.types.media_buy.PackageCountConstraints` | `media-buy/change-term-constraints.json#/oneOf/2` | _adapter |
| `MediaBuyChangeTermConstraints4` | `adcp.types.media_buy.EffectiveTimingConstraints` | `media-buy/change-term-constraints.json#/oneOf/3` | _adapter |
| `MediaBuyChangeTermConstraintsMoney` | `adcp.types.common.MediaBuyChangeTermConstraintsMoney` | `media-buy/change-term-constraints.json#/definitions/money` | _flat |
| `MediaBuyCommitmentResponse` | `adcp.types.media_buy.MediaBuyCommitmentResponse` | `media-buy/media-buy-commitment-response.json#` | _flat |
| `MediaBuyCommitmentResponse1` | `adcp.types.media_buy.CommittedMediaBuy` | `media-buy/media-buy-commitment-response.json#/oneOf/0` | _flat |
| `MediaBuyCommitmentResponse2` | `adcp.types.media_buy.CommitmentError` | `media-buy/media-buy-commitment-response.json#/oneOf/1` | _flat |
| `MediaBuyCommitmentResponse3` | `adcp.types.media_buy.CommitmentSubmitted` | `media-buy/media-buy-commitment-response.json#/oneOf/2` | _flat |
| `MediaBuyCommitmentResponseCompleted` | `adcp.types.core.MediaBuyCommitmentResponseCompleted` | `core/async-response-data.json#/anyOf/10` | _flat |
| `MediaBuyCommitmentResponseFailed` | `adcp.types.core.MediaBuyCommitmentResponseFailed` | `core/async-response-data.json#/anyOf/10` | _flat |
| `MediaBuyCommitmentResponseSubmitted` | `adcp.types.core.MediaBuyCommitmentResponseSubmitted` | `core/async-response-data.json#/anyOf/10` | _flat |
| `MediaBuyDeliveryWebhookResult` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResult` | `media-buy/media-buy-delivery-webhook-result.json#` | _adapter |
| `MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItem` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItem` | `media-buy/media-buy-delivery-webhook-result.json#/properties/media_buy_deliveries/items` | _flat |
| `MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemByPackageItem` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemByPackageItem` | `media-buy/media-buy-delivery-webhook-result.json#/properties/media_buy_deliveries/items/properties/by_package/items` | _flat |
| `MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemTotals` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResultMediaBuyDeliveriesItemTotals` | `media-buy/media-buy-delivery-webhook-result.json#/properties/media_buy_deliveries/items/properties/totals` | _flat |
| `MediaBuyDeliveryWebhookResultReportingPeriod` | `adcp.types.media_buy.MediaBuyDeliveryWebhookResultReportingPeriod` | `media-buy/media-buy-delivery-webhook-result.json#/properties/reporting_period` | _flat |
| `MediaBuyFeatures` | `adcp.types.core.MediaBuyFeatures` | `core/media-buy-features.json#` | _adapter |
| `MediaBuyFrequencyCap` | `adcp.types.core.MediaBuyFrequencyCap` | `core/media-buy-frequency-cap.json#` | _flat |
| `MediaBuyFrequencyCapCapability` | `adcp.types.core.MediaBuyFrequencyCapCapability` | `core/media-buy-frequency-cap-capability.json#` | _flat |
| `MediaBuyFrequencyCapControlMode` | `adcp.types.enums.MediaBuyFrequencyCapControlMode` | `enums/media-buy-frequency-cap-control-mode.json#` | _flat |
| `MediaBuyFrequencyCapRequirement` | `adcp.types.core.MediaBuyFrequencyCapRequirement` | `core/media-buy-frequency-cap-requirement.json#` | _flat |
| `MediaBuyFrequencyCapSupport` | `adcp.types.core.MediaBuyFrequencyCapSupport` | `core/media-buy-frequency-cap-support.json#` | _flat |
| `MediaBuyHealth` | `adcp.types.enums.MediaBuyHealth` | `enums/media-buy-health.json#` | _flat |
| `MediaBuyPackage` | `adcp.types.media_buy.GetMediaBuysResponseMediaBuysItemPackagesItem` | `media-buy/get-media-buys-response.json#/properties/media_buys/items/properties/packages/items` | _adapter |
| `MediaBuyStatus` | `adcp.types.enums.MediaBuyStatus` | `enums/media-buy-status.json#` | _adapter |
| `MediaBuyValidAction` | `adcp.types.enums.MediaBuyValidAction` | `enums/media-buy-valid-action.json#` | _adapter |
| `MediaChannel` | `adcp.types.enums.MediaChannel` | `enums/channels.json#` | _adapter |
| `MediaEventTrigger` | `adcp.types.formats.MediaEventTrigger` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/5` | _flat |
| `MediaImage` | `adcp.types.core.MediaImage` | `core/assets/card-asset.json#/properties/media/oneOf/0` | _flat |
| `MediaVideo` | `adcp.types.core.MediaVideo` | `core/assets/card-asset.json#/properties/media/oneOf/1` | _flat |
| `MemberAgentTypeInput` | `adcp.types.enums.BrandAgentType` | `enums/brand-agent-type.json#` | unattributed |
| `Messaging` | `adcp.types.core.CreativeBriefMessaging` | `core/creative-brief.json#/properties/messaging` | legacy_names |
| `Metadata` | `adcp.types.content_standards.ArtifactMetadata` | `content-standards/artifact.json#/properties/metadata` | _adapter |
| `Method` | `adcp.types.common.HTTPMethod` | `enums/http-method.json#` | _adapter |
| `MetricOptimization` | `adcp.types.core.ProductMetricOptimization` | `core/product.json#/properties/metric_optimization` | legacy_names |
| `MetricScope` | `adcp.types.enums.MetricScope` | `enums/metric-scope.json#` | _flat |
| `MetricTargetCostPer` | `adcp.types.core.MetricTargetCostPer` | `core/optimization-goal.json#/oneOf/0/properties/target/oneOf/0` | _flat |
| `MetricTargetThresholdRate` | `adcp.types.core.MetricTargetThresholdRate` | `core/optimization-goal.json#/oneOf/0/properties/target/oneOf/1` | _flat |
| `MetricType` | `adcp.types.enums.MetricType` | `enums/metric-type.json#` | _adapter |
| `MetroAreaSystem` | `adcp.types.enums.MetroAreaSystem` | `enums/metro-system.json#` | _flat |
| `MetroRequirement1` | `adcp.types.core.MetroRequirementSystems` | `core/targeting-overlay-requirements.json#/definitions/metroRequirement/anyOf/1` | _flat |
| `MetroRequirementSystems` | `adcp.types.core.MetroRequirementSystems` | `core/targeting-overlay-requirements.json#/definitions/metroRequirement/anyOf/1` | _flat |
| `MetroSupport1` | `adcp.types.core.MetroSupportSystems` | `core/targeting-overlay-support.json#/definitions/metroSupport/anyOf/1` | _flat |
| `MetroSupportSystems` | `adcp.types.core.MetroSupportSystems` | `core/targeting-overlay-support.json#/definitions/metroSupport/anyOf/1` | _flat |
| `Mileage` | `adcp.types.core.VehicleItemMileage` | `core/vehicle-item.json#/properties/mileage` | legacy_names |
| `MissingMetric` | `adcp.types.core.MissingMetric` | `core/missing-metric.json#` | _adapter |
| `MissingMetric1` | `adcp.types.common.ObjScopeMetricIdQualifier` | `core/missing-metric.json#/oneOf/0` | _flat |
| `MissingMetric2` | `adcp.types.core.MissingMetricVendor` | `core/missing-metric.json#/oneOf/1` | _flat |
| `MissingMetricVendor` | `adcp.types.core.MissingMetricVendor` | `core/missing-metric.json#/oneOf/1` | _flat |
| `MixTargets` | `adcp.types.governance.SyncPlansRequestPlansItemChannelsMixTargetsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels/properties/mix_targets/additionalProperties` | _flat |
| `Modalities` | `adcp.types.sponsored_intelligence.SICapabilitiesModalities` | `sponsored-intelligence/si-capabilities.json#/properties/modalities` | legacy_names |
| `ModuleType` | `adcp.types.enums.JavaScriptModuleType` | `enums/javascript-module-type.json#` | _adapter |
| `Money` | `adcp.types.common.MediaBuyChangeTermConstraintsMoney` | `media-buy/change-term-constraints.json#/definitions/money` | legacy_names |
| `MoovAtomPosition` | `adcp.types.enums.MoovAtomPosition` | `enums/moov-atom-position.json#` | _flat |
| `MultiSuccess` | `adcp.types.core.MultiSuccess` | `core/async-response-data.json#/anyOf/27` | _flat |
| `Name` | `adcp.types.brand.Name` | `brand.json#/definitions/color_ref/oneOf/0` | _flat |
| `NamedFormatManifest` | `adcp.types.core.NamedFormatManifest` | `core/creative-manifest.json#/oneOf/0` | _flat · **BRANCH** |
| `NativeCommitEvidence` | `adcp.types.core.ReportingVerificationNativeCommitEvidence` | `core/reporting-verification.json#/properties/native_commit_evidence` | legacy_names |
| `NativeInFeedFormatDeclaration` | `adcp.types.core.NativeInFeedFormatDeclaration` | `core/product-format-declaration.json#/oneOf/10` | _flat |
| `NegativeKeyword` | `adcp.types.common.NegativeKeyword` | `core/negative-keyword.json#` | _flat |
| `NegativeKeywords` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargetingNegativeKeywords` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting/properties/negative_keywords` | legacy_names |
| `NegativeKeywordsAddItem` | `adcp.types.common.NegativeKeyword` | `core/negative-keyword.json#` | legacy_names |
| `NegativeKeywordsRemoveItem` | `adcp.types.common.NegativeKeyword` | `core/negative-keyword.json#` | legacy_names |
| `NotificationAuthentication` | `adcp.types.core.NotificationConfigAuthentication` | `core/notification-config.json#/properties/authentication` | _adapter |
| `NotificationConfig` | `adcp.types.core.NotificationConfig` | `core/notification-config.json#` | _adapter |
| `NotificationConfigAuthentication` | `adcp.types.core.NotificationConfigAuthentication` | `core/notification-config.json#/properties/authentication` | _flat |
| `NotificationType` | `adcp.types.enums.NotificationType` | `enums/notification-type.json#` | _adapter |
| `Notifications` | `adcp.types.protocol.CapabilityChangeNotificationsSupported` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/capability_changes/properties/notifications/oneOf/0` | _flat |
| `Notifications2` | `adcp.types.protocol.AccountNotificationsSupported` | `protocol/get-adcp-capabilities-response.json#/properties/account/properties/notifications/oneOf/0` | _flat |
| `Numeric` | `adcp.types.media_buy.Numeric` | `media-buy/build-creative-request.json#/properties/signal_conditions/items/allOf/0` | _flat |
| `Oauth` | `adcp.types.protocol.GetAdCPCapabilitiesResponseOauth` | `protocol/get-adcp-capabilities-response.json#/properties/oauth` | legacy_names |
| `ObjAllValues` | `adcp.types.core.ObjAllValues` | `core/geo-region-support.json#/properties/countries/additionalProperties/anyOf/0` | _flat |
| `ObjErrorsContextExt` | `adcp.types.content_standards.ObjErrorsContextExt` | `content-standards/calibrate-content-response.json#/oneOf/1` | _flat |
| `ObjScopeAsk` | `adcp.types.media_buy.ObjScopeAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/0` | _flat |
| `ObjScopeMetricIdQualifier` | `adcp.types.common.ObjScopeMetricIdQualifier` | `core/missing-metric.json#/oneOf/0` | _flat |
| `ObjScopeProductIdActionAsk` | `adcp.types.media_buy.ObjScopeProductIdActionAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/1` | _flat |
| `ObjScopeProposalIdActionAsk` | `adcp.types.media_buy.ObjScopeProposalIdActionAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/2` | _flat |
| `ObjTypeValueLanguage` | `adcp.types.content_standards.ObjTypeValueLanguage` | `content-standards/create-content-standards-request.json#/properties/calibration_exemplars/properties/fail/items/oneOf/0` | _flat |
| `ObjValues` | `adcp.types.core.ObjValues` | `core/geo-region-support.json#/properties/countries/additionalProperties/anyOf/1` | _flat |
| `ObligationCounts` | `adcp.types.media_buy.SuccessfulLookupObligationCounts` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/obligation_counts` | _adapter |
| `Offer` | `adcp.types.trusted_match.Offer` | `trusted-match/offer.json#` | _adapter |
| `OfferPrice` | `adcp.types.trusted_match.OfferPrice` | `trusted-match/offer-price.json#` | _adapter |
| `Offering` | `adcp.types.core.Offering` | `core/offering.json#` | _adapter |
| `OfferingAssetConstraint` | `adcp.types.core.OfferingAssetConstraint` | `core/requirements/offering-asset-constraint.json#` | _adapter |
| `OfferingAssetGroup` | `adcp.types.core.OfferingAssetGroup` | `core/offering-asset-group.json#` | _adapter |
| `OfferingAssetGroupItemsItem` | `adcp.types.core.OfferingAssetGroupItemsItem` | `core/offering-asset-group.json#/properties/items/items` | _flat |
| `OfferingAvailabilityStatus` | `adcp.types.enums.OfferingAvailabilityStatus` | `enums/offering-availability-status.json#` | _flat |
| `OfferingGeoTargets` | `adcp.types.core.OfferingGeoTargets` | `core/offering.json#/properties/geo_targets` | _flat |
| `OfferingGeoTargetsMetrosItem` | `adcp.types.core.OfferingGeoTargetsMetrosItem` | `core/offering.json#/properties/geo_targets/properties/metros/items` | _flat |
| `OohMetrics` | `adcp.types.core.DeliveryMetricsOohMetrics` | `core/delivery-metrics.json#/properties/ooh_metrics` | legacy_names |
| `Opaque` | `adcp.types.error_details.Opaque` | `error-details/governance-agent-not-accepted.json#/oneOf/1` | _flat |
| `OperationalFailure` | `adcp.types.media_buy.OperationalFailure` | `media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/1` | _flat |
| `OperationsContact` | `adcp.types.core.ReportingDeliveryCapabilitiesOperationsContact` | `core/reporting-delivery-capabilities.json#/properties/operations_contact` | _adapter |
| `OperatorIdentity` | `adcp.types.core.OperatorIdentity` | `core/operator-identity.json#` | _flat |
| `OperatorUnit` | `adcp.types.core.OperatorUnit` | `core/operator-unit.json#` | _flat |
| `OpportunityContext` | `adcp.types.core.OpportunityContext` | `core/opportunity-context.json#` | _flat |
| `OptimizationGoal` | `adcp.types.core.OptimizationGoal` | `core/optimization-goal.json#` | _adapter |
| `OptimizationGoal1` | `adcp.types.core.BudgetAllocationFixed` | `core/budget-allocation.json#/oneOf/0` | legacy_names |
| `OptimizationGoal2` | `adcp.types.core.BudgetAllocationFixed` | `core/budget-allocation.json#/oneOf/0` | legacy_names |
| `OptimizationGoal3` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | legacy_names |
| `OptimizationGoal4` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | legacy_names |
| `OptimizationGoalEvent` | `adcp.types.core.OptimizationGoalEvent` | `core/optimization-goal.json#/oneOf/1` | _flat |
| `OptimizationGoalEventEventSourcesItem` | `adcp.types.core.OptimizationGoalEventEventSourcesItem` | `core/optimization-goal.json#/oneOf/1/properties/event_sources/items` | _flat |
| `OptimizationGoalEventTarget` | `adcp.types.core.OptimizationGoalEventTarget` | `core/optimization-goal.json#/oneOf/1/properties/target` | _flat |
| `OptimizationGoalMetricTarget` | `adcp.types.core.OptimizationGoalMetricTarget` | `core/optimization-goal.json#/oneOf/0/properties/target` | _flat |
| `OptimizationGoalMetricTargetFrequency` | `adcp.types.core.OptimizationGoalMetricTargetFrequency` | `core/optimization-goal.json#/oneOf/0/properties/target_frequency` | _flat |
| `OptimizationGoalVendorMetric` | `adcp.types.core.OptimizationGoalVendorMetric` | `core/optimization-goal.json#/oneOf/2` | _flat |
| `OptimizationGoalVendorMetricTarget` | `adcp.types.core.OptimizationGoalVendorMetricTarget` | `core/optimization-goal.json#/oneOf/2/properties/target` | _flat |
| `Option` | `adcp.types.core.TransformerParamOptionsItem` | `core/transformer-param.json#/properties/options/items` | _flat |
| `OrderingEncoding` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsOrderingEncoding` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/ordering_encoding` | legacy_names |
| `Origin` | `adcp.types.core.Origin` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items/oneOf/2` | _flat |
| `OriginalError` | `adcp.types.error_details.StaleResponseDetailsOriginalError` | `error-details/stale-response.json#/properties/original_error` | legacy_names |
| `OutcomeMeasurement` | `adcp.types.core.OutcomeMeasurement` | `core/outcome-measurement.json#` | _adapter |
| `OutcomeTarget` | `adcp.types.media_buy.OutcomeTarget` | `media-buy/outcome-target.json#` | _flat |
| `OutcomeTargetCostPer` | `adcp.types.core.OutcomeTargetCostPer` | `core/outcome-target-cost-per.json#` | _flat |
| `OutcomeTargetCostStrength` | `adcp.types.common.OutcomeTargetCostStrength` | `enums/outcome-target-cost-strength.json#` | _flat |
| `OutcomeTargetGoal` | `adcp.types.media_buy.OutcomeTargetGoal` | `media-buy/outcome-target.json#/properties/goal` | _flat |
| `OutcomeType` | `adcp.types.enums.OutcomeType` | `enums/outcome-type.json#` | _flat |
| `OutputFormat` | `adcp.types.enums.PreviewOutputFormat` | `enums/preview-output-format.json#` | _adapter |
| `Overlay` | `adcp.types.core.Overlay` | `core/overlay.json#` | _adapter |
| `OverlayBounds` | `adcp.types.core.OverlayBounds` | `core/overlay.json#/properties/bounds` | _flat |
| `OverlayVisual` | `adcp.types.core.OverlayVisual` | `core/overlay.json#/properties/visual` | _flat |
| `Pacing` | `adcp.types.enums.Pacing` | `enums/pacing.json#` | _adapter |
| `Package` | `adcp.types.core.Package` | `core/package.json#` | _adapter |
| `PackageCancellation` | `adcp.types.core.PackageCancellation` | `core/package.json#/properties/cancellation` | _flat |
| `PackageControl` | `adcp.types.media_buy.PackageControl` | `media-buy/package-control.json#` | _flat |
| `PackageCountChangeConstraints` | `adcp.types.media_buy.PackageCountConstraints` | `media-buy/change-term-constraints.json#/oneOf/2` | _adapter |
| `PackageCountConstraints` | `adcp.types.media_buy.PackageCountConstraints` | `media-buy/change-term-constraints.json#/oneOf/2` | _flat |
| `PackageDeliveryMetricValue` | `adcp.types.core.PackageDeliveryMetricValue` | `core/package-delivery-metric-value.json#` | _flat |
| `PackageDeliveryMetricValueQualifier` | `adcp.types.core.PackageDeliveryMetricValueQualifier` | `core/package-delivery-metric-value.json#/allOf/1/properties/qualifier` | _flat |
| `PackageFormatSnapshot` | `adcp.types.core.PackageFormatSnapshot` | `core/package-format-snapshot.json#` | _flat |
| `PackageFormatSnapshot1` | `adcp.types.core.ImageFormatDeclaration` | `core/product-format-declaration.json#/oneOf/0` | legacy_names |
| `PackageFormatSnapshot10` | `adcp.types.core.SponsoredPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/9` | legacy_names |
| `PackageFormatSnapshot11` | `adcp.types.core.NativeInFeedFormatDeclaration` | `core/product-format-declaration.json#/oneOf/10` | legacy_names |
| `PackageFormatSnapshot12` | `adcp.types.core.ResponsiveCreativeFormatDeclaration` | `core/product-format-declaration.json#/oneOf/11` | legacy_names |
| `PackageFormatSnapshot13` | `adcp.types.core.AgentPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/12` | legacy_names |
| `PackageFormatSnapshot14` | `adcp.types.core.SellerRenderedStatefulDisplayFormatDeclaration` | `core/product-format-declaration.json#/oneOf/13` | legacy_names |
| `PackageFormatSnapshot15` | `adcp.types.core.CoordinatedPlacementsFormatDeclaration` | `core/product-format-declaration.json#/oneOf/14` | legacy_names |
| `PackageFormatSnapshot16` | `adcp.types.core.CustomFormatDeclaration` | `core/product-format-declaration.json#/oneOf/15` | legacy_names |
| `PackageFormatSnapshot2` | `adcp.types.core.HTML5FormatDeclaration` | `core/product-format-declaration.json#/oneOf/1` | legacy_names |
| `PackageFormatSnapshot3` | `adcp.types.core.DisplayTagFormatDeclaration` | `core/product-format-declaration.json#/oneOf/2` | legacy_names |
| `PackageFormatSnapshot4` | `adcp.types.core.ImageCarouselFormatDeclaration` | `core/product-format-declaration.json#/oneOf/3` | legacy_names |
| `PackageFormatSnapshot5` | `adcp.types.core.HostedVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/4` | legacy_names |
| `PackageFormatSnapshot6` | `adcp.types.core.VASTVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/5` | legacy_names |
| `PackageFormatSnapshot7` | `adcp.types.core.HostedAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/6` | legacy_names |
| `PackageFormatSnapshot8` | `adcp.types.core.VASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/7` | legacy_names |
| `PackageFormatSnapshot9` | `adcp.types.core.DAASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/8` | legacy_names |
| `PackageFormatSnapshotCustom` | `adcp.types.core.PackageFormatSnapshotCustom` | `core/package-format-snapshot.json#/allOf/0` | _flat |
| `PackageFormatSnapshotImage` | `adcp.types.core.PackageFormatSnapshotImage` | `core/package-format-snapshot.json#/allOf/0` | _flat |
| `PackageFormatSnapshotPlacementRefsItem` | `adcp.types.core.PackageFormatSnapshotPlacementRefsItem` | `core/package-format-snapshot.json#/properties/placement_refs/items` | _flat |
| `PackageRequest` | `adcp.types.media_buy.PackageRequest` | `media-buy/package-request.json#` | _adapter |
| `PackageRequestCommittedMetricsItem` | `adcp.types.media_buy.PackageRequestCommittedMetricsItem` | `media-buy/package-request.json#/properties/committed_metrics/items` | _flat |
| `PackageSignalTargeting` | `adcp.types.core.PackageSignalTargeting` | `core/package-signal-targeting.json#` | _adapter |
| `PackageSignalTargeting1` | `adcp.types.core.SignalTargetingExpressionBinary` | `core/signal-targeting-expression.json#/oneOf/0` | legacy_names |
| `PackageSignalTargeting2` | `adcp.types.core.SignalTargetingExpressionCategorical` | `core/signal-targeting-expression.json#/oneOf/1` | legacy_names |
| `PackageSignalTargeting3` | `adcp.types.core.SignalTargetingExpressionNumeric` | `core/signal-targeting-expression.json#/oneOf/2` | legacy_names |
| `PackageSignalTargeting4` | `adcp.types.core.PackageSignalTargeting` | `core/package-signal-targeting.json#` | legacy_names |
| `PackageSignalTargetingBinary` | `adcp.types.core.PackageSignalTargetingBinary` | `core/package-signal-targeting.json#/allOf/0` | _flat |
| `PackageSignalTargetingCategorical` | `adcp.types.core.PackageSignalTargetingCategorical` | `core/package-signal-targeting.json#/allOf/0` | _flat |
| `PackageSignalTargetingGroup` | `adcp.types.core.PackageSignalTargetingGroup` | `core/package-signal-targeting-group.json#` | _adapter |
| `PackageSignalTargetingGroups` | `adcp.types.core.PackageSignalTargetingGroups` | `core/package-signal-targeting-groups.json#` | _adapter |
| `PackageSignalTargetingNumeric` | `adcp.types.core.PackageSignalTargetingNumeric` | `core/package-signal-targeting.json#/allOf/0` | _flat |
| `PackageTargetingResolution` | `adcp.types.core.PackageTargetingResolution` | `core/package-targeting-resolution.json#` | _flat |
| `PackageUpdate` | `adcp.types.media_buy.PackageUpdate` | `media-buy/package-update.json#` | _adapter |
| `Pagination` | `adcp.types.common.GetCollectionListRequestPagination` | `collection/get-collection-list-request.json#/properties/pagination` | _adapter |
| `PaginationRequest` | `adcp.types.core.PaginationRequest` | `core/pagination-request.json#` | _adapter |
| `PaginationResponse` | `adcp.types.core.PaginationResponse` | `core/pagination-response.json#` | _adapter |
| `PairedRedirect` | `adcp.types.core.PairedRedirect` | `core/assets/display-tag-asset.json#/oneOf/2` | _flat |
| `PairedRedirectMacroDeclarationsItem` | `adcp.types.core.PairedRedirectMacroDeclarationsItem` | `core/assets/display-tag-asset.json#/oneOf/2/properties/macro_declarations/items` | _flat |
| `PairedRedirectMacroDeclarationsItemLocation` | `adcp.types.core.PairedRedirectMacroDeclarationsItemLocation` | `core/assets/display-tag-asset.json#/oneOf/2/properties/macro_declarations/items/allOf/1/properties/location` | _flat |
| `Panel` | `adcp.types.core.DeliveryMetricsOohMetricsPanelsItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/panels/items` | _flat |
| `ParameterMapping` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV2ParameterMappingsItem` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v2/properties/parameter_mappings/items` | _flat |
| `Parameters` | `adcp.types.pricing_options.CPPPricingOptionParameters` | `pricing-options/cpp-option.json#/properties/parameters` | _adapter |
| `ParametersFromFormatId` | `adcp.types.core.ParametersFromFormatId` | `core/format.json#/properties/renders/items/oneOf/1` | _flat |
| `Params10` | `adcp.types.formats.CanonicalFormatNativeInFeed` | `formats/canonical/native_in_feed.json#` | legacy_names |
| `Params11` | `adcp.types.formats.CanonicalFormatResponsiveCreative` | `formats/canonical/responsive_creative.json#` | legacy_names |
| `Params12` | `adcp.types.formats.CanonicalFormatAgentPlacementAISurfaceSponsoredPlacement` | `formats/canonical/agent_placement.json#` | legacy_names |
| `Params13` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplay` | `formats/canonical/seller_rendered_stateful_display.json#` | legacy_names |
| `Params2` | `adcp.types.formats.CanonicalFormatHTML5Banner` | `formats/canonical/html5.json#` | legacy_names |
| `Params3` | `adcp.types.formats.CanonicalFormatDisplayTag` | `formats/canonical/display_tag.json#` | legacy_names |
| `Params4` | `adcp.types.formats.CanonicalFormatImageCarousel` | `formats/canonical/image_carousel.json#` | legacy_names |
| `Params5` | `adcp.types.formats.CanonicalFormatHostedVideo` | `formats/canonical/video_hosted.json#` | legacy_names |
| `Params6` | `adcp.types.formats.CanonicalFormatVASTVideo` | `formats/canonical/video_vast.json#` | legacy_names |
| `Params7` | `adcp.types.formats.CanonicalFormatHostedAudio` | `formats/canonical/audio_hosted.json#` | legacy_names |
| `Params8` | `adcp.types.formats.CanonicalFormatDAASTAudio` | `formats/canonical/audio_daast.json#` | legacy_names |
| `Params9` | `adcp.types.formats.CanonicalFormatSponsoredPlacementRetailMediaCatalogDriven` | `formats/canonical/sponsored_placement.json#` | legacy_names |
| `Partial` | `adcp.types.media_buy.Partial` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/1` | _flat |
| `PartialFailure` | `adcp.types.media_buy.LogEventSuccessPartialFailuresItem` | `media-buy/log-event-response.json#/oneOf/0/properties/partial_failures/items` | _flat |
| `PartialProposalsItem` | `adcp.types.media_buy.PartialProposalsItem` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/0/properties/proposals/items` | _flat |
| `PayingPrincipal` | `adcp.types.sponsored_intelligence.SISponsoredContextPayingPrincipal` | `sponsored-intelligence/si-sponsored-context.json#/properties/paying_principal` | legacy_names |
| `Payload` | `adcp.types.core.WholesaleFeedEventProductPricedProductPayload` | `core/wholesale-feed-event.json#/oneOf/2/properties/payload` | _flat |
| `Payload1` | `adcp.types.core.RegistryEventPropertyStalePropertyPayload` | `core/registry-event.json#/oneOf/3/properties/payload` | _flat |
| `Payload10` | `adcp.types.core.AgentDiscoveredAgent` | `core/registry-event.json#/oneOf/9` | legacy_names |
| `Payload11` | `adcp.types.core.AgentRemovedAgent` | `core/registry-event.json#/oneOf/10` | legacy_names |
| `Payload12` | `adcp.types.core.RegistryEventAuthorizationPayload` | `core/registry-event.json#/$defs/authorizationPayload` | legacy_names |
| `Payload13` | `adcp.types.core.RegistryEventAuthorizationPayload` | `core/registry-event.json#/$defs/authorizationPayload` | legacy_names |
| `Payload14` | `adcp.types.core.RegistryEventAuthorizationPayload` | `core/registry-event.json#/$defs/authorizationPayload` | legacy_names |
| `Payload17` | `adcp.types.core.WholesaleFeedEventProductCreatedProductPayload` | `core/wholesale-feed-event.json#/oneOf/0/properties/payload` | _flat |
| `Payload18` | `adcp.types.core.WholesaleFeedEventProductUpdatedProductPayload` | `core/wholesale-feed-event.json#/oneOf/1/properties/payload` | _flat |
| `Payload2` | `adcp.types.core.RegistryEventPropertyReactivatedPropertyPayload` | `core/registry-event.json#/oneOf/4/properties/payload` | _flat |
| `Payload20` | `adcp.types.core.WholesaleFeedEventProductRemovedProductPayload` | `core/wholesale-feed-event.json#/oneOf/3/properties/payload` | _flat |
| `Payload21` | `adcp.types.core.WholesaleFeedEventSignalCreatedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/4/properties/payload` | _flat |
| `Payload22` | `adcp.types.core.WholesaleFeedEventSignalUpdatedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/5/properties/payload` | _flat |
| `Payload23` | `adcp.types.core.WholesaleFeedEventSignalPricedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/6/properties/payload` | _flat |
| `Payload24` | `adcp.types.core.WholesaleFeedEventSignalRemovedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/7/properties/payload` | _flat |
| `Payload25` | `adcp.types.core.WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload` | `core/wholesale-feed-event.json#/oneOf/8/properties/payload` | legacy_names |
| `Payload3` | `adcp.types.core.PropertyMergedProperty` | `core/registry-event.json#/oneOf/2` | legacy_names |
| `Payload4` | `adcp.types.core.PropertyStaleProperty` | `core/registry-event.json#/oneOf/3` | legacy_names |
| `Payload5` | `adcp.types.core.RegistryEventAgentRemovedAgentPayload` | `core/registry-event.json#/oneOf/10/properties/payload` | _flat |
| `Payload6` | `adcp.types.core.RegistryEventAgentProfileUpdatedAgentPayload` | `core/registry-event.json#/oneOf/11/properties/payload` | _flat |
| `Payload7` | `adcp.types.core.RegistryEventCompliancePayload` | `core/registry-event.json#/$defs/compliancePayload` | legacy_names |
| `Payload8` | `adcp.types.core.RegistryEventAgentVerificationEarnedAgentPayload` | `core/registry-event.json#/oneOf/13/properties/payload` | _flat |
| `Payload9` | `adcp.types.core.RegistryEventAgentVerificationLostAgentPayload` | `core/registry-event.json#/oneOf/14/properties/payload` | _flat |
| `PaymentTerms` | `adcp.types.enums.PaymentTerms` | `enums/payment-terms.json#` | _adapter |
| `PerAdSpend` | `adcp.types.core.PerAdSpend` | `core/optimization-goal.json#/oneOf/1/properties/target/oneOf/1` | _flat |
| `PerLeaf` | `adcp.types.media_buy.BuildCreativeEstimateEstimatePerLeafItem` | `media-buy/build-creative-response.json#/oneOf/3/properties/estimate/properties/per_leaf/items` | _flat |
| `PerUnit` | `adcp.types.core.PerUnit` | `core/vendor-pricing-option.json#/allOf/1` | _flat |
| `PerUnitPricing` | `adcp.types.core.PerUnitPricing` | `core/signal-pricing.json#/oneOf/3` | _flat |
| `PerUnitVendorPricingOption` | `adcp.types.core.PerUnit` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `PercentOfMedia` | `adcp.types.core.PercentOfMedia` | `core/vendor-pricing-option.json#/allOf/1` | _flat |
| `PercentOfMediaPricing` | `adcp.types.core.PercentOfMediaPricing` | `core/signal-pricing.json#/oneOf/1` | _flat |
| `PercentOfMediaVendorPricingOption` | `adcp.types.core.PercentOfMedia` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `Performance` | `adcp.types.core.PerformanceFeedback` | `core/performance-feedback.json#` | _adapter |
| `PerformanceBaseline` | `adcp.types.enums.PerformanceBaseline` | `enums/performance-baseline.json#` | _flat |
| `PerformanceFeedback` | `adcp.types.core.PerformanceFeedback` | `core/performance-feedback.json#` | _adapter |
| `PerformanceFeedbackAssertion` | `adcp.types.core.PerformanceFeedbackAssertion` | `core/performance-feedback-assertion.json#` | _flat |
| `PerformanceFeedbackAssertionEvidence` | `adcp.types.core.PerformanceFeedbackAssertionEvidence` | `core/performance-feedback-assertion.json#/properties/evidence` | _flat |
| `PerformanceFeedbackAssertionEvidenceConfidenceInterval` | `adcp.types.core.PerformanceFeedbackAssertionEvidenceConfidenceInterval` | `core/performance-feedback-assertion.json#/properties/evidence/properties/confidence_interval` | _flat |
| `PerformanceFeedbackMetric` | `adcp.types.core.PerformanceFeedbackMetric` | `core/performance-feedback-metric.json#` | _flat |
| `PerformanceFeedbackMetric1` | `adcp.types.core.PerformanceFeedbackMetricStandard` | `core/performance-feedback-metric.json#/oneOf/0` | _flat |
| `PerformanceFeedbackMetric2` | `adcp.types.core.PerformanceFeedbackMetricVendor` | `core/performance-feedback-metric.json#/oneOf/1` | _flat |
| `PerformanceFeedbackMetricStandard` | `adcp.types.core.PerformanceFeedbackMetricStandard` | `core/performance-feedback-metric.json#/oneOf/0` | _flat |
| `PerformanceFeedbackMetricVendor` | `adcp.types.core.PerformanceFeedbackMetricVendor` | `core/performance-feedback-metric.json#/oneOf/1` | _flat |
| `PerformanceStandard` | `adcp.types.core.PerformanceStandard` | `core/performance-standard.json#` | _flat |
| `PerformanceStandardMetric` | `adcp.types.enums.PerformanceStandardMetric` | `enums/performance-standard-metric.json#` | _flat |
| `Period` | `adcp.types.core.ReportingConsumerStatusPeriod` | `core/reporting-consumer-status.json#/properties/period` | _flat |
| `PeriodsView` | `adcp.types.media_buy.PeriodsView` | `media-buy/get-reporting-status-response.json#/oneOf/0/oneOf/1` | _flat |
| `PhysicalChecksums` | `adcp.types.core.SHA256PhysicalChecksum` | `core/reporting-verification.json#/properties/physical_checksums/items/oneOf/0` | _flat |
| `PhysicalChecksums1` | `adcp.types.core.SHA512PhysicalChecksum` | `core/reporting-verification.json#/properties/physical_checksums/items/oneOf/1` | _flat |
| `PixelTracker` | `adcp.types.core.PixelTracker` | `core/assets/asset-union.json#/oneOf/22` | _flat |
| `PixelTrackerAsset` | `adcp.types.core.PixelTrackerAsset` | `core/assets/pixel-tracker-asset.json#` | _adapter |
| `PixelTrackerEvent` | `adcp.types.enums.PixelTrackingEvent` | `enums/pixel-tracking-event.json#` | _adapter |
| `PixelTrackerImg` | `adcp.types.core.PixelTrackerImg` | `core/tracker-execution-selector.json#/oneOf/0` | _flat |
| `PixelTrackingEvent` | `adcp.types.enums.PixelTrackingEvent` | `enums/pixel-tracking-event.json#` | _adapter |
| `PlaceCatalogSupport` | `adcp.types.core.TargetingOverlaySupportPlaceCatalogSupport` | `core/targeting-overlay-support.json#/definitions/placeCatalogSupport` | legacy_names |
| `PlaceSupport` | `adcp.types.core.TargetingOverlaySupportPlaceSupport` | `core/targeting-overlay-support.json#/definitions/placeSupport` | legacy_names |
| `Placement` | `adcp.types.core.Placement` | `core/placement.json#` | _adapter |
| `PlacementDefinition` | `adcp.types.core.PlacementDefinition` | `core/placement-definition.json#` | _flat |
| `PlacementDefinitionIdentifiersItem` | `adcp.types.core.PlacementDefinitionIdentifiersItem` | `core/placement-definition.json#/properties/identifiers/items` | _flat |
| `PlacementDefinitionPublisherDoohPlacementAttributes` | `adcp.types.core.PlacementDefinitionPublisherDoohPlacementAttributes` | `core/placement-definition.json#/definitions/PublisherDoohPlacementAttributes` | _flat |
| `PlacementDefinitionPublisherDoohScreenResolution` | `adcp.types.core.PlacementDefinitionPublisherDoohScreenResolution` | `core/placement-definition.json#/definitions/PublisherDoohScreenResolution` | _flat |
| `PlacementDeliveryMetrics` | `adcp.types.core.PlacementDeliveryMetrics` | `core/placement-delivery-metrics.json#` | _flat |
| `PlacementEvidence` | `adcp.types.core.PlacementEvidence` | `core/placement-evidence.json#` | _flat |
| `PlacementForecastDimension` | `adcp.types.core.PlacementForecastDimension` | `core/forecast-dimension-placement.json#` | _flat |
| `PlacementIdentity` | `adcp.types.core.PlacementIdentity` | `core/placement-identity.json#` | _flat |
| `PlacementIdentity1` | `adcp.types.core.PublisherCatalogPlacementIdentity` | `core/placement-identity.json#/oneOf/0` | _flat |
| `PlacementIdentity2` | `adcp.types.core.SellerInlinePlacementIdentity` | `core/placement-identity.json#/oneOf/1` | _flat |
| `PlacementPresentationDocument` | `adcp.types.core.PlacementPresentationDocument` | `core/placement-presentation.json#` | _adapter |
| `PlacementPresentationDocumentBoxDecoration` | `adcp.types.core.PlacementPresentationDocumentBoxDecoration` | `core/placement-presentation.json#/definitions/box_decoration` | _flat |
| `PlacementPresentationDocumentCanvas` | `adcp.types.core.PlacementPresentationDocumentCanvas` | `core/placement-presentation.json#/properties/canvas` | _flat |
| `PlacementPresentationDocumentCreativeSlot` | `adcp.types.core.PlacementPresentationDocumentCreativeSlot` | `core/placement-presentation.json#/properties/creative_slot` | _flat |
| `PlacementPresentationDocumentImageDecoration` | `adcp.types.core.PlacementPresentationDocumentImageDecoration` | `core/placement-presentation.json#/definitions/image_decoration` | _flat |
| `PlacementPresentationDocumentImageDecorationImageRef` | `adcp.types.core.PlacementPresentationDocumentImageDecorationImageRef` | `core/placement-presentation.json#/definitions/image_decoration/properties/image_ref` | _flat |
| `PlacementPresentationDocumentRectangle` | `adcp.types.core.PlacementPresentationDocumentRectangle` | `core/placement-presentation.json#/definitions/rectangle` | _flat |
| `PlacementPresentationDocumentTextDecoration` | `adcp.types.core.PlacementPresentationDocumentTextDecoration` | `core/placement-presentation.json#/definitions/text_decoration` | _flat |
| `PlacementPresentationReference` | `adcp.types.core.PlacementPresentationReference` | `core/presentation-ref.json#` | _adapter |
| `PlacementProductDoohPlacementAttributes` | `adcp.types.core.PlacementProductDoohPlacementAttributes` | `core/placement.json#/definitions/ProductDoohPlacementAttributes` | _flat |
| `PlacementProductDoohScreenResolution` | `adcp.types.core.PlacementProductDoohScreenResolution` | `core/placement.json#/definitions/ProductDoohScreenResolution` | _flat |
| `PlacementPropertyDeliveryMetrics` | `adcp.types.core.PlacementPropertyDeliveryMetrics` | `core/placement-property-delivery-metrics.json#` | _flat |
| `PlacementReference` | `adcp.types.core.PlacementReference` | `core/placement-ref.json#` | _adapter |
| `PlacementSelection` | `adcp.types.core.PlacementSelection` | `core/placement-selection.json#` | _flat |
| `PlacementSelection1` | `adcp.types.core.SelectedPlacements` | `core/placement-selection.json#/oneOf/0` | _flat |
| `PlacementSelection2` | `adcp.types.core.ProductDefaultPlacements` | `core/placement-selection.json#/oneOf/1` | _flat |
| `Placements` | `adcp.types.adagents.Placements` | `adagents.json#/oneOf/1/allOf/0/anyOf/3` | _flat |
| `PlannedDelivery` | `adcp.types.core.PlannedDelivery` | `core/planned-delivery.json#` | _flat |
| `PlannedDeliveryGeo` | `adcp.types.core.PlannedDeliveryGeo` | `core/planned-delivery.json#/properties/geo` | _flat |
| `PlatformDeployment` | `adcp.types.core.DeploymentPlatform` | `core/deployment.json#/oneOf/0` | _adapter |
| `PlatformDestination` | `adcp.types.core.DestinationPlatform` | `core/destination.json#/oneOf/0` | _adapter |
| `PlatformExtensionRef` | `adcp.types.core.PlatformExtensionReference` | `core/platform-extension-ref.json#` | legacy_names |
| `PlatformExtensionReference` | `adcp.types.core.PlatformExtensionReference` | `core/platform-extension-ref.json#` | _flat |
| `PlatformSegment` | `adcp.types.core.PlatformSegment` | `core/audience-source.json#/oneOf/1` | _flat |
| `Plz` | `adcp.types.core.Plz` | `core/postal-country-system.json#/anyOf/3` | _flat |
| `Point` | `adcp.types.core.SignalCoverageForecastPointsItem` | `core/signal-coverage-forecast.json#/properties/points/items` | _flat |
| `PolicyCategory` | `adcp.types.enums.PolicyCategory` | `enums/policy-category.json#` | _flat |
| `PolicyCategoryDefinition` | `adcp.types.governance.PolicyCategoryDefinition` | `governance/policy-category-definition.json#` | _flat |
| `PolicyCategoryDefinitionFacetsItem` | `adcp.types.governance.PolicyCategoryDefinitionFacetsItem` | `governance/policy-category-definition.json#/properties/facets/items` | _flat |
| `PolicyCategoryDefinitionRegulatoryFrameworksItem` | `adcp.types.governance.PolicyCategoryDefinitionRegulatoryFrameworksItem` | `governance/policy-category-definition.json#/properties/regulatory_frameworks/items` | _flat |
| `PolicyEnforcementLevel` | `adcp.types.enums.PolicyEnforcementLevel` | `enums/policy-enforcement.json#` | _flat |
| `PolicyEntry` | `adcp.types.governance.PolicyEntry` | `governance/policy-entry.json#` | _flat |
| `PolicyEntryExemplar` | `adcp.types.governance.PolicyEntryExemplar` | `governance/policy-entry.json#/$defs/exemplar` | _flat |
| `PolicyEntryExemplars` | `adcp.types.governance.PolicyEntryExemplars` | `governance/policy-entry.json#/properties/exemplars` | _flat |
| `PolicyEntryIssuer` | `adcp.types.governance.PolicyEntryIssuer` | `governance/policy-entry.json#/properties/issuer` | _flat |
| `PolicyProfile` | `adcp.types.core.BiddingPolicyCapabilityPolicyProfile` | `core/bidding-policy-capability.json#/definitions/policy_profile` | legacy_names |
| `PolicyRef` | `adcp.types.media_buy.AcceptancePolicyProfilePolicyRefsItem` | `media-buy/acceptance-policy-profile.json#/properties/policy_refs/items` | _flat |
| `PolicyReference` | `adcp.types.governance.PolicyReference` | `governance/policy-ref.json#` | _flat |
| `PolicyViolationDetails` | `adcp.types.error_details.PolicyViolationDetails` | `error-details/policy-violation.json#` | _adapter |
| `PositivePostalAreaSupport` | `adcp.types.core.PositivePostalAreaSupport` | `core/positive-postal-area-support.json#` | _flat |
| `PostalArea` | `adcp.types.core.PostalArea` | `core/postal-area.json#` | _adapter |
| `PostalArea112` | `adcp.types.core.PostalAreaUS` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea113` | `adcp.types.core.PostalAreaGB` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea114` | `adcp.types.core.PostalAreaCA` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea115` | `adcp.types.core.PostalAreaPlz` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea116` | `adcp.types.core.PostalAreaFRCodePostal` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea117` | `adcp.types.core.PostalAreaAUPostcode` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea118` | `adcp.types.core.PostalAreaBRCep` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea119` | `adcp.types.core.PostalAreaINPin` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea120` | `adcp.types.core.PostalAreaZAPostalCode` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalArea2` | `adcp.types.core.PostalAreaWithFusedSystem` | `core/postal-area.json#/anyOf/1` | _flat |
| `PostalAreaAUPostcode` | `adcp.types.core.PostalAreaAUPostcode` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaBRCep` | `adcp.types.core.PostalAreaBRCep` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaCA` | `adcp.types.core.PostalAreaCA` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaCountrySystem` | `adcp.types.core.PostalAreaCountrySystem` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaFRCodePostal` | `adcp.types.core.PostalAreaFRCodePostal` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaGB` | `adcp.types.core.PostalAreaGB` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaINPin` | `adcp.types.core.PostalAreaINPin` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaPlz` | `adcp.types.core.PostalAreaPlz` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaSupport` | `adcp.types.core.PostalAreaSupport` | `core/postal-area-support.json#` | _flat |
| `PostalAreaUS` | `adcp.types.core.PostalAreaUS` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalAreaWithFusedSystem` | `adcp.types.core.PostalAreaWithFusedSystem` | `core/postal-area.json#/anyOf/1` | _flat |
| `PostalAreaZAPostalCode` | `adcp.types.core.PostalAreaZAPostalCode` | `core/postal-area.json#/anyOf/0/allOf/0` | _flat |
| `PostalCodeSystem` | `adcp.types.enums.PostalCodeSystem` | `enums/postal-system.json#` | _flat |
| `PostalCountrySystem` | `adcp.types.core.PostalCountrySystem` | `core/postal-country-system.json#` | _flat |
| `PostalCountrySystem1` | `adcp.types.core.US` | `core/postal-country-system.json#/anyOf/0` | _flat |
| `PostalCountrySystem10` | `adcp.types.core.BRCep` | `core/postal-country-system.json#/anyOf/6` | legacy_names |
| `PostalCountrySystem2` | `adcp.types.core.GB` | `core/postal-country-system.json#/anyOf/1` | _flat |
| `PostalCountrySystem3` | `adcp.types.core.CA` | `core/postal-country-system.json#/anyOf/2` | _flat |
| `PostalCountrySystem4` | `adcp.types.core.GB` | `core/postal-country-system.json#/anyOf/1` | legacy_names |
| `PostalCountrySystem5` | `adcp.types.core.CA` | `core/postal-country-system.json#/anyOf/2` | legacy_names |
| `PostalCountrySystem6` | `adcp.types.core.CA` | `core/postal-country-system.json#/anyOf/2` | legacy_names |
| `PostalCountrySystem7` | `adcp.types.core.Plz` | `core/postal-country-system.json#/anyOf/3` | legacy_names |
| `PostalCountrySystem8` | `adcp.types.core.FRCodePostal` | `core/postal-country-system.json#/anyOf/4` | legacy_names |
| `PostalCountrySystem9` | `adcp.types.core.AUPostcode` | `core/postal-country-system.json#/anyOf/5` | legacy_names |
| `Posting` | `adcp.types.core.DeliveryMetricsOohMetricsPostingsItem` | `core/delivery-metrics.json#/properties/ooh_metrics/properties/postings/items` | _flat |
| `Preview` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativePreview` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/preview` | legacy_names |
| `Preview2` | `adcp.types.media_buy.BuildCreativeSuccessPreviewPreviewsItem` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items` | _flat |
| `Preview3` | `adcp.types.creative.PreviewCreativeVariantResponsePreviewsItem` | `creative/preview-creative-response.json#/oneOf/2/properties/previews/items` | _flat |
| `Preview4` | `adcp.types.media_buy.BuildCreativeMultiSuccessPreviewPreviewsItem` | `media-buy/build-creative-response.json#/oneOf/1/properties/preview/properties/previews/items` | _flat |
| `PreviewAsset` | `adcp.types.brand.GetRightsSuccessRightsItemPreviewAssetsItem` | `brand/get-rights-response.json#/oneOf/0/properties/rights/items/properties/preview_assets/items` | _flat |
| `PreviewBatchResultError` | `adcp.types.creative.PreviewBatchResultError` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/oneOf/1` | _flat |
| `PreviewBatchResultSuccess` | `adcp.types.creative.PreviewBatchResultSuccess` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/oneOf/0` | _flat |
| `PreviewCreativeBatchResponse` | `adcp.types.creative.PreviewCreativeBatchResponse` | `creative/preview-creative-response.json#/oneOf/1` | _flat |
| `PreviewCreativeBatchResponseResultsItem` | `adcp.types.creative.PreviewCreativeBatchResponseResultsItem` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items` | _flat |
| `PreviewCreativeBatchResponseResultsItemResponse` | `adcp.types.creative.PreviewCreativeBatchResponseResultsItemResponse` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/properties/response` | _flat |
| `PreviewCreativeBatchResponseResultsItemResponsePreviewsItem` | `adcp.types.creative.PreviewCreativeBatchResponseResultsItemResponsePreviewsItem` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/properties/response/properties/previews/items` | _flat |
| `PreviewCreativeBatchResponseResultsItemResponsePreviewsItemInput` | `adcp.types.creative.PreviewCreativeBatchResponseResultsItemResponsePreviewsItemInput` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/properties/response/properties/previews/items/properties/input` | _flat |
| `PreviewCreativeRequest` | `adcp.types.creative.PreviewCreativeRequest` | `creative/preview-creative-request.json#` | _adapter |
| `PreviewCreativeRequestRequestsItem` | `adcp.types.creative.PreviewCreativeRequestRequestsItem` | `creative/preview-creative-request.json#/properties/requests/items` | _flat |
| `PreviewCreativeResponse` | `adcp.types.creative.PreviewCreativeResponse` | `creative/preview-creative-response.json#` | _flat |
| `PreviewCreativeResponse1` | `adcp.types.creative.PreviewCreativeSingleResponse` | `creative/preview-creative-response.json#/oneOf/0` | _adapter |
| `PreviewCreativeResponse2` | `adcp.types.creative.PreviewCreativeBatchResponse` | `creative/preview-creative-response.json#/oneOf/1` | _adapter |
| `PreviewCreativeResponse3` | `adcp.types.creative.PreviewCreativeVariantResponse` | `creative/preview-creative-response.json#/oneOf/2` | _adapter |
| `PreviewCreativeResponse4` | `adcp.types.creative.PreviewCreativeSubmitted` | `creative/preview-creative-response.json#/oneOf/3` | _adapter |
| `PreviewCreativeSingleResponse` | `adcp.types.creative.PreviewCreativeSingleResponse` | `creative/preview-creative-response.json#/oneOf/0` | _flat |
| `PreviewCreativeSingleResponsePreviewsItem` | `adcp.types.creative.PreviewCreativeSingleResponsePreviewsItem` | `creative/preview-creative-response.json#/oneOf/0/properties/previews/items` | _flat |
| `PreviewCreativeSingleResponsePreviewsItemInput` | `adcp.types.creative.PreviewCreativeSingleResponsePreviewsItemInput` | `creative/preview-creative-response.json#/oneOf/0/properties/previews/items/properties/input` | _flat |
| `PreviewCreativeSubmitted` | `adcp.types.creative.PreviewCreativeSubmitted` | `creative/preview-creative-response.json#/oneOf/3` | _flat |
| `PreviewCreativeVariantResponse` | `adcp.types.creative.PreviewCreativeVariantResponse` | `creative/preview-creative-response.json#/oneOf/2` | _flat |
| `PreviewCreativeVariantResponsePreviewsItem` | `adcp.types.creative.PreviewCreativeVariantResponsePreviewsItem` | `creative/preview-creative-response.json#/oneOf/2/properties/previews/items` | _flat |
| `PreviewInput` | `adcp.types.common.BuildCreativeSuccessPreviewPreviewsItemInput` | `media-buy/build-creative-response.json#/oneOf/0/properties/preview/properties/previews/items/properties/input` | legacy_names |
| `PreviewOutputFormat` | `adcp.types.enums.PreviewOutputFormat` | `enums/preview-output-format.json#` | _adapter |
| `PreviewRender` | `adcp.types.creative.PreviewRender` | `creative/preview-render.json#` | _adapter |
| `PreviewRender1` | `adcp.types.creative.Url` | `creative/preview-render.json#/oneOf/0` | _adapter |
| `PreviewRender2` | `adcp.types.creative.Html` | `creative/preview-render.json#/oneOf/1` | _adapter |
| `PreviewRender3` | `adcp.types.creative.Both` | `creative/preview-render.json#/oneOf/2` | _adapter |
| `PreviewRenderHtmlEmbedding` | `adcp.types.creative.PreviewRenderHtmlEmbedding` | `creative/preview-render.json#/oneOf/1/properties/embedding` | _flat |
| `PreviewRendererMetadata` | `adcp.types.core.PreviewRendererMetadata` | `core/preview-renderer-metadata.json#` | _adapter |
| `Price` | `adcp.types.core.Price` | `core/price.json#` | _flat |
| `PriceAdjustmentKind` | `adcp.types.enums.PriceAdjustmentKind` | `enums/adjustment-kind.json#` | _flat |
| `PriceBreakdown` | `adcp.types.pricing_options.PriceBreakdown` | `pricing-options/price-breakdown.json#` | _flat |
| `PriceBreakdownAdjustmentsItem` | `adcp.types.pricing_options.PriceBreakdownAdjustmentsItem` | `pricing-options/price-breakdown.json#/properties/adjustments/items` | _flat |
| `PriceGuidance` | `adcp.types.pricing_options.PriceGuidance` | `pricing-options/price-guidance.json#` | _adapter |
| `PricingModel` | `adcp.types.common.PricingModel` | `enums/pricing-model.json#` | _adapter |
| `PricingOption` | `adcp.types.core.PricingOption` | `core/pricing-option.json#` | _adapter |
| `PricingOptionCpm` | `adcp.types.core.PricingOptionCpm` | `core/pricing-option.json#/oneOf/0` | _flat |
| `PricingOptionTime` | `adcp.types.core.PricingOptionTime` | `core/pricing-option.json#/oneOf/9` | _flat |
| `PricingStructure` | `adcp.types.enums.PricingStructure` | `enums/pricing-structure.json#` | _flat |
| `Principal` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpPrincipal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/principal` | legacy_names |
| `PrincipalAppliedResult` | `adcp.types.protocol.AppliedPrincipalConfiguration` | `protocol/sync-principal-response.json#/properties/result/oneOf/0` | _adapter |
| `PrincipalChangedWebhook` | `adcp.types.core.PrincipalChangedWebhook` | `core/principal-changed-webhook.json#` | _adapter |
| `PrincipalConfiguration` | `adcp.types.protocol.SyncPrincipalRequestConfiguration` | `protocol/sync-principal-request.json#/properties/configuration` | _adapter |
| `PrincipalCurrentResult` | `adcp.types.protocol.CurrentPrincipalConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/0` | _adapter |
| `PrincipalDeclarationsState` | `adcp.types.core.PrincipalDeclarationsState` | `core/principal-declarations-state.json#` | _adapter |
| `PrincipalDeclarationsStateExclusionsItem` | `adcp.types.core.PrincipalDeclarationsStateExclusionsItem` | `core/principal-declarations-state.json#/properties/exclusions/items` | _flat |
| `PrincipalKind` | `adcp.types.enums.PrincipalKind` | `enums/principal-kind.json#` | _adapter |
| `PrincipalReadFailedResult` | `adcp.types.protocol.FailedPrincipalRead` | `protocol/get-principal-response.json#/properties/result/oneOf/3` | _adapter |
| `PrincipalRecognizedResult` | `adcp.types.protocol.RecognizedPrincipalWithoutStandingConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/1` | _adapter |
| `PrincipalState` | `adcp.types.core.PrincipalState` | `core/principal-state.json#` | _adapter |
| `PrincipalStateRetiredDestinationsItem` | `adcp.types.core.PrincipalStateRetiredDestinationsItem` | `core/principal-state.json#/properties/retired_destinations/items` | _flat |
| `PrincipalSyncFailedResult` | `adcp.types.protocol.FailedPrincipalSync` | `protocol/sync-principal-response.json#/properties/result/oneOf/2` | _adapter |
| `PrincipalUnconfiguredResult` | `adcp.types.protocol.GetPrincipalResponseResult` | `protocol/get-principal-response.json#/properties/result` | _adapter |
| `PrincipalValidatedResult` | `adcp.types.protocol.SyncPrincipalResponseResult` | `protocol/sync-principal-response.json#/properties/result` | _adapter |
| `PriorAuthorization` | `adcp.types.media_buy.PriorAuthorization` | `media-buy/acceptance-policy-requirement.json#/oneOf/6` | _flat |
| `PrivacyPolicyAcknowledged` | `adcp.types.sponsored_intelligence.SIIdentityPrivacyPolicyAcknowledged` | `sponsored-intelligence/si-identity.json#/properties/privacy_policy_acknowledged` | legacy_names |
| `ProducerIdentity` | `adcp.types.core.ReportingDeliveryOfferingMethodProducerIdentity` | `core/reporting-delivery-offering.json#/properties/method/properties/producer_identity` | legacy_names |
| `Product` | `adcp.types.core.Product` | `core/product.json#` | _adapter |
| `ProductAllocation` | `adcp.types.core.ProductAllocation` | `core/product-allocation.json#` | _adapter |
| `ProductAllowedAction` | `adcp.types.core.ProductAllowedAction` | `core/product-allowed-action.json#` | _adapter |
| `ProductAudienceActivation` | `adcp.types.core.ProductAudienceActivation` | `core/product.json#/properties/audience_activation` | _flat |
| `ProductAudienceEvidenceRequirements` | `adcp.types.core.ProductAudienceEvidenceRequirements` | `core/product-audience-evidence-requirements.json#` | _flat |
| `ProductAudienceEvidenceRequirementsAcceptedAttestationIssuersItem` | `adcp.types.core.ProductAudienceEvidenceRequirementsAcceptedAttestationIssuersItem` | `core/product-audience-evidence-requirements.json#/properties/accepted_attestation_issuers/items` | _flat |
| `ProductAudienceEvidenceRequirementsMaximumAge` | `adcp.types.core.ProductAudienceEvidenceRequirementsMaximumAge` | `core/product-audience-evidence-requirements.json#/properties/maximum_age` | _flat |
| `ProductCard` | `adcp.types.core.ProductProductCard` | `core/product.json#/properties/product_card` | _adapter |
| `ProductCardDetailed` | `adcp.types.core.ProductProductCardDetailed` | `core/product.json#/properties/product_card_detailed` | _adapter |
| `ProductCardReferenceAsset` | `adcp.types.core.ProductCardReferenceAsset` | `core/product-card-reference-asset.json#` | _flat |
| `ProductCardReferenceAssetAsset` | `adcp.types.core.ProductCardReferenceAssetAsset` | `core/product-card-reference-asset.json#/properties/asset` | _flat |
| `ProductCatalog` | `adcp.types.brand.BrandDiscoveryProductCatalog` | `brand.json#/definitions/product_catalog` | _adapter |
| `ProductCatalogMatch` | `adcp.types.core.ProductCatalogMatch` | `core/product.json#/properties/catalog_match` | _flat |
| `ProductChangeMap1` | `adcp.types.core.ProductChangeMapValue` | `core/product-change-map.json#` | _flat |
| `ProductChangeMapValue` | `adcp.types.core.ProductChangeMapValue` | `core/product-change-map.json#` | _flat |
| `ProductChanges` | `adcp.types.media_buy.ProductChanges` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/1` | _flat |
| `ProductConversionTracking` | `adcp.types.core.ProductConversionTracking` | `core/product.json#/properties/conversion_tracking` | _flat |
| `ProductCreatedProduct` | `adcp.types.core.ProductCreatedProduct` | `core/wholesale-feed-event.json#/oneOf/0` | _flat |
| `ProductDefaultCollections` | `adcp.types.core.ProductDefaultCollections` | `core/collection-selection.json#/oneOf/1` | _flat |
| `ProductDefaultPlacements` | `adcp.types.core.ProductDefaultPlacements` | `core/placement-selection.json#/oneOf/1` | _flat |
| `ProductDeliveryMeasurement` | `adcp.types.core.ProductDeliveryMeasurement` | `core/product.json#/properties/delivery_measurement` | _flat |
| `ProductDiscoveryCriteria` | `adcp.types.media_buy.ProductDiscoveryCriteria` | `media-buy/product-discovery-criteria.json#` | _flat |
| `ProductDiscoveryTargetingResolution` | `adcp.types.media_buy.ProductDiscoveryTargetingResolution` | `media-buy/get-products-targeting-resolution.json#` | _flat |
| `ProductDoohPlacementAttributes` | `adcp.types.core.PlacementProductDoohPlacementAttributes` | `core/placement.json#/definitions/ProductDoohPlacementAttributes` | legacy_names |
| `ProductDoohScreenResolution` | `adcp.types.core.PlacementProductDoohScreenResolution` | `core/placement.json#/definitions/ProductDoohScreenResolution` | legacy_names |
| `ProductExecutionRequirement` | `adcp.types.core.ProductExecutionRequirement` | `core/product-execution-requirement.json#` | _flat |
| `ProductExecutionRequirement1` | `adcp.types.core.EventSourceExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/0` | _flat |
| `ProductExecutionRequirement2` | `adcp.types.core.CatalogExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/1` | _flat |
| `ProductExecutionRequirement3` | `adcp.types.core.DownstreamConnectionExecutionRequirement` | `core/product-execution-requirement.json#/oneOf/2` | _flat |
| `ProductFilters` | `adcp.types.core.ProductFilters` | `core/product-filters.json#` | _adapter |
| `ProductFiltersAudienceActivationMethodsItem` | `adcp.types.core.ProductFiltersAudienceActivationMethodsItem` | `core/product-filters.json#/properties/audience_activation_methods/items` | _flat |
| `ProductFiltersGeoProximityItem` | `adcp.types.core.ProductFiltersGeoProximityItem` | `core/product-filters.json#/properties/geo_proximity/items` | _flat · **PAYLOAD** |
| `ProductFiltersGeoProximityItemGeometry` | `adcp.types.core.ProductFiltersGeoProximityItemGeometry` | `core/product-filters.json#/properties/geo_proximity/items/oneOf/2` | _flat · **BRANCH** |
| `ProductFiltersGeoProximityItemLatLngRadius` | `adcp.types.core.ProductFiltersGeoProximityItemLatLngRadius` | `core/product-filters.json#/properties/geo_proximity/items/oneOf/1` | _flat · **BRANCH** |
| `ProductFiltersGeoProximityItemLatLngTransportModeTravelTime` | `adcp.types.core.ProductFiltersGeoProximityItemLatLngTransportModeTravelTime` | `core/product-filters.json#/properties/geo_proximity/items/oneOf/0` | _flat · **BRANCH** |
| `ProductFiltersKeywordsItem` | `adcp.types.core.ProductFiltersKeywordsItem` | `core/product-filters.json#/properties/keywords/items` | _flat |
| `ProductFiltersMetrosItem` | `adcp.types.core.ProductFiltersMetrosItem` | `core/product-filters.json#/properties/metros/items` | _flat |
| `ProductFiltersRequiredGeoTargetingItem` | `adcp.types.core.ProductFiltersRequiredGeoTargetingItem` | `core/product-filters.json#/properties/required_geo_targeting/items` | _flat |
| `ProductFiltersRequiredVendorMetricsItem` | `adcp.types.core.ProductFiltersRequiredVendorMetricsItem` | `core/product-filters.json#/properties/required_vendor_metrics/items` | _flat |
| `ProductFiltersSignalTargetingItem` | `adcp.types.core.ProductFiltersSignalTargetingItem` | `core/product-filters.json#/properties/signal_targeting/items` | _flat |
| `ProductFiltersTrustedMatch` | `adcp.types.core.ProductFiltersTrustedMatch` | `core/product-filters.json#/properties/trusted_match` | _flat |
| `ProductFiltersTrustedMatchProvidersItem` | `adcp.types.core.ProductFiltersTrustedMatchProvidersItem` | `core/product-filters.json#/properties/trusted_match/properties/providers/items` | _flat |
| `ProductFormatDeclaration` | `adcp.types.core.ProductFormatDeclaration` | `core/product-format-declaration.json#` | _adapter |
| `ProductFormatDeclaration1` | `adcp.types.core.ImageFormatDeclaration` | `core/product-format-declaration.json#/oneOf/0` | _flat |
| `ProductFormatDeclaration10` | `adcp.types.core.SponsoredPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/9` | _flat |
| `ProductFormatDeclaration11` | `adcp.types.core.NativeInFeedFormatDeclaration` | `core/product-format-declaration.json#/oneOf/10` | _flat |
| `ProductFormatDeclaration12` | `adcp.types.core.ResponsiveCreativeFormatDeclaration` | `core/product-format-declaration.json#/oneOf/11` | _flat |
| `ProductFormatDeclaration13` | `adcp.types.core.AgentPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/12` | _flat |
| `ProductFormatDeclaration14` | `adcp.types.core.SellerRenderedStatefulDisplayFormatDeclaration` | `core/product-format-declaration.json#/oneOf/13` | _flat |
| `ProductFormatDeclaration15` | `adcp.types.core.CoordinatedPlacementsFormatDeclaration` | `core/product-format-declaration.json#/oneOf/14` | _flat |
| `ProductFormatDeclaration16` | `adcp.types.core.CustomFormatDeclaration` | `core/product-format-declaration.json#/oneOf/15` | _flat |
| `ProductFormatDeclaration2` | `adcp.types.core.HTML5FormatDeclaration` | `core/product-format-declaration.json#/oneOf/1` | _flat |
| `ProductFormatDeclaration3` | `adcp.types.core.DisplayTagFormatDeclaration` | `core/product-format-declaration.json#/oneOf/2` | _flat |
| `ProductFormatDeclaration4` | `adcp.types.core.ImageCarouselFormatDeclaration` | `core/product-format-declaration.json#/oneOf/3` | _flat |
| `ProductFormatDeclaration5` | `adcp.types.core.HostedVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/4` | _flat |
| `ProductFormatDeclaration6` | `adcp.types.core.VASTVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/5` | _flat |
| `ProductFormatDeclaration7` | `adcp.types.core.HostedAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/6` | _flat |
| `ProductFormatDeclaration8` | `adcp.types.core.VASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/7` | _flat |
| `ProductFormatDeclaration9` | `adcp.types.core.DAASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/8` | _flat |
| `ProductIdentity` | `adcp.types.core.ProductIdentity` | `core/product-identity.json#` | _flat |
| `ProductLocalFormatOptionReference` | `adcp.types.core.ProductLocalFormatOptionReference` | `core/format-option-ref.json#/oneOf/1` | _flat |
| `ProductMaterialSubmission` | `adcp.types.core.ProductMaterialSubmission` | `core/product.json#/properties/material_submission` | _flat |
| `ProductMediaBuySupport` | `adcp.types.core.ProductMediaBuySupport` | `core/media-buy-support.json#` | _flat |
| `ProductMediaBuySupportRequirements` | `adcp.types.core.ProductMediaBuySupportRequirements` | `core/media-buy-support-requirements.json#` | _flat |
| `ProductMetricOptimization` | `adcp.types.core.ProductMetricOptimization` | `core/product.json#/properties/metric_optimization` | _flat |
| `ProductOfferFilters` | `adcp.types.core.ProductOfferFilters` | `core/product-offer-filters.json#` | _flat |
| `ProductOfferFiltersAvailabilityHorizon` | `adcp.types.core.ProductOfferFiltersAvailabilityHorizon` | `core/product-offer-filters.json#/properties/availability_horizon` | _flat |
| `ProductOfferFiltersRequiredPerformanceStandardsItem` | `adcp.types.core.ProductOfferFiltersRequiredPerformanceStandardsItem` | `core/product-offer-filters.json#/properties/required_performance_standards/items` | _flat |
| `ProductOfferFiltersRequiredVendorMetricsItem` | `adcp.types.core.ProductOfferFiltersRequiredVendorMetricsItem` | `core/product-offer-filters.json#/properties/required_vendor_metrics/items` | _flat |
| `ProductPricedProduct` | `adcp.types.core.ProductPricedProduct` | `core/wholesale-feed-event.json#/oneOf/2` | _flat |
| `ProductProductCard` | `adcp.types.core.ProductProductCard` | `core/product.json#/properties/product_card` | _flat |
| `ProductProductCardDetailed` | `adcp.types.core.ProductProductCardDetailed` | `core/product.json#/properties/product_card_detailed` | _flat |
| `ProductProductCardDetailedSpecificationsItem` | `adcp.types.core.ProductProductCardDetailedSpecificationsItem` | `core/product.json#/properties/product_card_detailed/properties/specifications/items` | _flat |
| `ProductPurchase` | `adcp.types.media_buy.ProductPurchase` | `media-buy/product-purchase.json#` | _flat |
| `ProductPurchaseInput` | `adcp.types.media_buy.ProductPurchaseInput` | `media-buy/product-purchase-input.json#` | _flat |
| `ProductRefinementRequests` | `adcp.types.media_buy.ProductRefinementRequests` | `media-buy/product-refinement.json#` | _flat |
| `ProductRefinementRequests1` | `adcp.types.media_buy.ProductRefinementRequestsItem` | `media-buy/product-refinement.json#/items` | _adapter |
| `ProductRefinementRequests2` | `adcp.types.media_buy.ProductRefinementRequestsItemRequest` | `media-buy/product-refinement.json#/items/oneOf/0` | _flat |
| `ProductRefinementRequests3` | `adcp.types.media_buy.ProductRefinementRequestsItemProduct` | `media-buy/product-refinement.json#/items/oneOf/1` | _flat |
| `ProductRefinementRequests4` | `adcp.types.media_buy.ProductRefinementRequestsItemProposal` | `media-buy/product-refinement.json#/items/oneOf/2` | _flat |
| `ProductRefinementRequestsItem` | `adcp.types.media_buy.ProductRefinementRequestsItem` | `media-buy/product-refinement.json#/items` | _flat |
| `ProductRefinementRequestsItemProduct` | `adcp.types.media_buy.ProductRefinementRequestsItemProduct` | `media-buy/product-refinement.json#/items/oneOf/1` | _flat |
| `ProductRefinementRequestsItemProposal` | `adcp.types.media_buy.ProductRefinementRequestsItemProposal` | `media-buy/product-refinement.json#/items/oneOf/2` | _flat |
| `ProductRefinementRequestsItemRequest` | `adcp.types.media_buy.ProductRefinementRequestsItemRequest` | `media-buy/product-refinement.json#/items/oneOf/0` | _flat |
| `ProductRemovedProduct` | `adcp.types.core.ProductRemovedProduct` | `core/wholesale-feed-event.json#/oneOf/3` | _flat |
| `ProductResponseFields` | `adcp.types.media_buy.ProductResponseFields` | `media-buy/product-fields.json#` | _flat |
| `ProductSignalTargetingOption` | `adcp.types.core.ProductSignalTargetingOption` | `core/product-signal-targeting-option.json#` | _adapter |
| `ProductTarget` | `adcp.types.creative.ProductTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/1` | _flat |
| `ProductTargetingResolution` | `adcp.types.core.ProductTargetingResolution` | `core/product-targeting-resolution.json#` | _flat |
| `ProductTrustedMatch` | `adcp.types.core.ProductTrustedMatch` | `core/product.json#/properties/trusted_match` | _flat |
| `ProductTrustedMatchProvidersItem` | `adcp.types.core.ProductTrustedMatchProvidersItem` | `core/product.json#/properties/trusted_match/properties/providers/items` | _flat |
| `ProductUpdatedProduct` | `adcp.types.core.ProductUpdatedProduct` | `core/wholesale-feed-event.json#/oneOf/1` | _flat |
| `ProductionQuality` | `adcp.types.enums.ProductionQuality` | `enums/production-quality.json#` | _flat |
| `ProductsAvailableCompleted` | `adcp.types.media_buy.ProductsAvailableCompleted` | `media-buy/request-proposals-response.json#/anyOf/1` | _flat |
| `Properties` | `adcp.types.adagents.Properties` | `adagents.json#/oneOf/1/allOf/0/anyOf/2` | _flat |
| `Property` | `adcp.types.core.Property` | `core/property.json#` | _adapter |
| `PropertyCreatedProperty` | `adcp.types.core.PropertyCreatedProperty` | `core/registry-event.json#/oneOf/0` | _flat |
| `PropertyDeliveryMetrics` | `adcp.types.core.PropertyDeliveryMetrics` | `core/property-delivery-metrics.json#` | _flat |
| `PropertyError` | `adcp.types.property.PropertyError` | `property/property-error.json#` | _flat |
| `PropertyFeature` | `adcp.types.property.PropertyFeature` | `property/property-feature.json#` | _flat |
| `PropertyFeatureDefinition` | `adcp.types.property.PropertyFeatureDefinition` | `property/property-feature-definition.json#` | _flat |
| `PropertyFeatureDefinitionCoverage` | `adcp.types.property.PropertyFeatureDefinitionCoverage` | `property/property-feature-definition.json#/properties/coverage` | _flat |
| `PropertyFeatureResult` | `adcp.types.property.PropertyFeatureResult` | `property/property-feature-result.json#` | _flat |
| `PropertyFeatureValue` | `adcp.types.property.PropertyFeatureValue` | `property/property-feature-value.json#` | _flat |
| `PropertyIdActivationKey` | `adcp.types.core.SegmentId` | `core/activation-key.json#/oneOf/0` | _adapter |
| `PropertyIdentifierTypes` | `adcp.types.enums.PropertyIdentifierTypes` | `enums/identifier-types.json#` | _adapter |
| `PropertyIds` | `adcp.types.adagents.PropertyIds` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/0` | _flat |
| `PropertyList` | `adcp.types.property.PropertyList` | `property/property-list.json#` | _adapter |
| `PropertyListApplication` | `adcp.types.core.PropertyListApplication` | `core/inventory-list-application.json#/oneOf/0` | _flat |
| `PropertyListApplicationSummary` | `adcp.types.core.PropertyListApplicationSummary` | `core/inventory-list-application.json#/oneOf/0/properties/summary` | _flat |
| `PropertyListChangedWebhook` | `adcp.types.property.PropertyListChangedWebhook` | `property/property-list-changed-webhook.json#` | _adapter |
| `PropertyListChangedWebhookChangeSummary` | `adcp.types.property.PropertyListChangedWebhookChangeSummary` | `property/property-list-changed-webhook.json#/properties/change_summary` | _flat |
| `PropertyListFilters` | `adcp.types.property.PropertyListFilters` | `property/property-list-filters.json#` | _adapter |
| `PropertyListReference` | `adcp.types.core.PropertyListReference` | `core/property-list-ref.json#` | _adapter |
| `PropertyMergedProperty` | `adcp.types.core.PropertyMergedProperty` | `core/registry-event.json#/oneOf/2` | _flat |
| `PropertyPayload` | `adcp.types.core.RegistryEventPropertyPayload` | `core/registry-event.json#/$defs/propertyPayload` | legacy_names |
| `PropertyReactivatedProperty` | `adcp.types.core.PropertyReactivatedProperty` | `core/registry-event.json#/oneOf/4` | _flat |
| `PropertyReference` | `adcp.types.core.PropertyReference` | `core/property-ref.json#` | _flat |
| `PropertyStaleProperty` | `adcp.types.core.PropertyStaleProperty` | `core/registry-event.json#/oneOf/3` | _flat |
| `PropertyTagActivationKey` | `adcp.types.core.KeyValue` | `core/activation-key.json#/oneOf/1` | _adapter |
| `PropertyTags` | `adcp.types.adagents.PropertyTags` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/1` | _flat |
| `PropertyType` | `adcp.types.enums.PropertyType` | `enums/property-type.json#` | _adapter |
| `PropertyUpdatedProperty` | `adcp.types.core.PropertyUpdatedProperty` | `core/registry-event.json#/oneOf/1` | _flat |
| `Proposal` | `adcp.types.core.Proposal` | `core/proposal.json#` | _adapter |
| `Proposal2` | `adcp.types.media_buy.RefineProposalsResponseSubmitted` | `media-buy/refine-proposals-response.json#/anyOf/1` | legacy_names |
| `ProposalBudgetConstraint` | `adcp.types.media_buy.ProposalBudgetConstraint` | `media-buy/proposal-budget-constraint.json#` | _flat |
| `ProposalDecline` | `adcp.types.media_buy.ProposalDecline` | `media-buy/proposal-decline.json#` | _flat |
| `ProposalDeclineReason` | `adcp.types.enums.ProposalDeclineReason` | `enums/proposal-decline-reason.json#` | _flat |
| `ProposalRefinement` | `adcp.types.media_buy.ProposalRefinement` | `media-buy/proposal-refinement.json#` | _flat |
| `ProposalRefinement2` | `adcp.types.media_buy.ProposalRefinement` | `media-buy/proposal-refinement.json#` | legacy_names |
| `ProposalRefinement9` | `adcp.types.media_buy.ProposalRefinement` | `media-buy/proposal-refinement.json#` | legacy_names |
| `ProposalRefinementAlternatives` | `adcp.types.media_buy.ProposalRefinementAlternatives` | `media-buy/proposal-refinement.json#/properties/alternatives` | _flat |
| `ProposalRefinementConstraints` | `adcp.types.media_buy.ProposalRefinementConstraints` | `media-buy/proposal-refinement.json#/properties/constraints` | _flat |
| `ProposalRefinementConstraintsCpm` | `adcp.types.media_buy.ProposalRefinementConstraintsCpm` | `media-buy/proposal-refinement.json#/properties/constraints/properties/cpm` | _flat |
| `ProposalRefinementConstraintsFlight` | `adcp.types.media_buy.ProposalRefinementConstraintsFlight` | `media-buy/proposal-refinement.json#/properties/constraints/properties/flight` | _flat |
| `ProposalRefinementConstraintsImpressions` | `adcp.types.media_buy.ProposalRefinementConstraintsImpressions` | `media-buy/proposal-refinement.json#/properties/constraints/properties/impressions` | _flat |
| `ProposalRefinementReason` | `adcp.types.enums.ProposalRefinementReason` | `enums/proposal-refinement-reason.json#` | _flat |
| `ProposalStatus` | `adcp.types.enums.ProposalStatus` | `enums/proposal-status.json#` | _flat |
| `ProposalTotalBudgetGuidance` | `adcp.types.core.ProposalTotalBudgetGuidance` | `core/proposal.json#/properties/total_budget_guidance` | _flat |
| `ProposedCommitment` | `adcp.types.common.MediaBuyChangeTermConstraintsMoney` | `media-buy/change-term-constraints.json#/definitions/money` | legacy_names |
| `ProposedCompleted` | `adcp.types.media_buy.ProposedCompleted` | `media-buy/request-proposals-response.json#/anyOf/0` | _flat |
| `ProtocolEnvelope` | `adcp.types.core.ProtocolEnvelope` | `core/protocol-envelope.json#` | _adapter |
| `ProtocolResponse` | `adcp.types.core.ProtocolResponse` | `core/response.json#` | _adapter |
| `Provenance` | `adcp.types.core.Provenance` | `core/provenance.json#` | _adapter |
| `ProvenanceAiTool` | `adcp.types.core.ProvenanceAiTool` | `core/provenance.json#/properties/ai_tool` | _flat |
| `ProvenanceAuditObservationsSuccess` | `adcp.types.compliance.ProvenanceAuditObservationsSuccess` | `compliance/comply-test-controller-response.json#/oneOf/5` | _flat |
| `ProvenanceC2pa` | `adcp.types.core.ProvenanceC2pa` | `core/provenance.json#/properties/c2pa` | _flat |
| `ProvenanceDeclaredBy` | `adcp.types.core.ProvenanceDeclaredBy` | `core/provenance.json#/properties/declared_by` | _adapter |
| `ProvenanceDisclosure` | `adcp.types.core.ProvenanceDisclosure` | `core/provenance.json#/properties/disclosure` | _flat |
| `ProvenanceDisclosureJurisdictionsItem` | `adcp.types.core.ProvenanceDisclosureJurisdictionsItem` | `core/provenance.json#/properties/disclosure/properties/jurisdictions/items` | _flat |
| `ProvenanceDisclosureJurisdictionsItemRenderGuidance` | `adcp.types.core.ProvenanceDisclosureJurisdictionsItemRenderGuidance` | `core/provenance.json#/properties/disclosure/properties/jurisdictions/items/properties/render_guidance` | _flat |
| `ProvenanceEmbeddedProvenanceItem` | `adcp.types.core.ProvenanceEmbeddedProvenanceItem` | `core/provenance.json#/properties/embedded_provenance/items` | _flat |
| `ProvenanceEmbeddedProvenanceItemVerifyAgent` | `adcp.types.core.ProvenanceEmbeddedProvenanceItemVerifyAgent` | `core/provenance.json#/properties/embedded_provenance/items/properties/verify_agent` | _flat |
| `ProvenanceRequirements` | `adcp.types.core.CreativePolicyProvenanceRequirements` | `core/creative-policy.json#/properties/provenance_requirements` | legacy_names |
| `ProvenanceVerificationItem` | `adcp.types.core.ProvenanceVerificationItem` | `core/provenance.json#/properties/verification/items` | _flat |
| `ProvenanceWatermarksItem` | `adcp.types.core.ProvenanceWatermarksItem` | `core/provenance.json#/properties/watermarks/items` | _flat |
| `ProvenanceWatermarksItemVerifyAgent` | `adcp.types.core.ProvenanceWatermarksItemVerifyAgent` | `core/provenance.json#/properties/watermarks/items/properties/verify_agent` | _flat |
| `ProvidePerformanceFeedbackByBuyerRefRequest` | `adcp.types.media_buy.ProvidePerformanceFeedbackRequest` | `media-buy/provide-performance-feedback-request.json#` | _adapter |
| `ProvidePerformanceFeedbackByMediaBuyRequest` | `adcp.types.media_buy.ProvidePerformanceFeedbackRequest` | `media-buy/provide-performance-feedback-request.json#` | _adapter |
| `ProvidePerformanceFeedbackError` | `adcp.types.media_buy.ProvidePerformanceFeedbackError` | `media-buy/provide-performance-feedback-response.json#/oneOf/1` | _flat |
| `ProvidePerformanceFeedbackErrorResponse` | `adcp.types.media_buy.ProvidePerformanceFeedbackError` | `media-buy/provide-performance-feedback-response.json#/oneOf/1` | _adapter |
| `ProvidePerformanceFeedbackRequest` | `adcp.types.media_buy.ProvidePerformanceFeedbackRequest` | `media-buy/provide-performance-feedback-request.json#` | _adapter |
| `ProvidePerformanceFeedbackResponse` | `adcp.types.media_buy.ProvidePerformanceFeedbackResponse` | `media-buy/provide-performance-feedback-response.json#` | _adapter |
| `ProvidePerformanceFeedbackResponse1` | `adcp.types.media_buy.ProvidePerformanceFeedbackSuccess` | `media-buy/provide-performance-feedback-response.json#/oneOf/0` | _adapter |
| `ProvidePerformanceFeedbackResponse2` | `adcp.types.media_buy.ProvidePerformanceFeedbackError` | `media-buy/provide-performance-feedback-response.json#/oneOf/1` | _adapter |
| `ProvidePerformanceFeedbackSuccess` | `adcp.types.media_buy.ProvidePerformanceFeedbackSuccess` | `media-buy/provide-performance-feedback-response.json#/oneOf/0` | _flat |
| `ProvidePerformanceFeedbackSuccessResponse` | `adcp.types.media_buy.ProvidePerformanceFeedbackSuccess` | `media-buy/provide-performance-feedback-response.json#/oneOf/0` | _adapter |
| `ProviderIdentityMatchResponse` | `adcp.types.trusted_match.IdentityMatchResponseProviderRouter` | `trusted-match/provider-identity-match-response.json#` | legacy_names |
| `ProvisionBinding` | `adcp.types.core.ProvisionBinding` | `core/reporting-write-destination.json#/oneOf/1` | _flat |
| `ProvisionRecipient` | `adcp.types.core.ProvisionRecipient` | `core/reporting-dataset-share-destination.json#/oneOf/1` | _flat |
| `ProvisionRecipientProvider` | `adcp.types.core.ProvisionRecipientProvider` | `core/reporting-dataset-share-destination.json#/oneOf/1/properties/provider` | _flat |
| `ProvisionRecipientRecipient` | `adcp.types.core.ProvisionRecipientRecipient` | `core/reporting-dataset-share-destination.json#/oneOf/1/properties/recipient` | _flat |
| `ProvisioningMode` | `adcp.types.account.ProvisioningMode` | `account/sync-accounts-request.json#/properties/accounts/items/oneOf/0` | _flat |
| `Public` | `adcp.types.core.Public` | `core/wholesale-feed-event.json#/$defs/appliesTo/oneOf/0` | _flat |
| `PublicPackageRequest` | `adcp.types.media_buy.PackageRequest` | `media-buy/package-request.json#` | legacy_names |
| `PublicPackageUpdate` | `adcp.types.media_buy.PackageUpdate` | `media-buy/package-update.json#` | legacy_names |
| `PublishedPost` | `adcp.types.core.PublishedPost` | `core/assets/asset-union.json#/oneOf/20` | _flat |
| `PublishedPostAsset` | `adcp.types.core.PublishedPostAsset` | `core/assets/published-post-asset.json#` | _adapter |
| `PublishedPostAsset1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `PublishedPostAsset2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `PublishedPostAssetIdentityRef` | `adcp.types.core.PublishedPostAssetIdentityRef` | `core/assets/published-post-asset.json#/properties/identity_ref` | _flat |
| `PublishedPostAssetReferenceAuthorization` | `adcp.types.core.PublishedPostAssetReferenceAuthorization` | `core/assets/published-post-asset.json#/properties/reference_authorization` | _flat |
| `PublisherAdagentsChangedPublisher` | `adcp.types.core.PublisherAdagentsChangedPublisher` | `core/registry-event.json#/oneOf/16` | _flat |
| `PublisherAdagentsDiscoveredPublisher` | `adcp.types.core.PublisherAdagentsDiscoveredPublisher` | `core/registry-event.json#/oneOf/15` | _flat |
| `PublisherAdagentsPayload` | `adcp.types.core.RegistryEventPublisherAdagentsPayload` | `core/registry-event.json#/$defs/publisherAdagentsPayload` | legacy_names |
| `PublisherCatalogFormatOptionReference` | `adcp.types.core.PublisherCatalogFormatOptionReference` | `core/format-option-ref.json#/oneOf/0` | _flat |
| `PublisherCatalogPlacementIdentity` | `adcp.types.core.PublisherCatalogPlacementIdentity` | `core/placement-identity.json#/oneOf/0` | _flat |
| `PublisherCollectionsSource` | `adcp.types.collection.PublisherCollectionsSource` | `collection/base-collection-source.json#/oneOf/1` | _flat |
| `PublisherDesignatedPreviewProvider` | `adcp.types.core.PublisherDesignatedPreviewProvider` | `core/preview-provider.json#` | _adapter |
| `PublisherDesignatedPreviewProviderRoutesItem` | `adcp.types.core.PublisherDesignatedPreviewProviderRoutesItem` | `core/preview-provider.json#/properties/routes/items` | _flat |
| `PublisherDoohPlacementAttributes` | `adcp.types.core.PlacementDefinitionPublisherDoohPlacementAttributes` | `core/placement-definition.json#/definitions/PublisherDoohPlacementAttributes` | legacy_names |
| `PublisherDoohScreenResolution` | `adcp.types.core.PlacementDefinitionPublisherDoohScreenResolution` | `core/placement-definition.json#/definitions/PublisherDoohScreenResolution` | legacy_names |
| `PublisherEntry` | `adcp.types.aao.AAODirectoryAgentPublishersInverseLookupResponsePublisherEntry` | `aao/agent-publishers.json#/definitions/PublisherEntry` | legacy_names |
| `PublisherGenresSource` | `adcp.types.collection.PublisherGenresSource` | `collection/base-collection-source.json#/oneOf/2` | _flat |
| `PublisherIdentifierTypes` | `adcp.types.enums.PublisherIdentifierTypes` | `enums/publisher-identifier-types.json#` | _adapter |
| `PublisherPreviewRoute` | `adcp.types.core.PublisherDesignatedPreviewProviderRoutesItem` | `core/preview-provider.json#/properties/routes/items` | _adapter |
| `PublisherProperties` | `adcp.types.core.PublisherPropertySelector` | `core/publisher-property-selector.json#` | _adapter |
| `PublisherPropertiesAll` | `adcp.types.core.PublisherPropertySelectorAll` | `core/publisher-property-selector.json#/oneOf/0` | _adapter |
| `PublisherPropertiesById` | `adcp.types.core.PublisherPropertySelectorById` | `core/publisher-property-selector.json#/oneOf/1` | _adapter |
| `PublisherPropertiesByIdInternal` | `adcp.types.core.PublisherPropertySelectorById` | `core/publisher-property-selector.json#/oneOf/1` | legacy_names |
| `PublisherPropertiesByTag` | `adcp.types.core.PublisherPropertySelectorByTag` | `core/publisher-property-selector.json#/oneOf/2` | _adapter |
| `PublisherPropertiesByTagInternal` | `adcp.types.core.PublisherPropertySelectorByTag` | `core/publisher-property-selector.json#/oneOf/2` | legacy_names |
| `PublisherPropertiesInternal` | `adcp.types.core.PublisherPropertySelectorAll` | `core/publisher-property-selector.json#/oneOf/0` | legacy_names |
| `PublisherPropertyIDsSource` | `adcp.types.property.PublisherPropertyIDsSource` | `property/base-property-source.json#/oneOf/1` | _flat |
| `PublisherPropertySelector` | `adcp.types.core.PublisherPropertySelector` | `core/publisher-property-selector.json#` | _flat |
| `PublisherPropertySelector1` | `adcp.types.core.PublisherPropertySelectorAll` | `core/publisher-property-selector.json#/oneOf/0` | _adapter |
| `PublisherPropertySelector2` | `adcp.types.core.PublisherPropertySelectorById` | `core/publisher-property-selector.json#/oneOf/1` | _adapter |
| `PublisherPropertySelector3` | `adcp.types.core.PublisherPropertySelectorByTag` | `core/publisher-property-selector.json#/oneOf/2` | _adapter |
| `PublisherPropertySelectorAll` | `adcp.types.core.PublisherPropertySelectorAll` | `core/publisher-property-selector.json#/oneOf/0` | _flat |
| `PublisherPropertySelectorById` | `adcp.types.core.PublisherPropertySelectorById` | `core/publisher-property-selector.json#/oneOf/1` | _flat |
| `PublisherPropertySelectorByTag` | `adcp.types.core.PublisherPropertySelectorByTag` | `core/publisher-property-selector.json#/oneOf/2` | _flat |
| `PublisherRef` | `adcp.types.core.PublisherRef` | `core/canonical-placement.json#/oneOf/0` | _flat |
| `PublisherTMPXMacroMapping` | `adcp.types.trusted_match.PublisherTMPXMacroMapping` | `trusted-match/publisher-tmpx-config.json#` | _flat |
| `PublisherTagsSource` | `adcp.types.property.PublisherTagsSource` | `property/base-property-source.json#/oneOf/0` | _flat |
| `PublisherTargetingKVMapping` | `adcp.types.trusted_match.PublisherTargetingKVMapping` | `trusted-match/publisher-targeting-kv-config.json#` | _flat |
| `PublisherTargetingKvMapping` | `adcp.types.trusted_match.PublisherTargetingKVMapping` | `trusted-match/publisher-targeting-kv-config.json#` | _flat |
| `PublisherTmpxMacroMapping` | `adcp.types.trusted_match.PublisherTMPXMacroMapping` | `trusted-match/publisher-tmpx-config.json#` | _flat |
| `PurchaseBinding` | `adcp.types.media_buy.CommittedMediaBuyPurchaseBindingsItem` | `media-buy/media-buy-commitment-response.json#/oneOf/0/properties/purchase_bindings/items` | _flat |
| `PurchaseContinuation1` | `adcp.types.media_buy.ProposedCompleted` | `media-buy/request-proposals-response.json#/anyOf/0` | legacy_names |
| `PurchaseContinuation2` | `adcp.types.media_buy.ProductsAvailableCompleted` | `media-buy/request-proposals-response.json#/anyOf/1` | legacy_names |
| `PurchaseContinuation3` | `adcp.types.media_buy.RejectedCompleted` | `media-buy/request-proposals-response.json#/anyOf/2` | legacy_names |
| `PurchaseContinuation4` | `adcp.types.media_buy.RequestProposalsResponseSubmitted` | `media-buy/request-proposals-response.json#/anyOf/3` | legacy_names |
| `PurchaseType` | `adcp.types.enums.PurchaseType` | `enums/purchase-type.json#` | _flat |
| `Purge` | `adcp.types.creative.ListCreativesResponseCreativesItemPurge` | `creative/list-creatives-response.json#/properties/creatives/items/properties/purge` | legacy_names |
| `PushNotificationAuthentication` | `adcp.types.common.PushNotificationConfigAuthentication` | `core/push-notification-config.json#/properties/authentication` | _adapter |
| `PushNotificationConfig` | `adcp.types.core.PushNotificationConfig` | `core/push-notification-config.json#` | _adapter |
| `PushNotificationConfigAuthentication` | `adcp.types.common.PushNotificationConfigAuthentication` | `core/push-notification-config.json#/properties/authentication` | _flat |
| `Qualifier1` | `adcp.types.core.CommittedMetricStandard` | `core/committed-metric.json#/oneOf/0` | legacy_names |
| `Qualifier3` | `adcp.types.common.CanonicalMetricQualifier` | `core/canonical-metric-qualifier.json#` | legacy_names |
| `QuartileData` | `adcp.types.core.DeliveryMetricsQuartileData` | `core/delivery-metrics.json#/properties/quartile_data` | _adapter |
| `QuerySummary` | `adcp.types.common.TasksListResponseQuerySummary` | `core/tasks-list-response.json#/properties/query_summary` | _adapter |
| `Range` | `adcp.types.core.AudienceCharacteristicRange` | `core/audience-characteristic.json#/properties/range` | _adapter |
| `RankByItem` | `adcp.types.core.EvaluatorSpecRankByItem` | `core/evaluator-spec.json#/properties/rank_by/items` | legacy_names |
| `RankByItem1` | `adcp.types.core.EvaluatorSpecRankByItem` | `core/evaluator-spec.json#/properties/rank_by/items` | legacy_names |
| `RankByItem2` | `adcp.types.core.EvaluatorSpecRankByItem` | `core/evaluator-spec.json#/properties/rank_by/items` | legacy_names |
| `RateLimitedDetails` | `adcp.types.error_details.RateLimitedDetails` | `error-details/rate-limited.json#` | _adapter |
| `RawAttestation` | `adcp.types.compliance.RawAttestation` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items/oneOf/0` | _flat |
| `ReachAggregation` | `adcp.types.enums.ReachAggregation` | `enums/reach-aggregation.json#` | _flat |
| `ReachUnit` | `adcp.types.enums.ReachUnit` | `enums/reach-unit.json#` | _adapter |
| `ReachWindow` | `adcp.types.common.DeliveryMetricsReachWindow` | `core/delivery-metrics.json#/properties/reach_window` | _flat |
| `RealEstateItem` | `adcp.types.core.RealEstateItem` | `core/real-estate-item.json#` | _flat |
| `RealEstateItemArea` | `adcp.types.core.RealEstateItemArea` | `core/real-estate-item.json#/properties/area` | _flat |
| `ReallocationThreshold` | `adcp.types.governance.ReallocationThreshold` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/oneOf/0` | _flat |
| `ReallocationUnlimited` | `adcp.types.governance.ReallocationUnlimited` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/oneOf/1` | _flat |
| `Recipient` | `adcp.types.core.ProvisionRecipientRecipient` | `core/reporting-dataset-share-destination.json#/oneOf/1/properties/recipient` | legacy_names |
| `RecognizedPrincipalWithoutStandingConfiguration` | `adcp.types.protocol.RecognizedPrincipalWithoutStandingConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/1` | _flat |
| `Record` | `adcp.types.content_standards.ValidateContentDeliveryRequestRecordsItem` | `content-standards/validate-content-delivery-request.json#/properties/records/items` | _flat |
| `RecordedCalls1` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | legacy_names |
| `RecordedCalls2` | `adcp.types.compliance.ListScenariosSuccess` | `compliance/comply-test-controller-response.json#/oneOf/0` | legacy_names |
| `RecordedReportingAdjustmentReceipt` | `adcp.types.media_buy.RecordedReportingAdjustmentReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/2` | _flat |
| `RecordedReportingConsumerStatus` | `adcp.types.media_buy.RecordedReportingConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/0` | _flat |
| `RecordedReportingReceipt` | `adcp.types.media_buy.RecordedReportingReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/0` | _flat |
| `Rectangle` | `adcp.types.core.PlacementPresentationDocumentRectangle` | `core/placement-presentation.json#/definitions/rectangle` | legacy_names |
| `Reference` | `adcp.types.core.RightsAttestationEvaluationReference` | `core/rights-attestation-evaluation.json#/properties/reference` | legacy_names |
| `ReferenceAsset` | `adcp.types.core.ReferenceAsset` | `core/reference-asset.json#` | _flat |
| `ReferenceAuthorization` | `adcp.types.core.PublishedPostAssetReferenceAuthorization` | `core/assets/published-post-asset.json#/properties/reference_authorization` | legacy_names |
| `ReferenceAuthorization1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `ReferenceRenderer` | `adcp.types.core.ReferenceRenderer` | `core/reference-renderer.json#` | _adapter |
| `ReferenceRendererProvenance` | `adcp.types.core.ReferenceRendererProvenance` | `core/reference-renderer.json#/properties/provenance` | _adapter |
| `Refine` | `adcp.types.media_buy.GetProductsRequestRefineItem` | `media-buy/get-products-request.json#/properties/refine/items` | _adapter |
| `Refine1` | `adcp.types.media_buy.ObjScopeAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/0` | _flat |
| `Refine2` | `adcp.types.media_buy.ObjScopeProductIdActionAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/1` | _flat |
| `Refine3` | `adcp.types.media_buy.ObjScopeProposalIdActionAsk` | `media-buy/get-products-request.json#/properties/refine/items/oneOf/2` | _flat |
| `RefineProposals` | `adcp.types.core.RefineProposals` | `core/canonical-media-buy-action.json#/oneOf/1` | _flat |
| `RefineProposalsAsyncSubmitted` | `adcp.types.core.RefineProposalsAsyncSubmitted` | `core/async-response-data.json#/anyOf/8` | _flat |
| `RefineProposalsInputRequired` | `adcp.types.media_buy.RefineProposalsInputRequired` | `media-buy/refine-proposals-async-response-input-required.json#` | _flat |
| `RefineProposalsRequest` | `adcp.types.media_buy.RefineProposalsRequest` | `media-buy/refine-proposals-request.json#` | _adapter |
| `RefineProposalsResponse` | `adcp.types.media_buy.RefineProposalsResponse` | `media-buy/refine-proposals-response.json#` | _adapter |
| `RefineProposalsResponse1` | `adcp.types.media_buy.Completed` | `media-buy/refine-proposals-response.json#/anyOf/0` | legacy_names |
| `RefineProposalsResponse2` | `adcp.types.media_buy.RefineProposalsResponseSubmitted` | `media-buy/refine-proposals-response.json#/anyOf/1` | legacy_names |
| `RefineProposalsResponseCompactTaskSubmitted` | `adcp.types.core.RefineProposalsResponseCompactTaskSubmitted` | `core/async-response-data.json#/anyOf/7` | _flat |
| `RefineProposalsResponseCompleted` | `adcp.types.core.RefineProposalsResponseCompleted` | `core/async-response-data.json#/anyOf/7` | _flat |
| `RefineProposalsResponseResultsItem` | `adcp.types.media_buy.RefineProposalsResponseResultsItem` | `media-buy/refine-proposals-response.json#/properties/results/items` | _flat |
| `RefineProposalsResponseResultsItemFinalizedProposal` | `adcp.types.media_buy.RefineProposalsResponseResultsItemFinalizedProposal` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/2/properties/proposal` | _flat |
| `RefineProposalsResponseResultsItemUnable` | `adcp.types.media_buy.RefineProposalsResponseResultsItemUnable` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/3` | _flat |
| `RefineProposalsResponseSubmitted` | `adcp.types.media_buy.RefineProposalsResponseSubmitted` | `media-buy/refine-proposals-response.json#/anyOf/1` | _flat |
| `RefineProposalsSubmitted` | `adcp.types.media_buy.RefineProposalsSubmitted` | `media-buy/refine-proposals-async-response-submitted.json#` | _flat |
| `RefineProposalsTotalBudgetGuidance` | `adcp.types.core.CanonicalProposalTotalBudgetGuidance` | `core/canonical-proposal.json#/properties/total_budget_guidance` | _adapter |
| `RefineProposalsWorking` | `adcp.types.media_buy.RefineProposalsWorking` | `media-buy/refine-proposals-async-response-working.json#` | _flat |
| `RefinementApplied1` | `adcp.types.media_buy.RefinementAppliedItemRequest` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/0` | _adapter |
| `RefinementApplied2` | `adcp.types.media_buy.RefinementAppliedItemProduct` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/1` | _adapter |
| `RefinementApplied3` | `adcp.types.media_buy.RefinementAppliedItemProposal` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/2` | _adapter |
| `RefinementAppliedItemProduct` | `adcp.types.media_buy.RefinementAppliedItemProduct` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/1` | _flat |
| `RefinementAppliedItemProposal` | `adcp.types.media_buy.RefinementAppliedItemProposal` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/2` | _flat |
| `RefinementAppliedItemRequest` | `adcp.types.media_buy.RefinementAppliedItemRequest` | `media-buy/get-products-response.json#/properties/refinement_applied/items/oneOf/0` | _flat |
| `Region` | `adcp.types.core.CanvasConstraintRegion` | `core/canvas-constraint.json#/properties/region` | legacy_names |
| `RegistryAcceptancePolicyProfileReference` | `adcp.types.media_buy.RegistryAcceptancePolicyProfileReference` | `media-buy/acceptance-policy-profile-ref.json#` | _adapter |
| `RegistryEvent` | `adcp.types.core.RegistryEvent` | `core/registry-event.json#` | _flat |
| `RegistryEvent1` | `adcp.types.core.PropertyCreatedProperty` | `core/registry-event.json#/oneOf/0` | legacy_names |
| `RegistryEvent10` | `adcp.types.core.AgentDiscoveredAgent` | `core/registry-event.json#/oneOf/9` | legacy_names |
| `RegistryEvent11` | `adcp.types.core.AgentRemovedAgent` | `core/registry-event.json#/oneOf/10` | legacy_names |
| `RegistryEvent12` | `adcp.types.core.AgentProfileUpdatedAgent` | `core/registry-event.json#/oneOf/11` | legacy_names |
| `RegistryEvent13` | `adcp.types.core.AgentComplianceChangedAgent` | `core/registry-event.json#/oneOf/12` | legacy_names |
| `RegistryEvent14` | `adcp.types.core.AgentVerificationEarnedAgent` | `core/registry-event.json#/oneOf/13` | legacy_names |
| `RegistryEvent15` | `adcp.types.core.AgentVerificationLostAgent` | `core/registry-event.json#/oneOf/14` | legacy_names |
| `RegistryEvent16` | `adcp.types.core.PublisherAdagentsDiscoveredPublisher` | `core/registry-event.json#/oneOf/15` | legacy_names |
| `RegistryEvent17` | `adcp.types.core.PublisherAdagentsChangedPublisher` | `core/registry-event.json#/oneOf/16` | legacy_names |
| `RegistryEvent18` | `adcp.types.core.AuthorizationGrantedAuthorization` | `core/registry-event.json#/oneOf/17` | legacy_names |
| `RegistryEvent19` | `adcp.types.core.AuthorizationRevokedAuthorization` | `core/registry-event.json#/oneOf/18` | legacy_names |
| `RegistryEvent2` | `adcp.types.core.PropertyUpdatedProperty` | `core/registry-event.json#/oneOf/1` | legacy_names |
| `RegistryEvent20` | `adcp.types.core.AuthorizationModifiedAuthorization` | `core/registry-event.json#/oneOf/19` | legacy_names |
| `RegistryEvent3` | `adcp.types.core.PropertyMergedProperty` | `core/registry-event.json#/oneOf/2` | legacy_names |
| `RegistryEvent4` | `adcp.types.core.PropertyStaleProperty` | `core/registry-event.json#/oneOf/3` | legacy_names |
| `RegistryEvent5` | `adcp.types.core.PropertyReactivatedProperty` | `core/registry-event.json#/oneOf/4` | legacy_names |
| `RegistryEvent6` | `adcp.types.core.CollectionCreatedCollection` | `core/registry-event.json#/oneOf/5` | legacy_names |
| `RegistryEvent7` | `adcp.types.core.CollectionUpdatedCollection` | `core/registry-event.json#/oneOf/6` | legacy_names |
| `RegistryEvent8` | `adcp.types.core.CollectionMergedCollection` | `core/registry-event.json#/oneOf/7` | legacy_names |
| `RegistryEvent9` | `adcp.types.core.CollectionRemovedCollection` | `core/registry-event.json#/oneOf/8` | legacy_names |
| `RegistryEventAgentDiscoveredAgentPayload` | `adcp.types.core.RegistryEventAgentDiscoveredAgentPayload` | `core/registry-event.json#/oneOf/9/properties/payload` | _flat |
| `RegistryEventAgentProfilePayload` | `adcp.types.core.RegistryEventAgentProfilePayload` | `core/registry-event.json#/$defs/agentProfilePayload` | _flat |
| `RegistryEventAgentProfileUpdatedAgentPayload` | `adcp.types.core.RegistryEventAgentProfileUpdatedAgentPayload` | `core/registry-event.json#/oneOf/11/properties/payload` | _flat |
| `RegistryEventAgentRemovedAgentPayload` | `adcp.types.core.RegistryEventAgentRemovedAgentPayload` | `core/registry-event.json#/oneOf/10/properties/payload` | _flat |
| `RegistryEventAgentVerificationEarnedAgentPayload` | `adcp.types.core.RegistryEventAgentVerificationEarnedAgentPayload` | `core/registry-event.json#/oneOf/13/properties/payload` | _flat |
| `RegistryEventAgentVerificationLostAgentPayload` | `adcp.types.core.RegistryEventAgentVerificationLostAgentPayload` | `core/registry-event.json#/oneOf/14/properties/payload` | _flat |
| `RegistryEventAuthorizationPayload` | `adcp.types.core.RegistryEventAuthorizationPayload` | `core/registry-event.json#/$defs/authorizationPayload` | _flat |
| `RegistryEventCollectionCreatedCollectionPayload` | `adcp.types.core.RegistryEventCollectionCreatedCollectionPayload` | `core/registry-event.json#/oneOf/5/properties/payload` | _flat |
| `RegistryEventCollectionIdentifier` | `adcp.types.core.RegistryEventCollectionIdentifier` | `core/registry-event.json#/$defs/collectionIdentifier` | _flat |
| `RegistryEventCollectionMergedCollectionPayload` | `adcp.types.core.RegistryEventCollectionMergedCollectionPayload` | `core/registry-event.json#/oneOf/7/properties/payload` | _flat |
| `RegistryEventCollectionPayload` | `adcp.types.core.RegistryEventCollectionPayload` | `core/registry-event.json#/$defs/collectionPayload` | _flat |
| `RegistryEventCollectionRemovedCollectionPayload` | `adcp.types.core.RegistryEventCollectionRemovedCollectionPayload` | `core/registry-event.json#/oneOf/8/properties/payload` | _flat |
| `RegistryEventCollectionUpdatedCollectionPayload` | `adcp.types.core.RegistryEventCollectionUpdatedCollectionPayload` | `core/registry-event.json#/oneOf/6/properties/payload` | _flat |
| `RegistryEventCompliancePayload` | `adcp.types.core.RegistryEventCompliancePayload` | `core/registry-event.json#/$defs/compliancePayload` | _flat |
| `RegistryEventCompliancePayloadStoryboardsItem` | `adcp.types.core.RegistryEventCompliancePayloadStoryboardsItem` | `core/registry-event.json#/$defs/compliancePayload/properties/storyboards/items` | _flat |
| `RegistryEventPropertyCreatedPropertyPayload` | `adcp.types.core.RegistryEventPropertyCreatedPropertyPayload` | `core/registry-event.json#/oneOf/0/properties/payload` | _flat |
| `RegistryEventPropertyMergedPropertyPayload` | `adcp.types.core.RegistryEventPropertyMergedPropertyPayload` | `core/registry-event.json#/oneOf/2/properties/payload` | _flat |
| `RegistryEventPropertyPayload` | `adcp.types.core.RegistryEventPropertyPayload` | `core/registry-event.json#/$defs/propertyPayload` | _flat |
| `RegistryEventPropertyReactivatedPropertyPayload` | `adcp.types.core.RegistryEventPropertyReactivatedPropertyPayload` | `core/registry-event.json#/oneOf/4/properties/payload` | _flat |
| `RegistryEventPropertyStalePropertyPayload` | `adcp.types.core.RegistryEventPropertyStalePropertyPayload` | `core/registry-event.json#/oneOf/3/properties/payload` | _flat |
| `RegistryEventPropertyUpdatedPropertyPayload` | `adcp.types.core.RegistryEventPropertyUpdatedPropertyPayload` | `core/registry-event.json#/oneOf/1/properties/payload` | _flat |
| `RegistryEventPublisherAdagentsPayload` | `adcp.types.core.RegistryEventPublisherAdagentsPayload` | `core/registry-event.json#/$defs/publisherAdagentsPayload` | _flat |
| `RegistryFeedResponse` | `adcp.types.core.RegistryFeedResponse` | `core/registry-feed-response.json#` | _flat |
| `RegistryFeedResponseFreshness` | `adcp.types.core.RegistryFeedResponseFreshness` | `core/registry-feed-response.json#/properties/freshness` | _flat |
| `RegulatoryBasi` | `adcp.types.governance.AttributeDefinitionRegulatoryBasisItem` | `governance/attribute-definition.json#/properties/regulatory_basis/items` | _flat |
| `RegulatoryFramework` | `adcp.types.governance.PolicyCategoryDefinitionRegulatoryFrameworksItem` | `governance/policy-category-definition.json#/properties/regulatory_frameworks/items` | _flat |
| `Rejected` | `adcp.types.compliance.Rejected` | `compliance/task-completion-data.json#/anyOf/0` | _flat |
| `RejectedCompleted` | `adcp.types.media_buy.RejectedCompleted` | `media-buy/request-proposals-response.json#/anyOf/2` | _flat |
| `RelatedCollection` | `adcp.types.core.CollectionRelatedCollectionsItem` | `core/collection.json#/properties/related_collections/items` | _flat |
| `RelationshipNotifications` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyRelationshipNotifications` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/relationship_notifications` | legacy_names |
| `RemoveMediaBuyFrequencyCap` | `adcp.types.media_buy.RemoveMediaBuyFrequencyCap` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/5` | _flat |
| `RemoveTargetingSetValues` | `adcp.types.core.RemoveTargetingSetValues` | `core/targeting-modification.json#/oneOf/1` | _flat |
| `RemoveTargetingSetValuesSelector` | `adcp.types.core.RemoveTargetingSetValuesSelector` | `core/targeting-modification.json#/oneOf/1/properties/selector` | _flat |
| `RenderGuidance` | `adcp.types.core.ProvenanceDisclosureJurisdictionsItemRenderGuidance` | `core/provenance.json#/properties/disclosure/properties/jurisdictions/items/properties/render_guidance` | legacy_names |
| `RenderWithDimensions` | `adcp.types.core.RenderWithDimensions` | `core/format.json#/properties/renders/items/oneOf/0` | _flat |
| `Renders` | `adcp.types.core.RenderWithDimensions` | `core/format.json#/properties/renders/items/oneOf/0` | _adapter |
| `Renders1` | `adcp.types.core.ParametersFromFormatId` | `core/format.json#/properties/renders/items/oneOf/1` | _flat |
| `Repair` | `adcp.types.core.AccountChangeRepair` | `core/account-change.json#/properties/repair` | legacy_names |
| `RepeatableAssetGroup` | `adcp.types.core.RepeatableGroupAsset` | `core/format.json#/properties/assets/items/oneOf/1` | _adapter |
| `RepeatableGroupAsset` | `adcp.types.core.RepeatableGroupAsset` | `core/format.json#/properties/assets/items/oneOf/1` | _flat |
| `RepeatableGroupAssetAssetsItem` | `adcp.types.core.RepeatableGroupAssetAssetsItem` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items` | _flat |
| `ReplaceAssignment` | `adcp.types.creative.ReplaceAssignment` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/2` | _flat |
| `ReplaceTargetingValue` | `adcp.types.core.ReplaceTargetingValue` | `core/targeting-modification.json#/oneOf/0` | _flat |
| `ReportPlanAdjustmentRequest` | `adcp.types.governance.ReportPlanAdjustmentRequest` | `governance/report-plan-adjustment-request.json#` | _adapter |
| `ReportPlanAdjustmentRequestEvidence` | `adcp.types.governance.ReportPlanAdjustmentRequestEvidence` | `governance/report-plan-adjustment-request.json#/properties/evidence` | _flat |
| `ReportPlanAdjustmentResponse` | `adcp.types.governance.ReportPlanAdjustmentResponse` | `governance/report-plan-adjustment-response.json#` | _adapter |
| `ReportPlanAdjustmentResponsePlanSummary` | `adcp.types.governance.ReportPlanAdjustmentResponsePlanSummary` | `governance/report-plan-adjustment-response.json#/properties/plan_summary` | _flat |
| `ReportPlanOutcomeRequest` | `adcp.types.governance.ReportPlanOutcomeRequest` | `governance/report-plan-outcome-request.json#` | _adapter |
| `ReportPlanOutcomeRequestDelivery` | `adcp.types.governance.ReportPlanOutcomeRequestDelivery` | `governance/report-plan-outcome-request.json#/properties/delivery` | _flat |
| `ReportPlanOutcomeRequestSellerResponse` | `adcp.types.governance.ReportPlanOutcomeRequestSellerResponse` | `governance/report-plan-outcome-request.json#/properties/seller_response` | _flat |
| `ReportPlanOutcomeRequestSellerResponsePackagesItem` | `adcp.types.governance.ReportPlanOutcomeRequestSellerResponsePackagesItem` | `governance/report-plan-outcome-request.json#/properties/seller_response/properties/packages/items` | _flat |
| `ReportPlanOutcomeResponse` | `adcp.types.governance.ReportPlanOutcomeResponse` | `governance/report-plan-outcome-response.json#` | _adapter |
| `ReportPlanOutcomeResponseFindingsItem` | `adcp.types.governance.ReportPlanOutcomeResponseFindingsItem` | `governance/report-plan-outcome-response.json#/properties/findings/items` | _flat |
| `ReportPlanOutcomeResponsePlanSummary` | `adcp.types.governance.ReportPlanOutcomeResponsePlanSummary` | `governance/report-plan-outcome-response.json#/properties/plan_summary` | _flat |
| `ReportUsageRequest` | `adcp.types.account.ReportUsageRequest` | `account/report-usage-request.json#` | _adapter |
| `ReportUsageRequestUsageItem` | `adcp.types.account.ReportUsageRequestUsageItem` | `account/report-usage-request.json#/properties/usage/items` | _flat |
| `ReportUsageResponse` | `adcp.types.account.ReportUsageResponse` | `account/report-usage-response.json#` | _adapter |
| `ReportedOutcomeError` | `adcp.types.governance.ReportedOutcomeError` | `governance/reported-outcome-error.json#` | _flat |
| `ReportedSpend` | `adcp.types.common.AccountCreditLimit` | `core/account.json#/properties/credit_limit` | legacy_names |
| `ReportingAdjustment` | `adcp.types.core.ReportingAdjustment` | `core/reporting-adjustment.json#` | _adapter |
| `ReportingAdjustmentAccountingPeriod` | `adcp.types.common.ReportingAdjustmentAccountingPeriod` | `core/reporting-adjustment.json#/properties/accounting_period` | _flat |
| `ReportingAdjustmentReceipt` | `adcp.types.core.ReportingAdjustmentReceipt` | `core/reporting-adjustment-receipt.json#` | _adapter |
| `ReportingBucket` | `adcp.types.core.AccountReportingBucket` | `core/account.json#/properties/reporting_bucket` | _adapter |
| `ReportingCanonicalContentDigest` | `adcp.types.core.ReportingCanonicalContentDigest` | `core/reporting-canonical-content-digest.json#` | _adapter |
| `ReportingCanonicalizationContract` | `adcp.types.core.ReportingCanonicalizationContract` | `core/reporting-canonicalization-contract.json#` | _adapter |
| `ReportingCanonicalizationContractGoldenVectors` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectors` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors` | _flat |
| `ReportingCanonicalizationContractGoldenVectorsAdditionalItem` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsAdditionalItem` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/additional/items` | _flat |
| `ReportingCanonicalizationContractGoldenVectorsEmptyReport` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsEmptyReport` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/empty_report` | _flat |
| `ReportingCanonicalizationContractGoldenVectorsOrderingEncoding` | `adcp.types.core.ReportingCanonicalizationContractGoldenVectorsOrderingEncoding` | `core/reporting-canonicalization-contract.json#/properties/golden_vectors/properties/ordering_encoding` | _flat |
| `ReportingCapabilities` | `adcp.types.core.ReportingCapabilities` | `core/reporting-capabilities.json#` | _adapter |
| `ReportingCapabilitiesVendorMetricsItem` | `adcp.types.core.ReportingCapabilitiesVendorMetricsItem` | `core/reporting-capabilities.json#/properties/vendor_metrics/items` | _flat |
| `ReportingCloud` | `adcp.types.common.DeliveryRecipientCloud` | `enums/delivery-recipient-cloud.json#` | legacy_names |
| `ReportingCommitment` | `adcp.types.media_buy.CommercialTermsReportingCommitmentsItem` | `media-buy/commercial-terms.json#/properties/reporting_commitments/items` | _flat |
| `ReportingConsumerStatus` | `adcp.types.core.ReportingConsumerStatus` | `core/reporting-consumer-status.json#` | _adapter |
| `ReportingConsumerStatusPeriod` | `adcp.types.core.ReportingConsumerStatusPeriod` | `core/reporting-consumer-status.json#/properties/period` | _flat |
| `ReportingControlTotal` | `adcp.types.core.ReportingControlTotal` | `core/reporting-control-total.json#` | _adapter |
| `ReportingControlTotal1` | `adcp.types.core.IntegerReportingControlTotal` | `core/reporting-control-total.json#/oneOf/0` | _flat |
| `ReportingControlTotal2` | `adcp.types.core.DecimalReportingControlTotal` | `core/reporting-control-total.json#/oneOf/1` | _flat |
| `ReportingCoverage` | `adcp.types.core.ReportingCoverage` | `core/reporting-coverage.json#` | _flat |
| `ReportingCoverageLimitationsItem` | `adcp.types.core.ReportingCoverageLimitationsItem` | `core/reporting-coverage.json#/properties/limitations/items` | _flat |
| `ReportingDatasetShareDestination` | `adcp.types.core.ReportingDatasetShareDestination` | `core/reporting-dataset-share-destination.json#` | _adapter |
| `ReportingDatasetShareDestination1` | `adcp.types.core.ReportingDatasetShareDestinationExisting` | `core/reporting-dataset-share-destination.json#/oneOf/0` | _flat |
| `ReportingDatasetShareDestination2` | `adcp.types.core.ProvisionRecipient` | `core/reporting-dataset-share-destination.json#/oneOf/1` | _flat |
| `ReportingDatasetShareDestinationExisting` | `adcp.types.core.ReportingDatasetShareDestinationExisting` | `core/reporting-dataset-share-destination.json#/oneOf/0` | _flat |
| `ReportingDeliveryCapabilities` | `adcp.types.core.ReportingDeliveryCapabilities` | `core/reporting-delivery-capabilities.json#` | _adapter |
| `ReportingDeliveryCapabilitiesOperationsContact` | `adcp.types.core.ReportingDeliveryCapabilitiesOperationsContact` | `core/reporting-delivery-capabilities.json#/properties/operations_contact` | _flat |
| `ReportingDeliveryConfiguration` | `adcp.types.core.ReportingDeliveryConfiguration` | `core/reporting-delivery-config.json#` | _adapter |
| `ReportingDeliveryConfigurationScope` | `adcp.types.core.ReportingDeliveryConfigurationScope` | `core/reporting-delivery-config.json#/properties/scope` | _flat |
| `ReportingDeliveryConfigurationState` | `adcp.types.core.ReportingDeliveryConfigurationState` | `core/reporting-delivery-config-state.json#` | _adapter |
| `ReportingDeliveryConfigurationStateSetup` | `adcp.types.core.ReportingDeliveryConfigurationStateSetup` | `core/reporting-delivery-config-state.json#/properties/setup` | _flat |
| `ReportingDeliveryMethod` | `adcp.types.core.ReportingDeliveryMethod` | `core/reporting-delivery-method.json#` | _adapter |
| `ReportingDeliveryMethod1` | `adcp.types.core.ReportingDeliveryMethodFileTransfer` | `core/reporting-delivery-method.json#/oneOf/0` | _flat |
| `ReportingDeliveryMethod2` | `adcp.types.core.DatasetShare` | `core/reporting-delivery-method.json#/oneOf/1` | _flat |
| `ReportingDeliveryMethod3` | `adcp.types.core.WarehouseMaterialization` | `core/reporting-delivery-method.json#/oneOf/2` | _flat |
| `ReportingDeliveryMethodFileTransfer` | `adcp.types.core.ReportingDeliveryMethodFileTransfer` | `core/reporting-delivery-method.json#/oneOf/0` | _flat |
| `ReportingDeliveryOffering` | `adcp.types.core.ReportingDeliveryOffering` | `core/reporting-delivery-offering.json#` | _adapter |
| `ReportingDeliveryOfferingMethod` | `adcp.types.core.ReportingDeliveryOfferingMethod` | `core/reporting-delivery-offering.json#/properties/method` | _flat |
| `ReportingDeliveryOfferingMethodProducerIdentity` | `adcp.types.core.ReportingDeliveryOfferingMethodProducerIdentity` | `core/reporting-delivery-offering.json#/properties/method/properties/producer_identity` | _flat |
| `ReportingDeliveryOfferingReportingProfile` | `adcp.types.core.ReportingDeliveryOfferingReportingProfile` | `core/reporting-delivery-offering.json#/properties/reporting_profile` | _flat |
| `ReportingDeliveryReadyWebhook` | `adcp.types.core.ReportingDeliveryReadyWebhook` | `core/reporting-delivery-ready-webhook.json#` | _adapter |
| `ReportingDestinationOffering` | `adcp.types.protocol.GetAdCPCapabilitiesResponseAdcpPrincipalReportingDestinationOfferingsItem` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/principal/properties/reporting_destination_offerings/items` | _flat |
| `ReportingDestinationSetupState` | `adcp.types.enums.ReportingDestinationSetupState` | `enums/reporting-destination-setup-state.json#` | _flat |
| `ReportingDimensions` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensions` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions` | legacy_names |
| `ReportingFileCompression` | `adcp.types.core.ReportingFileCompression` | `core/reporting-file-compression.json#` | _adapter |
| `ReportingFileEntry` | `adcp.types.core.ReportingFileEntry` | `core/reporting-file-entry.json#` | _adapter |
| `ReportingFileManifest` | `adcp.types.core.ReportingFileManifest` | `core/reporting-file-manifest.json#` | _adapter |
| `ReportingFinality` | `adcp.types.enums.ReportingFinality` | `enums/reporting-finality.json#` | _flat |
| `ReportingFrequency` | `adcp.types.enums.ReportingFrequency` | `enums/reporting-frequency.json#` | _adapter |
| `ReportingHealth` | `adcp.types.enums.ReportingHealth` | `enums/reporting-health.json#` | _flat |
| `ReportingLedgerChangedWebhook` | `adcp.types.core.ReportingLedgerChangedWebhook` | `core/reporting-ledger-changed-webhook.json#` | _flat |
| `ReportingMaterialization` | `adcp.types.core.ReportingMaterialization` | `core/reporting-materialization.json#` | _adapter |
| `ReportingObligation` | `adcp.types.core.ReportingObligation` | `core/reporting-obligation.json#` | _adapter |
| `ReportingObligationCounts` | `adcp.types.media_buy.SuccessfulLookupObligationCounts` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/obligation_counts` | _adapter |
| `ReportingOperationsContact` | `adcp.types.core.ReportingDeliveryCapabilitiesOperationsContact` | `core/reporting-delivery-capabilities.json#/properties/operations_contact` | _adapter |
| `ReportingPeriod` | `adcp.types.creative.GetCreativeDeliveryResponseReportingPeriod` | `creative/get-creative-delivery-response.json#/properties/reporting_period` | _adapter |
| `ReportingProfile` | `adcp.types.core.ReportingDeliveryOfferingReportingProfile` | `core/reporting-delivery-offering.json#/properties/reporting_profile` | legacy_names |
| `ReportingReceipt` | `adcp.types.core.ReportingReceipt` | `core/reporting-receipt.json#` | _adapter |
| `ReportingReconciliationMode` | `adcp.types.core.ReportingReconciliationMode` | `core/reporting-reconciliation-mode.json#` | _adapter |
| `ReportingReliabilityMeasurementPeriod` | `adcp.types.core.ReportingReliabilityStatisticsReportingReliabilityMeasurementPeriod` | `core/reporting-reliability-statistics.json#/definitions/ReportingReliabilityMeasurementPeriod` | legacy_names |
| `ReportingReliabilityStatistics` | `adcp.types.core.ReportingReliabilityStatistics` | `core/reporting-reliability-statistics.json#` | _flat |
| `ReportingReliabilityStatisticsAdjustmentMagnitudeItem` | `adcp.types.core.ReportingReliabilityStatisticsAdjustmentMagnitudeItem` | `core/reporting-reliability-statistics.json#/properties/adjustment_magnitude/items` | _flat |
| `ReportingReliabilityStatisticsEvidence` | `adcp.types.core.ReportingReliabilityStatisticsEvidence` | `core/reporting-reliability-statistics.json#/properties/evidence` | _flat |
| `ReportingReliabilityStatisticsLatencyPercentiles` | `adcp.types.core.ReportingReliabilityStatisticsLatencyPercentiles` | `core/reporting-reliability-statistics.json#/definitions/LatencyPercentiles` | _flat |
| `ReportingReliabilityStatisticsReportingReliabilityMeasurementPeriod` | `adcp.types.core.ReportingReliabilityStatisticsReportingReliabilityMeasurementPeriod` | `core/reporting-reliability-statistics.json#/definitions/ReportingReliabilityMeasurementPeriod` | _flat |
| `ReportingReportDefinition` | `adcp.types.core.ReportingReportDefinition` | `core/reporting-report-definition.json#` | _adapter |
| `ReportingReportDefinitionCalendar` | `adcp.types.core.ReportingReportDefinitionCalendar` | `core/reporting-report-definition.json#/properties/calendar` | _flat |
| `ReportingReportDefinitionFinalityPoliciesItem` | `adcp.types.core.ReportingReportDefinitionFinalityPoliciesItem` | `core/reporting-report-definition.json#/properties/finality_policies/items` | _flat |
| `ReportingReportDefinitionMetricsItem` | `adcp.types.core.ReportingReportDefinitionMetricsItem` | `core/reporting-report-definition.json#/properties/metrics/items` | _flat |
| `ReportingReportDefinitionRestatementPolicy` | `adcp.types.core.ReportingReportDefinitionRestatementPolicy` | `core/reporting-report-definition.json#/properties/restatement_policy` | _flat |
| `ReportingReportDefinitionSource` | `adcp.types.core.ReportingReportDefinitionSource` | `core/reporting-report-definition.json#/properties/source` | _flat |
| `ReportingResource` | `adcp.types.core.ReportingResource` | `core/reporting-resource.json#` | _adapter |
| `ReportingRevision` | `adcp.types.core.ReportingRevision` | `core/reporting-revision.json#` | _adapter |
| `ReportingRevisionBinding` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseReportingRevisionBinding` | `media-buy/get-media-buy-delivery-response.json#/properties/reporting_revision_binding` | legacy_names |
| `ReportingSchedule` | `adcp.types.core.ReportingSchedule` | `core/reporting-schedule.json#` | _adapter |
| `ReportingScheduleOffering` | `adcp.types.core.ReportingScheduleOffering` | `core/reporting-schedule-offering.json#` | _adapter |
| `ReportingStatusChangedWebhook` | `adcp.types.core.ReportingStatusChangedWebhook` | `core/reporting-status-changed-webhook.json#` | _flat |
| `ReportingStatusIssue` | `adcp.types.core.ReportingStatusIssue` | `core/reporting-status-issue.json#` | _adapter |
| `ReportingVerification` | `adcp.types.core.ReportingVerification` | `core/reporting-verification.json#` | _adapter |
| `ReportingVerificationNativeCommitEvidence` | `adcp.types.core.ReportingVerificationNativeCommitEvidence` | `core/reporting-verification.json#/properties/native_commit_evidence` | _flat |
| `ReportingVerificationPhysicalChecksumsItem` | `adcp.types.core.ReportingVerificationPhysicalChecksumsItem` | `core/reporting-verification.json#/properties/physical_checksums/items` | _flat |
| `ReportingVerificationProfile` | `adcp.types.core.ReportingVerificationProfile` | `core/reporting-verification-profile.json#` | _adapter |
| `ReportingVerificationProfileSet` | `adcp.types.core.ReportingVerificationProfileSet` | `core/reporting-verification-profile-set.json#` | _flat |
| `ReportingWebhook` | `adcp.types.core.ReportingWebhook` | `core/reporting-webhook.json#` | _adapter |
| `ReportingWebhookAuthentication` | `adcp.types.common.PushNotificationConfigAuthentication` | `core/push-notification-config.json#/properties/authentication` | _adapter |
| `ReportingWriteDestination` | `adcp.types.core.ReportingWriteDestination` | `core/reporting-write-destination.json#` | _adapter |
| `ReportingWriteDestination1` | `adcp.types.core.ReportingWriteDestinationExisting` | `core/reporting-write-destination.json#/oneOf/0` | _flat |
| `ReportingWriteDestination2` | `adcp.types.core.ProvisionBinding` | `core/reporting-write-destination.json#/oneOf/1` | _flat |
| `ReportingWriteDestinationExisting` | `adcp.types.core.ReportingWriteDestinationExisting` | `core/reporting-write-destination.json#/oneOf/0` | _flat |
| `RepresentationDestination` | `adcp.types.core.RepresentationDestination` | `core/representation-destination.json#` | _flat |
| `RepresentationRejection` | `adcp.types.core.RepresentationRejection` | `core/representation-rejection.json#` | _flat |
| `RepresentationResolution` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeRepresentationResolution` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/representation_resolution` | legacy_names |
| `RepresentationSelection` | `adcp.types.core.RepresentationSelection` | `core/representation-selection.json#` | _flat |
| `RepresentationSelectionStrategy` | `adcp.types.enums.RepresentationSelectionStrategy` | `enums/representation-selection-strategy.json#` | _flat |
| `Request` | `adcp.types.creative.PreviewCreativeRequestRequestsItem` | `creative/preview-creative-request.json#/properties/requests/items` | _adapter |
| `RequestProposalsAsyncSubmitted` | `adcp.types.core.RequestProposalsAsyncSubmitted` | `core/async-response-data.json#/anyOf/6` | _flat |
| `RequestProposalsInputRequired` | `adcp.types.media_buy.RequestProposalsInputRequired` | `media-buy/request-proposals-async-response-input-required.json#` | _flat |
| `RequestProposalsRequest` | `adcp.types.media_buy.RequestProposalsRequest` | `media-buy/request-proposals-request.json#` | _adapter |
| `RequestProposalsRequestAccount` | `adcp.types.media_buy.RequestProposalsRequestAccount` | `media-buy/request-proposals-request.json#/anyOf/1` | _flat |
| `RequestProposalsRequestBrand` | `adcp.types.media_buy.RequestProposalsRequestBrand` | `media-buy/request-proposals-request.json#/anyOf/0` | _flat |
| `RequestProposalsRequestOpportunity` | `adcp.types.media_buy.RequestProposalsRequestOpportunity` | `media-buy/request-proposals-request.json#/properties/opportunity` | _flat |
| `RequestProposalsResponse` | `adcp.types.media_buy.RequestProposalsResponse` | `media-buy/request-proposals-response.json#` | _adapter |
| `RequestProposalsResponse1` | `adcp.types.media_buy.ProposedCompleted` | `media-buy/request-proposals-response.json#/anyOf/0` | legacy_names |
| `RequestProposalsResponse2` | `adcp.types.media_buy.ProductsAvailableCompleted` | `media-buy/request-proposals-response.json#/anyOf/1` | legacy_names |
| `RequestProposalsResponse3` | `adcp.types.media_buy.RejectedCompleted` | `media-buy/request-proposals-response.json#/anyOf/2` | legacy_names |
| `RequestProposalsResponse4` | `adcp.types.media_buy.RequestProposalsResponseSubmitted` | `media-buy/request-proposals-response.json#/anyOf/3` | legacy_names |
| `RequestProposalsResponseCompactTaskSubmitted` | `adcp.types.core.RequestProposalsResponseCompactTaskSubmitted` | `core/async-response-data.json#/anyOf/5` | _flat |
| `RequestProposalsResponseIncompleteItem` | `adcp.types.media_buy.RequestProposalsResponseIncompleteItem` | `media-buy/request-proposals-response.json#/properties/incomplete/items` | _flat |
| `RequestProposalsResponseProductsAvailableCompleted` | `adcp.types.core.RequestProposalsResponseProductsAvailableCompleted` | `core/async-response-data.json#/anyOf/5` | _flat |
| `RequestProposalsResponseProposalsItem` | `adcp.types.media_buy.RequestProposalsResponseProposalsItem` | `media-buy/request-proposals-response.json#/properties/proposals/items` | _flat |
| `RequestProposalsResponseProposedCompleted` | `adcp.types.core.RequestProposalsResponseProposedCompleted` | `core/async-response-data.json#/anyOf/5` | _flat |
| `RequestProposalsResponsePurchaseContinuation` | `adcp.types.media_buy.RequestProposalsResponsePurchaseContinuation` | `media-buy/request-proposals-response.json#/properties/purchase_continuation` | _flat |
| `RequestProposalsResponseRejectedCompleted` | `adcp.types.core.RequestProposalsResponseRejectedCompleted` | `core/async-response-data.json#/anyOf/5` | _flat |
| `RequestProposalsResponseSubmitted` | `adcp.types.media_buy.RequestProposalsResponseSubmitted` | `media-buy/request-proposals-response.json#/anyOf/3` | _flat |
| `RequestProposalsSubmitted` | `adcp.types.media_buy.RequestProposalsSubmitted` | `media-buy/request-proposals-async-response-submitted.json#` | _flat |
| `RequestProposalsWorking` | `adcp.types.media_buy.RequestProposalsWorking` | `media-buy/request-proposals-async-response-working.json#` | _flat |
| `RequestSigning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseRequestSigning` | `protocol/get-adcp-capabilities-response.json#/properties/request_signing` | legacy_names |
| `RequestSigningErrorCode` | `adcp.types.enums.RequestSigningErrorCode` | `enums/request-signing-error-code.json#` | _flat |
| `RequiredDisclosure` | `adcp.types.core.CreativeBriefComplianceRequiredDisclosuresItem` | `core/creative-brief.json#/properties/compliance/properties/required_disclosures/items` | _flat |
| `RequiredGeoTargetingItem` | `adcp.types.core.ProductFiltersRequiredGeoTargetingItem` | `core/product-filters.json#/properties/required_geo_targeting/items` | legacy_names |
| `RequiredPerformanceStandard` | `adcp.types.core.ProductOfferFiltersRequiredPerformanceStandardsItem` | `core/product-offer-filters.json#/properties/required_performance_standards/items` | _flat |
| `Requirement` | `adcp.types.property.ValidationResultFeaturesItemRequirement` | `property/validation-result.json#/properties/features/items/properties/requirement` | legacy_names |
| `RequoteRequiredDetails` | `adcp.types.error_details.RequoteRequiredDetails` | `error-details/requote-required.json#` | _adapter |
| `ResolvedPolicy` | `adcp.types.governance.SyncPlansResponsePlansItemResolvedPoliciesItem` | `governance/sync-plans-response.json#/properties/plans/items/properties/resolved_policies/items` | _flat |
| `Resolver` | `adcp.types.core.AttestationCapabilitiesAcceptedIssuersItemResolversItem` | `core/attestation-capabilities.json#/properties/accepted_issuers/items/properties/resolvers/items` | _flat |
| `ResourceRef` | `adcp.types.core.DownstreamConnectionRequirementResourceRef` | `core/downstream-connection-requirement.json#/properties/resource_ref` | legacy_names |
| `Response` | `adcp.types.creative.PreviewCreativeBatchResponseResultsItemResponse` | `creative/preview-creative-response.json#/oneOf/1/properties/results/items/properties/response` | _adapter |
| `ResponsePayload` | `adcp.types.core.ResponsePayloadJWSEnvelopeResponsePayload` | `core/response-payload-jws-envelope.json#/definitions/response_payload` | legacy_names |
| `ResponsePayloadJWSEnvelope` | `adcp.types.core.ResponsePayloadJWSEnvelope` | `core/response-payload-jws-envelope.json#` | _flat |
| `ResponsePayloadJWSEnvelopeResponsePayload` | `adcp.types.core.ResponsePayloadJWSEnvelopeResponsePayload` | `core/response-payload-jws-envelope.json#/definitions/response_payload` | _flat |
| `ResponsePayloadJwsEnvelope` | `adcp.types.core.ResponsePayloadJWSEnvelope` | `core/response-payload-jws-envelope.json#` | _adapter |
| `ResponseType` | `adcp.types.enums.WebhookResponseType` | `enums/webhook-response-type.json#` | _adapter |
| `Responsive` | `adcp.types.core.LegacyFormatRendersItemDimensionsResponsive` | `core/format.json#/properties/renders/items/properties/dimensions/properties/responsive` | _adapter |
| `ResponsiveCreativeFormatDeclaration` | `adcp.types.core.ResponsiveCreativeFormatDeclaration` | `core/product-format-declaration.json#/oneOf/11` | _flat |
| `RestatementPolicy` | `adcp.types.core.ReportingReportDefinitionRestatementPolicy` | `core/reporting-report-definition.json#/properties/restatement_policy` | legacy_names |
| `RestrictedAttribute` | `adcp.types.enums.RestrictedAttribute` | `enums/restricted-attribute.json#` | _flat |
| `Result` | `adcp.types.protocol.GetPrincipalResponseResult` | `protocol/get-principal-response.json#/properties/result` | _adapter |
| `Result13` | `adcp.types.protocol.AppliedPrincipalConfiguration` | `protocol/sync-principal-response.json#/properties/result/oneOf/0` | _adapter |
| `Result15` | `adcp.types.protocol.FailedPrincipalSync` | `protocol/sync-principal-response.json#/properties/result/oneOf/2` | _adapter |
| `Result2` | `adcp.types.protocol.CurrentPrincipalConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/0` | _adapter |
| `Result3` | `adcp.types.protocol.RecognizedPrincipalWithoutStandingConfiguration` | `protocol/get-principal-response.json#/properties/result/oneOf/1` | _adapter |
| `Result5` | `adcp.types.protocol.FailedPrincipalRead` | `protocol/get-principal-response.json#/properties/result/oneOf/3` | _adapter |
| `ResultEntry1` | `adcp.types.brand.VerifyBrandClaimsResultSuccess` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/0` | _flat |
| `ResultEntry2` | `adcp.types.brand.VerifyBrandClaimsResultError` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/1` | _flat |
| `Results` | `adcp.types.media_buy.GetMediaBuyDeliveryResponse` | `media-buy/get-media-buy-delivery-response.json#` | _adapter |
| `Results1` | `adcp.types.media_buy.Results` | `media-buy/decline-proposals-response.json#/anyOf/0` | legacy_names |
| `Results2` | `adcp.types.media_buy.Results` | `media-buy/decline-proposals-response.json#/anyOf/0` | legacy_names |
| `Results20` | `adcp.types.media_buy.RecordedReportingReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/0` | _flat |
| `Results21` | `adcp.types.media_buy.UnchangedReportingReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/1` | _flat |
| `Results22` | `adcp.types.media_buy.RecordedReportingAdjustmentReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/2` | _flat |
| `Results23` | `adcp.types.media_buy.UnchangedReportingAdjustmentReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/3` | _flat |
| `Results26` | `adcp.types.media_buy.UnchangedReportingConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/1` | _flat |
| `Results27` | `adcp.types.media_buy.FailedReportingConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/2` | _flat |
| `ResultsSummary` | `adcp.types.content_standards.ResultsSummary` | `content-standards/validate-content-delivery-response.json#/oneOf/0` | _flat |
| `RetiredDestination` | `adcp.types.core.PrincipalStateRetiredDestinationsItem` | `core/principal-state.json#/properties/retired_destinations/items` | _flat |
| `RevenueShare` | `adcp.types.core.RevenueShare` | `core/pricing-option.json#/oneOf/7` | _flat |
| `RevenueSharePricingOption` | `adcp.types.pricing_options.RevenueSharePricingOption` | `pricing-options/revenue-share-option.json#` | _flat |
| `Revise` | `adcp.types.media_buy.Revise` | `media-buy/proposal-refinement.json#/oneOf/1` | _flat |
| `ReviseAlternatives` | `adcp.types.media_buy.ReviseAlternatives` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/2` | _flat |
| `ReviseConstraints` | `adcp.types.media_buy.ReviseConstraints` | `media-buy/proposal-refinement.json#/oneOf/1/anyOf/0` | _flat |
| `Revised` | `adcp.types.media_buy.Revised` | `media-buy/refine-proposals-response.json#/properties/results/items/oneOf/0` | _flat |
| `RevisionView` | `adcp.types.media_buy.RevisionView` | `media-buy/get-reporting-status-response.json#/oneOf/0/oneOf/2` | _flat |
| `RevisionViewPagination` | `adcp.types.media_buy.RevisionViewPagination` | `media-buy/get-reporting-status-response.json#/oneOf/0/oneOf/1/properties/pagination` | _flat |
| `RevocationNotification` | `adcp.types.brand.RevocationNotification` | `brand/revocation-notification.json#` | _flat |
| `RevokedPublisherDomain` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain1` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain2` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain3` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain4` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain5` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RevokedPublisherDomain6` | `adcp.types.adagents.AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem` | `adagents.json#/oneOf/1/properties/revoked_publisher_domains/items` | _flat |
| `RightType` | `adcp.types.enums.RightType` | `enums/right-type.json#` | _flat |
| `RightUse` | `adcp.types.enums.RightUse` | `enums/right-use.json#` | _flat |
| `RightsAgent` | `adcp.types.core.RightsConstraintRightsAgent` | `core/rights-constraint.json#/properties/rights_agent` | legacy_names |
| `RightsAttestationEvaluation` | `adcp.types.core.RightsAttestationEvaluation` | `core/rights-attestation-evaluation.json#` | _flat |
| `RightsAttestationEvaluationEvaluation` | `adcp.types.core.RightsAttestationEvaluationEvaluation` | `core/rights-attestation-evaluation.json#/properties/evaluation` | _flat |
| `RightsAttestationEvaluationEvaluationActionBinding` | `adcp.types.core.RightsAttestationEvaluationEvaluationActionBinding` | `core/rights-attestation-evaluation.json#/properties/evaluation/allOf/1/properties/action_binding` | _flat |
| `RightsAttestationEvaluationReference` | `adcp.types.core.RightsAttestationEvaluationReference` | `core/rights-attestation-evaluation.json#/properties/reference` | _flat |
| `RightsAttestations` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyRightsAttestations` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/rights_attestations` | legacy_names |
| `RightsBillingPeriod` | `adcp.types.enums.RightsBillingPeriod` | `enums/rights-billing-period.json#` | _flat |
| `RightsConstraint` | `adcp.types.core.RightsConstraint` | `core/rights-constraint.json#` | _flat |
| `RightsConstraintAttestationRefsItem` | `adcp.types.core.RightsConstraintAttestationRefsItem` | `core/rights-constraint.json#/properties/attestation_refs/items` | _flat |
| `RightsConstraintAttestationRefsItemSubject` | `adcp.types.core.RightsConstraintAttestationRefsItemSubject` | `core/rights-constraint.json#/properties/attestation_refs/items/allOf/1/properties/subject` | _flat |
| `RightsConstraintDisclosure` | `adcp.types.core.RightsConstraintDisclosure` | `core/rights-constraint.json#/properties/disclosure` | _flat |
| `RightsConstraintRightsAgent` | `adcp.types.core.RightsConstraintRightsAgent` | `core/rights-constraint.json#/properties/rights_agent` | _flat |
| `RightsPricingOption` | `adcp.types.brand.RightsPricingOption` | `brand/rights-pricing-option.json#` | _adapter |
| `RightsTerms` | `adcp.types.brand.RightsTerms` | `brand/rights-terms.json#` | _adapter |
| `RightsTermsExclusivity` | `adcp.types.brand.RightsTermsExclusivity` | `brand/rights-terms.json#/properties/exclusivity` | _flat |
| `Roas` | `adcp.types.core.BiddingPolicyRoas` | `core/bidding-policy.json#/properties/roas` | legacy_names |
| `Role2` | `adcp.types.core.AssetVariantVideo` | `core/assets/asset-union.json#/oneOf/1` | legacy_names |
| `Route` | `adcp.types.core.PublisherDesignatedPreviewProviderRoutesItem` | `core/preview-provider.json#/properties/routes/items` | _adapter |
| `RuntimeAttestation` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemEntriesItemRuntimeAttestationsItem` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/entries/items/properties/runtime_attestations/items` | _flat |
| `RuntimeAttestation1` | `adcp.types.core.AttestationResourceSubject` | `core/attestation-subject.json#/oneOf/2` | legacy_names |
| `RuntimeAttestationEvaluation` | `adcp.types.governance.CheckGovernanceResponseRuntimeAttestationEvaluationsItem` | `governance/check-governance-response.json#/properties/runtime_attestation_evaluations/items` | _flat |
| `RuntimeAttestations` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernanceRuntimeAttestations` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/runtime_attestations` | legacy_names |
| `SHA256PhysicalChecksum` | `adcp.types.core.SHA256PhysicalChecksum` | `core/reporting-verification.json#/properties/physical_checksums/items/oneOf/0` | _flat |
| `SHA512PhysicalChecksum` | `adcp.types.core.SHA512PhysicalChecksum` | `core/reporting-verification.json#/properties/physical_checksums/items/oneOf/1` | _flat |
| `SICapabilities` | `adcp.types.sponsored_intelligence.SICapabilities` | `sponsored-intelligence/si-capabilities.json#` | _flat |
| `SICapabilitiesA2ui` | `adcp.types.sponsored_intelligence.SICapabilitiesA2ui` | `sponsored-intelligence/si-capabilities.json#/properties/a2ui` | _flat |
| `SICapabilitiesCommerce` | `adcp.types.sponsored_intelligence.SICapabilitiesCommerce` | `sponsored-intelligence/si-capabilities.json#/properties/commerce` | _flat |
| `SICapabilitiesComponents` | `adcp.types.sponsored_intelligence.SICapabilitiesComponents` | `sponsored-intelligence/si-capabilities.json#/properties/components` | _flat |
| `SICapabilitiesModalities` | `adcp.types.sponsored_intelligence.SICapabilitiesModalities` | `sponsored-intelligence/si-capabilities.json#/properties/modalities` | _flat |
| `SIComponentCatalog` | `adcp.types.a2ui.SIComponentCatalog` | `a2ui/si-catalog.json#` | _flat |
| `SIContextUse` | `adcp.types.sponsored_intelligence.SIContextUse` | `sponsored-intelligence/si-context-use.json#` | _flat |
| `SIGetOfferingRequest` | `adcp.types.sponsored_intelligence.SIGetOfferingRequest` | `sponsored-intelligence/si-get-offering-request.json#` | _flat |
| `SIGetOfferingResponse` | `adcp.types.sponsored_intelligence.SIGetOfferingResponse` | `sponsored-intelligence/si-get-offering-response.json#` | _flat |
| `SIGetOfferingResponseMatchingProductsItem` | `adcp.types.sponsored_intelligence.SIGetOfferingResponseMatchingProductsItem` | `sponsored-intelligence/si-get-offering-response.json#/properties/matching_products/items` | _flat |
| `SIGetOfferingResponseOffering` | `adcp.types.sponsored_intelligence.SIGetOfferingResponseOffering` | `sponsored-intelligence/si-get-offering-response.json#/properties/offering` | _flat |
| `SIIdentity` | `adcp.types.sponsored_intelligence.SIIdentity` | `sponsored-intelligence/si-identity.json#` | _flat |
| `SIIdentityPrivacyPolicyAcknowledged` | `adcp.types.sponsored_intelligence.SIIdentityPrivacyPolicyAcknowledged` | `sponsored-intelligence/si-identity.json#/properties/privacy_policy_acknowledged` | _flat |
| `SIIdentityUser` | `adcp.types.sponsored_intelligence.SIIdentityUser` | `sponsored-intelligence/si-identity.json#/properties/user` | _flat |
| `SIIdentityUserShippingAddress` | `adcp.types.sponsored_intelligence.SIIdentityUserShippingAddress` | `sponsored-intelligence/si-identity.json#/properties/user/properties/shipping_address` | _flat |
| `SIInitiateSessionRequest` | `adcp.types.sponsored_intelligence.SIInitiateSessionRequest` | `sponsored-intelligence/si-initiate-session-request.json#` | _flat |
| `SIInitiateSessionResponse` | `adcp.types.sponsored_intelligence.SIInitiateSessionResponse` | `sponsored-intelligence/si-initiate-session-response.json#` | _flat |
| `SIInitiateSessionResponseResponse` | `adcp.types.sponsored_intelligence.SIInitiateSessionResponseResponse` | `sponsored-intelligence/si-initiate-session-response.json#/properties/response` | _flat |
| `SISendMessageRequest` | `adcp.types.sponsored_intelligence.SISendMessageRequest` | `sponsored-intelligence/si-send-message-request.json#` | _flat |
| `SISendMessageRequestActionResponse` | `adcp.types.sponsored_intelligence.SISendMessageRequestActionResponse` | `sponsored-intelligence/si-send-message-request.json#/properties/action_response` | _flat |
| `SISendMessageResponse` | `adcp.types.sponsored_intelligence.SISendMessageResponse` | `sponsored-intelligence/si-send-message-response.json#` | _flat |
| `SISendMessageResponseHandoff` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoff` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff` | _flat |
| `SISendMessageResponseHandoffContextForCheckout` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoffContextForCheckout` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff/properties/context_for_checkout` | _flat |
| `SISendMessageResponseHandoffIntent` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoffIntent` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff/properties/intent` | _flat |
| `SISendMessageResponseHandoffIntentPrice` | `adcp.types.sponsored_intelligence.SISendMessageResponseHandoffIntentPrice` | `sponsored-intelligence/si-send-message-response.json#/properties/handoff/properties/intent/properties/price` | _flat |
| `SISendMessageResponseResponse` | `adcp.types.sponsored_intelligence.SISendMessageResponseResponse` | `sponsored-intelligence/si-send-message-response.json#/properties/response` | _flat |
| `SISessionStatus` | `adcp.types.enums.SISessionStatus` | `enums/si-session-status.json#` | _flat |
| `SISponsoredContext` | `adcp.types.sponsored_intelligence.SISponsoredContext` | `sponsored-intelligence/si-sponsored-context.json#` | _flat |
| `SISponsoredContextDeclaredBy` | `adcp.types.sponsored_intelligence.SISponsoredContextDeclaredBy` | `sponsored-intelligence/si-sponsored-context.json#/properties/declared_by` | _flat |
| `SISponsoredContextDisclosureObligation` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligation` | `sponsored-intelligence/si-sponsored-context.json#/properties/disclosure_obligation` | _flat |
| `SISponsoredContextDisclosureObligationJurisdictionsItem` | `adcp.types.sponsored_intelligence.SISponsoredContextDisclosureObligationJurisdictionsItem` | `sponsored-intelligence/si-sponsored-context.json#/properties/disclosure_obligation/properties/jurisdictions/items` | _flat |
| `SISponsoredContextPayingPrincipal` | `adcp.types.sponsored_intelligence.SISponsoredContextPayingPrincipal` | `sponsored-intelligence/si-sponsored-context.json#/properties/paying_principal` | _flat |
| `SISponsoredContextPayingPrincipalAccount` | `adcp.types.sponsored_intelligence.SISponsoredContextPayingPrincipalAccount` | `sponsored-intelligence/si-sponsored-context.json#/properties/paying_principal/properties/account` | _flat |
| `SISponsoredContextReceipt` | `adcp.types.sponsored_intelligence.SISponsoredContextReceipt` | `sponsored-intelligence/si-sponsored-context-receipt.json#` | _flat |
| `SISponsoredContextReceiptHostReceipt` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceipt` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt` | _flat |
| `SISponsoredContextReceiptHostReceiptDisclosureCommitment` | `adcp.types.sponsored_intelligence.SISponsoredContextReceiptHostReceiptDisclosureCommitment` | `sponsored-intelligence/si-sponsored-context-receipt.json#/properties/host_receipt/properties/disclosure_commitment` | _flat |
| `SITerminateSessionRequest` | `adcp.types.sponsored_intelligence.SITerminateSessionRequest` | `sponsored-intelligence/si-terminate-session-request.json#` | _flat |
| `SITerminateSessionRequestTerminationContext` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContext` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context` | _flat |
| `SITerminateSessionRequestTerminationContextTransactionIntent` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContextTransactionIntent` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context/properties/transaction_intent` | _flat |
| `SITerminateSessionResponse` | `adcp.types.sponsored_intelligence.SITerminateSessionResponse` | `sponsored-intelligence/si-terminate-session-response.json#` | _flat |
| `SITerminateSessionResponseAcpHandoff` | `adcp.types.sponsored_intelligence.SITerminateSessionResponseAcpHandoff` | `sponsored-intelligence/si-terminate-session-response.json#/properties/acp_handoff` | _flat |
| `SITerminateSessionResponseFollowUp` | `adcp.types.sponsored_intelligence.SITerminateSessionResponseFollowUp` | `sponsored-intelligence/si-terminate-session-response.json#/properties/follow_up` | _flat |
| `SIUIElement` | `adcp.types.sponsored_intelligence.SIUIElement` | `sponsored-intelligence/si-ui-element.json#` | _flat |
| `SLAWindow` | `adcp.types.core.SLAWindow` | `core/sla-window.json#` | _flat |
| `Salary` | `adcp.types.core.JobItemSalary` | `core/job-item.json#/properties/salary` | legacy_names |
| `SalesAssisted` | `adcp.types.media_buy.SalesAssisted` | `media-buy/acceptance-policy-requirement.json#/oneOf/8` | _flat |
| `ScalarBinding` | `adcp.types.core.CatalogFieldBindingScalarBinding` | `core/requirements/catalog-field-binding.json#/definitions/ScalarBinding` | legacy_names |
| `ScanType` | `adcp.types.enums.ScanType` | `enums/scan-type.json#` | _flat |
| `Scheme` | `adcp.types.common.AuthenticationScheme` | `enums/auth-scheme.json#` | _adapter |
| `ScopeCapability` | `adcp.types.core.BiddingPolicyCapabilityScopeCapability` | `core/bidding-policy-capability.json#/definitions/scope_capability` | legacy_names |
| `ScopedCreativeApproval` | `adcp.types.core.ScopedCreativeApproval` | `core/creative-approval-scope.json#` | _flat |
| `ScrollProgressScrollScrollLinked` | `adcp.types.formats.ScrollProgressScrollScrollLinked` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/3` | _flat |
| `ScrollThresholdScroll` | `adcp.types.formats.ScrollThresholdScroll` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/2` | _flat |
| `SealedCredential` | `adcp.types.trusted_match.IdentityMatchRequestSealedCredentialsItem` | `trusted-match/identity-match-request.json#/properties/sealed_credentials/items` | _flat |
| `SearchBrandResult` | `adcp.types.brand.SearchBrandsResponseSearchBrandResult` | `brand/search-brands-response.json#/definitions/SearchBrandResult` | legacy_names |
| `SearchBrandsError` | `adcp.types.brand.SearchBrandsError` | `brand/search-brands-response.json#/oneOf/1` | _flat |
| `SearchBrandsRequest` | `adcp.types.brand.SearchBrandsRequest` | `brand/search-brands-request.json#` | _flat |
| `SearchBrandsResponse` | `adcp.types.brand.SearchBrandsResponse` | `brand/search-brands-response.json#` | _flat |
| `SearchBrandsResponseSearchBrandResult` | `adcp.types.brand.SearchBrandsResponseSearchBrandResult` | `brand/search-brands-response.json#/definitions/SearchBrandResult` | _flat |
| `SearchBrandsResponseSearchBrandResultLogosItem` | `adcp.types.brand.SearchBrandsResponseSearchBrandResultLogosItem` | `brand/search-brands-response.json#/definitions/SearchBrandResult/properties/logos/items` | _flat |
| `SearchBrandsResponseSearchBrandResultRights` | `adcp.types.brand.SearchBrandsResponseSearchBrandResultRights` | `brand/search-brands-response.json#/definitions/SearchBrandResult/properties/rights` | _flat |
| `SearchBrandsSuccess` | `adcp.types.brand.SearchBrandsSuccess` | `brand/search-brands-response.json#/oneOf/0` | _flat |
| `Security` | `adcp.types.core.WebhookAssetSecurity` | `core/assets/webhook-asset.json#/properties/security` | _adapter |
| `SeedSource` | `adcp.types.core.SignalDefinitionModelingSeedSource` | `core/signal-definition.json#/properties/modeling/properties/seed_source` | _flat |
| `SeedSuccess` | `adcp.types.compliance.SeedSuccess` | `compliance/comply-test-controller-response.json#/oneOf/4` | _flat |
| `Segment` | `adcp.types.creative.VideoBriefSegmentsItem` | `creative/video-brief.json#/properties/segments/items` | _flat |
| `SegmentId` | `adcp.types.core.SegmentId` | `core/activation-key.json#/oneOf/0` | _flat |
| `SegmentIdActivationKey` | `adcp.types.core.SegmentId` | `core/activation-key.json#/oneOf/0` | _adapter |
| `SelectedCollections` | `adcp.types.core.SelectedCollections` | `core/collection-selection.json#/oneOf/0` | _flat |
| `SelectedCollectionsCollectionsItem` | `adcp.types.core.SelectedCollectionsCollectionsItem` | `core/collection-selection.json#/oneOf/0/properties/collections/items` | _flat |
| `SelectedPlacements` | `adcp.types.core.SelectedPlacements` | `core/placement-selection.json#/oneOf/0` | _flat |
| `Selector` | `adcp.types.core.RemoveTargetingSetValuesSelector` | `core/targeting-modification.json#/oneOf/1/properties/selector` | legacy_names |
| `SellerAgentReference` | `adcp.types.core.SellerAgentReference` | `core/seller-agent-ref.json#` | _adapter |
| `SellerInline` | `adcp.types.core.SellerInline` | `core/canonical-placement.json#/oneOf/1` | _flat |
| `SellerInlinePlacementIdentity` | `adcp.types.core.SellerInlinePlacementIdentity` | `core/placement-identity.json#/oneOf/1` | _flat |
| `SellerPolicyDeclineReason` | `adcp.types.enums.SellerPolicyDeclineReason` | `enums/seller-policy-decline-reason.json#` | _flat |
| `SellerRenderedStatefulDisplayFormatDeclaration` | `adcp.types.core.SellerRenderedStatefulDisplayFormatDeclaration` | `core/product-format-declaration.json#/oneOf/13` | _flat |
| `SellerResponse` | `adcp.types.governance.ReportPlanOutcomeRequestSellerResponse` | `governance/report-plan-outcome-request.json#/properties/seller_response` | legacy_names |
| `ServiceAccount` | `adcp.types.content_standards.ServiceAccount` | `content-standards/artifact.json#/$defs/asset_access/oneOf/1` | _flat |
| `SettingsUpdateMode` | `adcp.types.account.SettingsUpdateMode` | `account/sync-accounts-request.json#/properties/accounts/items/oneOf/1` | _flat |
| `Setup` | `adcp.types.common.AccountSetup` | `core/account.json#/properties/setup` | _adapter |
| `SharedSlot` | `adcp.types.formats.CanonicalFormatCoordinatedPlacementsSharedSlotsItem` | `formats/canonical/coordinated_placements.json#/properties/shared_slots/items` | _flat |
| `ShippingAddress` | `adcp.types.sponsored_intelligence.SIIdentityUserShippingAddress` | `sponsored-intelligence/si-identity.json#/properties/user/properties/shipping_address` | legacy_names |
| `SiCapabilities` | `adcp.types.sponsored_intelligence.SICapabilities` | `sponsored-intelligence/si-capabilities.json#` | _adapter |
| `SiComponentCatalog` | `adcp.types.a2ui.SIComponentCatalog` | `a2ui/si-catalog.json#` | _flat |
| `SiContextUse` | `adcp.types.sponsored_intelligence.SIContextUse` | `sponsored-intelligence/si-context-use.json#` | _flat |
| `SiGetOfferingRequest` | `adcp.types.sponsored_intelligence.SIGetOfferingRequest` | `sponsored-intelligence/si-get-offering-request.json#` | _adapter |
| `SiGetOfferingResponse` | `adcp.types.sponsored_intelligence.SIGetOfferingResponse` | `sponsored-intelligence/si-get-offering-response.json#` | _adapter |
| `SiIdentity` | `adcp.types.sponsored_intelligence.SIIdentity` | `sponsored-intelligence/si-identity.json#` | _adapter |
| `SiInitiateSessionRequest` | `adcp.types.sponsored_intelligence.SIInitiateSessionRequest` | `sponsored-intelligence/si-initiate-session-request.json#` | _adapter |
| `SiInitiateSessionResponse` | `adcp.types.sponsored_intelligence.SIInitiateSessionResponse` | `sponsored-intelligence/si-initiate-session-response.json#` | _adapter |
| `SiSendActionResponseRequest` | `adcp.types.sponsored_intelligence.SISendMessageRequest` | `sponsored-intelligence/si-send-message-request.json#` | _adapter |
| `SiSendMessageRequest` | `adcp.types.sponsored_intelligence.SISendMessageRequest` | `sponsored-intelligence/si-send-message-request.json#` | _adapter |
| `SiSendMessageResponse` | `adcp.types.sponsored_intelligence.SISendMessageResponse` | `sponsored-intelligence/si-send-message-response.json#` | _adapter |
| `SiSendTextMessageRequest` | `adcp.types.sponsored_intelligence.SISendMessageRequest` | `sponsored-intelligence/si-send-message-request.json#` | _adapter |
| `SiSessionStatus` | `adcp.types.enums.SISessionStatus` | `enums/si-session-status.json#` | _flat |
| `SiSponsoredContext` | `adcp.types.sponsored_intelligence.SISponsoredContext` | `sponsored-intelligence/si-sponsored-context.json#` | _flat |
| `SiSponsoredContextDeclaredBy` | `adcp.types.sponsored_intelligence.SISponsoredContextDeclaredBy` | `sponsored-intelligence/si-sponsored-context.json#/properties/declared_by` | _adapter |
| `SiSponsoredContextReceipt` | `adcp.types.sponsored_intelligence.SISponsoredContextReceipt` | `sponsored-intelligence/si-sponsored-context-receipt.json#` | _flat |
| `SiTerminateSessionRequest` | `adcp.types.sponsored_intelligence.SITerminateSessionRequest` | `sponsored-intelligence/si-terminate-session-request.json#` | _adapter |
| `SiTerminateSessionResponse` | `adcp.types.sponsored_intelligence.SITerminateSessionResponse` | `sponsored-intelligence/si-terminate-session-response.json#` | _adapter |
| `SiUiElement` | `adcp.types.sponsored_intelligence.SIUIElement` | `sponsored-intelligence/si-ui-element.json#` | _adapter |
| `Signal` | `adcp.types.core.WholesaleFeedEventSignal` | `core/wholesale-feed-event.json#/$defs/signal` | _adapter |
| `SignalActivation` | `adcp.types.protocol.GetAdCPCapabilitiesResponseGovernanceRuntimeAttestationsSignalActivation` | `protocol/get-adcp-capabilities-response.json#/properties/governance/properties/runtime_attestations/properties/signal_activation` | legacy_names |
| `SignalAvailabilityType` | `adcp.types.enums.SignalAvailabilityType` | `enums/signal-catalog-type.json#` | _adapter |
| `SignalBinary` | `adcp.types.core.SignalBinary` | `core/audience-selector.json#/oneOf/0` | _flat |
| `SignalCatalogType` | `adcp.types.enums.SignalAvailabilityType` | `enums/signal-catalog-type.json#` | _adapter |
| `SignalCategorical` | `adcp.types.core.SignalCategorical` | `core/audience-selector.json#/oneOf/1` | _flat |
| `SignalCondition1` | `adcp.types.core.SignalTargetingBinary` | `core/signal-targeting.json#/oneOf/0` | legacy_names |
| `SignalCondition2` | `adcp.types.core.SignalTargetingCategorical` | `core/signal-targeting.json#/oneOf/1` | legacy_names |
| `SignalCondition3` | `adcp.types.core.SignalTargetingNumeric` | `core/signal-targeting.json#/oneOf/2` | legacy_names |
| `SignalCondition4` | `adcp.types.media_buy.BuildCreativeRequestSignalConditionsItem` | `media-buy/build-creative-request.json#/properties/signal_conditions/items` | legacy_names |
| `SignalCoverageForecast` | `adcp.types.core.SignalCoverageForecast` | `core/signal-coverage-forecast.json#` | _adapter |
| `SignalCoverageForecastPointsItem` | `adcp.types.core.SignalCoverageForecastPointsItem` | `core/signal-coverage-forecast.json#/properties/points/items` | _flat |
| `SignalCoverageForecastPointsItemMetrics` | `adcp.types.core.SignalCoverageForecastPointsItemMetrics` | `core/signal-coverage-forecast.json#/properties/points/items/allOf/1/properties/metrics` | _flat |
| `SignalCoverageForecastScope` | `adcp.types.core.SignalCoverageForecastScope` | `core/signal-coverage-forecast.json#/properties/scope` | _flat |
| `SignalCreatedSignal` | `adcp.types.core.SignalCreatedSignal` | `core/wholesale-feed-event.json#/oneOf/4` | _flat |
| `SignalDefinition` | `adcp.types.core.SignalDefinition` | `core/signal-definition.json#` | _flat |
| `SignalDefinitionDataSubjectRights` | `adcp.types.core.SignalDefinitionDataSubjectRights` | `core/signal-definition.json#/properties/data_subject_rights` | _flat |
| `SignalDefinitionDataSubjectRightsChannelsItem` | `adcp.types.core.SignalDefinitionDataSubjectRightsChannelsItem` | `core/signal-definition.json#/properties/data_subject_rights/properties/channels/items` | _flat |
| `SignalDefinitionEnrichment` | `adcp.types.core.SignalDefinitionEnrichment` | `core/signal-definition-enrichment.json#` | _adapter |
| `SignalDefinitionModeling` | `adcp.types.core.SignalDefinitionModeling` | `core/signal-definition.json#/properties/modeling` | _flat |
| `SignalDefinitionModelingSeedSource` | `adcp.types.core.SignalDefinitionModelingSeedSource` | `core/signal-definition.json#/properties/modeling/properties/seed_source` | _flat |
| `SignalDefinitionOnboarder` | `adcp.types.core.SignalDefinitionOnboarder` | `core/signal-definition.json#/properties/onboarder` | _flat |
| `SignalDefinitionRange` | `adcp.types.core.SignalDefinitionRange` | `core/signal-definition.json#/properties/range` | _flat |
| `SignalDefinitionTaxonomy` | `adcp.types.core.SignalDefinitionTaxonomy` | `core/signal-definition.json#/properties/taxonomy` | _flat |
| `SignalDefinitionTaxonomyValueMappingsItem` | `adcp.types.core.SignalDefinitionTaxonomyValueMappingsItem` | `core/signal-definition.json#/properties/taxonomy/properties/value_mappings/items` | _flat |
| `SignalDefinitionTaxonomyValuesItem` | `adcp.types.core.SignalDefinitionTaxonomyValuesItem` | `core/signal-definition.json#/properties/taxonomy/properties/values/items` | _flat |
| `SignalFilters` | `adcp.types.core.SignalFilters` | `core/signal-filters.json#` | _adapter |
| `SignalForecastDimension` | `adcp.types.core.SignalForecastDimension` | `core/forecast-dimension-signal.json#` | _flat |
| `SignalID` | `adcp.types.core.SignalID` | `core/signal-id.json#` | _flat |
| `SignalIDAgent` | `adcp.types.core.SignalIDAgent` | `core/signal-id.json#/oneOf/1` | _flat |
| `SignalIDCatalog` | `adcp.types.core.SignalIDCatalog` | `core/signal-id.json#/oneOf/0` | _flat |
| `SignalId` | `adcp.types.core.SignalID` | `core/signal-id.json#` | _flat |
| `SignalId8` | `adcp.types.core.SignalIDCatalog` | `core/signal-id.json#/oneOf/0` | _flat |
| `SignalId9` | `adcp.types.core.SignalIDAgent` | `core/signal-id.json#/oneOf/1` | _flat |
| `SignalIds` | `adcp.types.adagents.SignalIds` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/4` | _flat |
| `SignalListing` | `adcp.types.core.SignalListing` | `core/signal-listing.json#` | _adapter |
| `SignalListingRange` | `adcp.types.common.SignalListingRange` | `core/signal-listing.json#/properties/range` | _flat |
| `SignalModelingDisclosure` | `adcp.types.core.SignalModelingDisclosure` | `core/signal-modeling-disclosure.json#` | _flat |
| `SignalModelingDisclosureJurisdictionsItem` | `adcp.types.core.SignalModelingDisclosureJurisdictionsItem` | `core/signal-modeling-disclosure.json#/properties/jurisdictions/items` | _flat |
| `SignalNumeric` | `adcp.types.core.SignalNumeric` | `core/audience-selector.json#/oneOf/2` | _flat |
| `SignalPricedSignal` | `adcp.types.core.SignalPricedSignal` | `core/wholesale-feed-event.json#/oneOf/6` | _flat |
| `SignalRef` | `adcp.types.core.SignalRef` | `core/signal-ref.json#` | _adapter |
| `SignalRef1` | `adcp.types.core.SignalRefProduct` | `core/signal-ref.json#/oneOf/0` | _flat |
| `SignalRef2` | `adcp.types.core.DataProvider` | `core/signal-ref.json#/oneOf/1` | _flat |
| `SignalRef3` | `adcp.types.core.SignalRefSignalSource` | `core/signal-ref.json#/oneOf/2` | _flat |
| `SignalRefProduct` | `adcp.types.core.SignalRefProduct` | `core/signal-ref.json#/oneOf/0` | _flat |
| `SignalRefSignalSource` | `adcp.types.core.SignalRefSignalSource` | `core/signal-ref.json#/oneOf/2` | _flat |
| `SignalRemovedSignal` | `adcp.types.core.SignalRemovedSignal` | `core/wholesale-feed-event.json#/oneOf/7` | _flat |
| `SignalSelectionGroupRule` | `adcp.types.core.SignalSelectionGroupRule` | `core/signal-selection-group-rule.json#` | _flat |
| `SignalSource` | `adcp.types.enums.SignalSource` | `enums/signal-source.json#` | _flat |
| `SignalTags` | `adcp.types.adagents.SignalTags` | `adagents.json#/oneOf/1/properties/authorized_agents/items/oneOf/5` | _flat |
| `SignalTagsValue` | `adcp.types.adagents.SignalTagsValue` | `adagents.json#/oneOf/1/properties/tags/additionalProperties` | _flat |
| `SignalTargeting` | `adcp.types.core.SignalTargeting` | `core/signal-targeting.json#` | _adapter |
| `SignalTargeting1` | `adcp.types.core.SignalTargetingBinary` | `core/signal-targeting.json#/oneOf/0` | _flat |
| `SignalTargeting2` | `adcp.types.core.SignalTargetingCategorical` | `core/signal-targeting.json#/oneOf/1` | _flat |
| `SignalTargeting3` | `adcp.types.core.SignalTargetingNumeric` | `core/signal-targeting.json#/oneOf/2` | _flat |
| `SignalTargetingBinary` | `adcp.types.core.SignalTargetingBinary` | `core/signal-targeting.json#/oneOf/0` | _flat |
| `SignalTargetingCategorical` | `adcp.types.core.SignalTargetingCategorical` | `core/signal-targeting.json#/oneOf/1` | _flat |
| `SignalTargetingExpression` | `adcp.types.core.SignalTargetingExpression` | `core/signal-targeting-expression.json#` | _adapter |
| `SignalTargetingExpression1` | `adcp.types.core.SignalTargetingExpressionBinary` | `core/signal-targeting-expression.json#/oneOf/0` | _flat |
| `SignalTargetingExpression2` | `adcp.types.core.SignalTargetingExpressionCategorical` | `core/signal-targeting-expression.json#/oneOf/1` | _flat |
| `SignalTargetingExpression3` | `adcp.types.core.SignalTargetingExpressionNumeric` | `core/signal-targeting-expression.json#/oneOf/2` | _flat |
| `SignalTargetingExpressionBinary` | `adcp.types.core.SignalTargetingExpressionBinary` | `core/signal-targeting-expression.json#/oneOf/0` | _flat |
| `SignalTargetingExpressionCategorical` | `adcp.types.core.SignalTargetingExpressionCategorical` | `core/signal-targeting-expression.json#/oneOf/1` | _flat |
| `SignalTargetingExpressionNumeric` | `adcp.types.core.SignalTargetingExpressionNumeric` | `core/signal-targeting-expression.json#/oneOf/2` | _flat |
| `SignalTargetingItem` | `adcp.types.core.ProductFiltersSignalTargetingItem` | `core/product-filters.json#/properties/signal_targeting/items` | legacy_names |
| `SignalTargetingItem2` | `adcp.types.core.SignalTargetingBinary` | `core/signal-targeting.json#/oneOf/0` | legacy_names |
| `SignalTargetingItem3` | `adcp.types.core.SignalTargetingCategorical` | `core/signal-targeting.json#/oneOf/1` | legacy_names |
| `SignalTargetingItem4` | `adcp.types.core.ProductFiltersSignalTargetingItem` | `core/product-filters.json#/properties/signal_targeting/items` | legacy_names |
| `SignalTargetingNumeric` | `adcp.types.core.SignalTargetingNumeric` | `core/signal-targeting.json#/oneOf/2` | _flat |
| `SignalTargetingRules` | `adcp.types.core.SignalTargetingRules` | `core/signal-targeting-rules.json#` | _adapter |
| `SignalType` | `adcp.types.enums.SignalAvailabilityType` | `enums/signal-catalog-type.json#` | _adapter |
| `SignalUpdatedSignal` | `adcp.types.core.SignalUpdatedSignal` | `core/wholesale-feed-event.json#/oneOf/5` | _flat |
| `SignalValueType` | `adcp.types.enums.SignalValueType` | `enums/signal-value-type.json#` | _flat |
| `SignalsByProvider` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisherSignalsByProviderValue` | `trusted-match/context-match-response.json#/properties/signals_by_provider/additionalProperties` | _flat |
| `SignalsFeatures` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSignalsFeatures` | `protocol/get-adcp-capabilities-response.json#/properties/signals/properties/features` | legacy_names |
| `SignedUrl` | `adcp.types.content_standards.SignedUrl` | `content-standards/artifact.json#/$defs/asset_access/oneOf/2` | _flat |
| `SimulationSuccess` | `adcp.types.compliance.SimulationSuccess` | `compliance/comply-test-controller-response.json#/oneOf/2` | _flat |
| `Single` | `adcp.types.core.Single` | `core/async-response-data.json#/anyOf/28` | _flat |
| `SlaWindow` | `adcp.types.core.SLAWindow` | `core/sla-window.json#` | _flat |
| `Slot` | `adcp.types.formats.CanonicalFormatBaseSlotsItem` | `formats/canonical/_base.json#/properties/slots/items` | _flat |
| `Snapshot` | `adcp.types.creative.ListCreativesResponseCreativesItemSnapshot` | `creative/list-creatives-response.json#/properties/creatives/items/properties/snapshot` | _adapter |
| `SnapshotUnavailableReason` | `adcp.types.enums.SnapshotUnavailableReason` | `enums/snapshot-unavailable-reason.json#` | _adapter |
| `SocialPlacementSurface` | `adcp.types.enums.SocialPlacementSurface` | `enums/social-placement-surface.json#` | _flat |
| `Sort` | `adcp.types.common.TasksListRequestSort` | `core/tasks-list-request.json#/properties/sort` | _adapter |
| `SortApplied` | `adcp.types.common.TasksListResponseQuerySummarySortApplied` | `core/tasks-list-response.json#/properties/query_summary/properties/sort_applied` | _adapter |
| `SortDirection` | `adcp.types.common.SortDirection` | `enums/sort-direction.json#` | _adapter |
| `SortMetric` | `adcp.types.enums.SortMetric` | `enums/sort-metric.json#` | _flat |
| `SourceCoverageItem` | `adcp.types.account.ListAccountChangesResponseSourceCoverageItem` | `account/list-account-changes-response.json#/properties/source_coverage/items` | _flat |
| `SourceFinal` | `adcp.types.core.SourceFinal` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/0` | _flat |
| `SourceLocalizationReadback` | `adcp.types.core.SourceLocalizationReadback` | `core/creative-localization-readback.json#/properties/variants/items/oneOf/0` | _flat |
| `Special` | `adcp.types.core.Special` | `core/special.json#` | _flat |
| `SpecialCategory` | `adcp.types.enums.SpecialCategory` | `enums/special-category.json#` | _flat |
| `Specification` | `adcp.types.core.ProductProductCardDetailedSpecificationsItem` | `core/product.json#/properties/product_card_detailed/properties/specifications/items` | _flat |
| `Spend` | `adcp.types.account.GetAccountFinancialsSuccessSpend` | `account/get-account-financials-response.json#/oneOf/0/properties/spend` | legacy_names |
| `SponsoredIntelligence` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligence` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence` | legacy_names |
| `SponsoredPlacementFormatDeclaration` | `adcp.types.core.SponsoredPlacementFormatDeclaration` | `core/product-format-declaration.json#/oneOf/9` | _flat |
| `SponsoredPlacementType` | `adcp.types.enums.SponsoredPlacementType` | `enums/sponsored-placement-type.json#` | _flat |
| `Spot` | `adcp.types.media_buy.GetMediaBuyDeliveryRequestReportingDimensionsSpot` | `media-buy/get-media-buy-delivery-request.json#/properties/reporting_dimensions/properties/spot` | legacy_names |
| `SpotReportingCapability` | `adcp.types.core.SpotReportingCapability` | `core/spot-reporting-capability.json#` | _flat |
| `Stabilized` | `adcp.types.core.Stabilized` | `core/reporting-report-definition.json#/properties/finality_policies/items/oneOf/2` | _flat |
| `StaleResponse` | `adcp.types.error_details.StaleResponseDetails` | `error-details/stale-response.json#` | legacy_names |
| `StaleResponseDetails` | `adcp.types.error_details.StaleResponseDetails` | `error-details/stale-response.json#` | _adapter |
| `StaleResponseDetailsOriginalError` | `adcp.types.error_details.StaleResponseDetailsOriginalError` | `error-details/stale-response.json#/properties/original_error` | _flat |
| `StaleResponseDetailsUpstream` | `adcp.types.error_details.StaleResponseDetailsUpstream` | `error-details/stale-response.json#/properties/upstream` | _flat |
| `Standard` | `adcp.types.media_buy.Standard` | `media-buy/package-request.json#/properties/committed_metrics/items/oneOf/0` | _flat |
| `Standards` | `adcp.types.content_standards.Standards` | `content-standards/list-content-standards-response.json#/oneOf/0` | _flat |
| `StandardsId` | `adcp.types.content_standards.StandardsId` | `content-standards/create-content-standards-response.json#/oneOf/0` | _flat |
| `State` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayStatesItem` | `formats/canonical/seller_rendered_stateful_display.json#/properties/states/items` | _flat |
| `StateTransitionSuccess` | `adcp.types.compliance.StateTransitionSuccess` | `compliance/comply-test-controller-response.json#/oneOf/1` | _flat |
| `StatusSummary` | `adcp.types.creative.ListCreativesResponseStatusSummary` | `creative/list-creatives-response.json#/properties/status_summary` | _adapter |
| `Statuses` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryStatuses` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/statuses` | legacy_names |
| `StoreCatchment` | `adcp.types.core.TargetingOverlayStoreCatchmentsItem` | `core/targeting.json#/properties/store_catchments/items` | _flat |
| `StoreItem` | `adcp.types.core.StoreItem` | `core/store-item.json#` | _flat |
| `Storyboard` | `adcp.types.core.RegistryEventCompliancePayloadStoryboardsItem` | `core/registry-event.json#/$defs/compliancePayload/properties/storyboards/items` | _flat |
| `Structural` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural` | _adapter |
| `Subject` | `adcp.types.media_buy.AcceptanceContextSubjectsItem` | `media-buy/acceptance-context.json#/properties/subjects/items` | _flat |
| `SubmittedSubmitted` | `adcp.types.core.SubmittedSubmitted` | `core/async-response-data.json#/anyOf/28` | _flat |
| `Success` | `adcp.types.content_standards.Success` | `content-standards/get-content-standards-response.json#/oneOf/0` | _flat |
| `SuccessfulLookup` | `adcp.types.media_buy.SuccessfulLookup` | `media-buy/get-reporting-status-response.json#/oneOf/0` | _flat |
| `SuccessfulLookupObligationCounts` | `adcp.types.media_buy.SuccessfulLookupObligationCounts` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/obligation_counts` | _flat |
| `SuccessfulLookupScope` | `adcp.types.media_buy.SuccessfulLookupScope` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/scope` | _flat |
| `SuccessfulLookupScopeDeliveryConfigGenerationsItem` | `adcp.types.media_buy.SuccessfulLookupScopeDeliveryConfigGenerationsItem` | `media-buy/get-reporting-status-response.json#/oneOf/0/properties/scope/properties/delivery_config_generations/items` | _flat |
| `Summary2` | `adcp.types.core.PropertyListApplication` | `core/inventory-list-application.json#/oneOf/0` | legacy_names |
| `SummaryView` | `adcp.types.media_buy.SummaryView` | `media-buy/get-reporting-status-response.json#/oneOf/0/oneOf/0` | _flat |
| `SupportedFormat` | `adcp.types.protocol.GetAdCPCapabilitiesResponseCreativeSupportedFormatsItem` | `protocol/get-adcp-capabilities-response.json#/properties/creative/properties/supported_formats/items` | _flat |
| `SupportedVersionsCompatibilityDetails` | `adcp.types.error_details.SupportedVersionsCompatibilityDetails` | `error-details/vast-version-mismatch.json#/anyOf/2` | _flat |
| `SyncAccountsAccount` | `adcp.types.account.SyncAccountsSuccessAccountsItem` | `account/sync-accounts-response.json#/oneOf/0/properties/accounts/items` | _adapter |
| `SyncAccountsCreditLimit` | `adcp.types.common.AccountCreditLimit` | `core/account.json#/properties/credit_limit` | _adapter |
| `SyncAccountsError` | `adcp.types.account.SyncAccountsError` | `account/sync-accounts-response.json#/oneOf/1` | _flat |
| `SyncAccountsErrorResponse` | `adcp.types.account.SyncAccountsError` | `account/sync-accounts-response.json#/oneOf/1` | _adapter |
| `SyncAccountsRequest` | `adcp.types.account.SyncAccountsRequest` | `account/sync-accounts-request.json#` | _adapter |
| `SyncAccountsRequestAccountsItem` | `adcp.types.account.SyncAccountsRequestAccountsItem` | `account/sync-accounts-request.json#/properties/accounts/items` | _flat |
| `SyncAccountsRequestAccountsItemNotificationConfigsItem` | `adcp.types.account.SyncAccountsRequestAccountsItemNotificationConfigsItem` | `account/sync-accounts-request.json#/properties/accounts/items/properties/notification_configs/items` | _flat |
| `SyncAccountsResponse` | `adcp.types.account.SyncAccountsResponse` | `account/sync-accounts-response.json#` | _adapter |
| `SyncAccountsResponse1` | `adcp.types.account.SyncAccountsSuccess` | `account/sync-accounts-response.json#/oneOf/0` | _adapter |
| `SyncAccountsResponse2` | `adcp.types.account.SyncAccountsError` | `account/sync-accounts-response.json#/oneOf/1` | _adapter |
| `SyncAccountsSuccess` | `adcp.types.account.SyncAccountsSuccess` | `account/sync-accounts-response.json#/oneOf/0` | _flat |
| `SyncAccountsSuccessAccountsItem` | `adcp.types.account.SyncAccountsSuccessAccountsItem` | `account/sync-accounts-response.json#/oneOf/0/properties/accounts/items` | _flat |
| `SyncAccountsSuccessResponse` | `adcp.types.account.SyncAccountsSuccess` | `account/sync-accounts-response.json#/oneOf/0` | _adapter |
| `SyncAgentNotificationConfigsRequest` | `adcp.types.protocol.SyncAgentNotificationConfigsRequest` | `protocol/sync-agent-notification-configs-request.json#` | _adapter |
| `SyncAgentNotificationConfigsRequestNotificationConfigsItem` | `adcp.types.protocol.SyncAgentNotificationConfigsRequestNotificationConfigsItem` | `protocol/sync-agent-notification-configs-request.json#/properties/notification_configs/items` | _flat |
| `SyncAgentNotificationConfigsResponse` | `adcp.types.protocol.SyncAgentNotificationConfigsResponse` | `protocol/sync-agent-notification-configs-response.json#` | _adapter |
| `SyncAudiences` | `adcp.types.core.SyncAudiences` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/0` | _flat |
| `SyncAudiencesAudience` | `adcp.types.media_buy.SyncAudiencesRequestAudiencesItem` | `media-buy/sync-audiences-request.json#/properties/audiences/items` | _adapter |
| `SyncAudiencesError` | `adcp.types.media_buy.SyncAudiencesError` | `media-buy/sync-audiences-response.json#/oneOf/1` | _flat |
| `SyncAudiencesErrorResponse` | `adcp.types.media_buy.SyncAudiencesError` | `media-buy/sync-audiences-response.json#/oneOf/1` | _adapter |
| `SyncAudiencesRequest` | `adcp.types.media_buy.SyncAudiencesRequest` | `media-buy/sync-audiences-request.json#` | _adapter |
| `SyncAudiencesRequestAudiencesItem` | `adcp.types.media_buy.SyncAudiencesRequestAudiencesItem` | `media-buy/sync-audiences-request.json#/properties/audiences/items` | _flat |
| `SyncAudiencesResponse` | `adcp.types.media_buy.SyncAudiencesResponse` | `media-buy/sync-audiences-response.json#` | _adapter |
| `SyncAudiencesResponse1` | `adcp.types.media_buy.SyncAudiencesSuccess` | `media-buy/sync-audiences-response.json#/oneOf/0` | _adapter |
| `SyncAudiencesResponse2` | `adcp.types.media_buy.SyncAudiencesError` | `media-buy/sync-audiences-response.json#/oneOf/1` | _adapter |
| `SyncAudiencesResponse3` | `adcp.types.media_buy.SyncAudiencesSubmitted` | `media-buy/sync-audiences-response.json#/oneOf/2` | _adapter |
| `SyncAudiencesSubmitted` | `adcp.types.media_buy.SyncAudiencesSubmitted` | `media-buy/sync-audiences-response.json#/oneOf/2` | _flat |
| `SyncAudiencesSubmittedResponse` | `adcp.types.media_buy.SyncAudiencesSubmitted` | `media-buy/sync-audiences-response.json#/oneOf/2` | _adapter |
| `SyncAudiencesSuccess` | `adcp.types.media_buy.SyncAudiencesSuccess` | `media-buy/sync-audiences-response.json#/oneOf/0` | _flat |
| `SyncAudiencesSuccessAudiencesItem` | `adcp.types.media_buy.SyncAudiencesSuccessAudiencesItem` | `media-buy/sync-audiences-response.json#/oneOf/0/properties/audiences/items` | _flat |
| `SyncAudiencesSuccessAudiencesItemMatchBreakdownItem` | `adcp.types.media_buy.SyncAudiencesSuccessAudiencesItemMatchBreakdownItem` | `media-buy/sync-audiences-response.json#/oneOf/0/properties/audiences/items/properties/match_breakdown/items` | _flat |
| `SyncAudiencesSuccessAudiencesItemSource` | `adcp.types.media_buy.SyncAudiencesSuccessAudiencesItemSource` | `media-buy/sync-audiences-response.json#/oneOf/0/properties/audiences/items/properties/source` | _flat |
| `SyncAudiencesSuccessResponse` | `adcp.types.media_buy.SyncAudiencesSuccess` | `media-buy/sync-audiences-response.json#/oneOf/0` | _adapter |
| `SyncCatalogResult` | `adcp.types.media_buy.SyncCatalogsSuccessCatalogsItem` | `media-buy/sync-catalogs-response.json#/oneOf/0/properties/catalogs/items` | _adapter |
| `SyncCatalogsAsyncInputRequired` | `adcp.types.core.SyncCatalogsAsyncInputRequired` | `core/async-response-data.json#/anyOf/40` | _flat |
| `SyncCatalogsAsyncSubmitted` | `adcp.types.core.SyncCatalogsAsyncSubmitted` | `core/async-response-data.json#/anyOf/41` | _flat |
| `SyncCatalogsAsyncWorking` | `adcp.types.core.SyncCatalogsAsyncWorking` | `core/async-response-data.json#/anyOf/39` | _flat |
| `SyncCatalogsError` | `adcp.types.media_buy.SyncCatalogsError` | `media-buy/sync-catalogs-response.json#/oneOf/1` | _flat |
| `SyncCatalogsErrorErrorsItem` | `adcp.types.media_buy.SyncCatalogsErrorErrorsItem` | `media-buy/sync-catalogs-response.json#/oneOf/1/properties/errors/items` | _flat |
| `SyncCatalogsErrorResponse` | `adcp.types.media_buy.SyncCatalogsError` | `media-buy/sync-catalogs-response.json#/oneOf/1` | _adapter |
| `SyncCatalogsInputRequired` | `adcp.types.media_buy.SyncCatalogsInputRequired` | `media-buy/sync-catalogs-async-response-input-required.json#` | _adapter |
| `SyncCatalogsRequest` | `adcp.types.media_buy.SyncCatalogsRequest` | `media-buy/sync-catalogs-request.json#` | _adapter |
| `SyncCatalogsResponse` | `adcp.types.media_buy.SyncCatalogsResponse` | `media-buy/sync-catalogs-response.json#` | _adapter |
| `SyncCatalogsResponse1` | `adcp.types.media_buy.SyncCatalogsSuccess` | `media-buy/sync-catalogs-response.json#/oneOf/0` | _adapter |
| `SyncCatalogsResponse2` | `adcp.types.media_buy.SyncCatalogsError` | `media-buy/sync-catalogs-response.json#/oneOf/1` | _adapter |
| `SyncCatalogsResponse3` | `adcp.types.media_buy.SyncCatalogsResponseSubmitted` | `media-buy/sync-catalogs-response.json#/oneOf/2` | _adapter |
| `SyncCatalogsResponseCompleted` | `adcp.types.core.SyncCatalogsResponseCompleted` | `core/async-response-data.json#/anyOf/38` | _flat |
| `SyncCatalogsResponseError` | `adcp.types.core.SyncCatalogsResponseError` | `core/async-response-data.json#/anyOf/38` | _flat |
| `SyncCatalogsResponseStatusTaskId` | `adcp.types.core.SyncCatalogsResponseStatusTaskId` | `core/async-response-data.json#/anyOf/38` | _flat |
| `SyncCatalogsResponseSubmitted` | `adcp.types.media_buy.SyncCatalogsResponseSubmitted` | `media-buy/sync-catalogs-response.json#/oneOf/2` | _flat |
| `SyncCatalogsSubmitted` | `adcp.types.media_buy.SyncCatalogsSubmitted` | `media-buy/sync-catalogs-async-response-submitted.json#` | _adapter |
| `SyncCatalogsSubmittedResponse` | `adcp.types.media_buy.SyncCatalogsResponseSubmitted` | `media-buy/sync-catalogs-response.json#/oneOf/2` | _adapter |
| `SyncCatalogsSuccess` | `adcp.types.media_buy.SyncCatalogsSuccess` | `media-buy/sync-catalogs-response.json#/oneOf/0` | _flat |
| `SyncCatalogsSuccessCatalogsItem` | `adcp.types.media_buy.SyncCatalogsSuccessCatalogsItem` | `media-buy/sync-catalogs-response.json#/oneOf/0/properties/catalogs/items` | _flat |
| `SyncCatalogsSuccessCatalogsItemItemIssuesItem` | `adcp.types.media_buy.SyncCatalogsSuccessCatalogsItemItemIssuesItem` | `media-buy/sync-catalogs-response.json#/oneOf/0/properties/catalogs/items/properties/item_issues/items` | _flat |
| `SyncCatalogsSuccessResponse` | `adcp.types.media_buy.SyncCatalogsSuccess` | `media-buy/sync-catalogs-response.json#/oneOf/0` | _adapter |
| `SyncCatalogsWorking` | `adcp.types.media_buy.SyncCatalogsWorking` | `media-buy/sync-catalogs-async-response-working.json#` | _adapter |
| `SyncCreativeResult` | `adcp.types.creative.SyncCreativesSuccessCreativesItem` | `creative/sync-creatives-response.json#/oneOf/0/properties/creatives/items` | _adapter |
| `SyncCreatives` | `adcp.types.core.SyncCreatives` | `core/canonical-media-buy-action.json#/oneOf/2` | _flat |
| `SyncCreativesAsyncInputRequired` | `adcp.types.core.SyncCreativesAsyncInputRequired` | `core/async-response-data.json#/anyOf/36` | _flat |
| `SyncCreativesAsyncSubmitted` | `adcp.types.core.SyncCreativesAsyncSubmitted` | `core/async-response-data.json#/anyOf/37` | _flat |
| `SyncCreativesAsyncWorking` | `adcp.types.core.SyncCreativesAsyncWorking` | `core/async-response-data.json#/anyOf/35` | _flat |
| `SyncCreativesCreative` | `adcp.types.creative.SyncCreativesSuccessCreativesItem` | `creative/sync-creatives-response.json#/oneOf/0/properties/creatives/items` | _adapter |
| `SyncCreativesError` | `adcp.types.creative.SyncCreativesError` | `creative/sync-creatives-response.json#/oneOf/1` | _flat |
| `SyncCreativesErrorResponse` | `adcp.types.creative.SyncCreativesError` | `creative/sync-creatives-response.json#/oneOf/1` | _adapter |
| `SyncCreativesInputRequired` | `adcp.types.creative.SyncCreativesInputRequired` | `creative/sync-creatives-async-response-input-required.json#` | _flat |
| `SyncCreativesRequest` | `adcp.types.creative.SyncCreativesRequest` | `creative/sync-creatives-request.json#` | _adapter |
| `SyncCreativesRequestAssignmentOperationsItem` | `adcp.types.creative.SyncCreativesRequestAssignmentOperationsItem` | `creative/sync-creatives-request.json#/properties/assignment_operations/items` | _flat |
| `SyncCreativesRequestAssignmentsItem` | `adcp.types.creative.SyncCreativesRequestAssignmentsItem` | `creative/sync-creatives-request.json#/properties/assignments/items` | _flat |
| `SyncCreativesRequestCreativesItem` | `adcp.types.creative.SyncCreativesRequestCreativesItem` | `creative/sync-creatives-request.json#/properties/creatives/items` | _flat |
| `SyncCreativesResponse` | `adcp.types.creative.SyncCreativesResponse` | `creative/sync-creatives-response.json#` | _adapter |
| `SyncCreativesResponse1` | `adcp.types.creative.SyncCreativesSuccess` | `creative/sync-creatives-response.json#/oneOf/0` | _adapter |
| `SyncCreativesResponse2` | `adcp.types.creative.SyncCreativesError` | `creative/sync-creatives-response.json#/oneOf/1` | _adapter |
| `SyncCreativesResponse3` | `adcp.types.creative.SyncCreativesResponseSubmitted` | `creative/sync-creatives-response.json#/oneOf/2` | _adapter |
| `SyncCreativesResponseError` | `adcp.types.core.SyncCreativesResponseError` | `core/async-response-data.json#/anyOf/34` | _flat |
| `SyncCreativesResponseStatusTaskId` | `adcp.types.core.SyncCreativesResponseStatusTaskId` | `core/async-response-data.json#/anyOf/34` | _flat |
| `SyncCreativesResponseSubmitted` | `adcp.types.creative.SyncCreativesResponseSubmitted` | `creative/sync-creatives-response.json#/oneOf/2` | _flat |
| `SyncCreativesResponseSuccess` | `adcp.types.core.SyncCreativesResponseSuccess` | `core/async-response-data.json#/anyOf/34` | _flat |
| `SyncCreativesSubmitted` | `adcp.types.creative.SyncCreativesSubmitted` | `creative/sync-creatives-async-response-submitted.json#` | _flat |
| `SyncCreativesSubmittedResponse` | `adcp.types.creative.SyncCreativesResponseSubmitted` | `creative/sync-creatives-response.json#/oneOf/2` | _adapter |
| `SyncCreativesSuccess` | `adcp.types.creative.SyncCreativesSuccess` | `creative/sync-creatives-response.json#/oneOf/0` | _flat |
| `SyncCreativesSuccessCreativesItem` | `adcp.types.creative.SyncCreativesSuccessCreativesItem` | `creative/sync-creatives-response.json#/oneOf/0/properties/creatives/items` | _flat |
| `SyncCreativesSuccessResponse` | `adcp.types.creative.SyncCreativesSuccess` | `creative/sync-creatives-response.json#/oneOf/0` | _adapter |
| `SyncCreativesWorking` | `adcp.types.creative.SyncCreativesWorking` | `creative/sync-creatives-async-response-working.json#` | _flat |
| `SyncEventSourcesError` | `adcp.types.media_buy.SyncEventSourcesError` | `media-buy/sync-event-sources-response.json#/oneOf/1` | _flat |
| `SyncEventSourcesErrorResponse` | `adcp.types.media_buy.SyncEventSourcesError` | `media-buy/sync-event-sources-response.json#/oneOf/1` | _adapter |
| `SyncEventSourcesRequest` | `adcp.types.media_buy.SyncEventSourcesRequest` | `media-buy/sync-event-sources-request.json#` | _adapter |
| `SyncEventSourcesRequestEventSourcesItem` | `adcp.types.media_buy.SyncEventSourcesRequestEventSourcesItem` | `media-buy/sync-event-sources-request.json#/properties/event_sources/items` | _flat |
| `SyncEventSourcesResponse` | `adcp.types.media_buy.SyncEventSourcesResponse` | `media-buy/sync-event-sources-response.json#` | _adapter |
| `SyncEventSourcesResponse1` | `adcp.types.media_buy.SyncEventSourcesSuccess` | `media-buy/sync-event-sources-response.json#/oneOf/0` | _adapter |
| `SyncEventSourcesResponse2` | `adcp.types.media_buy.SyncEventSourcesError` | `media-buy/sync-event-sources-response.json#/oneOf/1` | _adapter |
| `SyncEventSourcesSetup` | `adcp.types.media_buy.SyncEventSourcesSuccessEventSourcesItemSetup` | `media-buy/sync-event-sources-response.json#/oneOf/0/properties/event_sources/items/properties/setup` | _adapter |
| `SyncEventSourcesSuccess` | `adcp.types.media_buy.SyncEventSourcesSuccess` | `media-buy/sync-event-sources-response.json#/oneOf/0` | _flat |
| `SyncEventSourcesSuccessEventSourcesItem` | `adcp.types.media_buy.SyncEventSourcesSuccessEventSourcesItem` | `media-buy/sync-event-sources-response.json#/oneOf/0/properties/event_sources/items` | _flat |
| `SyncEventSourcesSuccessEventSourcesItemSetup` | `adcp.types.media_buy.SyncEventSourcesSuccessEventSourcesItemSetup` | `media-buy/sync-event-sources-response.json#/oneOf/0/properties/event_sources/items/properties/setup` | _flat |
| `SyncEventSourcesSuccessResponse` | `adcp.types.media_buy.SyncEventSourcesSuccess` | `media-buy/sync-event-sources-response.json#/oneOf/0` | _adapter |
| `SyncGovernanceAccount` | `adcp.types.account.SyncGovernanceRequestAccountsItem` | `account/sync-governance-request.json#/properties/accounts/items` | _adapter |
| `SyncGovernanceError` | `adcp.types.account.SyncGovernanceError` | `account/sync-governance-response.json#/oneOf/1` | _flat |
| `SyncGovernanceGovernanceAgent` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItem` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items` | _adapter |
| `SyncGovernanceRequest` | `adcp.types.account.SyncGovernanceRequest` | `account/sync-governance-request.json#` | _adapter |
| `SyncGovernanceRequestAccountsItem` | `adcp.types.account.SyncGovernanceRequestAccountsItem` | `account/sync-governance-request.json#/properties/accounts/items` | _flat |
| `SyncGovernanceRequestAccountsItemGovernanceAgentsItem` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItem` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items` | _flat |
| `SyncGovernanceRequestAccountsItemGovernanceAgentsItemAuthentication` | `adcp.types.account.SyncGovernanceRequestAccountsItemGovernanceAgentsItemAuthentication` | `account/sync-governance-request.json#/properties/accounts/items/properties/governance_agents/items/properties/authentication` | _flat |
| `SyncGovernanceResponse` | `adcp.types.account.SyncGovernanceResponse` | `account/sync-governance-response.json#` | _adapter |
| `SyncGovernanceResponse1` | `adcp.types.account.SyncGovernanceSuccess` | `account/sync-governance-response.json#/oneOf/0` | _flat |
| `SyncGovernanceSuccess` | `adcp.types.account.SyncGovernanceSuccess` | `account/sync-governance-response.json#/oneOf/0` | _flat |
| `SyncGovernanceSuccessAccountsItem` | `adcp.types.account.SyncGovernanceSuccessAccountsItem` | `account/sync-governance-response.json#/oneOf/0/properties/accounts/items` | _flat |
| `SyncPlansRequest` | `adcp.types.governance.SyncPlansRequest` | `governance/sync-plans-request.json#` | _adapter |
| `SyncPlansRequestPlansItem` | `adcp.types.governance.SyncPlansRequestPlansItem` | `governance/sync-plans-request.json#/properties/plans/items` | _flat |
| `SyncPlansRequestPlansItemBudget` | `adcp.types.governance.SyncPlansRequestPlansItemBudget` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget` | _flat |
| `SyncPlansRequestPlansItemBudgetAllocationsValue` | `adcp.types.governance.SyncPlansRequestPlansItemBudgetAllocationsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/budget/properties/allocations/additionalProperties` | _flat |
| `SyncPlansRequestPlansItemChannels` | `adcp.types.governance.SyncPlansRequestPlansItemChannels` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels` | _flat |
| `SyncPlansRequestPlansItemChannelsMixTargetsValue` | `adcp.types.governance.SyncPlansRequestPlansItemChannelsMixTargetsValue` | `governance/sync-plans-request.json#/properties/plans/items/properties/channels/properties/mix_targets/additionalProperties` | _flat |
| `SyncPlansRequestPlansItemDelegationsItem` | `adcp.types.governance.SyncPlansRequestPlansItemDelegationsItem` | `governance/sync-plans-request.json#/properties/plans/items/properties/delegations/items` | _flat |
| `SyncPlansRequestPlansItemDelegationsItemBudgetLimit` | `adcp.types.governance.SyncPlansRequestPlansItemDelegationsItemBudgetLimit` | `governance/sync-plans-request.json#/properties/plans/items/properties/delegations/items/properties/budget_limit` | _flat |
| `SyncPlansRequestPlansItemPortfolio` | `adcp.types.governance.SyncPlansRequestPlansItemPortfolio` | `governance/sync-plans-request.json#/properties/plans/items/properties/portfolio` | _flat |
| `SyncPlansRequestPlansItemPortfolioTotalBudgetCap` | `adcp.types.governance.SyncPlansRequestPlansItemPortfolioTotalBudgetCap` | `governance/sync-plans-request.json#/properties/plans/items/properties/portfolio/properties/total_budget_cap` | _flat |
| `SyncPlansResponse` | `adcp.types.governance.SyncPlansResponse` | `governance/sync-plans-response.json#` | _adapter |
| `SyncPlansResponsePlansItem` | `adcp.types.governance.SyncPlansResponsePlansItem` | `governance/sync-plans-response.json#/properties/plans/items` | _flat |
| `SyncPlansResponsePlansItemCategoriesItem` | `adcp.types.governance.SyncPlansResponsePlansItemCategoriesItem` | `governance/sync-plans-response.json#/properties/plans/items/properties/categories/items` | _flat |
| `SyncPlansResponsePlansItemResolvedPoliciesItem` | `adcp.types.governance.SyncPlansResponsePlansItemResolvedPoliciesItem` | `governance/sync-plans-response.json#/properties/plans/items/properties/resolved_policies/items` | _flat |
| `SyncPrincipalRequest` | `adcp.types.protocol.SyncPrincipalRequest` | `protocol/sync-principal-request.json#` | _adapter |
| `SyncPrincipalRequestConfiguration` | `adcp.types.protocol.SyncPrincipalRequestConfiguration` | `protocol/sync-principal-request.json#/properties/configuration` | _flat |
| `SyncPrincipalRequestConfigurationNotificationConfigsItem` | `adcp.types.protocol.SyncPrincipalRequestConfigurationNotificationConfigsItem` | `protocol/sync-principal-request.json#/properties/configuration/properties/notification_configs/items` | _flat |
| `SyncPrincipalResponse` | `adcp.types.protocol.SyncPrincipalResponse` | `protocol/sync-principal-response.json#` | _adapter |
| `SyncPrincipalResponseResult` | `adcp.types.protocol.SyncPrincipalResponseResult` | `protocol/sync-principal-response.json#/properties/result` | _flat |
| `SyncReportingReceiptsRequest` | `adcp.types.media_buy.SyncReportingReceiptsRequest` | `media-buy/sync-reporting-receipts-request.json#` | _adapter |
| `SyncReportingReceiptsRequestAdjustmentReceiptsItem` | `adcp.types.media_buy.SyncReportingReceiptsRequestAdjustmentReceiptsItem` | `media-buy/sync-reporting-receipts-request.json#/properties/adjustment_receipts/items` | _flat |
| `SyncReportingReceiptsRequestReceiptsItem` | `adcp.types.media_buy.SyncReportingReceiptsRequestReceiptsItem` | `media-buy/sync-reporting-receipts-request.json#/properties/receipts/items` | _flat |
| `SyncReportingReceiptsResponse` | `adcp.types.media_buy.SyncReportingReceiptsResponse` | `media-buy/sync-reporting-receipts-response.json#` | _adapter |
| `SyncReportingStatusRequest` | `adcp.types.media_buy.SyncReportingStatusRequest` | `media-buy/sync-reporting-status-request.json#` | _adapter |
| `SyncReportingStatusRequestStatusesItem` | `adcp.types.media_buy.SyncReportingStatusRequestStatusesItem` | `media-buy/sync-reporting-status-request.json#/properties/statuses/items` | _flat |
| `SyncReportingStatusResponse` | `adcp.types.media_buy.SyncReportingStatusResponse` | `media-buy/sync-reporting-status-response.json#` | _adapter |
| `SyncReportingStatusResponseResultsItem` | `adcp.types.media_buy.SyncReportingStatusResponseResultsItem` | `media-buy/sync-reporting-status-response.json#/properties/results/items` | _flat |
| `System11` | `adcp.types.core.INPin` | `core/postal-country-system.json#/anyOf/7` | legacy_names |
| `System12` | `adcp.types.core.ZAPostalCode` | `core/postal-country-system.json#/anyOf/8` | legacy_names |
| `System13` | `adcp.types.core.CountrySystem` | `core/postal-country-system.json#/anyOf/9` | legacy_names |
| `System2` | `adcp.types.core.CountrySystemValues` | `core/postal-area.json#/anyOf/0` | legacy_names |
| `TMPError` | `adcp.types.trusted_match.TMPError` | `trusted-match/error.json#` | _flat |
| `TMPIdentityMatch` | `adcp.types.core.TMPIdentityMatch` | `core/audience-activation-method.json#/oneOf/1` | _flat |
| `TMPIdentityMatchBuyerAgent` | `adcp.types.core.TMPIdentityMatchBuyerAgent` | `core/audience-activation-method.json#/oneOf/1/properties/buyer_agent` | _flat |
| `TMPProviderRegistration` | `adcp.types.trusted_match.TMPProviderRegistration` | `trusted-match/provider-registration.json#` | _flat |
| `TMPResponseType` | `adcp.types.enums.TMPResponseType` | `enums/response-type.json#` | _flat |
| `TMPXChunk` | `adcp.types.trusted_match.TMPXChunk` | `trusted-match/tmpx-chunk.json#` | _flat |
| `TagURL` | `adcp.types.core.TagURL` | `core/assets/display-tag-asset.json#/oneOf/0` | _flat |
| `Tags` | `adcp.types.adagents.SignalTagsValue` | `adagents.json#/oneOf/1/properties/tags/additionalProperties` | _adapter |
| `Talent` | `adcp.types.core.Talent` | `core/talent.json#` | _flat |
| `TalentRole` | `adcp.types.enums.TalentRole` | `enums/talent-role.json#` | _flat |
| `Target1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `Target10` | `adcp.types.core.CanonicalOptimizationGoalEventTarget` | `core/canonical-optimization-goal.json#/oneOf/1/properties/target` | _flat |
| `Target16` | `adcp.types.core.PerAdSpend` | `core/optimization-goal.json#/oneOf/1/properties/target/oneOf/1` | _flat |
| `Target17` | `adcp.types.core.MaximizeValue` | `core/optimization-goal.json#/oneOf/1/properties/target/oneOf/2` | _flat |
| `Target3` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | legacy_names |
| `Target4` | `adcp.types.core.BudgetAllocationSellerOptimized` | `core/budget-allocation.json#/oneOf/1` | legacy_names |
| `TargetLocalizationReadback` | `adcp.types.core.TargetLocalizationReadback` | `core/creative-localization-readback.json#/properties/variants/items/oneOf/1` | _flat |
| `TargetVariant` | `adcp.types.core.CreativeLocalizationTargetVariantsItem` | `core/creative-localization.json#/properties/target_variants/items` | _flat |
| `Targeting` | `adcp.types.protocol.GetAdCPCapabilitiesResponseMediaBuyExecutionTargeting` | `protocol/get-adcp-capabilities-response.json#/properties/media_buy/properties/execution/properties/targeting` | legacy_names |
| `TargetingKv` | `adcp.types.trusted_match.ContextMatchResponseRouterPublisherTargetingKvsItem` | `trusted-match/context-match-response.json#/definitions/targeting_kvs/items` | _flat |
| `TargetingModification` | `adcp.types.core.TargetingModification` | `core/targeting-modification.json#` | _flat |
| `TargetingModification1` | `adcp.types.core.ReplaceTargetingValue` | `core/targeting-modification.json#/oneOf/0` | _flat |
| `TargetingModification2` | `adcp.types.core.RemoveTargetingSetValues` | `core/targeting-modification.json#/oneOf/1` | _flat |
| `TargetingOverlay` | `adcp.types.core.TargetingOverlay` | `core/targeting.json#` | _adapter |
| `TargetingOverlayAgeRestriction` | `adcp.types.core.TargetingOverlayAgeRestriction` | `core/targeting.json#/properties/age_restriction` | _flat |
| `TargetingOverlayGeoProximityItem` | `adcp.types.core.TargetingOverlayGeoProximityItem` | `core/targeting.json#/properties/geo_proximity/items` | _flat · **PAYLOAD** |
| `TargetingOverlayGeoProximityItemGeometry` | `adcp.types.core.TargetingOverlayGeoProximityItemGeometry` | `core/targeting.json#/properties/geo_proximity/items/properties/geometry` | _flat |
| `TargetingOverlayGeoProximityItemLatLngRadius` | `adcp.types.core.TargetingOverlayGeoProximityItemLatLngRadius` | `core/targeting.json#/properties/geo_proximity/items/oneOf/1` | _flat · **BRANCH** |
| `TargetingOverlayGeoProximityItemLatLngTransportModeTravelTime` | `adcp.types.core.TargetingOverlayGeoProximityItemLatLngTransportModeTravelTime` | `core/targeting.json#/properties/geo_proximity/items/oneOf/0` | _flat · **BRANCH** |
| `TargetingOverlayGeoProximityItemRadius` | `adcp.types.core.TargetingOverlayGeoProximityItemRadius` | `core/targeting.json#/properties/geo_proximity/items/properties/radius` | _flat |
| `TargetingOverlayGeoProximityItemTravelTime` | `adcp.types.core.TargetingOverlayGeoProximityItemTravelTime` | `core/targeting.json#/properties/geo_proximity/items/properties/travel_time` | _flat |
| `TargetingOverlayInput` | `adcp.types.core.TargetingOverlayInput` | `core/targeting-input.json#` | _adapter |
| `TargetingOverlayRequirements` | `adcp.types.core.TargetingOverlayRequirements` | `core/targeting-overlay-requirements.json#` | _flat |
| `TargetingOverlayRequirementsDemographicsAge` | `adcp.types.core.TargetingOverlayRequirementsDemographicsAge` | `core/targeting-overlay-requirements.json#/properties/demographics/anyOf/1` | _flat |
| `TargetingOverlayRequirementsGeoProximity` | `adcp.types.core.TargetingOverlayRequirementsGeoProximity` | `core/targeting-overlay-requirements.json#/properties/geo_proximity/anyOf/1` | _flat |
| `TargetingOverlayStoreCatchmentsItem` | `adcp.types.core.TargetingOverlayStoreCatchmentsItem` | `core/targeting.json#/properties/store_catchments/items` | _flat |
| `TargetingOverlaySupport` | `adcp.types.core.TargetingOverlaySupport` | `core/targeting-overlay-support.json#` | _flat |
| `TargetingOverlaySupportDemographicsAge` | `adcp.types.core.TargetingOverlaySupportDemographicsAge` | `core/targeting-overlay-support.json#/properties/demographics/anyOf/1` | _flat |
| `TargetingOverlaySupportGeoProximity` | `adcp.types.core.TargetingOverlaySupportGeoProximity` | `core/targeting-overlay-support.json#/properties/geo_proximity/anyOf/1` | _flat |
| `TargetingOverlaySupportPlaceCatalogSupport` | `adcp.types.core.TargetingOverlaySupportPlaceCatalogSupport` | `core/targeting-overlay-support.json#/definitions/placeCatalogSupport` | _flat |
| `TargetingOverlaySupportPlaceSupport` | `adcp.types.core.TargetingOverlaySupportPlaceSupport` | `core/targeting-overlay-support.json#/definitions/placeSupport` | _flat |
| `TargetingOverlaySupportPlacementSelection` | `adcp.types.core.TargetingOverlaySupportPlacementSelection` | `core/targeting-overlay-support.json#/properties/placement_selection/anyOf/1` | _flat |
| `TargetingRestriction` | `adcp.types.media_buy.TargetingRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/10` | _flat |
| `TargetingUnknownAgeEligibilityConstraint` | `adcp.types.core.TargetingUnknownAgeEligibilityConstraint` | `core/targeting-unknown-age-eligibility-constraint.json#` | _flat |
| `TargetingVerifiedAgeBasisConstraint` | `adcp.types.core.TargetingVerifiedAgeBasisConstraint` | `core/targeting-verified-age-basis-constraint.json#` | _flat |
| `Targets1` | `adcp.types.creative.CanonicalFormatTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/0` | _flat |
| `Targets2` | `adcp.types.creative.ProductTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/1` | _flat |
| `Targets3` | `adcp.types.creative.ThirdPartyFormatTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/2` | _flat |
| `Targets4` | `adcp.types.creative.CreativeCapabilityTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/3` | _flat |
| `Task` | `adcp.types.common.TasksListResponseTasksItem` | `core/tasks-list-response.json#/properties/tasks/items` | _flat |
| `TaskStatus` | `adcp.types.enums.TaskStatus` | `enums/task-status.json#` | _adapter |
| `TaskType` | `adcp.types.enums.TaskType` | `enums/task-type.json#` | _adapter |
| `Tasks` | `adcp.types.core.ReportingVerificationProfileSet` | `core/reporting-verification-profile-set.json#` | legacy_names |
| `Tasks1` | `adcp.types.protocol.CreateMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/0` | _flat |
| `Tasks2` | `adcp.types.protocol.UpdateMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/1` | _flat |
| `Tasks3` | `adcp.types.protocol.BuyProducts` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/2` | _flat |
| `Tasks4` | `adcp.types.protocol.AcceptProposal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/3` | _flat |
| `Tasks5` | `adcp.types.protocol.ControlMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/4` | _flat |
| `Tasks6` | `adcp.types.protocol.BuildCreative` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/5` | _flat |
| `Tasks7` | `adcp.types.protocol.ActivateSignal` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/6` | _flat |
| `Tasks8` | `adcp.types.protocol.AcquireRights` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/7` | _flat |
| `Tasks9` | `adcp.types.protocol.UpdateRights` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/8` | _flat |
| `TasksGetRequest` | `adcp.types.core.TasksGetRequest` | `core/tasks-get-request.json#` | _flat |
| `TasksGetResponse` | `adcp.types.core.TasksGetResponse` | `core/tasks-get-response.json#` | _flat |
| `TasksGetResponseError` | `adcp.types.common.TasksGetResponseError` | `core/tasks-get-response.json#/properties/error` | _flat |
| `TasksGetResponseErrorDetails` | `adcp.types.common.TasksGetResponseErrorDetails` | `core/tasks-get-response.json#/properties/error/properties/details` | _flat |
| `TasksGetResponseHistoryItem` | `adcp.types.common.TasksGetResponseHistoryItem` | `core/tasks-get-response.json#/properties/history/items` | _flat |
| `TasksGetResponseProgress` | `adcp.types.common.TasksGetResponseProgress` | `core/tasks-get-response.json#/properties/progress` | _flat |
| `TasksListRequest` | `adcp.types.core.TasksListRequest` | `core/tasks-list-request.json#` | _flat |
| `TasksListRequestFilters` | `adcp.types.common.TasksListRequestFilters` | `core/tasks-list-request.json#/properties/filters` | _flat |
| `TasksListRequestSort` | `adcp.types.common.TasksListRequestSort` | `core/tasks-list-request.json#/properties/sort` | _flat |
| `TasksListResponse` | `adcp.types.core.TasksListResponse` | `core/tasks-list-response.json#` | _flat |
| `TasksListResponseQuerySummary` | `adcp.types.common.TasksListResponseQuerySummary` | `core/tasks-list-response.json#/properties/query_summary` | _flat |
| `TasksListResponseQuerySummaryDomainBreakdown` | `adcp.types.common.TasksListResponseQuerySummaryDomainBreakdown` | `core/tasks-list-response.json#/properties/query_summary/properties/domain_breakdown` | _flat |
| `TasksListResponseQuerySummarySortApplied` | `adcp.types.common.TasksListResponseQuerySummarySortApplied` | `core/tasks-list-response.json#/properties/query_summary/properties/sort_applied` | _flat |
| `TasksListResponseTasksItem` | `adcp.types.common.TasksListResponseTasksItem` | `core/tasks-list-response.json#/properties/tasks/items` | _flat |
| `TasksListSort` | `adcp.types.common.TasksListRequestSort` | `core/tasks-list-request.json#/properties/sort` | _adapter |
| `TerminationContext` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContext` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context` | legacy_names |
| `Terms` | `adcp.types.core.InsertionOrderTerms` | `core/insertion-order.json#/properties/terms` | legacy_names |
| `TextAsset` | `adcp.types.core.TextAsset` | `core/assets/text-asset.json#` | _adapter |
| `TextAssetRequirements` | `adcp.types.core.TextAssetRequirements` | `core/requirements/text-asset-requirements.json#` | _flat |
| `TextContent` | `adcp.types.core.TextAsset` | `core/assets/text-asset.json#` | _adapter |
| `TextDecoration` | `adcp.types.core.PlacementPresentationDocumentTextDecoration` | `core/placement-presentation.json#/definitions/text_decoration` | legacy_names |
| `TextFormatAsset` | `adcp.types.core.IndividualTextAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/3` | _adapter |
| `TextFormatGroupAsset` | `adcp.types.core.GroupTextAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/3` | _adapter |
| `ThirdPartyFormatTarget` | `adcp.types.creative.ThirdPartyFormatTarget` | `creative/validate-input-request.json#/properties/targets/items/oneOf/2` | _flat |
| `Thresholds` | `adcp.types.governance.GetPlanAuditLogsResponsePlansItemSummaryDriftMetricsThresholds` | `governance/get-plan-audit-logs-response.json#/properties/plans/items/properties/summary/properties/drift_metrics/properties/thresholds` | legacy_names |
| `TimeBasedPricingOption` | `adcp.types.pricing_options.TimeBasedPricingOption` | `pricing-options/time-option.json#` | _adapter |
| `TimeBasedPricingOptionParameters` | `adcp.types.pricing_options.TimeBasedPricingOptionParameters` | `pricing-options/time-option.json#/properties/parameters` | _flat |
| `TimeBasedView` | `adcp.types.core.DeliveryMetricsTimeBasedViewsItem` | `core/delivery-metrics.json#/properties/time_based_views/items` | _flat |
| `TimeForecastDimension` | `adcp.types.core.TimeForecastDimension` | `core/forecast-dimension-time.json#` | _flat |
| `TimeRange` | `adcp.types.content_standards.GetMediaBuyArtifactsRequestTimeRange` | `content-standards/get-media-buy-artifacts-request.json#/properties/time_range` | legacy_names |
| `TimeRestriction` | `adcp.types.media_buy.TimeRestriction` | `media-buy/acceptance-policy-requirement.json#/oneOf/14` | _flat |
| `Timer` | `adcp.types.formats.Timer` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/0` | _flat |
| `TmpError` | `adcp.types.trusted_match.TMPError` | `trusted-match/error.json#` | _adapter |
| `TmpIdentityMatch` | `adcp.types.core.TmpIdentityMatch` | `core/product-filters.json#/properties/audience_activation_methods/items/oneOf/1` | _flat |
| `TmpOffer` | `adcp.types.trusted_match.Offer` | `trusted-match/offer.json#` | _adapter |
| `TmpProviderRegistration` | `adcp.types.trusted_match.TMPProviderRegistration` | `trusted-match/provider-registration.json#` | _flat |
| `TmpProviderRegistration1` | `adcp.types.trusted_match.ContextMatch` | `trusted-match/provider-registration.json#/anyOf/0` | _flat |
| `TmpProviderRegistration2` | `adcp.types.trusted_match.IdentityMatch` | `trusted-match/provider-registration.json#/anyOf/1` | _flat |
| `TmpResponseType` | `adcp.types.enums.TMPResponseType` | `enums/response-type.json#` | _flat |
| `TmpxChunk` | `adcp.types.trusted_match.TMPXChunk` | `trusted-match/tmpx-chunk.json#` | _flat |
| `TmpxProviders` | `adcp.types.trusted_match.IdentityMatchResponseRouterPublisherTmpxProvidersValue` | `trusted-match/identity-match-response.json#/properties/tmpx_providers/additionalProperties` | _flat |
| `Tone` | `adcp.types.brand.Tone` | `brand.json#/definitions/brand/properties/tone/oneOf/1` | _flat |
| `TotalBudgetCap` | `adcp.types.governance.SyncPlansRequestPlansItemPortfolioTotalBudgetCap` | `governance/sync-plans-request.json#/properties/plans/items/properties/portfolio/properties/total_budget_cap` | legacy_names |
| `TotalBudgetGuidance` | `adcp.types.core.CanonicalProposalTotalBudgetGuidance` | `core/canonical-proposal.json#/properties/total_budget_guidance` | _adapter |
| `Totals` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemTotals` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/totals` | _adapter |
| `TrackerExecutionActor` | `adcp.types.enums.TrackerExecutionActor` | `enums/tracker-execution-actor.json#` | _flat |
| `TrackerExecutionContract` | `adcp.types.core.TrackerExecutionContract` | `core/tracker-execution-contract.json#` | _flat |
| `TrackerExecutionSelector` | `adcp.types.core.TrackerExecutionSelector` | `core/tracker-execution-selector.json#` | _flat |
| `TrackerExecutionSelector1` | `adcp.types.core.PixelTrackerImg` | `core/tracker-execution-selector.json#/oneOf/0` | _flat |
| `TrackerExecutionSelector2` | `adcp.types.core.PixelTrackerImg` | `core/tracker-execution-selector.json#/oneOf/0` | legacy_names |
| `TrackerExecutionSelector3` | `adcp.types.core.TrackerExecutionSelectorVastTracker` | `core/tracker-execution-selector.json#/oneOf/1` | legacy_names |
| `TrackerExecutionSelectorDaastTracker` | `adcp.types.core.TrackerExecutionSelectorDaastTracker` | `core/tracker-execution-selector.json#/oneOf/2` | _flat |
| `TrackerExecutionSelectorVastTracker` | `adcp.types.core.TrackerExecutionSelectorVastTracker` | `core/tracker-execution-selector.json#/oneOf/1` | _flat |
| `TrackerFiringPath` | `adcp.types.enums.TrackerFiringPath` | `enums/tracker-firing-path.json#` | _flat |
| `TrackingEvent` | `adcp.types.enums.VASTTrackingEvent` | `enums/vast-tracking-event.json#` | _adapter |
| `TransactionIntent` | `adcp.types.sponsored_intelligence.SITerminateSessionRequestTerminationContextTransactionIntent` | `sponsored-intelligence/si-terminate-session-request.json#/properties/termination_context/properties/transaction_intent` | legacy_names |
| `Transformer` | `adcp.types.core.Transformer` | `core/transformer.json#` | _flat |
| `TransformerMultiplicity` | `adcp.types.core.TransformerMultiplicity` | `core/transformer.json#/properties/multiplicity` | _flat |
| `TransformerParam` | `adcp.types.core.TransformerParam` | `core/transformer-param.json#` | _flat |
| `TransformerParamOptionsItem` | `adcp.types.core.TransformerParamOptionsItem` | `core/transformer-param.json#/properties/options/items` | _flat |
| `TransformerVoiceSynthesisRefItem` | `adcp.types.core.TransformerVoiceSynthesisRefItem` | `core/transformer.json#/properties/voice_synthesis_ref/items` | _flat |
| `TransformerVoiceSynthesisRefItemBrandAgent` | `adcp.types.core.TransformerVoiceSynthesisRefItemBrandAgent` | `core/transformer.json#/properties/voice_synthesis_ref/items/properties/brand_agent` | _flat |
| `TransparencyReporting` | `adcp.types.media_buy.TransparencyReporting` | `media-buy/acceptance-policy-requirement.json#/oneOf/15` | _flat |
| `Transport` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointTransportsItem` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items` | legacy_names |
| `Transport1` | `adcp.types.protocol.GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointTransportsItem` | `protocol/get-adcp-capabilities-response.json#/properties/sponsored_intelligence/properties/endpoint/properties/transports/items` | _flat |
| `TransportMode` | `adcp.types.enums.TransportMode` | `enums/transport-mode.json#` | _flat |
| `TransportModeTravelTime` | `adcp.types.core.TransportModeTravelTime` | `core/catchment.json#/oneOf/0` | _flat · **BRANCH** |
| `TravelTimeUnit` | `adcp.types.enums.TravelTimeUnit` | `enums/travel-time-unit.json#` | _flat |
| `TruncationSentinel` | `adcp.types.core.TruncationSentinel` | `core/truncation-sentinel.json#` | _flat |
| `TruncationSentinelTruncation` | `adcp.types.core.TruncationSentinelTruncation` | `core/truncation-sentinel.json#/properties/_truncation` | _flat |
| `Trusted` | `adcp.types.core.Trusted` | `core/brand-response-authorization-result.json#/oneOf/0` | _flat |
| `TrustedMatch` | `adcp.types.core.ProductTrustedMatch` | `core/product.json#/properties/trusted_match` | _adapter |
| `UIDType` | `adcp.types.enums.UIDType` | `enums/uid-type.json#` | _flat |
| `URL` | `adcp.types.core.URL` | `core/requirements/asset-requirements.json#/anyOf/10` | _flat |
| `URLAsset` | `adcp.types.core.URLAsset` | `core/assets/url-asset.json#` | _flat |
| `URLAssetMacroDeclarationsItem` | `adcp.types.core.URLAssetMacroDeclarationsItem` | `core/assets/url-asset.json#/properties/macro_declarations/items` | _flat |
| `URLAssetMacroDeclarationsItemLocation` | `adcp.types.core.URLAssetMacroDeclarationsItemLocation` | `core/assets/url-asset.json#/properties/macro_declarations/items/allOf/1/properties/location` | _flat |
| `URLAssetRequirements` | `adcp.types.core.URLAssetRequirements` | `core/requirements/url-asset-requirements.json#` | _flat |
| `URLAssetType` | `adcp.types.enums.URLAssetType` | `enums/url-asset-type.json#` | _flat |
| `US` | `adcp.types.core.US` | `core/postal-country-system.json#/anyOf/0` | _flat |
| `Uid` | `adcp.types.core.AudienceMemberUidsItem` | `core/audience-member.json#/properties/uids/items` | _flat |
| `UidType` | `adcp.types.enums.UIDType` | `enums/uid-type.json#` | _flat |
| `Unassign` | `adcp.types.creative.Unassign` | `creative/sync-creatives-request.json#/properties/assignment_operations/items/oneOf/1` | _flat |
| `UnavailableLookup` | `adcp.types.media_buy.UnavailableLookup` | `media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/0` | _flat |
| `UnavailableLookupAdcpError` | `adcp.types.media_buy.UnavailableLookupAdcpError` | `media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/0/properties/adcp_error` | _flat |
| `UnavailableLookupErrorsItem` | `adcp.types.media_buy.UnavailableLookupErrorsItem` | `media-buy/get-reporting-status-response.json#/oneOf/1/oneOf/0/properties/errors/items` | _flat |
| `UnchangedReportingAdjustmentReceipt` | `adcp.types.media_buy.UnchangedReportingAdjustmentReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/3` | _flat |
| `UnchangedReportingAdjustmentReceiptAdjustmentReceipt` | `adcp.types.media_buy.UnchangedReportingAdjustmentReceiptAdjustmentReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/2/properties/adjustment_receipt` | _flat |
| `UnchangedReportingConsumerStatus` | `adcp.types.media_buy.UnchangedReportingConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/1` | _flat |
| `UnchangedReportingConsumerStatusConsumerStatus` | `adcp.types.media_buy.UnchangedReportingConsumerStatusConsumerStatus` | `media-buy/sync-reporting-status-response.json#/properties/results/items/oneOf/0/properties/consumer_status` | _flat |
| `UnchangedReportingReceipt` | `adcp.types.media_buy.UnchangedReportingReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/1` | _flat |
| `UnchangedReportingReceiptReceipt` | `adcp.types.media_buy.UnchangedReportingReceiptReceipt` | `media-buy/sync-reporting-receipts-response.json#/properties/results/items/anyOf/0/properties/receipt` | _flat |
| `UnconfiguredPrincipal` | `adcp.types.protocol.UnconfiguredPrincipal` | `protocol/get-principal-response.json#/properties/result/oneOf/2` | _flat |
| `Uniform` | `adcp.types.core.Uniform` | `core/requirements/image-asset-requirements.json#/properties/bleed/oneOf/0` | _flat |
| `Unit` | `adcp.types.enums.DimensionUnit` | `enums/dimension-unit.json#` | _adapter |
| `UniversalMacro` | `adcp.types.enums.UniversalMacro` | `enums/universal-macro.json#` | _flat |
| `UnknownFormatAsset` | `adcp.types.core.LegacyFormatBaseIndividualAsset` | `core/format.json#/$defs/baseIndividualAsset` | _adapter |
| `UnknownGroupAsset` | `adcp.types.core.LegacyFormatBaseGroupAsset` | `core/format.json#/$defs/baseGroupAsset` | _adapter |
| `UnmetRequirement` | `adcp.types.error_details.ExecutionRequirementUnmetDetailsUnmetRequirementsItem` | `error-details/execution-requirement-unmet.json#/properties/unmet_requirements/items` | _flat |
| `UnsupportedRefinementDimensionDetails` | `adcp.types.error_details.UnsupportedRefinementDimensionDetails` | `error-details/unsupported-refinement-dimension.json#` | _adapter |
| `Untrusted` | `adcp.types.core.Untrusted` | `core/brand-response-authorization-result.json#/oneOf/1` | _flat |
| `UpdateCollectionListRequest` | `adcp.types.collection.UpdateCollectionListRequest` | `collection/update-collection-list-request.json#` | _adapter |
| `UpdateCollectionListResponse` | `adcp.types.collection.UpdateCollectionListResponse` | `collection/update-collection-list-response.json#` | _adapter |
| `UpdateContentStandardsError` | `adcp.types.content_standards.UpdateContentStandardsError` | `content-standards/update-content-standards-response.json#/oneOf/1` | _flat |
| `UpdateContentStandardsErrorResponse` | `adcp.types.content_standards.UpdateContentStandardsError` | `content-standards/update-content-standards-response.json#/oneOf/1` | _adapter |
| `UpdateContentStandardsRequest` | `adcp.types.content_standards.UpdateContentStandardsRequest` | `content-standards/update-content-standards-request.json#` | _adapter |
| `UpdateContentStandardsRequestScope` | `adcp.types.content_standards.UpdateContentStandardsRequestScope` | `content-standards/update-content-standards-request.json#/properties/scope` | _flat |
| `UpdateContentStandardsResponse` | `adcp.types.content_standards.UpdateContentStandardsResponse` | `content-standards/update-content-standards-response.json#` | _adapter |
| `UpdateContentStandardsResponse1` | `adcp.types.content_standards.UpdateContentStandardsSuccess` | `content-standards/update-content-standards-response.json#/oneOf/0` | _adapter |
| `UpdateContentStandardsResponse2` | `adcp.types.content_standards.UpdateContentStandardsError` | `content-standards/update-content-standards-response.json#/oneOf/1` | _adapter |
| `UpdateContentStandardsSuccess` | `adcp.types.content_standards.UpdateContentStandardsSuccess` | `content-standards/update-content-standards-response.json#/oneOf/0` | _flat |
| `UpdateContentStandardsSuccessResponse` | `adcp.types.content_standards.UpdateContentStandardsSuccess` | `content-standards/update-content-standards-response.json#/oneOf/0` | _adapter |
| `UpdateFrequency` | `adcp.types.common.UpdateFrequency` | `enums/update-frequency.json#` | _adapter |
| `UpdateMediaBuy` | `adcp.types.protocol.UpdateMediaBuy` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/1` | _flat |
| `UpdateMediaBuyAsyncInputRequired` | `adcp.types.core.UpdateMediaBuyAsyncInputRequired` | `core/async-response-data.json#/anyOf/24` | _flat |
| `UpdateMediaBuyAsyncSubmitted` | `adcp.types.core.UpdateMediaBuyAsyncSubmitted` | `core/async-response-data.json#/anyOf/25` | _flat |
| `UpdateMediaBuyAsyncWorking` | `adcp.types.core.UpdateMediaBuyAsyncWorking` | `core/async-response-data.json#/anyOf/23` | _flat |
| `UpdateMediaBuyError` | `adcp.types.media_buy.UpdateMediaBuyError` | `media-buy/update-media-buy-response.json#/oneOf/1` | _flat |
| `UpdateMediaBuyErrorResponse` | `adcp.types.media_buy.UpdateMediaBuyError` | `media-buy/update-media-buy-response.json#/oneOf/1` | _adapter |
| `UpdateMediaBuyInputRequired` | `adcp.types.media_buy.UpdateMediaBuyInputRequired` | `media-buy/update-media-buy-async-response-input-required.json#` | _flat |
| `UpdateMediaBuyPackagesRequest` | `adcp.types.media_buy.UpdateMediaBuyRequest` | `media-buy/update-media-buy-request.json#` | _adapter |
| `UpdateMediaBuyPropertiesRequest` | `adcp.types.media_buy.UpdateMediaBuyRequest` | `media-buy/update-media-buy-request.json#` | _adapter |
| `UpdateMediaBuyRequest` | `adcp.types.media_buy.UpdateMediaBuyRequest` | `media-buy/update-media-buy-request.json#` | _adapter |
| `UpdateMediaBuyResponse` | `adcp.types.media_buy.UpdateMediaBuyResponse` | `media-buy/update-media-buy-response.json#` | _adapter |
| `UpdateMediaBuyResponse1` | `adcp.types.media_buy.UpdateMediaBuySuccess` | `media-buy/update-media-buy-response.json#/oneOf/0` | _adapter |
| `UpdateMediaBuyResponse2` | `adcp.types.media_buy.UpdateMediaBuyError` | `media-buy/update-media-buy-response.json#/oneOf/1` | _adapter |
| `UpdateMediaBuyResponse3` | `adcp.types.media_buy.UpdateMediaBuyResponseSubmitted` | `media-buy/update-media-buy-response.json#/oneOf/2` | _adapter |
| `UpdateMediaBuyResponseError` | `adcp.types.core.UpdateMediaBuyResponseError` | `core/async-response-data.json#/anyOf/22` | _flat |
| `UpdateMediaBuyResponseStatusTaskId` | `adcp.types.core.UpdateMediaBuyResponseStatusTaskId` | `core/async-response-data.json#/anyOf/22` | _flat |
| `UpdateMediaBuyResponseSubmitted` | `adcp.types.media_buy.UpdateMediaBuyResponseSubmitted` | `media-buy/update-media-buy-response.json#/oneOf/2` | _flat |
| `UpdateMediaBuyResponseSuccess` | `adcp.types.core.UpdateMediaBuyResponseSuccess` | `core/async-response-data.json#/anyOf/22` | _flat |
| `UpdateMediaBuySubmitted` | `adcp.types.media_buy.UpdateMediaBuySubmitted` | `media-buy/update-media-buy-async-response-submitted.json#` | _flat |
| `UpdateMediaBuySubmittedResponse` | `adcp.types.media_buy.UpdateMediaBuyResponseSubmitted` | `media-buy/update-media-buy-response.json#/oneOf/2` | _adapter |
| `UpdateMediaBuySuccess` | `adcp.types.media_buy.UpdateMediaBuySuccess` | `media-buy/update-media-buy-response.json#/oneOf/0` | _flat |
| `UpdateMediaBuySuccessResponse` | `adcp.types.media_buy.UpdateMediaBuySuccess` | `media-buy/update-media-buy-response.json#/oneOf/0` | _adapter |
| `UpdateMediaBuyWorking` | `adcp.types.media_buy.UpdateMediaBuyWorking` | `media-buy/update-media-buy-async-response-working.json#` | _flat |
| `UpdatePropertyListRequest` | `adcp.types.property.UpdatePropertyListRequest` | `property/update-property-list-request.json#` | _adapter |
| `UpdatePropertyListResponse` | `adcp.types.property.UpdatePropertyListResponse` | `property/update-property-list-response.json#` | _adapter |
| `UpdateRights` | `adcp.types.protocol.UpdateRights` | `protocol/get-adcp-capabilities-response.json#/properties/adcp/properties/governance_enforcement/properties/tasks/items/oneOf/8` | _flat |
| `UpdateRightsError` | `adcp.types.brand.UpdateRightsError` | `brand/update-rights-response.json#/oneOf/1` | _flat |
| `UpdateRightsRequest` | `adcp.types.brand.UpdateRightsRequest` | `brand/update-rights-request.json#` | _adapter |
| `UpdateRightsResponse` | `adcp.types.brand.UpdateRightsResponse` | `brand/update-rights-response.json#` | _adapter |
| `UpdateRightsResponse1` | `adcp.types.brand.UpdateRightsSuccess` | `brand/update-rights-response.json#/oneOf/0` | _flat |
| `UpdateRightsResponse2` | `adcp.types.brand.UpdateRightsError` | `brand/update-rights-response.json#/oneOf/1` | _flat |
| `UpdateRightsSuccess` | `adcp.types.brand.UpdateRightsSuccess` | `brand/update-rights-response.json#/oneOf/0` | _flat |
| `UpdateRightsSuccessRightsConstraint` | `adcp.types.brand.UpdateRightsSuccessRightsConstraint` | `brand/update-rights-response.json#/oneOf/0/properties/rights_constraint` | _flat |
| `Upstream` | `adcp.types.error_details.StaleResponseDetailsUpstream` | `error-details/stale-response.json#/properties/upstream` | legacy_names |
| `UpstreamTrafficSuccess` | `adcp.types.compliance.UpstreamTrafficSuccess` | `compliance/comply-test-controller-response.json#/oneOf/6` | _flat |
| `UpstreamTrafficSuccessRecordedCallsItem` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItem` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items` | _flat |
| `UpstreamTrafficSuccessRecordedCallsItemIdentifierMatchProofsItem` | `adcp.types.compliance.UpstreamTrafficSuccessRecordedCallsItemIdentifierMatchProofsItem` | `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items/properties/identifier_match_proofs/items` | _flat |
| `UrlAsset` | `adcp.types.core.URLAsset` | `core/assets/url-asset.json#` | _adapter |
| `UrlAssetRequirements` | `adcp.types.core.URLAssetRequirements` | `core/requirements/url-asset-requirements.json#` | _flat |
| `UrlAssetType` | `adcp.types.enums.URLAssetType` | `enums/url-asset-type.json#` | _adapter |
| `UrlContent` | `adcp.types.core.URLAsset` | `core/assets/url-asset.json#` | _adapter |
| `UrlDaastAsset` | `adcp.types.core.DAASTAssetUrl` | `core/assets/daast-asset.json#/oneOf/0` | _adapter |
| `UrlDimensions` | `adcp.types.creative.UrlDimensions` | `creative/preview-render.json#/oneOf/0/properties/dimensions` | _flat |
| `UrlFormatAsset` | `adcp.types.core.IndividualUrlAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/11` | _adapter |
| `UrlFormatGroupAsset` | `adcp.types.core.GroupUrlAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/11` | _adapter |
| `UrlPreviewRender` | `adcp.types.creative.Url` | `creative/preview-render.json#/oneOf/0` | _adapter |
| `UrlType` | `adcp.types.enums.URLAssetType` | `enums/url-asset-type.json#` | _adapter |
| `UrlVastAsset` | `adcp.types.core.VASTAssetUrl` | `core/assets/vast-asset.json#/oneOf/0` | _adapter |
| `UsageItem` | `adcp.types.account.ReportUsageRequestUsageItem` | `account/report-usage-request.json#/properties/usage/items` | _flat |
| `User` | `adcp.types.sponsored_intelligence.SIIdentityUser` | `sponsored-intelligence/si-identity.json#/properties/user` | legacy_names |
| `UserAction` | `adcp.types.formats.UserAction` | `formats/canonical/seller_rendered_stateful_display.json#/properties/transitions/items/oneOf/4` | _flat |
| `UserControls` | `adcp.types.formats.CanonicalFormatSellerRenderedStatefulDisplayUserControls` | `formats/canonical/seller_rendered_stateful_display.json#/properties/user_controls` | legacy_names |
| `UserMatch` | `adcp.types.core.UserMatch` | `core/user-match.json#` | _flat |
| `V1CanonicalDimensions` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructuralDimensions` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural/properties/dimensions` | _adapter |
| `V1CanonicalGlobPattern` | `adcp.types.registries.FormatIdGlob` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/0` | _adapter |
| `V1CanonicalMapping` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItem` | `registries/v1-canonical-mapping.json#/properties/mappings/items` | _adapter |
| `V1CanonicalStructural` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural` | _adapter |
| `V1CanonicalStructuralPattern` | `adcp.types.registries.V1PatternStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1` | _adapter |
| `V1CanonicalV2Projection` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV2` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v2` | _adapter |
| `V1CreativeNamedFormatReference` | `adcp.types.core.V1CreativeNamedFormatReference` | `core/creative-asset.json#/oneOf/0` | _flat · **BRANCH** |
| `V1Pattern` | `adcp.types.registries.FormatIdGlob` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/0` | _adapter |
| `V1Pattern1` | `adcp.types.registries.V1PatternStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1` | _adapter |
| `V1PatternStructural` | `adcp.types.registries.V1PatternStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1` | _flat |
| `V1V2CanonicalFormatMappingRegistry` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistry` | `registries/v1-canonical-mapping.json#` | _adapter |
| `V1V2CanonicalFormatMappingRegistryMappingsItem` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItem` | `registries/v1-canonical-mapping.json#/properties/mappings/items` | _flat |
| `V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructural` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural` | _flat |
| `V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructuralDimensions` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV1PatternStructuralStructuralDimensions` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v1_pattern/oneOf/1/properties/structural/properties/dimensions` | _flat |
| `V1V2CanonicalFormatMappingRegistryMappingsItemV2` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV2` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v2` | _flat |
| `V1V2CanonicalFormatMappingRegistryMappingsItemV2ParameterMappingsItem` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV2ParameterMappingsItem` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v2/properties/parameter_mappings/items` | _flat |
| `V2` | `adcp.types.registries.V1V2CanonicalFormatMappingRegistryMappingsItemV2` | `registries/v1-canonical-mapping.json#/properties/mappings/items/properties/v2` | _adapter |
| `V2CreativeCanonicalFormatKind` | `adcp.types.core.V2CreativeCanonicalFormatKind` | `core/creative-asset.json#/oneOf/1` | _flat · **BRANCH** |
| `VAST` | `adcp.types.core.VAST` | `core/requirements/asset-requirements.json#/anyOf/8` | _flat |
| `VASTAsset` | `adcp.types.core.VASTAsset` | `core/assets/vast-asset.json#` | _flat |
| `VASTAssetInline` | `adcp.types.core.VASTAssetInline` | `core/assets/vast-asset.json#/oneOf/1` | _flat |
| `VASTAssetRequirements` | `adcp.types.core.VASTAssetRequirements` | `core/requirements/vast-asset-requirements.json#` | _flat |
| `VASTAssetUrl` | `adcp.types.core.VASTAssetUrl` | `core/assets/vast-asset.json#/oneOf/0` | _flat |
| `VASTAudioFormatDeclaration` | `adcp.types.core.VASTAudioFormatDeclaration` | `core/product-format-declaration.json#/oneOf/7` | _flat |
| `VASTMediaDeliveryMethod` | `adcp.types.enums.VASTMediaDeliveryMethod` | `enums/vast-media-delivery-method.json#` | _flat |
| `VASTMediaFileRequirements` | `adcp.types.core.VASTMediaFileRequirements` | `core/vast-media-file-requirements.json#` | _flat |
| `VASTTrackerAsset` | `adcp.types.core.VASTTrackerAsset` | `core/assets/vast-tracker-asset.json#` | _flat |
| `VASTTrackerConstraints` | `adcp.types.core.VASTTrackerConstraints` | `core/vast-tracker-constraints.json#` | _flat |
| `VASTTrackingEvent` | `adcp.types.enums.VASTTrackingEvent` | `enums/vast-tracking-event.json#` | _flat |
| `VASTVersion` | `adcp.types.enums.VASTVersion` | `enums/vast-version.json#` | _flat |
| `VASTVersionMismatchDetails` | `adcp.types.error_details.VASTVersionMismatchDetails` | `error-details/vast-version-mismatch.json#` | _flat |
| `VASTVideoFormatDeclaration` | `adcp.types.core.VASTVideoFormatDeclaration` | `core/product-format-declaration.json#/oneOf/5` | _flat |
| `VCPMPricingOption` | `adcp.types.pricing_options.VCPMPricingOption` | `pricing-options/vcpm-option.json#` | _flat |
| `ValidateContentDeliveryErrorResponse` | `adcp.types.content_standards.ValidateContentDeliveryResponseErrors` | `content-standards/validate-content-delivery-response.json#/oneOf/1` | _adapter |
| `ValidateContentDeliveryRequest` | `adcp.types.content_standards.ValidateContentDeliveryRequest` | `content-standards/validate-content-delivery-request.json#` | _adapter |
| `ValidateContentDeliveryRequestRecordsItem` | `adcp.types.content_standards.ValidateContentDeliveryRequestRecordsItem` | `content-standards/validate-content-delivery-request.json#/properties/records/items` | _flat |
| `ValidateContentDeliveryResponse` | `adcp.types.content_standards.ValidateContentDeliveryResponse` | `content-standards/validate-content-delivery-response.json#` | _adapter |
| `ValidateContentDeliveryResponse1` | `adcp.types.content_standards.ResultsSummary` | `content-standards/validate-content-delivery-response.json#/oneOf/0` | _adapter |
| `ValidateContentDeliveryResponse2` | `adcp.types.content_standards.ValidateContentDeliveryResponseErrors` | `content-standards/validate-content-delivery-response.json#/oneOf/1` | _adapter |
| `ValidateContentDeliveryResponseErrors` | `adcp.types.content_standards.ValidateContentDeliveryResponseErrors` | `content-standards/validate-content-delivery-response.json#/oneOf/1` | _flat |
| `ValidateContentDeliveryResponseResultsSummaryResultsItem` | `adcp.types.content_standards.ValidateContentDeliveryResponseResultsSummaryResultsItem` | `content-standards/validate-content-delivery-response.json#/oneOf/0/properties/results/items` | _flat |
| `ValidateContentDeliveryResponseResultsSummarySummary` | `adcp.types.content_standards.ValidateContentDeliveryResponseResultsSummarySummary` | `content-standards/validate-content-delivery-response.json#/oneOf/0/properties/summary` | _flat |
| `ValidateContentDeliverySuccessResponse` | `adcp.types.content_standards.ResultsSummary` | `content-standards/validate-content-delivery-response.json#/oneOf/0` | _adapter |
| `ValidateInputRequest` | `adcp.types.creative.ValidateInputRequest` | `creative/validate-input-request.json#` | _adapter |
| `ValidateInputRequestTargetsItem` | `adcp.types.creative.ValidateInputRequestTargetsItem` | `creative/validate-input-request.json#/properties/targets/items` | _flat |
| `ValidateInputResponse` | `adcp.types.creative.ValidateInputResponse` | `creative/validate-input-response.json#` | _adapter |
| `ValidateInputResult` | `adcp.types.creative.ValidateInputResult` | `creative/validate-input-result.json#` | _flat |
| `ValidateInputResultTarget` | `adcp.types.creative.ValidateInputResultTarget` | `creative/validate-input-result.json#/properties/target` | _flat |
| `ValidateInputResultViolationsItem` | `adcp.types.creative.ValidateInputResultViolationsItem` | `creative/validate-input-result.json#/properties/violations/items` | _flat |
| `ValidateInputResultWarningsItem` | `adcp.types.creative.ValidateInputResultWarningsItem` | `creative/validate-input-result.json#/properties/warnings/items` | _flat |
| `ValidatePropertyDeliveryRequest` | `adcp.types.property.ValidatePropertyDeliveryRequest` | `property/validate-property-delivery-request.json#` | _flat |
| `ValidatePropertyDeliveryResponse` | `adcp.types.property.ValidatePropertyDeliveryResponse` | `property/validate-property-delivery-response.json#` | _flat |
| `ValidatePropertyDeliveryResponseAggregate` | `adcp.types.property.ValidatePropertyDeliveryResponseAggregate` | `property/validate-property-delivery-response.json#/properties/aggregate` | _flat |
| `ValidatePropertyDeliveryResponseAuthorizationSummary` | `adcp.types.property.ValidatePropertyDeliveryResponseAuthorizationSummary` | `property/validate-property-delivery-response.json#/properties/authorization_summary` | _flat |
| `ValidatePropertyDeliveryResponseSummary` | `adcp.types.property.ValidatePropertyDeliveryResponseSummary` | `property/validate-property-delivery-response.json#/properties/summary` | _flat |
| `ValidatedPrincipalDryRun` | `adcp.types.protocol.ValidatedPrincipalDryRun` | `protocol/sync-principal-response.json#/properties/result/oneOf/1` | _flat |
| `ValidationMode` | `adcp.types.enums.ValidationMode` | `enums/validation-mode.json#` | _adapter |
| `ValidationResult` | `adcp.types.property.ValidationResult` | `property/validation-result.json#` | _flat |
| `ValidationResultFeaturesItem` | `adcp.types.property.ValidationResultFeaturesItem` | `property/validation-result.json#/properties/features/items` | _flat |
| `ValidationResultFeaturesItemRequirement` | `adcp.types.property.ValidationResultFeaturesItemRequirement` | `property/validation-result.json#/properties/features/items/properties/requirement` | _flat |
| `ValidityHint` | `adcp.types.core.AttestationReferenceValidityHint` | `core/attestation-reference.json#/properties/validity_hint` | legacy_names |
| `Value` | `adcp.types.core.SignalDefinitionTaxonomyValuesItem` | `core/signal-definition.json#/properties/taxonomy/properties/values/items` | legacy_names |
| `ValueItem` | `adcp.types.compliance.ValueItem` | `compliance/comply-test-controller-request.json#/properties/params/properties/not_yet_measurable_vendor_metrics/items` | _flat |
| `ValueMapping` | `adcp.types.core.SignalDefinitionTaxonomyValueMappingsItem` | `core/signal-definition.json#/properties/taxonomy/properties/value_mappings/items` | _flat |
| `Variant` | `adcp.types.core.Variant` | `core/async-response-data.json#/anyOf/28` | _flat |
| `VariantAxis` | `adcp.types.media_buy.BuildCreativeRequestVariantAxis` | `media-buy/build-creative-request.json#/properties/variant_axis` | legacy_names |
| `VariantSuccess` | `adcp.types.core.VariantSuccess` | `core/async-response-data.json#/anyOf/27` | _flat |
| `Variants1` | `adcp.types.core.SourceLocalizationReadback` | `core/creative-localization-readback.json#/properties/variants/items/oneOf/0` | _flat |
| `Variants2` | `adcp.types.core.TargetLocalizationReadback` | `core/creative-localization-readback.json#/properties/variants/items/oneOf/1` | _flat |
| `VastAsset` | `adcp.types.core.VASTAsset` | `core/assets/vast-asset.json#` | _adapter |
| `VastAsset1` | `adcp.types.core.AssetVariantVastUrl` | `core/assets/asset-union.json#/oneOf/3` | _adapter |
| `VastAsset2` | `adcp.types.core.AssetVariantVastInline` | `core/assets/asset-union.json#/oneOf/4` | _adapter |
| `VastAsset3` | `adcp.types.core.VASTAssetUrl` | `core/assets/vast-asset.json#/oneOf/0` | _flat |
| `VastAsset4` | `adcp.types.core.VASTAssetInline` | `core/assets/vast-asset.json#/oneOf/1` | _flat |
| `VastAssetRequirements` | `adcp.types.core.VASTAssetRequirements` | `core/requirements/vast-asset-requirements.json#` | _flat |
| `VastFormatAsset` | `adcp.types.core.IndividualVastAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/9` | _adapter |
| `VastFormatGroupAsset` | `adcp.types.core.GroupVastAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/9` | _adapter |
| `VastMediaDeliveryMethod` | `adcp.types.enums.VASTMediaDeliveryMethod` | `enums/vast-media-delivery-method.json#` | _flat |
| `VastMediafileRequirements` | `adcp.types.core.VASTMediaFileRequirements` | `core/vast-media-file-requirements.json#` | _flat |
| `VastTrackerAsset` | `adcp.types.core.VASTTrackerAsset` | `core/assets/vast-tracker-asset.json#` | _adapter |
| `VastTrackerConstraints` | `adcp.types.core.VASTTrackerConstraints` | `core/vast-tracker-constraints.json#` | _flat |
| `VastTrackingEvent` | `adcp.types.enums.VASTTrackingEvent` | `enums/vast-tracking-event.json#` | _adapter |
| `VastVersion` | `adcp.types.enums.VASTVersion` | `enums/vast-version.json#` | _adapter |
| `VastVersionMismatchDetails` | `adcp.types.error_details.VASTVersionMismatchDetails` | `error-details/vast-version-mismatch.json#` | _adapter |
| `VastVersionMismatchDetails1` | `adcp.types.error_details.AssetOutsideAcceptedVersionIntersection` | `error-details/vast-version-mismatch.json#/anyOf/0` | legacy_names |
| `VastVersionMismatchDetails2` | `adcp.types.error_details.InspectedDocumentVersionMismatch` | `error-details/vast-version-mismatch.json#/anyOf/1` | legacy_names |
| `VastVersionMismatchDetails3` | `adcp.types.error_details.SupportedVersionsCompatibilityDetails` | `error-details/vast-version-mismatch.json#/anyOf/2` | _flat |
| `Vcpm` | `adcp.types.core.Vcpm` | `core/pricing-option.json#/oneOf/1` | _flat |
| `VcpmAuctionPricingOption` | `adcp.types.pricing_options.VCPMPricingOption` | `pricing-options/vcpm-option.json#` | _adapter |
| `VcpmFixedRatePricingOption` | `adcp.types.pricing_options.VCPMPricingOption` | `pricing-options/vcpm-option.json#` | _adapter |
| `VcpmPricingOption` | `adcp.types.pricing_options.VCPMPricingOption` | `pricing-options/vcpm-option.json#` | _adapter |
| `VehicleItem` | `adcp.types.core.VehicleItem` | `core/vehicle-item.json#` | _flat |
| `VehicleItemMileage` | `adcp.types.core.VehicleItemMileage` | `core/vehicle-item.json#/properties/mileage` | _flat |
| `Vendor` | `adcp.types.media_buy.Vendor` | `media-buy/package-request.json#/properties/committed_metrics/items/oneOf/1` | _flat |
| `VendorErrorCodeRegistry` | `adcp.types.error_details.VendorErrorCodeRegistry` | `error-details/vendor-error-codes.json#` | _adapter |
| `VendorErrorCodeRegistryVendorsValue` | `adcp.types.error_details.VendorErrorCodeRegistryVendorsValue` | `error-details/vendor-error-codes.json#/properties/vendors/additionalProperties` | _flat |
| `VendorErrorCodeRegistryVendorsValueCodesValue` | `adcp.types.error_details.VendorErrorCodeRegistryVendorsValueCodesValue` | `error-details/vendor-error-codes.json#/properties/vendors/additionalProperties/properties/codes/additionalProperties` | _flat |
| `VendorMetricOptimization` | `adcp.types.core.VendorMetricOptimization` | `core/vendor-metric-optimization.json#` | _flat |
| `VendorMetricOptimizationSupportedMetric` | `adcp.types.core.VendorMetricOptimizationSupportedMetric` | `core/vendor-metric-optimization-supported-metric.json#` | _flat |
| `VendorMetricTarget` | `adcp.types.core.VendorMetricTarget` | `core/canonical-optimization-goal.json#/oneOf/0/properties/target` | _flat |
| `VendorMetricTargetCostPer` | `adcp.types.core.VendorMetricTargetCostPer` | `core/optimization-goal.json#/oneOf/2/properties/target/oneOf/0` | _flat |
| `VendorMetricTargetThresholdRate` | `adcp.types.core.VendorMetricTargetThresholdRate` | `core/optimization-goal.json#/oneOf/2/properties/target/oneOf/1` | _flat |
| `VendorMetricValue` | `adcp.types.core.VendorMetricValue` | `core/vendor-metric-value.json#` | _flat |
| `VendorPricing` | `adcp.types.core.VendorPricing` | `core/signal-pricing.json#` | _flat |
| `VendorPricing1` | `adcp.types.core.CpmPricing` | `core/signal-pricing.json#/oneOf/0` | _flat |
| `VendorPricing2` | `adcp.types.core.PercentOfMediaPricing` | `core/signal-pricing.json#/oneOf/1` | _flat |
| `VendorPricing3` | `adcp.types.core.FlatFeePricing` | `core/signal-pricing.json#/oneOf/2` | _flat |
| `VendorPricing4` | `adcp.types.core.PerUnitPricing` | `core/signal-pricing.json#/oneOf/3` | _flat |
| `VendorPricing5` | `adcp.types.core.CustomPricing` | `core/signal-pricing.json#/oneOf/4` | _flat |
| `VendorPricingOption` | `adcp.types.core.VendorPricingOption` | `core/vendor-pricing-option.json#` | _adapter |
| `VendorPricingOption1` | `adcp.types.core.VendorPricingOptionCpm` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `VendorPricingOption2` | `adcp.types.core.PercentOfMedia` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `VendorPricingOption3` | `adcp.types.core.FlatFee` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `VendorPricingOption4` | `adcp.types.core.PerUnit` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `VendorPricingOption5` | `adcp.types.core.VendorPricingOptionCustom` | `core/vendor-pricing-option.json#/allOf/1` | _adapter |
| `VendorPricingOption6` | `adcp.types.core.VendorPricingOption` | `core/vendor-pricing-option.json#` | legacy_names |
| `VendorPricingOptionCpm` | `adcp.types.core.VendorPricingOptionCpm` | `core/vendor-pricing-option.json#/allOf/1` | _flat |
| `VendorPricingOptionCustom` | `adcp.types.core.VendorPricingOptionCustom` | `core/vendor-pricing-option.json#/allOf/1` | _flat |
| `VendorRelationship` | `adcp.types.enums.VendorRelationship` | `enums/vendor-relationship.json#` | _flat |
| `Vendors` | `adcp.types.error_details.VendorErrorCodeRegistryVendorsValue` | `error-details/vendor-error-codes.json#/properties/vendors/additionalProperties` | _flat |
| `VenueBreakdownItem` | `adcp.types.core.DeliveryMetricsDoohMetricsVenueBreakdownItem` | `core/delivery-metrics.json#/properties/dooh_metrics/properties/venue_breakdown/items` | _adapter |
| `Verdict` | `adcp.types.content_standards.Verdict` | `content-standards/calibrate-content-response.json#/oneOf/0` | _flat |
| `Verification` | `adcp.types.governance.Verification` | `governance/accepted-governance-agents.json#/properties/any_of/items/oneOf/1` | _flat |
| `VerificationItem` | `adcp.types.core.ProvenanceVerificationItem` | `core/provenance.json#/properties/verification/items` | legacy_names |
| `VerificationStatus` | `adcp.types.brand.VerificationStatus` | `brand/verification-status.json#` | _flat |
| `VerifiedRole` | `adcp.types.enums.AdCPProtocol` | `enums/adcp-protocol.json#` | unattributed |
| `VerifyAgent1` | `adcp.types.core.AssetVariantImage` | `core/assets/asset-union.json#/oneOf/0` | legacy_names |
| `VerifyBrandClaimError` | `adcp.types.brand.VerifyBrandClaimError` | `brand/verify-brand-claim-response.json#/oneOf/1` | _flat |
| `VerifyBrandClaimErrorResponse` | `adcp.types.brand.VerifyBrandClaimError` | `brand/verify-brand-claim-response.json#/oneOf/1` | _flat |
| `VerifyBrandClaimPayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponsePayload` | `brand/verify-brand-claim-response.json#/definitions/signed_response/allOf/1/properties/payload` | _adapter |
| `VerifyBrandClaimRequest` | `adcp.types.brand.VerifyBrandClaimRequest` | `brand/verify-brand-claim-request.json#` | _adapter |
| `VerifyBrandClaimRequestParent` | `adcp.types.brand.VerifyBrandClaimRequestParent` | `brand/verify-brand-claim-request.json#/oneOf/1` | _flat |
| `VerifyBrandClaimRequestProperty` | `adcp.types.brand.VerifyBrandClaimRequestProperty` | `brand/verify-brand-claim-request.json#/oneOf/2` | _flat |
| `VerifyBrandClaimRequestSubsidiary` | `adcp.types.brand.VerifyBrandClaimRequestSubsidiary` | `brand/verify-brand-claim-request.json#/oneOf/0` | _flat |
| `VerifyBrandClaimRequestTrademark` | `adcp.types.brand.VerifyBrandClaimRequestTrademark` | `brand/verify-brand-claim-request.json#/oneOf/3` | _flat |
| `VerifyBrandClaimResponse` | `adcp.types.brand.VerifyBrandClaimResponse` | `brand/verify-brand-claim-response.json#` | _adapter |
| `VerifyBrandClaimResponseSignedResponse` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponse` | `brand/verify-brand-claim-response.json#/definitions/signed_response` | _flat |
| `VerifyBrandClaimResponseSignedResponsePayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponsePayload` | `brand/verify-brand-claim-response.json#/definitions/signed_response/allOf/1/properties/payload` | _flat |
| `VerifyBrandClaimResponseSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedSuccessPayload` | `brand/verify-brand-claim-response.json#/definitions/signed_success_payload` | _flat |
| `VerifyBrandClaimSignedResponse` | `adcp.types.brand.VerifyBrandClaimResponseSignedResponse` | `brand/verify-brand-claim-response.json#/definitions/signed_response` | _adapter |
| `VerifyBrandClaimSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimResponseSignedSuccessPayload` | `brand/verify-brand-claim-response.json#/definitions/signed_success_payload` | _adapter |
| `VerifyBrandClaimSuccess` | `adcp.types.brand.VerifyBrandClaimSuccess` | `brand/verify-brand-claim-response.json#/oneOf/0` | _flat |
| `VerifyBrandClaimSuccessResponse` | `adcp.types.brand.VerifyBrandClaimSuccess` | `brand/verify-brand-claim-response.json#/oneOf/0` | _flat |
| `VerifyBrandClaimsError` | `adcp.types.brand.VerifyBrandClaimsError` | `brand/verify-brand-claims-response.json#/oneOf/1` | _flat |
| `VerifyBrandClaimsErrorResponse` | `adcp.types.brand.VerifyBrandClaimsError` | `brand/verify-brand-claims-response.json#/oneOf/1` | _adapter |
| `VerifyBrandClaimsPayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponsePayload` | `brand/verify-brand-claims-response.json#/definitions/signed_response/allOf/1/properties/payload` | _adapter |
| `VerifyBrandClaimsRequest` | `adcp.types.brand.VerifyBrandClaimsRequestBulk` | `brand/verify-brand-claims-request.json#` | _adapter |
| `VerifyBrandClaimsRequestBulk` | `adcp.types.brand.VerifyBrandClaimsRequestBulk` | `brand/verify-brand-claims-request.json#` | _adapter |
| `VerifyBrandClaimsRequestBulkClaimEntry` | `adcp.types.brand.VerifyBrandClaimsRequestBulkClaimEntry` | `brand/verify-brand-claims-request.json#/definitions/claim_entry` | _flat |
| `VerifyBrandClaimsResponse` | `adcp.types.brand.VerifyBrandClaimsResponseBulk` | `brand/verify-brand-claims-response.json#` | _adapter |
| `VerifyBrandClaimsResponseBulk` | `adcp.types.brand.VerifyBrandClaimsResponseBulk` | `brand/verify-brand-claims-response.json#` | _adapter |
| `VerifyBrandClaimsResponseBulkSignedResponse` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponse` | `brand/verify-brand-claims-response.json#/definitions/signed_response` | _flat |
| `VerifyBrandClaimsResponseBulkSignedResponsePayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponsePayload` | `brand/verify-brand-claims-response.json#/definitions/signed_response/allOf/1/properties/payload` | _flat |
| `VerifyBrandClaimsResponseBulkSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedSuccessPayload` | `brand/verify-brand-claims-response.json#/definitions/signed_success_payload` | _flat |
| `VerifyBrandClaimsResultError` | `adcp.types.brand.VerifyBrandClaimsResultError` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/1` | _flat |
| `VerifyBrandClaimsResultSuccess` | `adcp.types.brand.VerifyBrandClaimsResultSuccess` | `brand/verify-brand-claims-response.json#/definitions/result_entry/oneOf/0` | _flat |
| `VerifyBrandClaimsSignedResponse` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedResponse` | `brand/verify-brand-claims-response.json#/definitions/signed_response` | _adapter |
| `VerifyBrandClaimsSignedSuccessPayload` | `adcp.types.brand.VerifyBrandClaimsResponseBulkSignedSuccessPayload` | `brand/verify-brand-claims-response.json#/definitions/signed_success_payload` | _adapter |
| `VerifyBrandClaimsSuccess` | `adcp.types.brand.VerifyBrandClaimsSuccess` | `brand/verify-brand-claims-response.json#/oneOf/0` | _flat |
| `VerifyParentClaimClaim` | `adcp.types.brand.VerifyParentClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/1/properties/claim` | _flat |
| `VerifyPropertyClaimClaim` | `adcp.types.brand.VerifyPropertyClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/2/properties/claim` | _flat |
| `VerifyPropertyClaimClaimProperty` | `adcp.types.brand.VerifyPropertyClaimClaimProperty` | `brand/verify-brand-claim-request.json#/oneOf/2/properties/claim/properties/property` | _flat |
| `VerifySubsidiaryClaimClaim` | `adcp.types.brand.VerifySubsidiaryClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/0/properties/claim` | _flat |
| `VerifyTrademarkClaimClaim` | `adcp.types.brand.VerifyTrademarkClaimClaim` | `brand/verify-brand-claim-request.json#/oneOf/3/properties/claim` | _flat |
| `VersionUnsupportedDetails` | `adcp.types.error_details.VersionUnsupportedDetails` | `error-details/version-unsupported.json#` | _adapter |
| `Video` | `adcp.types.sponsored_intelligence.Video` | `sponsored-intelligence/si-capabilities.json#/properties/modalities/properties/video/oneOf/1` | legacy_names |
| `VideoAsset` | `adcp.types.core.VideoAsset` | `core/assets/video-asset.json#` | _adapter |
| `VideoAssetRequirements` | `adcp.types.core.VideoAssetRequirements` | `core/requirements/video-asset-requirements.json#` | _flat |
| `VideoBrief` | `adcp.types.creative.VideoBrief` | `creative/video-brief.json#` | _flat |
| `VideoBriefSegmentsItem` | `adcp.types.creative.VideoBriefSegmentsItem` | `creative/video-brief.json#/properties/segments/items` | _flat |
| `VideoContent` | `adcp.types.core.VideoAsset` | `core/assets/video-asset.json#` | _adapter |
| `VideoFormatAsset` | `adcp.types.core.IndividualVideoAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/1` | _adapter |
| `VideoFormatGroupAsset` | `adcp.types.core.GroupVideoAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/1` | _adapter |
| `VideoPlacementType` | `adcp.types.enums.VideoPlacementType` | `enums/video-placement-type.json#` | _flat |
| `ViewThreshold1` | `adcp.types.pricing_options.DurationSeconds` | `pricing-options/cpv-option.json#/properties/parameters/properties/view_threshold/oneOf/1` | _flat |
| `ViewThresholdBasis` | `adcp.types.enums.ViewThresholdBasis` | `enums/view-threshold-basis.json#` | _flat |
| `Viewability1` | `adcp.types.core.DeliveryMetricsViewability` | `core/delivery-metrics.json#/properties/viewability` | legacy_names |
| `ViewabilityStandard` | `adcp.types.enums.ViewabilityStandard` | `enums/viewability-standard.json#` | _flat |
| `ViewedSecondsHistogramItem` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsHistogramItem` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_histogram/items` | legacy_names |
| `ViewedSecondsPercentiles` | `adcp.types.core.DeliveryMetricsViewabilityViewedSecondsPercentiles` | `core/delivery-metrics.json#/properties/viewability/properties/viewed_seconds_percentiles` | legacy_names |
| `Visual` | `adcp.types.core.OverlayVisual` | `core/overlay.json#/properties/visual` | legacy_names |
| `Voice` | `adcp.types.sponsored_intelligence.Voice` | `sponsored-intelligence/si-capabilities.json#/properties/modalities/properties/voice/oneOf/1` | _flat |
| `VoiceSynthesis` | `adcp.types.brand.GetBrandIdentitySuccessVoiceSynthesis` | `brand/get-brand-identity-response.json#/oneOf/0/properties/voice_synthesis` | legacy_names |
| `VoiceSynthesisRefItem` | `adcp.types.core.TransformerVoiceSynthesisRefItem` | `core/transformer.json#/properties/voice_synthesis_ref/items` | legacy_names |
| `WCAGLevel` | `adcp.types.enums.WCAGLevel` | `enums/wcag-level.json#` | _flat |
| `WarehouseMaterialization` | `adcp.types.core.WarehouseMaterialization` | `core/reporting-delivery-method.json#/oneOf/2` | _flat |
| `WarehouseMaterializationDestination` | `adcp.types.core.WarehouseMaterializationDestination` | `core/agent-reporting-destination.json#/oneOf/1` | _flat |
| `Warning` | `adcp.types.core.Warning` | `core/warning.json#` | _flat |
| `WarningAffectedResource` | `adcp.types.core.WarningAffectedResource` | `core/warning-resource.json#` | _flat |
| `WarningCode` | `adcp.types.enums.WarningCode` | `enums/warning-code.json#` | _flat |
| `Watermark` | `adcp.types.core.ProvenanceWatermarksItem` | `core/provenance.json#/properties/watermarks/items` | _flat |
| `WatermarkMediaType` | `adcp.types.enums.WatermarkMediaType` | `enums/watermark-media-type.json#` | _flat |
| `WcagLevel` | `adcp.types.enums.WCAGLevel` | `enums/wcag-level.json#` | _adapter |
| `WebhookActivityRecord` | `adcp.types.core.WebhookActivityRecord` | `core/webhook-activity-record.json#` | _flat |
| `WebhookAsset` | `adcp.types.core.WebhookAsset` | `core/assets/webhook-asset.json#` | _adapter |
| `WebhookAssetRequirements` | `adcp.types.core.WebhookAssetRequirements` | `core/requirements/webhook-asset-requirements.json#` | _flat |
| `WebhookAssetSecurity` | `adcp.types.core.WebhookAssetSecurity` | `core/assets/webhook-asset.json#/properties/security` | _flat |
| `WebhookChallenge` | `adcp.types.core.WebhookChallenge` | `core/webhook-challenge.json#` | _adapter |
| `WebhookChallengeResponse` | `adcp.types.core.WebhookChallengeResponse` | `core/webhook-challenge-response.json#` | _adapter |
| `WebhookContent` | `adcp.types.core.WebhookAsset` | `core/assets/webhook-asset.json#` | _adapter |
| `WebhookFormatAsset` | `adcp.types.core.IndividualWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/0/oneOf/12` | _adapter |
| `WebhookFormatGroupAsset` | `adcp.types.core.GroupWebhookAsset` | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items/oneOf/12` | _adapter |
| `WebhookResponseType` | `adcp.types.enums.WebhookResponseType` | `enums/webhook-response-type.json#` | _adapter |
| `WebhookSecurityMethod` | `adcp.types.enums.WebhookSecurityMethod` | `enums/webhook-security-method.json#` | _flat |
| `WebhookSigning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWebhookSigning` | `protocol/get-adcp-capabilities-response.json#/properties/webhook_signing` | legacy_names |
| `WholesaleFeedBulkChangeFeed` | `adcp.types.core.WholesaleFeedBulkChangeFeed` | `core/wholesale-feed-event.json#/oneOf/8` | _flat |
| `WholesaleFeedEvent` | `adcp.types.core.WholesaleFeedEvent` | `core/wholesale-feed-event.json#` | _adapter |
| `WholesaleFeedEvent1` | `adcp.types.core.ProductCreatedProduct` | `core/wholesale-feed-event.json#/oneOf/0` | legacy_names |
| `WholesaleFeedEvent2` | `adcp.types.core.ProductUpdatedProduct` | `core/wholesale-feed-event.json#/oneOf/1` | legacy_names |
| `WholesaleFeedEvent3` | `adcp.types.core.ProductPricedProduct` | `core/wholesale-feed-event.json#/oneOf/2` | legacy_names |
| `WholesaleFeedEvent4` | `adcp.types.core.ProductRemovedProduct` | `core/wholesale-feed-event.json#/oneOf/3` | legacy_names |
| `WholesaleFeedEvent5` | `adcp.types.core.SignalCreatedSignal` | `core/wholesale-feed-event.json#/oneOf/4` | legacy_names |
| `WholesaleFeedEvent6` | `adcp.types.core.SignalUpdatedSignal` | `core/wholesale-feed-event.json#/oneOf/5` | legacy_names |
| `WholesaleFeedEvent7` | `adcp.types.core.SignalPricedSignal` | `core/wholesale-feed-event.json#/oneOf/6` | legacy_names |
| `WholesaleFeedEvent8` | `adcp.types.core.SignalRemovedSignal` | `core/wholesale-feed-event.json#/oneOf/7` | legacy_names |
| `WholesaleFeedEvent9` | `adcp.types.core.WholesaleFeedBulkChangeFeed` | `core/wholesale-feed-event.json#/oneOf/8` | legacy_names |
| `WholesaleFeedEventAppliesTo` | `adcp.types.core.WholesaleFeedEventAppliesTo` | `core/wholesale-feed-event.json#/$defs/appliesTo` | _flat |
| `WholesaleFeedEventProductCreatedProductPayload` | `adcp.types.core.WholesaleFeedEventProductCreatedProductPayload` | `core/wholesale-feed-event.json#/oneOf/0/properties/payload` | _flat |
| `WholesaleFeedEventProductPricedProductPayload` | `adcp.types.core.WholesaleFeedEventProductPricedProductPayload` | `core/wholesale-feed-event.json#/oneOf/2/properties/payload` | _flat |
| `WholesaleFeedEventProductRemovedProductPayload` | `adcp.types.core.WholesaleFeedEventProductRemovedProductPayload` | `core/wholesale-feed-event.json#/oneOf/3/properties/payload` | _flat |
| `WholesaleFeedEventProductUpdatedProductPayload` | `adcp.types.core.WholesaleFeedEventProductUpdatedProductPayload` | `core/wholesale-feed-event.json#/oneOf/1/properties/payload` | _flat |
| `WholesaleFeedEventSignal` | `adcp.types.core.WholesaleFeedEventSignal` | `core/wholesale-feed-event.json#/$defs/signal` | _flat |
| `WholesaleFeedEventSignalCreatedSignalPayload` | `adcp.types.core.WholesaleFeedEventSignalCreatedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/4/properties/payload` | _flat |
| `WholesaleFeedEventSignalPricedSignalPayload` | `adcp.types.core.WholesaleFeedEventSignalPricedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/6/properties/payload` | _flat |
| `WholesaleFeedEventSignalRemovedSignalPayload` | `adcp.types.core.WholesaleFeedEventSignalRemovedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/7/properties/payload` | _flat |
| `WholesaleFeedEventSignalUpdatedSignalPayload` | `adcp.types.core.WholesaleFeedEventSignalUpdatedSignalPayload` | `core/wholesale-feed-event.json#/oneOf/5/properties/payload` | _flat |
| `WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload` | `adcp.types.core.WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload` | `core/wholesale-feed-event.json#/oneOf/8/properties/payload` | _flat |
| `WholesaleFeedSignal` | `adcp.types.core.WholesaleFeedEventSignal` | `core/wholesale-feed-event.json#/$defs/signal` | _adapter |
| `WholesaleFeedVersioning` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWholesaleFeedVersioning` | `protocol/get-adcp-capabilities-response.json#/properties/wholesale_feed_versioning` | legacy_names |
| `WholesaleFeedWebhook` | `adcp.types.core.WholesaleFeedWebhook` | `core/wholesale-feed-webhook.json#` | _adapter |
| `WholesaleFeedWebhooks` | `adcp.types.protocol.GetAdCPCapabilitiesResponseWholesaleFeedWebhooks` | `protocol/get-adcp-capabilities-response.json#/properties/wholesale_feed_webhooks` | legacy_names |
| `Window` | `adcp.types.media_buy.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItemWindowsItem` | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items/properties/windows/items` | _flat |
| `XEntityTypes` | `adcp.types.core.XEntityTypes` | `core/x-entity-types.json#` | _flat |
| `ZAPostalCode` | `adcp.types.core.ZAPostalCode` | `core/postal-country-system.json#/anyOf/8` | _flat |
| `ZipAsset` | `adcp.types.core.ZipAsset` | `core/assets/zip-asset.json#` | _adapter |

**WHAT IS NOT A ROW, counted and attributed rather than omitted.**
6,091 words stand in the 4 tables and 4,085 are rows. **The other
2,006 resolve too** — none of them is a failure this derivation
discovered — but each reaches something other than a class compiled from a document, so the
triple a row states has no third element, and each already has a section of its own above:

* **926** — a `frozenset`, a tuple or a helper upstream's restored files declare — `MEDIA_BUY_LEGACY_STATUS_VALUES` is the measured case. §1's subject.
* **918** — upstream's own hand-written declaration, served from the file restored at upstream's own path. §1's subject: no document states it, so there is no emitted class and no node.
* **160** — an `Annotated` constrained scalar or a union over branches — a type expression and not a class, so it has no `adcp.types.<domain>.<Name>` of its own. §3's subject.
* **2** — upstream's `canonical_creative` and `projections` layers, which SUBCLASS a class of ours. §5's subject — the word reaches their subclass and not our emitted class, which is exactly the substitution a row here must not claim.

The subclass set is the one this derivation had to be built around, and it is the reason the
record is read from `vars(cls)` and never with `getattr`: such a class INHERITS
`__adcp_schema__` from the class of ours it extends, so `getattr` finds a record, the word
looks like it reaches an emitted class, and it does not — it reaches a different object.
Measured: 2 rows whose
identity claim would have been false.

**Re-derivable, and every row is executable.**
`survey/alias_destinations.py --report` prints every figure above and each withheld set by
name. `tests_emit/test_the_resolving_spellings.py` parses the table out of this file and, for
every row, imports the word from `adcp.types`, imports the path, and requires the two to be
**the same object by identity** — then re-derives the whole set and requires it to equal what
is written here, so a bundle bump that moves an emitted name reddens rather than quietly
leaving this table behind.

**And 2 further nodes dispatch on a key set the same way
and are not in `j0fr`'s 8** —
`core/creative-representation.json#`, `creative/sync-creatives-request.json#/properties/creatives/items`. They are reported here
rather than folded into the count above, because the set named there is that row's
measurement and re-deriving it would be a second derivation of one number.

<!-- END GENERATED -->
---

## §13. `Format`, and the two ways a creative says which format it is

**THIS SECTION IS THE ONE AN ADOPTER WHO TOUCHES CREATIVE FORMATS HAS TO READ, and it is a
statement about AdCP 3.2–3.3 as a data model before it is a statement about this package.**
`adcp.types.canonical_creative` is deleted, and the word `Format` moved with it. Every line
of code below was executed against the committed tree before it was written down; where a
line does not work, this section says so instead of recommending it.

### The settled reading, in four sentences

- `format_id` is the LEGACY way of addressing a format — a structured
  `{agent_url, id}` object and never a bare string. `format_kind` + `params` is the
  canonical one.
- **The conversion is ONE-WAY.** `registries/v1-canonical-mapping.json` is authoritative for
  v1 → v2 projection ONLY; its own normative clause says v2 → v1 "MUST rely on
  `v1_format_ref` on the v2 `ProductFormatDeclaration` — sellers assert the v1 mapping".
  So id → kind is derivable and kind → id is NOT, unless the declaration carries the mapping.
- **`deprecated` on `format_id` is METADATA, NOT ABSENCE.** Seven documents state one of
  these fields as deprecated-and-present, and all seven resolve as declared fields on the
  public class: `Product.format_ids`, `Package.format_ids`, `Placement.format_ids`,
  `ProductFilters.format_ids`, `CreativeFilters.format_ids`, `CreativeManifest.format_id`,
  `CreativeAsset.format_id`.
- **A caller does not pick the addressing form by naming a class.** The payload decides and
  the model dispatches, which is the §12 ruling applied to formats.

### The word `Format`: what it was, what it is, and the one-line edit

Upstream's `Format` was the hand-written canonical declaration — `format_kind` and `params`,
required. **This package has no such class, and `adcp.types.Format` is a different subject**:
it is `core/format.json`'s root, the v1 REGISTERED format, and the bundle marks that document
`deprecated: true` as a whole.

```python
>>> from adcp.types import Format
>>> Format.__adcp_schema__
SchemaRef(document='core/format.json', pointer='#')
>>> sorted(n for n, f in Format.model_fields.items() if f.is_required())
['format_id', 'name']
>>> Format.__subclasses__()
[]
```

So an import of the word keeps resolving and **a construction of a canonical declaration
through it does not**. The destination is `ProductFormatDeclaration`, which is the emitted
annotation of `Product.format_options` and dispatches on `format_kind`:

```python
# BEFORE -- upstream's Format, the canonical declaration
from adcp.types import Format
option = Format.model_validate({
    "format_option_id": "opt_1",
    "format_kind": "image",
    "params": {"sizes": [{"width": 300, "height": 250}]},
    "v1_format_ref": [{"agent_url": "https://reference.adcp.org", "id": "display_300x250"}],
})
# -> ValidationError: 2 validation errors for Format
#      format_id  Field required
#      name       Field required

# AFTER -- the document's authoring declaration, same payload, one name changed
from adcp.types import ProductFormatDeclaration
option = ProductFormatDeclaration.model_validate({
    "format_option_id": "opt_1",
    "format_kind": "image",
    "params": {"sizes": [{"width": 300, "height": 250}]},
    "v1_format_ref": [{"agent_url": "https://reference.adcp.org", "id": "display_300x250"}],
})
# -> ImageFormatDeclaration
```

`ProductFormatDeclaration` is reachable as `from adcp import ProductFormatDeclaration` and as
`from adcp.types import ProductFormatDeclaration`; both were checked.

**And `v1_format_ref` is now a DECLARED FIELD rather than private state.** On upstream's
`Format` the seller's v1 mapping was kept in a private attribute that `model_dump` could not
reach. On the emitted declaration it is a field and it serializes — which is what makes the
kind → id direction answerable at all, because the registry says that direction must come
from the declaration and not from a table:

```python
>>> option.v1_format_ref
[FormatReferenceStructuredObject(agent_url=HttpUrl('https://reference.adcp.org/'), id='display_300x250', ...)]
>>> "v1_format_ref" in option.model_dump(mode="json", exclude_none=True)
True
```

### `FormatId` — the one downstream import that does not resolve, with its fix

`FormatId` IS the v1 reference and the identity is exact, not a resemblance:

```python
>>> from adcp.types import FormatId
>>> FormatId.__qualname__
'FormatReferenceStructuredObject'
>>> from adcp.types._schemas.creative.list_creatives_response import ListedCreativeNamedFormatReference
>>> ListedCreativeNamedFormatReference.model_fields["format_id"].annotation is FormatId
True
```

**But it is not on the top-level namespace**, and an application that reaches for it there
fails at import:

```python
# BEFORE
from adcp import FormatId
# -> ImportError: cannot import name 'FormatId' from 'adcp'

# AFTER
from adcp.types import FormatId
```

`FormatId` is absent from `adcp.__all__` as well, so this is a missing binding and not a
removal; the fix is the import line and nothing in the calling code changes.

### THE RECOMMENDED MIGRATION: hand over the payload, let the model choose

**Do not select a branch class and do not convert between the two forms.** At the nodes where
the bundle states the XOR, this package emits a real PARENT class with real children — not a
type alias — so `isinstance` holds against the parent for either form and the dispatch is the
document's own `required`/`not` clauses rather than anything this SDK invented.

**Five parents carry both addressing forms.** Derived by walking the emitted tree for a class
with one child requiring `format_id` and another requiring `format_kind`, then validating a
payload of each form through the parent:

| parent (`adcp.types.<domain>`) | `format_id` → | `format_kind` → |
|---|---|---|
| `core.CreativeAsset` | `V1CreativeNamedFormatReference` | `V2CreativeCanonicalFormatKind` |
| `core.CreativeManifest` | `NamedFormatManifest` | `CanonicalFormatManifest` |
| `creative.ListCreativesResponseCreativesItem` | `ListedCreativeNamedFormatReference` | `ListedCreativeCanonicalFormatKind` |
| `creative.sync_creatives_request.CreativesItem` | `CreativesItemFormatId` | `CreativesItemFormatKind` |
| `core.CreativeRepresentation` | **refused — see below** | `CreativeRepresentationFormatKind` |

```python
from adcp.types.core import CreativeAsset

REF = {"agent_url": "https://creative.adcontextprotocol.org", "id": "display_300x250"}
ASSETS = {"image": {"asset_type": "image", "asset_id": "i", "url": "https://x.example/a.png"}}
base = {"creative_id": "c1", "name": "n", "assets": ASSETS}

CreativeAsset.model_validate({**base, "format_id": REF})
# -> V1CreativeNamedFormatReference
CreativeAsset.model_validate({**base, "format_kind": "image"})
# -> V2CreativeCanonicalFormatKind
CreativeAsset.model_validate({**base, "format_id": REF, "format_kind": "image"})
# -> ValidationError: 0 of these clauses hold, the document admits exactly one:
#    'format_id' present and 'format_kind' absent; 'format_kind' present and 'format_id' absent
```

`isinstance` holds both ways, which is why naming a child buys nothing:

```python
>>> isinstance(CreativeAsset.model_validate({**base, "format_id": REF}), CreativeAsset)
True
>>> isinstance(CreativeAsset.model_validate({**base, "format_kind": "image"}), CreativeAsset)
True
```

**So the migration for a buy-side or sell-side application is: keep the payload you already
have, hand it to the parent, and read `type(...)` if you need to know which way it was
addressed.** That is the recommendation for anyone implementing AdCP 3.2–3.3 in any language.
This package reproduces the document's clause; it does not add one.

### One branch the document EMPTIES — do not construct it

`core/creative-representation.json` is an `allOf` whose second member unconditionally
`required: ["format_kind"]` and forbids `format_id`, while the manifest it `$ref`s at
`allOf/0` states a `oneOf` whose first branch requires `format_id` and forbids `format_kind`.
Conjoined, the named-format branch of a Creative Representation admits nothing.
`CreativeRepresentationFormatId` is emitted and refuses every payload — faithfully, because
that is the document's own answer reached by the document's own rules. The four cases, run:

```python
from adcp.types.core import CreativeRepresentation

REF = {"agent_url": "https://creative.adcontextprotocol.org", "id": "display_300x250"}
base = {"representation_id": "rep_1",
        "source": {"system": "dam", "source_representation": "master"},
        "assets": {"image": {"asset_type": "image", "asset_id": "i",
                             "url": "https://x.example/a.png"}}}

CreativeRepresentation.model_validate({**base, "format_kind": "image"})
# -> CreativeRepresentationFormatKind
CreativeRepresentation.model_validate({**base, "format_id": REF})
# -> ValidationError: 'format_kind' is a required property
CreativeRepresentation.model_validate({**base, "format_id": REF, "format_kind": "image"})
# -> ValidationError: 0 of these clauses hold, the document admits exactly one: ...
CreativeRepresentation.model_validate(base)
# -> ValidationError: 'format_kind' is a required property
```

**A Creative Representation is addressed by `format_kind` and only by `format_kind`.** Whether
that narrowing is intended is the bundle's question and is asked upstream as
`adcontextprotocol/adcp#8922`; the grade is unmoved by the answer, and
`tests_emit/test_a_branch_the_document_empties.py` is the gate.

### The projection helpers: which ones execute today

`src/adcp/canonical_formats/` is the shield for applications that must speak both forms, and
**it is partly broken against the emitted types right now**. Measured, one call each:

| entry point | state |
|---|---|
| `migrated_format_option_id(ref)` | works |
| `find_declaration_by_kind(kind, options)` | works |
| `upgrade_legacy_format_id(value)` | **raises** — it passes `duration_ms=None` and `pixel_ratio=None`, which `FormatReferenceStructuredObject` declares as non-nullable numbers |
| `project_legacy_format_id(...)`, `project_v1_format_to_declaration(...)` | **raise** — they build the deleted `Format`, so `format_id`/`name` come back required |
| `project_declaration_to_v1(...)`, `find_declaration_by_v1_format_id(...)` | **raise** `AttributeError: 'ImageFormatDeclaration' object has no attribute 'legacy_format_refs'` — that property belonged to the deleted class |

Those are defects of `src/adcp/canonical_formats/`, not of the type layer, and they are not
this section's to fix. **Until they are fixed, read the mapping off the declaration, which is
where the registry says it lives anyway:**

```python
from adcp.types import ProductFormatDeclaration

declaration = ProductFormatDeclaration.model_validate({
    "format_kind": "image",
    "params": {"sizes": [{"width": 300, "height": 250}]},
    "v1_format_ref": [{"agent_url": "https://reference.adcp.org", "id": "display_300x250"}],
})

# kind -> id, the only direction that needs the seller's own assertion
v1_ids = [ref.id for ref in (declaration.v1_format_ref or [])]
# -> ['display_300x250'], and [] for a declaration the seller asserted no mapping on,
#    which is the answer and not a gap to fill: the registry forbids inventing one.
```

```python
from adcp.types import FormatId

# the v1 reference itself, built from a mapping rather than with explicit Nones
FormatId.model_validate({"agent_url": "https://creative.adcontextprotocol.org",
                         "id": "display_300x250"})
# -> FormatReferenceStructuredObject(agent_url=HttpUrl('https://creative.adcontextprotocol.org/'),
#                                    id='display_300x250', ...)
```

### What changed in this repository's own example, and why

`examples/v3_reference_seller/src/platform.py` was the one example that constructed a format
the emitted types no longer admit: it built a canonical declaration and validated it through
`Format`. Five lines moved to `ProductFormatDeclaration` — the import, two
`list[Format]` annotations and two `Format.model_validate(...)` calls — and the comment
claiming the v1 mapping is private state was corrected, because `v1_format_ref` is a declared
field and does serialize. Running the patched `_product_format_options` on its own source
returns `ImageFormatDeclaration` and `HostedVideoFormatDeclaration`, with `v1_format_ref`
intact.

That file still does not IMPORT, for four names that are not formats and are outside this
section's scope: `CreateMediaBuySuccessResponse`, `UpdateMediaBuySuccessResponse`,
`ProvidePerformanceFeedbackSuccessResponse` and `SyncCreativeResult`. The first two are
upstream's words for the create/update success branch and the emitted classes are
`CreateMediaBuySuccess` and `UpdateMediaBuySuccess`; the other two did not resolve before the
canonical layer was deleted either.

No other example needed a change. `examples/hello_seller_creative.py` addresses its manifest
by `format_kind` and that is the live branch — `CreativeManifest` with `format_kind` validates
as `CanonicalFormatManifest`, and with `format_id` as `NamedFormatManifest`.

## §14. The schema states choices with `oneOf`, and you do not pick the branch — pydantic does

**MANY DOCUMENTS STATE A CHOICE.** A response that is either a success, an error or a
submitted envelope. A format addressed either by its v1 `format_id` or by its v2
`format_kind`. A pricing option that is CPM, percent-of-media, flat-fee, per-unit or custom.
An asset that is one of 21 kinds, and then, inside one of those kinds, delivered by URL or
inline. Sometimes the document names the deciding property in a `discriminator`; sometimes
the branches differ only in what they `require`, and a `not` clause forbids the other
branch's key. **Either way the choice is the DOCUMENT'S, and the emitted classes reproduce
it rather than invent it** — so the rule below holds for anyone implementing AdCP 3.2–3.3 in
any language, and it is not a feature of this package.

* **TO PARSE: hand the payload to the UNION class** — the class at the document's own root
  — and the correct branch is constructed for you: `ModelName.model_validate(payload)`.
* **TO BUILD a specific branch: instantiate THAT BRANCH directly.** You need neither the
  union nor a discriminator *decision*: the branch already is the answer. Where the document
  lists the discriminator in `required` you still pass it — its value is the one the branch's
  own name tells you, and the pydantic argument is not a dispatch instruction.
* **`isinstance` against the union holds for every branch**, which is what the union class is
  for. A branch instance IS an instance of the union, so a function annotated with the union
  accepts every branch and `isinstance(x, Branch)` narrows it.

There is no helper to learn and no special case: the same three sentences cover requests,
responses, assets, pricing options, principal results and every other union in the bundle.
One call on `CreateMediaBuyResponse` returns `CreateMediaBuySuccess`, `CreateMediaBuyError`
or `CreateMediaBuyResponseSubmitted` by reading the payload; one call on
`VendorPricingOption` returns `VendorPricingOptionCpm` or one of its four siblings by reading
`model`; one call on `VASTAsset` returns `VASTAssetUrl` or `VASTAssetInline` by reading
`delivery_type`; one call on `ProductFormatDeclaration` returns `ImageFormatDeclaration` or
one of its fifteen siblings by reading `format_kind`.

**This is also the single most common reason an upstream name has no counterpart here.** Of
the 73 upstream-imported names measured one-at-a-time in `verdicts/name-mapping.md`, the
largest group is a name for ONE BRANCH of a document whose root we emit —
`CreateMediaBuySuccessResponse`, `CreateMediaBuySubmittedResponse`,
`UpdateMediaBuySuccessResponse`, `UpdateMediaBuyErrorResponse`, `UrlVastAsset`,
`InlineVastAsset`, `UrlDaastAsset`, `InlineDaastAsset`, the six `AuthorizedAgentsBy*`,
`ListCreativesCanonicalCreative`, `VendorPricingOptionUnion`, `LegacyProductFormatDeclaration`,
`PrincipalReadResult`, `PrincipalSyncResult` — and in every one of those cases the edit worth
making is not a rename. **It is to stop selecting a class and hand the payload over.**

### Worked example 1 — PARSE: one call, 21 branches

`core/assets/asset-union.json` is a 21-arm `oneOf` with
`discriminator: {propertyName: "asset_type"}`, and we emit its root as `AssetVariant` with
one branch class per arm. Upstream's name for this union is `AssetInstance`. You do not
inspect `asset_type` to decide which class to use:

```python
from adcp.types.core import AssetVariant

AssetVariant.model_validate({
    "asset_type": "image", "asset_id": "hero",
    "url": "https://cdn.example.com/hero.png", "width": 300, "height": 250,
})
# -> AssetVariantImage      __adcp_schema__ pointer '#/oneOf/0'

AssetVariant.model_validate(
    {"asset_type": "display_tag", "asset_id": "tag", "snippet": "<div/>", "snippet_type": "html"}
)
# -> AssetVariantDisplayTag  pointer '#/oneOf/4'

AssetVariant.model_validate({"asset_type": "not_registered"})
# -> ValidationError: asset_type  is not valid under any of the 21 branches [type=oneOf]
AssetVariant.model_validate({})
# -> the same refusal: no branch, and no silent fallback
```

The second call is the one to read. **Upstream's `AssetInstance` is 20 arms and refuses
`display_tag`** — their `aliases.py:361-383` omits `DisplayTagAsset`, their
`AssetInstanceType` `Literal` omits the string, and their own `tests/test_public_api.py`
pins the 20 as a set equality — while `core/assets/asset-union.json#/oneOf/4` is
`display-tag-asset.json`, not deprecated, `const: "display_tag"`. That is a wire value their
public union rejects, so the port here is one value WIDER than the name it replaces, and
nothing you were sending stops working.

### Worked example 2 — BUILD: name the branch, state the const, pass no decision

`core/assets/daast-asset.json` is a 2-arm `oneOf` on `delivery_type`, reached from the asset
union at `#/oneOf/12` as a bare `$ref`. Upstream's two names for those arms are
`UrlDaastAsset` and `InlineDaastAsset`. To build the url arm, instantiate the url branch:

```python
from adcp.types.core import DAASTAsset, DAASTAssetUrl

asset = DAASTAssetUrl(
    asset_type="daast", delivery_type="url", url="https://daast.example.com/ad.xml"
)
# __adcp_schema__ = SchemaRef(document='core/assets/daast-asset.json', pointer='#/oneOf/0')
asset.model_dump(exclude_none=True)
# {'asset_type': 'daast', 'delivery_type': 'url', 'url': 'https://daast.example.com/ad.xml'}
isinstance(asset, DAASTAsset)      # True — the branch IS the union

# parsing the other arm is the same one call:
DAASTAsset.model_validate(
    {"asset_type": "daast", "delivery_type": "inline", "content": "<DAAST/>"}
)
# -> DAASTAssetInline   pointer '#/oneOf/1'
```

**Both `const` discriminators are required here, and that is the document, not us.**
`daast-asset.json` states `required: ['asset_type']` at the root and
`required: ['delivery_type', 'url']` at `#/oneOf/0`, each with a `const` and **no
`default`** anywhere. Upstream's generator turned those `const`s into pydantic defaults —
477 such pairs are recorded in `survey/invented-defaults-9.6.1.tsv`, these two among them —
so `UrlDaastAsset(url=...)` constructs there and raises here:

```python
DAASTAssetUrl(url="https://daast.example.com/ad.xml")
# -> ValidationError: 2 validation errors
#      asset_type     Field required
#      delivery_type  Field required
```

The corrected call is the one above, with both discriminators written out. We do not add the
defaults back: a class that supplies a required `const` for you admits a payload the document
refuses, and the whole point of the branch classes is that they do not.

### The upstream defect this rule is written from: `SyncCreativeResult`

**A ROW IS NOT A RESPONSE, AND UPSTREAM BOUND ONE NAME TO BOTH.** Their own docstring,
`src/adcp/types/aliases.py:735-737`:

> This is the item type from `SyncCreativesSuccessResponse.creatives[]`. In TypeScript,
> this would be: `type SyncCreativeResult = SyncCreativesSuccessResponse["creatives"][number]`

Their own binding, `src/adcp/types/aliases.py:514-519`:

```python
try:
    from adcp.types.domains.creative.sync_creatives_response import (
        Creative as SyncCreativeResultInternal,
    )
except ImportError:
    SyncCreativeResultInternal = _g.SyncCreativesResponse  # type: ignore[misc]
```

The `try` branch reaches the ROW; the `except` branch reaches the **whole response
document**. Their own consumer uses the row — `src/adcp/server/_creative_batch.py:40`
validates one failure entry per loop iteration with it, and their reference seller does the
same at `examples/v3_reference_seller/src/platform.py:1782`. On the shipped 9.6.1 wheel the
`try` wins, **so the fallback is latent rather than live, and upstream as shipped is right**;
what is wrong is the fallback itself. It is a defect and not a harmless default, because the
class it names has `extra='allow'`: a row's keys land as EXTRAS instead of being refused as
unknown. Measured on that class,
`SyncCreativesResponse1.model_validate({'creative_id': 'cr_1', 'action': 'created',
'creatives': []})` is **accepted** and dumps
`{'status': 'completed', 'replayed': False, 'creatives': [], 'creative_id': 'cr_1',
'action': 'created'}` — the row's two fields retained beside an invented envelope `status`.
**So a row validating against a response class says nothing about the row**; it says the
response class was loose enough to take it. Silencing a missing subject into a different
subject one level up is the shape to avoid: an unbound name is something a reader can act on,
and a fallback to the enclosing document is not.

**What the correct binding would have been.** The document states the row at a pointer of its
own, `creative/sync-creatives-response.json#/oneOf/0/properties/creatives/items`, and this
compiler emits a class there:

```python
from adcp.types.creative import SyncCreativesSuccessCreativesItem

SyncCreativesSuccessCreativesItem.model_validate(
    {"creative_id": "cr_1", "action": "created", "status": "approved"}
)
# -> the row class; __adcp_schema__ = SchemaRef(
#      document='creative/sync-creatives-response.json',
#      pointer='#/oneOf/0/properties/creatives/items')
```

And the response is reached through its own root, which dispatches over the `oneOf` exactly
as example 1 does. The two are different subjects at different pointers, and the test that
tells them apart is the one above: hand the ROW to the RESPONSE class and ours refuses it —

```python
from adcp.types.creative import SyncCreativesResponse

SyncCreativesResponse.model_validate(
    {"creative_id": "cr_1", "action": "created", "status": "approved"}
)
# -> ValidationError: status  is not valid under any of the 3 branches [type=oneOf]
```

`status` is the envelope's `TaskStatus` there, not the row's creative status, so `'approved'`
is not a member and `creatives` is missing. **A binding that cannot fail that way is not a
binding to the row.**
---

## Re-deriving this document, and the gate that keeps it true

Two interpreters, because the two trees cannot be imported into one — the table at the top
of this document is why.

```bash
uv venv $TMPDIR/up && uv pip install --python $TMPDIR/up/bin/python adcp==9.6.1
PYTHONPATH=.:src ./.venv/bin/python survey/migration_notes.py --dump-ours $TMPDIR/ours-identities.json
$TMPDIR/up/bin/python survey/migration_notes.py --corpus /srv/ws/wt-v92 --ours $TMPDIR/ours-identities.json --guide docs/migration-from-upstream.md
```

`--guide` makes the run a **gate**: every name in the six owed buckets must appear inside a
backticked span of this file, or the run exits 1 and names the ones missing. That is what
keeps this document from falling quietly behind an upstream release — a new name in
upstream's examples that nothing here answers is a red run, not a careful reread.

**`--corpus` IS REQUIRED AND HAS NO DEFAULT, AND AN EMPTY CORPUS IS AN ERROR RATHER THAN A
PASS.** This is the defect the gate itself had, and it is recorded because it is the exact
failure `final-state.md` forbids: *a check that passes when nothing happens decides
nothing.* Pointed at `/srv/ws/adcp-upstream` — a sparse, blobless clone whose
`sparse-checkout` is `static/schemas` plus `scripts`, with no `examples/` and no docs tree —
an earlier form of this script reported **"names every one of the 0 names it owes an entry
for"** and exited 0, **and went on reporting it with an owed name deleted from this
document.** The gate could not fail for any content of the guide, in the one environment a
reader was most likely to run it in.

So the three sets the run ranges over go through `tests/nodeset.claimed`, the idiom this
repository already has for refusing an empty one, and each names the corpus path it looked
in and the globs it looked for:

- the **example and skill sources** (`examples/**/*.py`, `skills/**/*.py`),
- the **documentation fences** (`README.md`, `llms.txt`, `MIGRATION*.md`, `docs/**/*.md`,
  `skills/**/*.md`) — claimed *separately*, because a checkout can carry one half and not
  the other and a claim on the total would be satisfied by the README alone,
- and the **owed set** itself, which is the one that bit.

A refusal reads `REFUSED: example and skill sources under <path> (examples/**/*.py,
skills/**/*.py): empty set of nodes -- every assertion over it holds vacuously`, and exits
1. **Six red directions are demonstrated rather than argued**: an owed name removed from
this document — tried three times, one name from the machinery set, one from §4 and one from
§6, each reported by name with exit 1; the sparse clone; a tree with docs and no examples; a
tree with examples and no docs; an empty directory; and `--corpus` omitted, which `argparse`
refuses with exit 2.

The run writes its partition to `--out`, which **defaults under `TMPDIR` and never the
working directory** — an earlier form wrote `migration-partition.json` into the worktree
root whenever it was invoked from there. That file carries, per name: where consumer code
spells it, its defining module on upstream's wheel, its bucket, its upstream identity, the
bundle document behind it where there is one, and the nearest identities of ours with the
agreement number — plus the corpus path and its file and fence counts, so a figure can be
checked against the corpus it came from. Every figure in this document is a field of that
file.

## `Format` and `LegacyFormat` are two different subjects

**This is the one place a word of ours changes meaning, and it changes by BREAKING rather
than by redirecting.** If your code imported `Format` from this SDK before this change, it
got the v1 named-format definition. It now gets the v2 canonical declaration, and the v1
subject answers to `LegacyFormat`.

| name | subject | addressed by |
|---|---|---|
| `adcp.types.core.Format` | the canonical format declaration — **this is the new way** | `format_kind` + `params` |
| `adcp.types.core.LegacyFormat` | the v1 named-format definition | `format_id`, a structured `{agent_url, id}` |

### Why the word moved

The documents give one word to two subjects. `core/format.json` is *titled* "Format" and
its own description says:

> **DEPRECATED in 3.2.** **Legacy named-format definition** retained for older 3.x peers
> and `list_creative_formats` compatibility projections. New products and creative agents
> author ProductFormatDeclaration canonical contracts instead.

So the deprecated definition held the word the canonical declaration needs, and the
document names itself in the same breath. `LegacyFormat` is the document's own phrase for
its own subject, recorded as an entry in `codegen/overrides.py` that quotes that sentence
and **fails the build if upstream ever stops saying it**.

### Why it had to break

A public word that changes meaning while staying importable is the worst outcome
available: code written against the old `Format` would keep importing, keep type-checking,
and quietly mean something else. So after this change the v1 subject is reachable under no
other word. Code that meant v1 raises `ImportError` or `AttributeError`, which is the
point — you find out at the import and not in production.

### Migrating

* **You meant the v1 named-format definition** — `format_id`, a reference to a format some
  agent publishes. Import `LegacyFormat`. It is unchanged in what it admits, and it is
  fully supported: measured over the bundle, `format_ids` carries `x-removed-in: 4.0.0` at
  13 sites but `format_id` names a removal version at **none**. "Legacy" is the document's
  word for it, not a shutdown date.
* **You meant a format declaration you author** — `format_kind` plus `params`. That is
  `Format` now, and it was already reachable as `ProductFormatDeclaration`, which still
  works and is the name the document states.
* **You meant "either of the two"** — there is no such type and deliberately so. No
  document states a union over the two definitions, no field accepts either-definition,
  and the only code that handles both is the conversion, which needs the distinction a
  parent type would erase.

### The conversion is ONE-WAY

`registries/v1-canonical-mapping.json` is normative and says so: the registry is
authoritative for **v1 → v2 projection only**, and v2 → v1 must rely on `v1_format_ref` on
the v2 declaration, which the *seller* asserts.

* **id → kind is derivable.** `adcp.canonical_formats.v1_to_v2` does it from the
  AAO-published registry.
* **kind → id is NOT derivable** from the kind alone. `adcp.canonical_formats.v2_to_v1`
  answers only where the declaration itself carries `v1_format_ref`; without it there is
  no answer, and manufacturing one would be inventing a format identity.

So never normalise a `format_kind` back to a `format_id`. If you need a v1 id, read
`v1_format_ref` and handle its absence.

### Two re-exports keep the v1 type under its new name, and that is faithful

`creative/list_creative_formats_response` and `media_buy/list_creative_formats_response`
both `$ref` `core/format.json` and mention `format_kind` zero times, so both re-export
`LegacyFormat`. That is what those documents say, per `core/format.json`'s own
"`list_creative_formats` compatibility projections" clause. The gap it leaves — a
`list_creative_formats` response that cannot carry a canonical declaration — is upstream's
and is asked at [adcontextprotocol/adcp#8962](https://github.com/adcontextprotocol/adcp/issues/8962).
It is not papered over here.

---

## §15. Enums you can read: named members, the document's own words, and the wire string

**You are migrating from frozensets of strings to documented enumerations.** Upstream
states a lifecycle vocabulary as a bare `frozenset` of literals. This package compiles the
same vocabulary from the document that defines it, so each value arrives as a named member
carrying the document's own explanation.

The porting guide above catalogues names. It does not say that the experience changes, and
that is the gap this section closes.

### Before: a frozenset, derived by subtraction

Upstream defines the media-buy lifecycle vocabulary at
`src/adcp/types/media_buy_status_helpers.py`:

```python
MEDIA_BUY_LEGACY_STATUS_VALUES = frozenset(
    {
        "active",
        "canceled",
        "paused",
        "pending_creatives",
        "pending_start",
        "rejected",
    }
)
```

Six strings. Read what you get, and what you do not:

* **No names.** You type `"pending_creatives"` and a typo is a runtime miss, not an
  `AttributeError`.
* **No documentation.** Nothing tells you that `pending_creatives` means the seller has
  already accepted the buy and only the buyer's creative submission is missing.
* **No link to a document.** The constant cites no schema, so you cannot check it against
  the protocol or tell when the protocol moves.
* **A membership set, not a type.** A function taking one of these six takes `str`.
* **A derivation only a comment explains.** The set is the enumeration *minus* `completed`,
  because `completed` is also the 3.1 task-envelope success status. The subtraction is
  invisible in the value; the module docstring is the only record of it.

### After: a `StrEnum` compiled from the document

This package compiles `enums/media-buy-status.json` to
`adcp.types.MediaBuyStatus`:

```python
__adcp_schema__ = SchemaRef(document='enums/media-buy-status.json', pointer='#')

class MediaBuyStatus(StrEnum):
    """
    Status of a media buy.
    """
    PENDING_CREATIVES = 'pending_creatives'
    """**Buyer-side action required.** The media buy is approved by the seller and has no
    creatives assigned — the buyer must attach creatives via `sync_creatives` before the buy
    can serve. … Naming convention: `pending_X` names the lifecycle phase that is next
    required (here, `creatives`), not a state of waiting on seller/operator approval —
    consistent with `pending_start` (waiting for the flight date to begin)."""

    pending_creatives = MemberAlias('PENDING_CREATIVES')
```

### What you gain, point by point

**Named members.** You write `MediaBuyStatus.PENDING_CREATIVES`. A misspelling raises
`AttributeError` where you typed it, rather than failing a comparison somewhere later.

**Per-member documentation, in the document's words.** The docstring on each member is the
schema's own `description`, compiled rather than paraphrased. Your editor shows it on
hover, and `help(MediaBuyStatus.PENDING_CREATIVES)` prints it. Nobody has to find the
protocol to learn what a value means.

**The member *is* the wire string.** `MediaBuyStatus` subclasses `StrEnum`, so a member
compares equal to its literal and serializes as itself:

```python
MediaBuyStatus.ACTIVE == "active"          # True
json.dumps({"status": MediaBuyStatus.ACTIVE})  # '{"status": "active"}'
```

You pass members where you used to pass strings, and existing string comparisons keep
working. Adopt the enum incrementally; nothing requires a sweep.

**Both spellings bind.** The member alias `MediaBuyStatus.pending_creatives` resolves to
`PENDING_CREATIVES`, so code that spells the value the way the wire spells it still
resolves. [§8 Member spellings](#8-member-spellings--the-attribute-a-caller-types-not-the-class)
states the rule and its limits.

**Traceability to the document.** Each module carries `__adcp_schema__`, a `SchemaRef`
naming the document and the pointer it came from. When you need to know what defines a
value, read the reference and go to the document. When the bundle moves, the enum moves
with it, because the enum is compiled and not transcribed.

**A type, not a membership set.** Annotate a parameter `MediaBuyStatus` and a type checker
grades the call sites. The frozenset could only ever give you `str`.

### The scale of it

Measured over this package:

| | count |
|---|---|
| `enums/*.json` documents in the pinned bundle | 206 |
| `StrEnum` classes compiled from them, one module each | 206 |
| `StrEnum` classes across the whole type surface, including enumerations declared inline on other documents' nodes | 750 |

Every one of the 206 carries `__adcp_schema__`, a `MemberAlias` per member, and a
`strict_validate` bound to its own node. Each also carries member docstrings wherever the
document supplies descriptions.

### Which of your constants becomes which emitted type

Eight names on the compat surface are hand-written rather than compiled.
[The eight hand-written names](plan/the-eight-hand-written-names.md) measures each one
against the emission. Three stop being hand-written and become a type you import. Five keep
their link, and the reason is the same in every case: no document states the thing the name
denotes, so there is nothing to compile.

| your name | what it is | what to import | why |
|---|---|---|---|
| `MEDIA_BUY_LEGACY_STATUS_VALUES` | `frozenset` of six strings | **`MediaBuyStatus`** | the enum states all six, and `enums/media-buy-status.json` defines them |
| `AccountResponse` | class subclassing the emitted `Account`, adding nothing | **`Account`** | zero fields and zero methods beyond its base, so it is a second name for one subject |
| `BusinessEntityResponse` | class subclassing the emitted `BusinessEntity`, adding nothing | **`BusinessEntity`** | the same measurement, zero fields and zero methods |
| `BrandSource` | `Enum` | keep the link: `adcp.types.registry.BrandSource` | vendored from `schemas/registry-openapi.yaml`, not a bundle document, so no emission claims it |
| `SchemaVariant` | metaclass (`_SchemaVariantMeta`) | keep the link | a metaclass is not a schema subject |
| `to_account_response` | function `(Account) -> AccountResponse` | keep the link | a conversion, and no emission provides a function |
| `project_geo_postal_areas` | function `(GeoPostalAreas, version) -> dict` | keep the link | a version-aware projection, same reason |
| `unwrap_enum_value` | function `(Any) -> Any` | keep the link | a helper, same reason |

Read the five "keep the link" rows as settled rather than pending. A function and a
metaclass are machinery, and [§1](#1-machinery-360-names-and-upstreams-wheel-still-has-every-one)
already decides that machinery stays with upstream's wheel. `BrandSource` is the one row
worth a second look. It comes from an OpenAPI spec rather than the JSON Schema bundle, and
its module offers 155 such names. Each is reachable as `adcp.types.registry.<word>`.

For `AccountResponse` and `BusinessEntityResponse`, import the base and delete the
subclass. Both already dispatch branches through the emitted base, so behaviour does not
change.

### The frozenset is one member short of the enum, and that is the whole of it

`MEDIA_BUY_LEGACY_STATUS_VALUES` is `MediaBuyStatus` minus exactly one member. Measured:

```
MediaBuyStatus        pending_creatives, pending_start, active, paused,
                      completed, rejected, canceled
the frozenset         active, canceled, paused, pending_creatives,
                      pending_start, rejected

enum minus frozenset  {'completed'}
frozenset minus enum  set()
```

So the subtraction is the entire content of the frozenset beyond the enum. Upstream drops
`completed` because it is also the 3.1 task-envelope success status, and a single vocabulary
of strings cannot hold both meanings at once.

**You are not losing information by migrating. You are getting a distinction upstream had to
paper over.** This package compiles `MediaBuyStatus` from `enums/media-buy-status.json` and
`TaskStatus` from `enums/task-status.json`. Both carry a `completed` member, and they are
separate types from separate documents. Hand a developer `MediaBuyStatus` and they cannot
confuse a lifecycle value with a task status, because the two are not the same type. The
version boundary the frozenset encodes as an absence, the emission models as structure.

What migrating costs is one spelling, not one fact. A membership test needs no replacement:
`value in MediaBuyStatus` answers for all six. What disappears is the one-word name for
*"the lifecycle values that are not `completed`"*. A caller that means that set states the
exclusion where a reader can see it.

### If you depend on the subtracted set, build it from the enum

No enum states the subtraction, because no document states it: the exclusion belongs to the
3.1 task-envelope overlap and not to the vocabulary. So state it yourself, in one line, with
its reason attached:

```python
# `completed` is also the 3.1 task-envelope success status, so it is ambiguous
# as a lifecycle value. See adcp.types.media_buy_status_helpers.
LIFECYCLE_ONLY = frozenset(MediaBuyStatus) - {MediaBuyStatus.COMPLETED}
```

That keeps the names, the docstrings, and the document reference, and it puts the
subtraction where a reader can see it.

## §16. Seventeen words a union arm's split removed, and what each one became

**These seventeen raise, and that is the design.** Each was a `$ref` arm onto a union root
emitted as a single class with no branches of its own — which admitted a payload its own target
refuses. §4's distribution clause now emits one class per branch of the target, so fifteen of the
seventeen became **several** classes and two were renamed.

**THE OLD WORD DOES NOT IMPORT, AND MUST NOT.** `CLAUDE.md`: *"THE RENAME MUST BREAK, NOT
REDIRECT. … A public word that changes meaning while staying importable is the worst available
outcome."* A one-to-many split has no single target to alias to — `AssetVariantVast` became
`AssetVariantVastUrl` **and** `AssetVariantVastInline`, and picking one silently would hand you a
class you did not name. So each of the seventeen is absent from `__all__` **and** raises:

```python
>>> adcp.types.AssetVariantVast
AttributeError
```

**Read the row, pick the branch your payload actually is.** Or hand the payload to the union base
and let pydantic select — `AssetVariant.model_validate(payload)` returns the right product and
`isinstance` holds against the base, the target's root and the product.

> **The adapter table maps all seventeen; that is a different statement.**
> `survey/adapter-surface-9.6.1.tsv` carries a row for each, naming every target, so the mapping
> is recorded and auditable. It is **not** a claim that the old spelling resolves — it does not.
> The table answers *"what did this word mean and what holds that meaning now"*; the surface
> answers *"does this word import"*, and the answer to the second is no, deliberately.

### The fifteen one-to-many

| the word that raises | its node | becomes — and which is which |
|---|---|---|
| `AssetVariantVast` | `core/assets/asset-union.json#/oneOf/3` | `AssetVariantVastUrl` (`delivery_type: "url"`) · `AssetVariantVastInline` (`"inline"`) |
| `AssetVariantDaast` | `…asset-union.json#/oneOf/12` | `AssetVariantDaastUrl` · `AssetVariantDaastInline`, same `delivery_type` split |
| `AssetVariantDisplayTag` | `…asset-union.json#/oneOf/4` | `DisplayTagTagUrl` (`"tag_url"`) · `DisplayTagInlineMarkup` (`"inline_markup"`) · `DisplayTagPairedRedirect` (`"paired_redirect"`) |
| `ItemVast` | `core/offering-asset-group.json#/properties/items/items` | `ItemVastUrl` · `ItemVastInline` |
| `ItemDaast` | same document | `ItemDaastUrl` · `ItemDaastInline` |
| `AdCPAsyncResponseDataCreateMediaBuyResponse` | `core/async-response-data.json#/anyOf/18` | `CreateMediaBuyResponseSuccess` · `CreateMediaBuyResponseError` · `CreateMediaBuyResponseStatusTaskId` (the submitted arm) |
| `AdCPAsyncResponseDataUpdateMediaBuyResponse` | `…#/anyOf/22` | `UpdateMediaBuyResponseSuccess` · `UpdateMediaBuyResponseError` · `UpdateMediaBuyResponseStatusTaskId` |
| `AdCPAsyncResponseDataSyncCreativesResponse` | `…#/anyOf/34` | `SyncCreativesResponseSuccess` · `SyncCreativesResponseError` · `SyncCreativesResponseStatusTaskId` |
| `AdCPAsyncResponseDataSyncCatalogsResponse` | `…#/anyOf/38` | `SyncCatalogsResponseCompleted` · `SyncCatalogsResponseError` · `SyncCatalogsResponseStatusTaskId` |
| `AdCPAsyncResponseDataGetCreativeFeaturesResponse` | `…#/anyOf/32` | `GetCreativeFeaturesResponseCompleted` · `GetCreativeFeaturesResponseError` · `GetCreativeFeaturesResponseStatusTaskId` |
| `AdCPAsyncResponseDataBuildCreativeResponse` | `…#/anyOf/27` | `BuildCreativeResponseSuccess` · `MultiSuccess` · `VariantSuccess` · `Estimate` · `BuildCreativeResponseError` · `BuildCreativeResponseStatusTaskId` — six, because `media-buy/build-creative-response.json` states six branches |
| `AdCPAsyncResponseDataPreviewCreativeResponse` | `…#/anyOf/28` | `Single` · `Batch` · `Variant` · `SubmittedSubmitted` |
| `AdCPAsyncResponseDataRequestProposalsResponse` | `…#/anyOf/5` | `RequestProposalsResponseProposedCompleted` · `RequestProposalsResponseProductsAvailableCompleted` · `RequestProposalsResponseRejectedCompleted` · `RequestProposalsResponseCompactTaskSubmitted` |
| `AdCPAsyncResponseDataRefineProposalsResponse` | `…#/anyOf/7` | `RefineProposalsResponseCompleted` · `RefineProposalsResponseCompactTaskSubmitted` |
| `AdCPAsyncResponseDataDeclineProposalsResponse` | `…#/anyOf/9` | `DeclineProposalsResponseResults` · `DeclineProposalsResponseCompactTaskSubmitted` |

Four of those product names are short — `MultiSuccess`, `VariantSuccess`, `Estimate`, `Single`,
`Batch`, `Variant`, and `SubmittedSubmitted` is a doubled word. That is the speller's depth-1 rule
(the same one that gives the accepted `Brief` and `Card`) and an occupied-candidate fall; they are
recorded as imperfect rather than defended, and none is a wrong subject.

### The two one-to-one

| the word that raises | becomes | why it moved |
|---|---|---|
| `AdCPAsyncResponseDataCompactTaskSubmitted` | **`AdCPAsyncResponseDataSubmitted`** | same bases, same module, same node — §4's collision speller shortened it once the arms that claimed the longer word distributed away. Not a subject change |
| `PackageFormatSnapshotDisplayTag` | **`DisplayTag`** | same bases, same node; shortened once `AssetVariantDisplayTag` stopped claiming the word |

### If you were importing one of the seventeen

```python
# before — one class, and it admitted payloads the document refuses
from adcp.types import AssetVariantVast
asset = AssetVariantVast(asset_type="vast", delivery_type="url", url=...)

# after — name the branch you mean
from adcp.types.core import AssetVariantVastUrl
asset = AssetVariantVastUrl(asset_type="vast", delivery_type="url", url=...)

# or let the document choose, which is what §14 of this document recommends
from adcp.types.core import AssetVariant
asset = AssetVariant.model_validate(payload)      # -> AssetVariantVastUrl
assert isinstance(asset, AssetVariant)            # the union base
```

### The transitions, measured

`tests/fixtures/public_api_snapshot.json`, regenerated with
`scripts/regenerate_public_api_snapshot.py`:

| | |
|---|---|
| `(module, name)` pairs | 8,886 → **8,942** (+56) |
| words that LEFT | 34 pairs over **17 distinct words — exactly the seventeen above** |
| words that ARRIVED | 90 pairs over **46 distinct words** |
| emitted classes | 2,714 → 2,741 (17 lost, **44** gained) |

**46 arrivals over 44 new classes, and the two extra are not new subjects.** `DisplayTag` and
`Estimate` already existed as classes elsewhere — `formats/canonical/coordinated_placements.py` and
`media_buy/build_creative_response.py` — and newly reach the flat surface because a product took
the same leaf word in another module. Artifact: `test-results/cause-a/snapshot-transitions.txt`.

## §17. The last thirteen published words, each one answered

**These thirteen are the whole of what upstream's 1,197 published names still owed a
sentence.** `tests_emit/test_every_upstream_name_resolves_or_is_noted.py` derives that
population from upstream's own hand-written `__all__` at the pinned rev and will not accept a
mention: a name counts as answered only where this document gives a REASON. The count was 146
when that gate landed; aliases and the sections above took it to thirteen, and this section
takes it to zero.

**EVERY ROW IS ONE OF `CLAUDE.md`'s FOUR ANSWERS, and "it does not map" is not among them.**
Eleven are **MAP IT** — the subject is emitted and a word moved — and two are **CLOSED**, with
the document that dropped the subject named. None of the thirteen is an emitter defect: each
subject was found, at its own node, and the reason the old spelling raises is in the row.

**THREE OF THE ELEVEN HAVE NO WORD OF OUR OWN, AND THAT IS NOT AN OMISSION.** Upstream's
generator minted a class per POSITION, including for a position whose document states a
constrained *scalar* or a bare union — `class GeoRegion(ScalarStr)`,
`FormatAssetUnion = Annotated[...]`. This tree lowers such a node to the ANNOTATION on the
field that holds it, because `rebuild-plan.md` §4 forbids minting a public name for a node
that declares no object, and `CLAUDE.md`'s own rule is that the SDK exists so a developer can
construct, read and dump a payload. So the subject is reached through the field, the row names
the field, and no second spelling is invented to stand in for a `str`.

| the word upstream published | the answer | what holds the subject today, and the document that says so |
|---|---|---|
| `DurationUnit` | map it | the enum at `core/duration.json#/properties/unit`, published as `adcp.types.FrequencyCapDurationUnit`. Upstream reached it through `adcp.types.domains.enums.duration_unit`; this bundle states the values on the duration document itself |
| `FormatAssetUnion` | map it | `core/format.json#/properties/assets/items`, published as `adcp.types.LegacyFormatAssetsItem`. Upstream's word was an `Annotated` union spelling over the arms, not a class; the arms are reachable and the payload picks one, per §14 |
| `GroupFormatAssetUnion` | map it | `core/format.json#/properties/assets/items/oneOf/1/properties/assets/items`, published as `adcp.types.RepeatableGroupAssetAssetsItem` — the assets of one repetition of a group, which is the node upstream's word was derived from |
| `GeoRegion` | map it, no word | `core/targeting.json#/properties/geo_regions/items` states `{"type": "string", "pattern": "^[A-Z]{2}-[A-Z0-9]{1,3}$"}` and nothing else, so this tree carries the pattern on the field: `adcp.types.TargetingOverlay.geo_regions` is a `list[str]` constrained to it. Pass ISO 3166-2 strings; upstream's `ScalarStr` subclass bought nothing a `str` does not |
| `IdentityMatchTmpxMacro` | closed | upstream's own docstring calls it *"Deprecated 3.1.8 TMPX macro/value compatibility model"*, and the pinned bundle states no `tmpx_macro` node in any of its 1,054 documents. `trusted-match/identity-match-response.json` carries `tmpx_providers`, keyed by the emitting `provider_id`, each entry an ordered list of `{slot_id, value}` chunks; the ad-server MACRO NAME is the publisher's and is resolved from `(provider_id, slot_id)` by `trusted-match/publisher-tmpx-config.json`. There is no macro name on the wire to carry |
| `MediaBuyDelivery` | map it | `media-buy/get-media-buy-delivery-response.json#/properties/media_buy_deliveries/items`, published as `adcp.types.GetMediaBuyDeliveryResponseMediaBuyDeliveriesItem` and at the domain path `adcp.types.domains.media_buy.get_media_buy_delivery_response.MediaBuyDeliveriesItem`. The flat word is lengthened because `media_buy_delivery_webhook_result.json` declares the same leaf |
| `ProviderRegistrationTmpxMacro` | closed | upstream's own docstring calls it *"Deprecated 3.1.8 registered macro-name compatibility model"*. `trusted-match/provider-registration.json` registers `tmpx_slots` — provider-local `slot_id` values — and states no macro name, deliberately: its own text says publishers map `(provider_id, slot_id)` to a local destination *"so the destination namespace stays publisher-owned and the router never accepts a destination name from an untrusted provider"* |
| `PublisherDomain` | map it | `core/domain-name.json#`, published as `adcp.types.DomainName`. `patches/8525` extracted the domain-name constraint into its own document, so the five positions at which upstream minted a separate `PublisherDomain` — `core/canonical-product.json`, `core/product.json`, `core/publisher-property-selector.json` and twice under `protocol/get-adcp-capabilities-response.json` — are one subject here with one spelling |
| `RefinementApplied` | map it | `media-buy/get-products-response.json#/properties/refinement_applied/items`, published as `adcp.types.GetProductsResponseRefinementAppliedItem`. Upstream's word was the `Annotated` list alias; the ITEM is the subject, and every branch of the response carries the same list |
| `RequestSigningRequiredForItem` | map it, no word | `protocol/get-adcp-capabilities-response.json#/properties/request_signing/properties/required_for/items` states `{"type": "string", "pattern": "^[a-z][a-z0-9_]*$"}`, so the constraint rides on the field: `adcp.types.RequestSigning.required_for` is a list of task names matching it. Pass the task names as strings |
| `SignalCoverageRange` | map it | `core/signal-listing.json#/properties/range`, published as `adcp.types.SignalListingRange` and at `adcp.types.domains.core.signal_listing.ObjMinMax`. The node `signals/get-signals-response.json#/properties/signals/items/properties/range` is a reference to it, so the subject belongs to the listing document and is spelled from there |
| `SyncAccountsSetup` | map it | `core/account.json#/properties/setup`, published as `adcp.types.Setup` (and `adcp.types.CoreSetup`). `account/sync-accounts-response.json` reaches it through a `$ref`, and §1's rule is that a named node which is a bare reference binds the symbol the referenced document declares rather than minting a second one |
| `ViewThreshold` | map it, one to many | `pricing-options/cpv-option.json#/properties/parameters/properties/view_threshold` is a two-arm `oneOf` and upstream collapsed it to one `ScalarFloat`. The percentage arm is a `float` in `[0, 1]` carried on `adcp.types.CPVPricingOptionParameters.view_threshold`; the time arm is `adcp.types.DurationSeconds`. Hand the value over and the model picks the arm, as §14 says |

### Re-deriving this section

The population is upstream's `__all__` at the rev `survey/upstream-machinery-9.6.1.tsv`
records, and the gate reads it out of git rather than out of a list:

```bash
eval "$(scripts/worktree_env.sh --export)"
python -m pytest tests_emit/test_every_upstream_name_resolves_or_is_noted.py
```

A name that joins the unserved set reddens there and owes one of the four answers — a row
here, a row in one of §1 to §6, or an alias. The adapter table
`survey/adapter-surface-9.6.1.tsv` carries the join's own verdict for each of the thirteen
and is where to start: ten read `DOCUMENT-NO-WORD-NO-IDENTITY`, which means a document states
the subject and no key of the join reached our class for it — a reading owed, never a name
without a subject.
