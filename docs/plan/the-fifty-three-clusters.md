# The 1:N cluster mapping

This document records the 1:N mapping from upstream's generated class names to our emitted
subjects. The aliasing layer consumes it. Ten parallel mapping agents produced the rows, one
row per cluster, where a cluster is the set of upstream names that share a stem. Read a
cluster as one decision and as many addresses as it holds names: `AuthorizedAgents` is one
decision and 43 addresses.

Each row carries a bucket:

* **`MAP_ONE_TO_MANY`** — several upstream names, one of our subjects, or a determinate
  per-name split inside one family.
* **`MAP_IT`** — one upstream name, one of our subjects.
* **`EMITTER_DEFECT`** — the document states a subject we fail to emit. These rows need
  emission work.
* **`CLOSED_NO_SUBJECT`** — no document in the pinned bundle states the subject, so there is
  nothing to map onto and nothing to emit.

An empty target column means the cluster is not one subject. The row names a target per
upstream name instead, and you split the row before you write a binding.

## Bucket counts

The agents returned 88 clusters. Only 32 cluster bodies reached this write-up; the remaining
56 were truncated in transit by a `JSON.stringify(rows).slice(0, 60000)` in the synthesiser.

**THAT IS NO LONGER A LIMITATION, AND THE TWO RIGHTMOST COLUMNS ARE NO LONGER THE FLOOR.**
All 88 decisions are in the repository, verbatim, at
`survey/cluster-decisions-wf_3758eba6-cb1.jsonl` (151,069 bytes, md5
`387850074c778ed9d0c02ace00ef8313`, committed at `310492cb8` because it was the only
surviving copy and it lived under a session-scoped directory). **Read that file, not this
table, for any count.** `survey/apply_cluster_decisions.py` parses it, applies it by bucket
and writes `survey/cluster-decisions-applied.json`; measured over all 88 rather than the 32:

| Bucket | Clusters | Upstream names | What the apply did |
|---|---|---|---|
| `MAP_ONE_TO_MANY` | 47 | — | 75 rows applied over both MAP buckets, 334 names bound |
| `MAP_IT` | 34 | — | 6 rows carry an EMPTY target and name a target PER NAME, so they are reported for splitting rather than given a plurality |
| `EMITTER_DEFECT` | 4 | 48 | all four **SUBJECT-GONE-COUNT-STALE**: the parent exists now, so 3 became MAP IT and 1 needs splitting. No emission work |
| `CLOSED_NO_SUBJECT` | 3 | 8 | `Issuer` **DOES NOT REPRODUCE** and re-opens; the other two REPRODUCE |

The table below is kept as the write-up of the 32 bodies that arrived, which carry the
evidence prose in full. It is not the population.

| Bucket | Clusters returned | Cluster bodies received | Upstream names in received bodies |
|---|---|---|---|
| `MAP_ONE_TO_MANY` | 47 | 27 | 196 |
| `MAP_IT` | 34 | 1 | 1 |
| `EMITTER_DEFECT` | 4 | 2 | 45 |
| `CLOSED_NO_SUBJECT` | 3 | 2 | 7 |
| **Total** | **88** | **32** | **249** |

Two figures deserve a reader's attention. First, 45 of the 249 received names sit in the two
emitter-defect clusters, and 43 of those 45 belong to a single missing union parent. Second,
the filename says 53 and the buckets sum to 88, so the filename reflects an earlier count.
The table above is the measurement.

## Map one to many

| Stem | Upstream names | Our target | Evidence that decided it |
|---|---|---|---|
| `CanonicalParameters` | `CanonicalParameters`, `CanonicalParameters1`–`CanonicalParameters33` (34) | `adcp.types._schemas.core.product_format_declaration.ProductFormatDeclaration` | The node is `core/format.json#/properties/canonical_parameters`, an `allOf` of two members. Member 0 carries a 16-branch `oneOf`, member 1 carries a `not` over the tracker-execution prohibition. Upstream's `CanonicalParameters1`–`16` pin `format_kind` in the document's branch order, which equals the order our 16 children pin at `core/product-format-declaration.json#/oneOf/0`–`#/oneOf/15`. `CanonicalParameters17` is the empty `not` wrapper; `18`–`33` are its mechanical intersections. We hold that prohibition as `AfterValidator(ForbiddenGroups(...))` on the field at `_schemas/core/format.py:636`, verified. `ProductFormatDeclaration` declares `_BRANCH_DISCRIMINATOR = "format_kind"` at `product_format_declaration.py:72` and has exactly 16 subclasses, counted. |
| `InputFormat` | `InputFormat`, `InputFormat1`–`InputFormat33` (34) | `adcp.types._schemas.core.product_format_declaration.ProductFormatDeclaration` | Same subject reached through `core/transformer.json#/properties/input_formats/items`. Upstream's `InputFormat1`–`16` share one 15-field declaration set and differ only in the type of `params`, in the document's branch order. `InputFormat17` is the empty prohibition wrapper and `18`–`33` are its intersections. We lower the prohibition to an annotation: `_schemas/core/transformer.py:104` reads `list[Annotated[ProductFormatDeclaration, AfterValidator(ForbiddenGroups((('tracker_execution_contract',), ('tracker_execution_contract_digest',))))]]`, verified byte for byte. |
| `Subject` | `Subject2`–`Subject4`, `Subject8`, `Subject10`–`Subject13`, `Subject15`, `Subject16`, `Subject19`–`Subject23`, `Subject25`, `Subject26`, `Subject31`–`Subject33`, `Subject35`, `Subject36` (22) | `adcp.types._schemas.core.attestation_subject.AttestationSubject` | All 22 are per-reference-site copies of `core/attestation-subject.json#`, reached through `core/attestation-reference.json#/properties/subject`. We emit the parent plus three children at `#`, `#/oneOf/0`, `#/oneOf/1`, and `#/oneOf/2`; `attestation_subject.py:78` sets `_branch_models = (AttestationBrandSubject, AttestationAgentSubject, AttestationResourceSubject)`, verified. Field sets place 14 names: `Subject2` and `Subject3` are the parents; `Subject11`, `15`, `21`, `31` are the brand branch; `Subject12`, `22`, `26`, `32` the agent branch; `Subject13`, `23`, `33` the resource branch; `Subject19` is the site-narrowed resource subject at `core/rights-constraint.json#/properties/attestation_refs/items/allOf/1/properties/subject`, which we emit as `core.rights_constraint.ObjTypeResourceType`. The other 8 names are cross-product artefacts and are listed under "What could not be decided". |
| `LocalizedCreativeAsset` | `LocalizedCreativeAsset2`–`4`, `7`–`13`, `15`–`17`, `19`–`22` (17) | `adcp.types._schemas.core.localized_creative_asset.LocalizedCreativeAsset` | `core/localized-creative-asset.json#` is an `allOf`: member 0 is the 21-branch asset union, member 1 is an `if`/`then` requiring `language` for `text` and `markdown`. Upstream flattens the `allOf` by multiple inheritance, so all 17 clustered classes have empty bodies and inherit their field set from one asset-union branch. We emit the node as one alias over `core.assets.asset_union.AssetVariant`, whose `_branch_models` are the 21 `AssetVariant*` children; `strict_validate` carries the `if`/`then` rule. Per-name branch targets follow the base class: 2 image, 3 video, 4 audio, 7 text, 8 url, 9 html, 10 javascript, 11 zip, 12 webhook, 13 css, 15 markdown, 16 brief, 17 catalog, 19 card, 20 pixel tracker, 21 VAST tracker, 22 DAAST tracker. |
| `Target` | `Target1`, `Target3`–`Target8`, `Target14`, `Target15`, `Target18`, `Target19` (11) | *(split, see evidence)* | The stem is not one subject: the 11 names land on 7 of our classes, so no single target is correct. Matched on the pair (`kind` const, value description), never the ordinal. `Target14` → `OptimizationGoalMetricTargetThresholdRate`; `Target15` → `OptimizationGoalEventTargetCostPer`; `Target18` → `OptimizationGoalVendorMetricTargetCostPer`; `Target19` → `OptimizationGoalVendorMetricTargetThresholdRate`, all under `core/optimization-goal.json`. Upstream re-emits the same seven goal targets into its budget-allocation module because `core/budget-allocation.json` inlines them; we import instead, so `Target3`–`Target8` map onto the same `core.optimization_goal` classes. `Target1` is the DAAST tracker scope enum at `core/assets/asset-union.json#/oneOf/20/properties/target` → `adcp.types._schemas.core.daast_tracker_constraints.DaastTarget`, verified: the enum holds exactly `linear` and `companion`. The split is 2/2/2/2/1/1/1, so there is no plurality winner. |
| `Location` | `Location1`, `Location2`, `Location4`–`Location6`, `Location8`, `Location9`, `Location17`, `Location18`, `Location26` (10) | *(split, see evidence)* | Ten decided names on five classes, so split before binding. Group by what the `field` keyword admits. `field` pinned to `url` → `core.assets.url_asset.Location`: `Location6`, `Location9`. `field` pinned to `content` → `core.assets.daast_asset.Location`: `Location1`, `Location8`, `Location26`. The unnarrowed five-member node → `core.macro_declaration.Location`: `Location2`. `field` narrowed to `markup` → `core.assets.display_tag_asset.InlineMarkupMacroDeclarationsItemLocation`: `Location4`, `Location17`. `field` narrowed to `[ad_request_url, clickthrough_url]` → `core.assets.display_tag_asset.PairedRedirectMacroDeclarationsItemLocation`: `Location5`, `Location18`. Method note: upstream's `Location2`, `4`, `5`, `17`, and `18` bodies all tie, because the generator dropped the `allOf` field override. The agent separated them by the `delivery_type` const on the consuming asset class, read against `display-tag-asset.json`'s three branches. |
| `AcceptProposalResponse` | `AcceptProposalResponse`, `1`–`3`, `5`–`7` (7) | `adcp.types._schemas.media_buy.accept_proposal_response.AcceptProposalResponse` | `media-buy/accept-proposal-response.json#` references `media-buy/media-buy-commitment-response.json#`, so our module is one alias. Verified at `accept_proposal_response.py:14`: `Annotated[MediaBuyCommitmentResponse, Field(description='Compact proposal-acceptance result ...')]`, the same description upstream puts on its union alias. Branch field sets match exactly on the pinned `status`: `1` and `5` pin `completed` with 13 fields → `CommittedMediaBuy` (`#/oneOf/0`); `2` and `6` pin `failed` → `CommitmentError` (`#/oneOf/1`); `3` and `7` pin `submitted` → `CommitmentSubmitted` (`#/oneOf/2`). |
| `BuyProductsResponse` | `BuyProductsResponse`, `1`–`3`, `5`–`7` (7) | `adcp.types._schemas.media_buy.media_buy_commitment_response.MediaBuyCommitmentResponse` | `media-buy/buy-products-response.json` is an `allOf` over one reference and states nothing of its own. Verified at `buy_products_response.py:14`: the module is one alias over `MediaBuyCommitmentResponse`. Branches matched on field set plus pinned `status`: `1`/`5` → `CommittedMediaBuy`, `2`/`6` → `CommitmentError`, `3`/`7` → `CommitmentSubmitted`. The row carries an ordinal trap worth repeating: `BuyProductsResponse2` is the error branch, so an ordinal match binds it to our position-2 success class. |
| `BrandDiscovery` | `BrandDiscovery`, `1`–`5` (6) | `adcp.types._schemas.brand.BrandDiscovery` | `brand.json#` is a five-branch `oneOf`. We emit the parent at `#` plus five children at `#/oneOf/0`–`#/oneOf/4`, and `BrandDiscovery._branch_models` is `(AuthoritativeLocationRedirect, HouseRedirect, BrandAgent, HousePortfolio, BrandCanonicalDocument)` at runtime. Field sets match branch for branch: `1` → `AuthoritativeLocationRedirect`, `2` → `HouseRedirect`, `3` → `BrandAgent`, `4` → `HousePortfolio`, `5` → `BrandCanonicalDocument`. Upstream's unnumbered name is the union alias over 1 through 5. |
| `BoundedValueLevel` | `BoundedValueLevel2`, `3`, `21`, `31` (4) | *(split 2+2, see evidence)* | All four live in `governance/reported-outcome-error.json`. `BoundedValueLevel2` and `BoundedValueLevel3` are union aliases upstream and union aliases for us: `_schemas/governance/reported_outcome_error.py:28` and `:25` spell the same three members each, so both map by name. `BoundedValueLevel21` and `BoundedValueLevel31` are root models upstream mints at each level's array branch. We mint no class at an array branch; `constraints.py:243` holds the rule as `ListMaxItems32 = Annotated[list[T], Field(max_length=32)]`, so both map onto that alias as applied at `#/definitions/bounded_value_level_2/anyOf/1` and `#/definitions/bounded_value_level_3/anyOf/1`. One divergence, recorded and not a mapping problem: upstream's dict member drops the `maxProperties: 32` the document states, and ours keeps it through `DictMaxProperties32`. |
| `Claim` | `Claim`, `Claim1`–`Claim3` (4) | *(split, four distinct classes)* | Four names, four classes, all emitted. Upstream's four are the per-branch `claim` payloads of `brand/verify-brand-claims-request.json#/properties/claims/items`; we dedupe onto `brand/verify-brand-claim-request.json`. `Claim` `{subsidiary_domain, subsidiary_brand_id, observed_at}` → `VerifySubsidiaryClaimClaim` (`#/oneOf/0/properties/claim`). `Claim1` `{parent_domain, claimant_says, observed_at}` → `VerifyParentClaimClaim` (`#/oneOf/1`). `Claim2` `{property, use_case}` → `ObjPropertyUseCase` (`#/oneOf/2`). `Claim3` `{mark, registry, number, countries, use_case}` → `VerifyTrademarkClaimClaim` (`#/oneOf/3`). Field sets tie nowhere, so the mapping is determinate per name. |
| `ColorRef` | `ColorRef`, `ColorRef1`–`ColorRef3` (4) | `adcp.types._schemas.brand.ColorRef` | The survey's `DOCUMENT-WE-DO-NOT-COMPILE` verdict is a document-name miss, not a gap: upstream generates from a private concatenation, and the subject is stated at `brand.json#/definitions/color_ref`, which we compile. Our `ColorRef` carries that `SchemaRef`, `_BRANCH_DISCRIMINATOR = 'kind'`, `extra='forbid'`, and the same description upstream puts on its root model. Branches separated by the pinned discriminator: `1` `kind='name'` → `ColorRefName`, `2` `kind='value'` → `ColorRefValue`, `3` `kind='surface'` → `ColorRefSurface`. Dispatch checked live, all three payloads construct the matching child. |
| `Payload` | `Payload12`–`Payload14`, `Payload25` (4) | `adcp.types._schemas.core.registry_event.AuthorizationPayload` | `Payload12` is the registry authorization payload. Its 29 field names, compared programmatically against our `AuthorizationPayload` at `#/$defs/authorizationPayload`, match in the same order, with class variables as our only extras. `Payload13` and `Payload14` are empty subclasses carried on the `authorization.revoked` and `authorization.modified` branches, which we type as the same class at `#/oneOf/18` and `#/oneOf/19`. Upstream itself declares the semantic spelling `class AuthorizationPayload(Payload12)`. `Payload25` is a separate subject: `{summary, affected_count, recommendation, applies_to, affected_entity_type}` → `core.wholesale_feed_event.WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload` at `core/wholesale-feed-event.json#/oneOf/8/properties/payload`. It needs its own row if the consumer keys by name. |
| `Input` | `Input`, `Input2`, `Input10` (3) | `adcp.types._schemas.media_buy.build_creative_response.BuildCreativeSuccessPreviewPreviewsItemInput` | One shape, `{name, macros, context_description}`, at six document positions. Our emitter shares one class for four of them and emits two response-side echoes. The named target is the plurality, four of six, and the reuse is an explicit import at `_schemas/core/creative_asset.py:21`, `_schemas/creative/preview_creative_request.py:22`, and `media_buy/build_creative_request.py:33`. Three exceptions the orchestrator must not overwrite: `Input` at `creative.preview_creative_response` → `PreviewCreativeSingleResponsePreviewsItemInput`; `Input2` at `creative.preview_creative_response` → `ResponsePreviewsItemInput`; `Input2` at `media_buy.build_creative_response` → `BuildCreativeMultiSuccessPreviewPreviewsItemInput`, reached only through the plural `creative_manifests` branch. |
| `MacroBearingUrl` | `MacroBearingUrl1`–`MacroBearingUrl3` (3) | `adcp.types.constraints.StrMacroBearingURLFormatUri` | `core/macro-bearing-url.json#` is a three-branch `anyOf` over a string. Branch assignment measured, not inferred from the ordinal: `MacroBearingUrl2` and `MacroBearingUrl4` are byte-identical scalar subclasses whose pattern equals `#/anyOf/2` character for character, and `MacroBearingUrl4` is already bound to `constraints.StrMacroBearingURL`. `MacroBearingUrl1` and `MacroBearingUrl3` are byte-identical root models over upstream's rendering of `format: uri`, so they are `#/anyOf/1`, which `constraints.py:302` holds as `StrMacroBearingURLFormatUri`. The `uri-template` branch gets no upstream type and falls to the bare `str` member. |
| `PostalArea` | `PostalArea1`, `PostalArea110`, `PostalArea121` (3) | `adcp.types._schemas.core.postal_area.PostalAreaCountrySystemValues` | Three real nodes, read by body. `PostalArea1` is a root model over ten members titled `PostalArea` → our class at `core/postal-area.json#/anyOf/0`, whose `_branch_models` are the same ten country and system pairings. `PostalArea121` is the tenth member fused with that node's `values` → `PostalAreaCountrySystem` at `#/anyOf/0/allOf/0`; it looks unconstrained upstream only because the generator drops the branch's `not` and `enum` keywords, and positional corroboration binds members 112 through 120 to branches 0 through 8. `PostalArea110` is a different document, `core/postal-country-system.json#` → `core.postal_country_system.PostalCountrySystem`, matched on title, both property descriptions, and `required`. |
| `RecordedCalls` | `RecordedCalls`, `RecordedCalls1`, `RecordedCalls2` (3) | `adcp.types._schemas.compliance.comply_test_controller_response.RecordedCallsItem` | Upstream's `RecordedCalls` is an `Annotated` union with `discriminator='attestation_mode'`. We emit the parent at `compliance/comply-test-controller-response.json#/oneOf/6/properties/recorded_calls/items` with the same discriminator, and `_branch_models = (RawAttestation, DigestAttestation)` at runtime. `RecordedCalls1` pins `raw` with `payload` required → `RawAttestation` (`#/oneOf/0`); `RecordedCalls2` pins `digest` with `payload_digest_sha256` required → `DigestAttestation` (`#/oneOf/1`). Shared fields sit on our parent instead of being copied into both children. |
| `Cancellation` | `Cancellation`, `Cancellation1` (2) | `adcp.types._schemas.core.media_buy.ObjCanceledAtCanceledByReason` | Two document nodes, identical in shape, deduped onto one class. Both state `{canceled_at, canceled_by, reason}`, require the first two, and forbid extras; they differ only in description wording. Verified: `media_buy/get_media_buys_response.py:48` imports the class, and lines 222 and 307 type both the package-level and media-buy-level fields with it. Its home is `core/media_buy.py:35` at `core/media-buy.json#/properties/cancellation`. Not `core.package.Cancellation`, which carries a fourth field, `acknowledged_at`, at `core/package.py:45` — neither upstream name has it. |
| `PublishedPostAsset` | `PublishedPostAsset1`, `PublishedPostAsset2` (2) | `adcp.types._schemas.core.assets.asset_union.AssetVariantPublishedPost` | Upstream splits one `anyOf` into two classes; we keep one class and lower the `anyOf` to a rule. The document states `anyOf: [{required: ['post_url']}, {required: ['platform_post_id']}]` at `core/assets/asset-union.json#/oneOf/16` and at `core/assets/published-post-asset.json#`. Upstream's `1` makes `post_url` required and `2` makes `platform_post_id` required, then wraps both in a root model — the same subject twice. Verified: our class at `#/oneOf/16` is `class AssetVariantPublishedPost(AssetVariant, PublishedPostAsset)` (`asset_union.py:206`) and inherits `RequiredGroups((('post_url',), ('platform_post_id',)), 'anyOf')` from `published_post_asset.py:80`. |
| `ColorValue` | `ColorValue1`, `ColorValue2` (2) | `adcp.types.constraints.BrandDiscoveryColorValue` | Both names reduce to one repeatable string rule. Verified: `constraints.py:166` is `BrandDiscoveryColorValue = Annotated[str, Field(pattern='^#[0-9A-Fa-f]{6}$')]`, the pattern upstream's `ColorValue1` carries. Matched on the pattern string, not the word colour: `constraints.py:170` holds the other spelling, `'^#[0-9a-fA-F]{6}$'`, under a different alias. `ColorValue2` is a non-empty array of the same scalar, which the scalar rule mints no class for; `_schemas/brand/__init__.py:358` spells the whole node as `BrandDiscoveryColorValue \| NonEmptyList[BrandDiscoveryColorValue]`, verified. |
| `EnvelopeField` | `EnvelopeField`, `EnvelopeField1` (2) | `adcp.types.constraints.StrMinLen1` | Both are bare scalar positions, not types. The node is `error-details/requote-required.json#/properties/envelope_field`, a `oneOf` of a `minLength: 1` string and a unique non-empty array of the same. We mint no class and spell both shapes in place: `_schemas/error_details/requote_required.py:24` reads `Annotated[StrMinLen1 \| Annotated[NonEmptyList[StrMinLen1], Field(json_schema_extra={'uniqueItems': True}), AfterValidator(Distinct())] \| None, ...]`, verified. So `EnvelopeField` → `constraints.StrMinLen1` (`constraints.py:318`) and `EnvelopeField1` → `constraints.NonEmptyList[StrMinLen1]` (`constraints.py:252`). |
| `FontRole` | `FontRole`, `FontRole1` (2) | `adcp.types._schemas.brand.BrandDiscoveryFontRole` | `brand.json#/definitions/font_role` is a two-branch `oneOf` of a string and an object. Upstream's root model carries a description our alias at `_schemas/brand/__init__.py:424` carries verbatim, and `get_args` gives `str \| BrandDiscoveryFontRoleFamily`. The object branch, upstream `FontRole1` `{family, files, opentype_features, fallbacks}`, is our `BrandDiscoveryFontRoleFamily` at `#/definitions/font_role/oneOf/1` with the same four fields and the same caps 36, 20, and 10. Note that `BrandDiscoveryFontRoleFamily` is importable but absent from the package `__all__`. |
| `Type` | `Type1`, `Type2` (2) | *(split, two distinct enums)* | Two names, two enums, both emitted. Matched on exact member value sets, not the word type. `Type1` `{border, divider, frame, watermark, pattern, texture_overlay, decorative}` → `_schemas.brand.GraphicElementType`, verified at `brand/__init__.py:1087` with those seven values in that order, from `brand.json#/definitions/graphic_element/properties/type`. `Type2` `{icon_set, illustration_system, image_library, video_library, template_library}` → `_schemas.brand.AssetLibraryType`, verified at `brand/__init__.py:1599`, from `brand.json#/definitions/asset_library/properties/type`. Upstream declares both in a module generated from a private concatenation we do not compile under that name, but `brand.json` states both nodes, so neither is an emitter defect. |
| `Usage` | `Usage`, `Usage1` (2) | *(stem collision, split)* | Not one subject, and nothing is missing. Upstream's `Usage` is `{max_per_layout, overlap_allowed}` consumed as shape usage rules; `Usage1` is `{max_per_frame, size_ratio}` consumed as icon usage rules. The field sets are disjoint, so no tie needs breaking. Ours: `Usage` → `_schemas.brand.BrandShapesUsage` at `brand.json#/definitions/brand_shapes/properties/usage`; `Usage1` → `_schemas.brand.IconographyUsage` at `#/definitions/iconography/properties/usage`, both confirmed through `model_fields`. One target for the pair binds the icon word to the shapes class, or the reverse. |
| `Results` | `Results1`, `Results4` (2) | `adcp.types._schemas.media_buy.decline_proposals_response.ResultsItemDeclined` | Field set `{proposal_id, outcome: Literal['declined'], reason}` with the pinned const. `Results4` is an empty subclass re-pinning the same const for the second response branch, so it is the same node duplicated. Ours sits at `media-buy/decline-proposals-response.json#/properties/results/items/oneOf/0` with `outcome: Annotated[Literal[Outcome.DECLINED], PinnedDefault]`, plus `ForbiddenGroups((('reason',),))` carrying the branch's `not: {required: ['reason']}` that upstream dropped. Both of our response branches reuse `list[ResultsItem]`, so one class serves both upstream copies. |
| `Results` | `Results2`, `Results5` (2) | `adcp.types._schemas.media_buy.decline_proposals_response.DeclineProposalsResponseResultsItemUnable` | Field set `{proposal_id, outcome: Literal['unable'], reason}` with `reason` required; `Results5` is an empty subclass re-pinning the same const. Verified at `decline_proposals_response.py:54`–`60`: the class sits at `#/properties/results/items/oneOf/1`, pins `Literal[Outcome.UNABLE]`, and types `reason` as a required `StrMinLen1`. The required `reason` is what separates it from the declined branch. |
| `Results` | `Results8`, `Results14` (2) | `adcp.types._schemas.media_buy.refine_proposals_response.ResultsItem` | **Evidence truncated in transit.** The agent's string ends mid-sentence at "Both are Annotated unions, not classes: refine_proposals_response.py". Checked independently: `_schemas/media_buy/refine_proposals_response.py:46` declares `ResultsItem(BranchDispatchMixin, AdCPBaseModel)` at `media-buy/refine-proposals-response.json#/properties/results/items` with `_BRANCH_DISCRIMINATOR = "outcome"` and children at `#/oneOf/0` and `#/oneOf/1`. The target exists and is the discriminated base, so the binding stands. The per-name halves of the union are unconfirmed. |

## Map it

One of 34 `MAP_IT` cluster bodies arrived. The other 33 are listed under "What could not be
decided".

| Stem | Upstream names | Our target | Evidence that decided it |
|---|---|---|---|
| `Results` | `Results3` | `adcp.types._schemas.media_buy.decline_proposals_response.ResultsItem` | Upstream's `Results3` is a union over the decline results item with `discriminator='outcome'`, not a class. The document states that discriminator beside `oneOf` at `media-buy/decline-proposals-response.json#/properties/results/items`, with shared properties `{outcome, proposal_id, reason}`. Verified at `decline_proposals_response.py:27`–`34`: we emit the base at that exact pointer with `_BRANCH_DISCRIMINATOR = "outcome"` and `_ROOT_REQUIRED = ('proposal_id', 'outcome')`. Upstream's bare `Results` alias names the same node. |

## Emitter defects

These are the only rows that require emission. The agents returned 4; 2 cluster bodies
arrived and both reproduce. Each missing subject below is a union parent the document states
beside a `discriminator`, which is the "children with no base" population in `CLAUDE.md`. At
those pointers obligations 1 and 3 of the union contract are impossible, because the parent
name resolves to nothing.

### `AuthorizedAgents` — 43 upstream names, 1 missing parent

* **Document:** `adagents.json`
* **Pointer:** `#/oneOf/1/properties/authorized_agents/items`
* **What the document states:** `{"discriminator": {"propertyName": "authorization_type"}, "oneOf": [6 branches]}`, with branch consts `property_ids`, `property_tags`, `inline_properties`, `publisher_properties`, `signal_ids`, and `signal_tags`.
* **What we emit:** the six children at `.../oneOf/0`–`.../oneOf/5`, verified at `_schemas/adagents.py:269`, `296`, `323`, `350`, `374`, and `386`, and no base. Verified: `grep -rn "authorized_agents/items'" src/adcp/types/_schemas/` returns zero hits, and the field at `adagents.py:449` is a bare `list[A | B | C | D | E | F]` with no parent and no `Field(discriminator=...)`.
* **Cluster breakdown:** 7 of the 43 names are the `Annotated` union aliases, one per reference site, and those 7 are what has no counterpart. The other 36 are trivial re-declarations of the same six children at each site, so they map one to many onto the six once the base exists.

### `CommittedMetrics` — 2 upstream names, 1 missing parent and 1 clean mapping

* **Document:** `media-buy/package-request.json`
* **Pointer:** `#/properties/committed_metrics/items`
* **What the document states:** `discriminator: {propertyName: 'scope'}` beside `oneOf`, confirmed by loading the document; upstream renders it as `Annotated[CommittedMetrics1 | CommittedMetrics2, Field(discriminator='scope')]`.
* **What we emit:** no base. Verified: no `SchemaRef` under `_schemas/` names that pointer, the field at `media_buy/package_request.py:91` is the bare union `list[ObjScopeMetricIdQualifier | CommittedMetricsItemVendor]`, and the two children share no parent.
* **The mappable half:** `CommittedMetrics1` pins `scope='standard'` with `{scope, metric_id, qualifier}` → `adcp.types._schemas.core.missing_metric.ObjScopeMetricIdQualifier` at `core/missing-metric.json#/oneOf/0`. `CommittedMetrics2` is already bound to `CommittedMetricsItemVendor`; `package_request.py:99` even spells `CommittedMetrics2 = CommittedMetricsItemVendor`. The row's residue is the missing parent, not a mapping.

### The 2 undelivered emitter defects

Two emitter-defect cluster bodies did not reach this document. Their stems, documents, and
pointers are unknown here. Recover them from the mapping agents' returns before you schedule
emission work, because an emitter-defect count is the only count in this report that converts
directly into code.

## Closed with no subject

No document in the pinned bundle states these subjects, so there is nothing to map and
nothing to emit. Two of the 3 returned cluster bodies arrived.

**Reason: the document is a declared exclusion from compilation.**

* `LegacyFallback` — `LegacyFallback`, `LegacyFallback1`, `LegacyFallback2`. The three are the
  mode-discriminated branches of `tools[].legacy_fallback` in `manifest.schema.json`. Verified:
  `codegen/bundle.py:41` reads `REGISTRY = ("index.json", "manifest.json",
  "manifest.schema.json")` under the comment "Files describing the bundle, not a message", so
  the exclusion is stated, and the survey verdict `DOCUMENT-WE-DO-NOT-COMPILE` follows it. The
  same exclusion is on the record at `scripts/public_api_accountability.py:208`. The file ships
  in the pinned bundle, nothing under `src/adcp/types/_schemas/` is generated from it, and no
  source file reads a `legacy_fallback` type — the only hits are an unrelated
  `allow_legacy_fallback` flag in `src/adcp/signing/`. Filing this as an emitter defect files a
  defect against a stated decision.

**Reason: the upstream field set is an unsatisfiable conjunction.**

* `Issuer` — `Issuer5`, `Issuer6`, `Issuer8`, `Issuer9`. Upstream merged each reference site's
  `brand` property into every `oneOf` branch instead of intersecting it with the branch's pinned
  `type`. Both reference sites pin the issuer to the brand branch alone:
  `core/rights-constraint.json#/properties/attestation_refs/items/allOf/1/properties/issuer` and
  `core/rights-attestation-evaluation.json#/properties/reference/allOf/1/properties/issuer` are
  identical. Conjoined with the agent branch or the origin branch of
  `core/attestation-issuer.json`, that is unsatisfiable, so no payload can be an `Issuer5`, `6`,
  `8`, or `9`. Our emission agrees with the documents, verified: `rights_constraint.py:93`
  declares `issuer: AttestationBrandIssuer`, and the three real branches exist at
  `attestation_issuer.py:31`, `41`, and `51`. Both the agent branch and the origin branch forbid
  extras and carry no `brand`, so these four names cannot map onto them.

## What could not be decided

Each item names what blocks it and the one measurement that settles it.

* **56 of 88 cluster bodies.** The agents' row payload was truncated after 32 rows, so 20
  `MAP_ONE_TO_MANY` rows, 33 `MAP_IT` rows, 2 `EMITTER_DEFECT` rows, and 1
  `CLOSED_NO_SUBJECT` row carry no stem, names, target, or evidence here. **Measurement:**
  re-read the ten mapping agents' returns and append the missing rows. Nothing in the bundle
  needs reading again.
* **`Results8` and `Results14` halves.** The target is confirmed against the file, and the
  per-name split is not. **Measurement:** compare each upstream body's pinned `outcome` value
  against the `Literal` on `ResultsItemRevised` (`#/oneOf/0`) and `ResultsItemPartial`
  (`#/oneOf/1`) in `_schemas/media_buy/refine_proposals_response.py`.
* **The bare stem for every split row.** `Target`, `Location`, `Claim`, `Type`, `Usage`,
  `BoundedValueLevel`, and `PostalArea` each decide per name and have no single target;
  `Target` splits 2/2/2/2/1/1/1, so no plurality winner exists. **Measurement:** read whether
  the aliasing layer keys by stem or by upstream name. If it keys by stem, these rows need a
  binding decision from the owner, not a measurement.
* **The 8 cross-product `Subject` names.** `Subject4`, `8`, `10`, `16`, `20`, `25`, `35`, and
  `36` each carry a field set no document states, because upstream distributed a site's
  narrowing over all three branches. Every subject site in the four documents pins
  `type='resource'`, which makes the brand-typed and agent-typed copies unsatisfiable.
  **Measurement:** confirm the pin at the four pointers the row names, then move these 8 names
  into `CLOSED_NO_SUBJECT` as their own row rather than leaving them inside a
  `MAP_ONE_TO_MANY` cluster.
* **`Payload25`.** The cluster merged two subjects. `Payload25` maps onto
  `core.wholesale_feed_event.WholesaleFeedEventWholesaleFeedBulkChangeFeedPayload`, which is
  not the cluster target. **Measurement:** none; split the row so the name binds to its own
  target.
* **The 2 undelivered emitter defects.** See the section above. **Measurement:** recover both
  rows, then check each named pointer for a `SchemaRef` under `src/adcp/types/_schemas/` the
  way the two delivered rows were checked.

## Verification of the agents' evidence

Eighteen of the 32 delivered rows were spot-checked against the files rather than trusted.
All 18 hold. The checks covered both delivered emitter defects, both delivered
`CLOSED_NO_SUBJECT` rows, the single delivered `MAP_IT` row, and 13 `MAP_ONE_TO_MANY` rows:
`AuthorizedAgents`, `CommittedMetrics`, `Cancellation`, `ColorValue`, `EnvelopeField`,
`CanonicalParameters`, `InputFormat`, `PublishedPostAsset`, `Type`, `Target`, `Subject`,
`AcceptProposalResponse`, `BuyProductsResponse`, `Results` (three rows), `LegacyFallback`, and
`Issuer`.

No row is `CONTESTED`. Two cosmetic drifts turned up and neither changes a binding: the
`EnvelopeField` row cites `requote_required.py:25` and the field sits at line 24, and the
`LegacyFallback` row cites `codegen/bundle.py:41`, which is the repository-root `codegen/`
package rather than `src/adcp/codegen/`.

## The 13 collapse groups are 5, and the unnamed siblings are owed nothing

**RECORDED HERE SO THE 13 IS NOT HANDED OUT AGAIN**, because it was handed out under the
wrong headline twice. `tests/test_two_words_two_subjects.py` reports 13 word groups that
"collapse two subjects into one class". Measured with `survey/collapse.py`, which states its
own population and sorts the collapses by FIELD SET rather than by count:

| module | words resolve | identical (design) | nested | **DISJOINT (the defect)** |
|---|---|---|---|---|
| `adcp.types` | 820 of upstream's 853 | 24 | 8 | **4** |
| `adcp.types.capabilities` | 55 of 58 | 0 | 0 | **1** |
| `adcp.types.aliases` | 308 of 405 | 10 | 1 | 0 |
| `adcp.types.buyer` | 39 of 46 | 0 | 0 | 0 |
| `adcp.types.seller` | 41 of 44 | 0 | 0 | 0 |

**So 5 disjoint collapses, not 13.** The other 32 rows are the N:1 relation the project is
built on -- upstream emits a class per POSITION and this tree one per SUBJECT -- and calling
them defects would condemn it. The 5 are `Creative` (4% shared), `CreditLimit` (50%),
`PreviewCreativeRequest` (50%), `ObjUrlMessageExpiresAt` (60%) and capabilities' `Features`
against `SignalsFeatures` (10 fields against 1).

**AND THE UNNAMED-SIBLING HALF IS NOT A RENAME.** The gate's other complaint is that a
sibling subject at the same document is named by no word of the module. Measured over eight
of the siblings it names -- `Adcp`, `Filters`, `Scope`, `Governance`, `Oauth`, `C2pa`,
`RendersItemParametersFromFormatId`, `CapabilityChanges` -- **upstream publishes a word for
none of the eight**, and six of the eight are already reachable at the flat `adcp.types`.
`_adapter` and `aliases` exist to serve upstream's spellings, so they cannot owe a word for a
subject upstream never published; asking them to name `Filters` asks them to mint a name no
document states, which §4 forbids. Eight of the 13 groups are in those two modules.

The 5 groups in `adcp.types.capabilities` ARE owed a word, because `CLAUDE.md` calls that
module "re-exports `get_adcp_capabilities_response` sub-models with disambiguated names" --
it is ours, and the sibling classes exist. `Filters` and `Scope` are the two siblings
reachable nowhere, which is a smaller and different question.
