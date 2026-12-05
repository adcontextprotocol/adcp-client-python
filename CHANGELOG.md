# Changelog

## [10.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.6.2...v10.0.0) (2026-12-04)

SDK 10 targets AdCP 3.3.0. This section consolidates the 28 betas and 9
release candidates released from `next`: every change since 9.6.2, with
entries 9.x already shipped left out. Read
[MIGRATION_v9_to_v10.md](MIGRATION_v9_to_v10.md) before upgrading; it
gives the adopter action for each breaking change. The per-prerelease
entries remain, unchanged, in [CHANGELOG.next.md](CHANGELOG.next.md).

### ⚠ BREAKING CHANGES

* **protocol:** the SDK pins AdCP 3.3.0 and speaks `"3.3"`. It advertises
  3.0, 3.1, 3.2, 3.3 and the 3.2-rc.7 alias; every 3.3 prerelease pin
  (`3.3-beta.0` through `3.3-rc.3`) raises `ConfigurationError`, and a peer
  advertising only one negotiates down to 3.2. Generated types, bundled
  schemas and validators follow the 3.3.0 bundle, including its
  `maxItems` / `maxLength` bounds on new and experimental fields, the
  protocol envelope on every response, the withdrawals of adcp#8537 and
  adcp#8501, and the renamed experimental values of adcp#8901.
* **types:** `UniversalMacro` is a `RootModel` union (the closed enum is
  `UniversalMacro3`); `adcp.types.experimental_identity` binds the generated
  3.3 types; macro declaration variants have names; `IdentityMatchTmpxMacro`
  and `ProviderRegistrationTmpxMacro` are removed; `adcp.types.generated_poc`
  no longer imports; generated enums drop their `_1` alias members.
* **types:** type-level changes with no changelog entry until now:
  `status` on `CreateMediaBuyResponse1` / `UpdateMediaBuyResponse1` and their
  `*SuccessResponse` / `Legacy*` names is the generated task-status enum
  (now also `adcp.types.ProtocolTaskStatus`) instead of `Literal['completed']`,
  so a subclass narrowing to `Literal['completed']` fails mypy;
  `AgentPermissionDeniedDetails.reason` is a required enum; bounded list
  items are `ScalarStr` subclasses (`list[PlanId]`); package-level domain
  modules no longer bind names a second schema now declares (`core.Category`,
  `core.Severity`, ...); request-local `Opportunity` / `Status` classes moved
  to `core.opportunity_context.OpportunityContext`; numbered generated
  classes renumbered, and `core.reporting_subscription.AccountId7` (from a
  prerelease) is gone.
* **codegen:** `model_dump()` writes wire names for aliased fields, re-emits a
  received `null`, reads a `None` keyword argument as unset, and leaves an
  unset schema default off the dump. `AdCPBaseModel` keeps unknown keys
  (`extra='allow'`) on open schema objects.
* **server:** a version pin, or the newest release in `supported_versions`,
  sets the release handlers run on. A task the caller's release does not
  define fails with `UNSUPPORTED_FEATURE`. MCP `tools/list` omits
  `outputSchema` unless `advertise_output_schemas=True`, and the default
  `schema_mode` is `"lean"`. `control_media_buy` refuses an undeclared
  `start_requires_all_creatives_approved: true`. `validate_platform` fails a
  declared `list_proposals` / `list_collections` without the method.
* **accounts:** `NaturalKeyAccounts` requires `loader_by_id`, and
  `ADCPClient` sends `{"account_id": ...}` to 3.3 sellers once provisioned.
  `AccountRegistry.ensure` returns an `AccountOutcome`. `list_account_changes`
  records need `changed_paths`, and `idempotency_key` reaches only the
  originating principal.
* **webhooks:** `WebhookReceiver` caps bodies at 1 MiB and bounds JSON depth
  and members before verification. Reporting and artifact registrations
  without `authentication` must be signed (`WebhookSigningProfileUnavailableError`).
  Challenge helpers require `seller_agent_url` and `event_types` and an
  RFC 9421 sender. Agent-level registrations of the 3.3 account-anchored
  notification types need `all_authorized_accounts: true`.
* **signing:** brand.json fetchers refuse a `max_body_bytes` above 2 MiB;
  RFC 9421 comes from `http-message-signatures` / `http-sf` and JWKs from
  `joserfc` (`jwk_thumbprint` returns `str`; `private_key_from_jwk` checks
  the public members). Constructing RFC 9421 signing or verification
  without Web Bot Auth emits a `DeprecationWarning`.
* **a2a:** with request signing configured, requests that break the AdCP 3.3
  operation-resolution hardening are refused.
* **client:** responses deeper than 64 or with more than 524,288 members
  raise `ADCPResponseTooComplexError`; 3.3 requests the 3.2 contract cannot
  express fail before sending; `start_requires_all_creatives_approved: true`
  is refused to a seller known not to declare it.
* **decisioning:** property-list domain identifiers must be lowercase ASCII
  hostnames; an advertised `measurement_window` must be declared; oversized
  `publisher_domains` / `data_provider_domains` are truncated;
  `find_declaration_by_kind` raises `FormatOptionRefRequiredError` when
  several declarations share a kind.
* **adagents:** permissive `resolve_properties_for_agent` needs
  `publisher_domain=`; an origin-only `authorized_agents[].url` authorizes
  every agent at that origin, and every matching entry authorizes.
* **canonical-formats:** `PixelTrackerDowngrade.v1` is `None` for 3.3
  playback events.
* **reporting:** reporting-subscription coverage, grant and controller rules
  follow 3.3.0-beta.4, and `ReliableReportingService` withholds
  `contract_version` 1.2 definitions from buyers below 3.3. The
  `adcp-reporting-storage` storage contract is 2: install
  `adcp-reporting-storage>=0.2.0b1` and run `python -m adcp migrate`.
* **deps:** `cryptography>=45.0.1`; new `joserfc`, `standardwebhooks`,
  `http-message-signatures` and `http-sf` requirements.

### Features

* **accounts:** reference accounts by account_id under AdCP 3.3 ([#1954](https://github.com/adcontextprotocol/adcp-client-python/issues/1954)) ([6bc872e](https://github.com/adcontextprotocol/adcp-client-python/commit/6bc872e18a37e894a9661e350c5df999d2678e22))
* **accounts:** add accounts.change and use for account requests ([6207e4c](https://github.com/adcontextprotocol/adcp-client-python/commit/6207e4c75240fc634d7f910d729b4637d12fbf74))
* **accounts:** enforce change feed changed_paths and per-reader idempotency_key ([#1647](https://github.com/adcontextprotocol/adcp-client-python/issues/1647)) ([#1805](https://github.com/adcontextprotocol/adcp-client-python/issues/1805)) ([d9ba90c](https://github.com/adcontextprotocol/adcp-client-python/commit/d9ba90cb430ca8bc18f87d7a768dc71fdb5801b6))
* **accounts:** read a pending account change back with change_status ([539d829](https://github.com/adcontextprotocol/adcp-client-python/commit/539d829b2d01c10216b4e7fddd5262aa39f4a938))
* **accounts:** ensure returns an AccountOutcome and routes to request_account ([406a58d](https://github.com/adcontextprotocol/adcp-client-python/commit/406a58dc062c996f370680192a086c6cb0588e61)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **adagents:** report unchecked cross-domain claims in undetermined ([#1951](https://github.com/adcontextprotocol/adcp-client-python/issues/1951)) ([47ec1ea](https://github.com/adcontextprotocol/adcp-client-python/commit/47ec1eaee582d016c30d36fef474507ac72a6993))
* **adagents:** attribute properties to a publisher domain, gate permissive resolution, verify cross-domain claims ([#1711](https://github.com/adcontextprotocol/adcp-client-python/issues/1711)) ([f775e13](https://github.com/adcontextprotocol/adcp-client-python/commit/f775e1344c94def42c5d018ecc9f45185a7cf2be))
* **canonical-formats:** rewrite 3.3 playback pixel trackers to custom for 3.2 peers ([#1643](https://github.com/adcontextprotocol/adcp-client-python/issues/1643)) ([#1800](https://github.com/adcontextprotocol/adcp-client-python/issues/1800)) ([41c3988](https://github.com/adcontextprotocol/adcp-client-python/commit/41c39887dbbfbd255a1e099b13feb97df635505e))
* **capabilities:** self-report adcp.implementation.sdks ([#1646](https://github.com/adcontextprotocol/adcp-client-python/issues/1646)) ([#1812](https://github.com/adcontextprotocol/adcp-client-python/issues/1812)) ([f01d750](https://github.com/adcontextprotocol/adcp-client-python/commit/f01d750cb1a1832144d524c51a2be3efcf5e0b6f))
* **client:** refuse start_requires_all_creatives_approved: true to a seller known not to declare it ([#1878](https://github.com/adcontextprotocol/adcp-client-python/issues/1878)) ([8a163c9](https://github.com/adcontextprotocol/adcp-client-python/commit/8a163c9bc772aaee4a728bb6e90d728726a81ef7)), closes [#1876](https://github.com/adcontextprotocol/adcp-client-python/issues/1876)
* **client:** mark local refusals as undispatched and classify every error's recovery ([63d6ad0](https://github.com/adcontextprotocol/adcp-client-python/commit/63d6ad0722ca58282176651541964a6366161867))
* **codegen:** mark wire-required fields, and leave an unset schema default off the dump ([#1683](https://github.com/adcontextprotocol/adcp-client-python/issues/1683)) ([d0ea184](https://github.com/adcontextprotocol/adcp-client-python/commit/d0ea1840a51aee259ce0853f5176ca17252b0651))
* **compat:** semantic 3.3 → 3.2 downgrade rules ([#1717](https://github.com/adcontextprotocol/adcp-client-python/issues/1717)) ([fab1adf](https://github.com/adcontextprotocol/adcp-client-python/commit/fab1adf1ca606dbe174820deb901d0a62333d849)), closes [#1667](https://github.com/adcontextprotocol/adcp-client-python/issues/1667)
* **decisioning:** let a raised AdcpError reject a request with every error ([#1780](https://github.com/adcontextprotocol/adcp-client-python/issues/1780)) ([#1804](https://github.com/adcontextprotocol/adcp-client-python/issues/1804)) ([0439d67](https://github.com/adcontextprotocol/adcp-client-python/commit/0439d676584391cb310fe84463bdfca51e8575e9))
* **decisioning:** AdCP 3.3 seller-side rules ([#1720](https://github.com/adcontextprotocol/adcp-client-python/issues/1720)) ([fbf13c9](https://github.com/adcontextprotocol/adcp-client-python/commit/fbf13c9d180e8e2a9ecd47daedba6c6b246a6bee))
* **decisioning:** resolve account_id references in NaturalKeyAccounts for AdCP 3.3 ([#1653](https://github.com/adcontextprotocol/adcp-client-python/issues/1653)) ([dca87b9](https://github.com/adcontextprotocol/adcp-client-python/commit/dca87b95257a64ddf35197eb99fe733740b4b0b7)), closes [#1478](https://github.com/adcontextprotocol/adcp-client-python/issues/1478)
* **errors:** AdCP 3.3 mutation_outcome and unsupported-targeting-dimension details ([#1642](https://github.com/adcontextprotocol/adcp-client-python/issues/1642)) ([#1811](https://github.com/adcontextprotocol/adcp-client-python/issues/1811)) ([40a82f5](https://github.com/adcontextprotocol/adcp-client-python/commit/40a82f5b6cf73fb49a971b82e67fe0f5007f2cc2))
* **examples:** serve the AdCP 3.3 property breakdowns from injected rows in the reference seller ([#1715](https://github.com/adcontextprotocol/adcp-client-python/issues/1715)) ([a998b82](https://github.com/adcontextprotocol/adcp-client-python/commit/a998b82242d262ad45ffded430a8386111cbceec)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **identity:** verify JWS artifacts on the issuer's Web Bot Auth key directory ([#1543](https://github.com/adcontextprotocol/adcp-client-python/issues/1543)) ([233ebee](https://github.com/adcontextprotocol/adcp-client-python/commit/233ebeefd1bd44640a9fa983299c6a65410b2356))
* **media-buy:** enforce AdCP 3.3 provisional-buy, revision-origin and webhook-signing rules ([#1807](https://github.com/adcontextprotocol/adcp-client-python/issues/1807)) ([c6aa913](https://github.com/adcontextprotocol/adcp-client-python/commit/c6aa91332979a3f798eecafcadf480817ad9d520)), closes [#1644](https://github.com/adcontextprotocol/adcp-client-python/issues/1644)
* **protocol:** adopt the signed AdCP 3.3.0 bundle ([#2002](https://github.com/adcontextprotocol/adcp-client-python/issues/2002)) ([a52e164](https://github.com/adcontextprotocol/adcp-client-python/commit/a52e164279aa0e97c5230186eb827f6920ce6e5d))
* **protocol:** adopt the signed AdCP 3.3.0-rc.3 bundle ([#1941](https://github.com/adcontextprotocol/adcp-client-python/issues/1941)) ([aa0d8bb](https://github.com/adcontextprotocol/adcp-client-python/commit/aa0d8bb4896bde20c81f6affc5e341873b81ebcb))
* **protocol:** adopt the signed AdCP 3.3.0-rc.0 bundle ([#1919](https://github.com/adcontextprotocol/adcp-client-python/issues/1919)) ([2f46153](https://github.com/adcontextprotocol/adcp-client-python/commit/2f4615392a65730a6ee832674cd4e6860b02b387))
* **protocol:** adopt the signed AdCP 3.3.0-beta.6 bundle ([#1901](https://github.com/adcontextprotocol/adcp-client-python/issues/1901)) ([ce9b30c](https://github.com/adcontextprotocol/adcp-client-python/commit/ce9b30c8f471925219043e76a9553d9d9ce05625))
* **protocol:** adopt the signed AdCP 3.3.0-beta.5 bundle ([#1866](https://github.com/adcontextprotocol/adcp-client-python/issues/1866)) ([f45385d](https://github.com/adcontextprotocol/adcp-client-python/commit/f45385d841dc92a5aa2736d88e812379bf15221b))
* **protocol:** adopt the signed AdCP 3.3.0-beta.3 bundle ([cd92060](https://github.com/adcontextprotocol/adcp-client-python/commit/cd920600706d3dec6d66e37db9ca68afc8820d94))
* **protocol:** adopt the signed AdCP 3.3.0-beta.2 bundle ([#1732](https://github.com/adcontextprotocol/adcp-client-python/issues/1732)) ([3e23bec](https://github.com/adcontextprotocol/adcp-client-python/commit/3e23becd8a2cb392ba9cd4df343f0a9a05456394))
* **protocol:** adopt the signed AdCP 3.3.0-beta.1 bundle ([#1691](https://github.com/adcontextprotocol/adcp-client-python/issues/1691)) ([b603eac](https://github.com/adcontextprotocol/adcp-client-python/commit/b603eac1ee0133cafea7ca18d899a1d26f8635af))
* **protocol:** adopt the signed AdCP 3.3.0-beta.0 bundle ([#1662](https://github.com/adcontextprotocol/adcp-client-python/issues/1662)) ([7472aae](https://github.com/adcontextprotocol/adcp-client-python/commit/7472aae088de21ea77b27c4d796d72cacde0751c))
* **reporting:** resolve live offerings per serving agent ([#1982](https://github.com/adcontextprotocol/adcp-client-python/issues/1982)) ([bdaa362](https://github.com/adcontextprotocol/adcp-client-python/commit/bdaa362b186ee9066d926bdf770e8ef3ae5a5c9d))
* **reporting:** Bind account offerings per configuration generation ([#1962](https://github.com/adcontextprotocol/adcp-client-python/issues/1962)) ([530572b](https://github.com/adcontextprotocol/adcp-client-python/commit/530572b309c087a5907dc338a32137f1d6cc4758))
* **reporting:** port policy-bound official finality to 10.x ([#1960](https://github.com/adcontextprotocol/adcp-client-python/issues/1960)) ([e70d0c1](https://github.com/adcontextprotocol/adcp-client-python/commit/e70d0c1d94e89643233bffab20eaa8bde73d19bc))
* **reporting:** refuse revisions outside an obligation's frozen coverage ([#1974](https://github.com/adcontextprotocol/adcp-client-python/issues/1974)) ([e5503cd](https://github.com/adcontextprotocol/adcp-client-python/commit/e5503cd12da3ed62307284a2bc4f92575a1c6240)), closes [#1973](https://github.com/adcontextprotocol/adcp-client-python/issues/1973)
* **reporting:** serve 1.2 report definitions only to AdCP 3.3 callers ([#1959](https://github.com/adcontextprotocol/adcp-client-python/issues/1959)) ([9034062](https://github.com/adcontextprotocol/adcp-client-python/commit/9034062f32a775e20c766af293069a93973f98ce))
* **reporting:** publish allow_partial periods over the covered denominator ([#1963](https://github.com/adcontextprotocol/adcp-client-python/issues/1963)) ([ab27a72](https://github.com/adcontextprotocol/adcp-client-python/commit/ab27a72e6c9315362d4c34af6206fbabbe5e50c7)), closes [#1961](https://github.com/adcontextprotocol/adcp-client-python/issues/1961)
* **reporting:** support reporting scope all_media_buys for sellers ([#1945](https://github.com/adcontextprotocol/adcp-client-python/issues/1945)) ([f386ba7](https://github.com/adcontextprotocol/adcp-client-python/commit/f386ba7fdf35ad7d321e4957059a66ed1f20caf8))
* **reporting:** freeze flat package coverage at period close ([beebb36](https://github.com/adcontextprotocol/adcp-client-python/commit/beebb368457856a2de2c6e9a0244b1863626e4fe))
* **reporting:** resolve dynamic status account surfaces ([37a610a](https://github.com/adcontextprotocol/adcp-client-python/commit/37a610ad092eed89c432728cb0a81ba9ec8bd775))
* **reporting:** notify the adopter when a reporting issue opens, escalates or resolves ([#1875](https://github.com/adcontextprotocol/adcp-client-python/issues/1875)) ([74bbe6f](https://github.com/adcontextprotocol/adcp-client-python/commit/74bbe6facd8c4108e803babc23e979e7b2b5c3a9))
* **reporting:** adopt AdCP 3.3.0-beta.4 coverage, grant and controller rules and the signed bundle ([#1851](https://github.com/adcontextprotocol/adcp-client-python/issues/1851)) ([a2fdc2b](https://github.com/adcontextprotocol/adcp-client-python/commit/a2fdc2b2c30edffec73567a09bc6a3a1dae86a75))
* **reporting:** add buyer reconcile and explain on client.reporting ([c830344](https://github.com/adcontextprotocol/adcp-client-python/commit/c830344ed5297551f9bf9ef0beeea756027f12ab))
* **reporting:** add the buyer receipts policy to reconcile ([9072f35](https://github.com/adcontextprotocol/adcp-client-python/commit/9072f3511113695e26315d55da2d57bc7171cef1))
* **reporting:** add the reporting test kit, reference seller and pytest fixture ([0dac622](https://github.com/adcontextprotocol/adcp-client-python/commit/0dac622ff94ae020154af66ab03886c99cf3a8e9))
* **reporting:** derive buyer reporting events with poll, events and handle_webhook ([49ea7de](https://github.com/adcontextprotocol/adcp-client-python/commit/49ea7deab231f23533548b77ce8e8f4642fc07fe))
* **reporting:** explain coverage with a shared CoverageTrace ([a025dbd](https://github.com/adcontextprotocol/adcp-client-python/commit/a025dbd77bf9d560ffc9997a14a10ef945bdead8))
* **reporting:** serve the reference seller standalone and pass the TypeScript storyboard ([76812b8](https://github.com/adcontextprotocol/adcp-client-python/commit/76812b8bdb836b8d061410bd9fe124fb82959865))
* **reporting:** add the buyer write facade and guard raw sync_principal ([a161a2d](https://github.com/adcontextprotocol/adcp-client-python/commit/a161a2d0ade374eccdc66e92079423fef0030199))
* **reporting:** apply the AdCP 3.3.0-beta.3 seller rules for subscriptions ([fc81bd2](https://github.com/adcontextprotocol/adcp-client-python/commit/fc81bd28a98a0bc7f76ee49c65c9a8bb29bdaa72))
* **reporting:** check reporting tasks against the current subscription grant ([d34633c](https://github.com/adcontextprotocol/adcp-client-python/commit/d34633c7945bd8119cf501238aa9f7ac0ce1d9f3))
* **reporting:** conform subscription coverage to the AdCP 3.3.0-beta.3 rules ([aefb17c](https://github.com/adcontextprotocol/adcp-client-python/commit/aefb17ca36d540904501835dafd3075e1b3b0084))
* **reporting:** deliver reporting subscriptions through production managed delivery ([6015c72](https://github.com/adcontextprotocol/adcp-client-python/commit/6015c72582809c589b3134e98fb0ac5e72ed4c7b))
* **reporting:** fail closed on a coverage period budget ([330ba77](https://github.com/adcontextprotocol/adcp-client-python/commit/330ba77f261b66ed3478c84ba9af249ebee9c5e2))
* **reporting:** hold reporting-subscription owed sets in the PostgreSQL ledger ([4808ee5](https://github.com/adcontextprotocol/adcp-client-python/commit/4808ee59f62d41c4988fefd792262838671a32dc))
* **reporting:** hold reporting-subscription owed sets in the reporting ledger ([e71bd79](https://github.com/adcontextprotocol/adcp-client-python/commit/e71bd79e31c8b5801057b7e3e9fdbf36dc3f67df))
* **reporting:** make the grant journal the one source of authorized_at ([7851c0d](https://github.com/adcontextprotocol/adcp-client-python/commit/7851c0d448f5080e7cc74ff3bcb692afb5b70cb2))
* **reporting:** mirror the TypeScript SDK's advanced path, engine errors and readback name ([1b8f704](https://github.com/adcontextprotocol/adcp-client-python/commit/1b8f7040b8127584288b940e89d2b62a52f4f763))
* **reporting:** mirror the TypeScript SDK's beta.3 names and the wire regranted_at ([5925a3a](https://github.com/adcontextprotocol/adcp-client-python/commit/5925a3a6027182ce6d342fef8b1a422ebc7678f0))
* **reporting:** read deactivated subscriptions as inactive in coverage ([e840da8](https://github.com/adcontextprotocol/adcp-client-python/commit/e840da86b66f7db94b9afa9e6f5ef398f734cc47))
* **reporting:** route destinations per account as the TypeScript SDK does ([1a34cfa](https://github.com/adcontextprotocol/adcp-client-python/commit/1a34cfa20bdd6983ee3a4b6a6a517ad69f0c5e37))
* **reporting:** serve reporting subscriptions from one SubscriptionOptions block ([3288d05](https://github.com/adcontextprotocol/adcp-client-python/commit/3288d05d4abc9da30941f8110bcd2402c62a5e60))
* **reporting:** serve reporting subscriptions from ReliableReportingService ([f2559ca](https://github.com/adcontextprotocol/adcp-client-python/commit/f2559cadb50f1bb9a0617e051750315925d084b8))
* **reporting:** subscription rows carry account_id and delivery re-checks authority ([e5d1c9a](https://github.com/adcontextprotocol/adcp-client-python/commit/e5d1c9a6974078f8f31921dc7afe4cac4e61372f))
* **reporting:** use owed and list_subscription_principals, as the TypeScript SDK does ([0a4e101](https://github.com/adcontextprotocol/adcp-client-python/commit/0a4e10125c4e1bb09878bbc2dda9dbf9987d0a72))
* **reporting:** accept reporting subscriptions on sync_principal and track what they owe ([#1698](https://github.com/adcontextprotocol/adcp-client-python/issues/1698)) ([04238b2](https://github.com/adcontextprotocol/adcp-client-python/commit/04238b2a5a18732bddecf03ac925eccb39db2538))
* **reporting:** add buyer client helpers and a tracker for reporting subscriptions ([#1699](https://github.com/adcontextprotocol/adcp-client-python/issues/1699)) ([8a7f482](https://github.com/adcontextprotocol/adcp-client-python/commit/8a7f48206a695e3c5dc3cc7ca46aea1df3c02609))
* **reporting:** apply the AdCP 3.3 reporting rules ([#1707](https://github.com/adcontextprotocol/adcp-client-python/issues/1707)) ([3e177e6](https://github.com/adcontextprotocol/adcp-client-python/commit/3e177e69fc0fcceafc40a8854f2b7099ad905ca0)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **reporting:** compute owed reporting-subscription periods and their capabilities ([#1696](https://github.com/adcontextprotocol/adcp-client-python/issues/1696)) ([58e825a](https://github.com/adcontextprotocol/adcp-client-python/commit/58e825a2c0f802b85edd1eba1a9e3aa7f2f160eb))
* **reporting:** persist reporting-subscription engine state through a CAS store ([#1722](https://github.com/adcontextprotocol/adcp-client-python/issues/1722)) ([10643c7](https://github.com/adcontextprotocol/adcp-client-python/commit/10643c7fb31f22ef24956c6841c23f6315da698a)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting-storage:** record issue-lifecycle transitions in a transactional outbox ([#1874](https://github.com/adcontextprotocol/adcp-client-python/issues/1874)) ([502a66f](https://github.com/adcontextprotocol/adcp-client-python/commit/502a66f103b17786606a817c1bea304ecf6f1e29))
* **reporting-storage:** make the contract-2 ledger upgrade rolling-deploy safe with expand and contract ([#1868](https://github.com/adcontextprotocol/adcp-client-python/issues/1868)) ([32fee89](https://github.com/adcontextprotocol/adcp-client-python/commit/32fee8983a3abfa221e6ad4c884d9355414ff6aa))
* **reporting-storage:** deliver reporting subscriptions through the PostgreSQL production store ([333772f](https://github.com/adcontextprotocol/adcp-client-python/commit/333772fafca5fc14b6ee6be4d7937757ff3550d3))
* **reporting-storage:** one storage decision with versioned migrations ([c0753d6](https://github.com/adcontextprotocol/adcp-client-python/commit/c0753d6ef5a5794905892668b6b9745fc9f24dd2))
* **reporting-storage:** add PostgreSQL stores for reporting subscriptions ([#1724](https://github.com/adcontextprotocol/adcp-client-python/issues/1724)) ([46a1e01](https://github.com/adcontextprotocol/adcp-client-python/commit/46a1e01a65e01d547a22a05a3858709c3309a011)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **server:** keep MCP tools/list under the 128 KiB discovery target by default ([#1958](https://github.com/adcontextprotocol/adcp-client-python/issues/1958)) ([16efbf5](https://github.com/adcontextprotocol/adcp-client-python/commit/16efbf5fd6bea278f2ff6c792271f32b48943f5a))
* **server:** refuse an undeclared creative start policy on control_media_buy ([#1872](https://github.com/adcontextprotocol/adcp-client-python/issues/1872)) ([7baf947](https://github.com/adcontextprotocol/adcp-client-python/commit/7baf947ee3f7a02ff7601c9f91c6589b052870ab)), closes [#1869](https://github.com/adcontextprotocol/adcp-client-python/issues/1869)
* **server:** seller helper for wholesale feed versions ([#1706](https://github.com/adcontextprotocol/adcp-client-python/issues/1706)) ([b014066](https://github.com/adcontextprotocol/adcp-client-python/commit/b014066004782ef312966a90ce0871ac01f2cca2)), closes [#1676](https://github.com/adcontextprotocol/adcp-client-python/issues/1676)
* **signing:** accept any well-formed adcp_use purpose in keygen ([#1708](https://github.com/adcontextprotocol/adcp-client-python/issues/1708)) ([612f97a](https://github.com/adcontextprotocol/adcp-client-python/commit/612f97af9afd66512dc97289d4e8c7f299bcc4e7))
* **signing:** accept brand.json up to 2 MiB for AdCP 3.3 ([#1654](https://github.com/adcontextprotocol/adcp-client-python/issues/1654)) ([ca8d422](https://github.com/adcontextprotocol/adcp-client-python/commit/ca8d42239dfe5b51d0004ca9771ab741c26f5d8c)), closes [#1635](https://github.com/adcontextprotocol/adcp-client-python/issues/1635)
* **signing:** pin the Public Suffix List snapshot used for eTLD+1 ([#1652](https://github.com/adcontextprotocol/adcp-client-python/issues/1652)) ([a6fd1fa](https://github.com/adcontextprotocol/adcp-client-python/commit/a6fd1fa4cad2e842287e8f7026199fa45ae28dfa)), closes [#1562](https://github.com/adcontextprotocol/adcp-client-python/issues/1562)
* **types:** remove the deprecated 3.1.8 TmpxMacro compatibility classes ([#1952](https://github.com/adcontextprotocol/adcp-client-python/issues/1952)) ([c4d398d](https://github.com/adcontextprotocol/adcp-client-python/commit/c4d398dedef7fec735dbb7f4db5bf0eaff640150))
* **types:** name macro declaration variants by their asset arm ([#1801](https://github.com/adcontextprotocol/adcp-client-python/issues/1801)) ([64bc9b7](https://github.com/adcontextprotocol/adcp-client-python/commit/64bc9b773d77aba5c31e0b911d45f58306518132)), closes [#1783](https://github.com/adcontextprotocol/adcp-client-python/issues/1783)
* **types:** dump wire names by default ([#1679](https://github.com/adcontextprotocol/adcp-client-python/issues/1679)) ([9c9b1f8](https://github.com/adcontextprotocol/adcp-client-python/commit/9c9b1f80065d1e34107c1ff6d70da11e737372be))
* **types:** let the schema decide which unknown keys a model keeps ([#1687](https://github.com/adcontextprotocol/adcp-client-python/issues/1687)) ([69ccd70](https://github.com/adcontextprotocol/adcp-client-python/commit/69ccd702a0170cc99575012d15751e03d26dc6e4))
* **types:** re-emit a received null, and read a None keyword argument as unset ([#1681](https://github.com/adcontextprotocol/adcp-client-python/issues/1681)) ([c048a8c](https://github.com/adcontextprotocol/adcp-client-python/commit/c048a8c0a8e77b4562551ba35b8b6d2937c1db2a))
* **types:** remove the adcp.types.generated_poc alias in v10 ([#1536](https://github.com/adcontextprotocol/adcp-client-python/issues/1536)) ([893720b](https://github.com/adcontextprotocol/adcp-client-python/commit/893720b649bf5ff5b7ac45d5e5c2c724469fbd98))
* **version:** accept 3.3-rc.0 as an explicit alias for 3.3-rc.3 ([#1964](https://github.com/adcontextprotocol/adcp-client-python/issues/1964)) ([64dfa3c](https://github.com/adcontextprotocol/adcp-client-python/commit/64dfa3c97526273519e8e6031e185596c15edc75))
* **webhooks:** sign deliveries under web-bot-auth when a registration asks ([#1860](https://github.com/adcontextprotocol/adcp-client-python/issues/1860)) ([6ec940d](https://github.com/adcontextprotocol/adcp-client-python/commit/6ec940d08cae91c979d1180e2146c682ff488b76)), closes [#1859](https://github.com/adcontextprotocol/adcp-client-python/issues/1859)
* **webhooks:** bound inbound bodies before verification and response JSON shape for AdCP 3.3 ([#1656](https://github.com/adcontextprotocol/adcp-client-python/issues/1656)) ([283f877](https://github.com/adcontextprotocol/adcp-client-python/commit/283f877de119cd75a5624237ea2ef67e0c1aa7c6)), closes [#1636](https://github.com/adcontextprotocol/adcp-client-python/issues/1636)
* emit platform_id and seller_id together on event sources and audiences ([#1953](https://github.com/adcontextprotocol/adcp-client-python/issues/1953)) ([97a8731](https://github.com/adcontextprotocol/adcp-client-python/commit/97a8731e46ad72b71ccf60b604de37c3cad81f5d))
* per-account reconcile report and fleet reconcile for reporting subscriptions ([#1802](https://github.com/adcontextprotocol/adcp-client-python/issues/1802)) ([33a8bb0](https://github.com/adcontextprotocol/adcp-client-python/commit/33a8bb0e645eb9734e17b5e8d65f2ef2bd011c9f))
* schedule status checks from expected_confirmation_at ([#1809](https://github.com/adcontextprotocol/adcp-client-python/issues/1809)) ([45a3f89](https://github.com/adcontextprotocol/adcp-client-python/commit/45a3f899436179b56a68e5615ebe933a2b3baab0))
* serve request_account and account requests from the AccountStore ([#1808](https://github.com/adcontextprotocol/adcp-client-python/issues/1808)) ([e556c3b](https://github.com/adcontextprotocol/adcp-client-python/commit/e556c3b1ed07e1669996e79a6b481ccf3c05ef28))
* wire the list_proposals and list_collections tasks ([#1803](https://github.com/adcontextprotocol/adcp-client-python/issues/1803)) ([0dc1b21](https://github.com/adcontextprotocol/adcp-client-python/commit/0dc1b21e23ee8136643cf37ffd0c2aafc9254b48))

* **signing:** RFC 9421 comes from maintained libraries for every profile.
  `http-message-signatures` builds the signature base, assembles
  `Signature-Input`, and signs and verifies for the AdCP RFC 9421 request and
  webhook profiles and for Web Bot Auth, through an SDK component resolver
  that adds the `;key` and `;req` parameters and the AdCP `@target-uri` /
  `@authority` canonicalization. `http-sf` parses Structured Fields and
  refuses duplicate keys and parameters; governance tokens and publisher-pin
  thumbprints use `joserfc`. **Dependencies:** the archived `http-sfv` is
  replaced by `http-message-signatures>=2.0.1,<3` and `http-sf>=1.4.0,<2`.
  Every request-signing and webhook conformance vector passes with the same
  error codes. Wire notes: the signer now emits signature parameters in the
  library's order (`created`, `keyid`, `alg`, `expires`, `nonce`, `tag`),
  which verifiers read from the header; `@signature-params` is the RFC 8941
  serialization of the received member; `Signature-Input`, `Signature` and
  `Content-Digest` must parse as a whole; and `parse_compact_jws` requires a
  JSON protected header with `alg`. Refs #1511.

* **identity:** The experimental Web Bot Auth profile follows the final
  adcontextprotocol/adcp#7894 (`e24eeb09`): one `web-bot-auth` signature
  and one `Signature-Agent` member per request (relays are refused), signed
  key directories only, `ed25519` and `rsa-pss-sha512` only (ES256 stays on
  the RFC 9421 profile), a 64-byte nonce on every request, and a reused nonce
  answered 429 with `Accept-Signature` carrying a fresh nonce.
  `verify_wba_governance_issuer` runs the profile's governance-token key and
  issuer checks. The removed options and other changes to this experimental
  surface are listed in
  [the migration guide](docs/agent-identity-3-3-migration.md#breaking-changes-to-the-experimental-api).
  Refs #1511.

### Bug Fixes

* **a2a:** enforce the AdCP 3.3 operation-resolution hardening clauses ([#1659](https://github.com/adcontextprotocol/adcp-client-python/issues/1659)) ([b3e34c2](https://github.com/adcontextprotocol/adcp-client-python/commit/b3e34c2ff52770b53e0460c8ff4eb3982e71418b)), closes [#1637](https://github.com/adcontextprotocol/adcp-client-python/issues/1637)
* **accounts:** never serve framework-internal account metadata or auth_info ([#1826](https://github.com/adcontextprotocol/adcp-client-python/issues/1826)) ([2e79ea9](https://github.com/adcontextprotocol/adcp-client-python/commit/2e79ea9b633576965ba4bf7e9dd85ae1e015040b))
* **accounts:** never serve destination_billing_entity on account reads ([#1823](https://github.com/adcontextprotocol/adcp-client-python/issues/1823)) ([50dc31e](https://github.com/adcontextprotocol/adcp-client-python/commit/50dc31e5d523ad0bd14198deba77d547628ae79f))
* **accounts:** keep the account status when use re-points a key ([80ce9f0](https://github.com/adcontextprotocol/adcp-client-python/commit/80ce9f02c4dbc9eeee3057af6233299787395dd8))
* **accounts:** compare normalized pending actions in refresh ([7873bac](https://github.com/adcontextprotocol/adcp-client-python/commit/7873bac850877243ebe0aea6153c93c15394d4a2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **accounts:** read requests back by request_ids and dedupe across instances ([e779518](https://github.com/adcontextprotocol/adcp-client-python/commit/e779518ae362657b125eb60a8ec70a5fc1976411)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **canonical-formats:** forward projection and narrowing repairs to next ([#1759](https://github.com/adcontextprotocol/adcp-client-python/issues/1759)) ([d005f95](https://github.com/adcontextprotocol/adcp-client-python/commit/d005f959d7b08a5b2320717ba45b50e20e7caf7d))
* **canonical-formats:** drop playback trackers on the v1 downgrade instead of firing them as impressions ([#1655](https://github.com/adcontextprotocol/adcp-client-python/issues/1655)) ([2ffa538](https://github.com/adcontextprotocol/adcp-client-python/commit/2ffa5380b3bff2a8983447efd8c48dde50964a7a)), closes [#1643](https://github.com/adcontextprotocol/adcp-client-python/issues/1643)
* **codegen:** find postal union arms by shape and pin their names ([#1939](https://github.com/adcontextprotocol/adcp-client-python/issues/1939)) ([1ce27d9](https://github.com/adcontextprotocol/adcp-client-python/commit/1ce27d929b5d14da5dc8438c7fedb75f54940390)), closes [#1935](https://github.com/adcontextprotocol/adcp-client-python/issues/1935)
* **codegen:** reuse SignalListing.Range in SignalListing subclasses by shape, and fail loudly on a miss ([#1891](https://github.com/adcontextprotocol/adcp-client-python/issues/1891)) ([c8434e2](https://github.com/adcontextprotocol/adcp-client-python/commit/c8434e2761d8d9684f2fcfcb39b739d29926eb47))
* **codegen:** name each generated enum value once ([#1799](https://github.com/adcontextprotocol/adcp-client-python/issues/1799)) ([0357253](https://github.com/adcontextprotocol/adcp-client-python/commit/03572535a5651f5ffda217bd289ec303492f6eb5))
* **codegen:** generate the composed envelope layout of adcp[#8547](https://github.com/adcontextprotocol/adcp-client-python/issues/8547) ([#1741](https://github.com/adcontextprotocol/adcp-client-python/issues/1741)) ([9a3bc5f](https://github.com/adcontextprotocol/adcp-client-python/commit/9a3bc5fe4382c71d0952f153de943a3c14c55644))
* **codegen:** keep the controller task_id bounds and the governance corpus valid ([3b01fab](https://github.com/adcontextprotocol/adcp-client-python/commit/3b01fab83d1bffc5e7c1b3bbfd961fdc74244773))
* **codegen:** find generated classes by name, and derive emitted envelope bases from the bundle ([#1705](https://github.com/adcontextprotocol/adcp-client-python/issues/1705)) ([50fe9e8](https://github.com/adcontextprotocol/adcp-client-python/commit/50fe9e8fc73ebc21635e3636d49fd3cbf512a35e)), closes [#1680](https://github.com/adcontextprotocol/adcp-client-python/issues/1680)
* **compat:** preserve installment collection identity on downgrade ([#1956](https://github.com/adcontextprotocol/adcp-client-python/issues/1956)) ([ddf83c5](https://github.com/adcontextprotocol/adcp-client-python/commit/ddf83c5ca1b01e379b6494e1f83424b6e002c6aa))
* **compat:** decide the compact response status from the served release's schema ([#1761](https://github.com/adcontextprotocol/adcp-client-python/issues/1761)) ([ed357a7](https://github.com/adcontextprotocol/adcp-client-python/commit/ed357a7852a3a7a24ce310e1776b19a3bb60eb63))
* **decisioning:** type the managed principal task parameters ([7fc664a](https://github.com/adcontextprotocol/adcp-client-python/commit/7fc664af01fbca75995c087397b1230aa64b9e4d)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **examples:** stop zero-filling impressions and flat multi-standard viewability in the reference seller ([#1709](https://github.com/adcontextprotocol/adcp-client-python/issues/1709)) ([a63836f](https://github.com/adcontextprotocol/adcp-client-python/commit/a63836f21dbe138d5ce021f9fab7e0a8954dbe20)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **identity:** one delegation-chain rule for demand-side grants ([#1817](https://github.com/adcontextprotocol/adcp-client-python/issues/1817)) ([d7ef70b](https://github.com/adcontextprotocol/adcp-client-python/commit/d7ef70b21f7c0ce61e5d70abc02211f29a10f3ac))
* **identity:** a grantee that is not a registrable domain covers no claim ([#1542](https://github.com/adcontextprotocol/adcp-client-python/issues/1542)) ([6cb3c8a](https://github.com/adcontextprotocol/adcp-client-python/commit/6cb3c8a2be7823b3f399cd7351dfa62154439d2c))
* **identity:** align AdCP 3.3 agent identity with the final spec and the Go and TS SDKs ([#1514](https://github.com/adcontextprotocol/adcp-client-python/issues/1514)) ([2b08ced](https://github.com/adcontextprotocol/adcp-client-python/commit/2b08cedcf5b75e7a364363e1cfcea676bd241456))
* **identity:** implicit grant authority extends to the brand's house ([#1565](https://github.com/adcontextprotocol/adcp-client-python/issues/1565)) ([4b8b7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/4b8b7e48ce9a695431c57317adbcbb77ee01d220))
* **identity:** never send a bound origin to the 3.2 profile, and treat a missing kid as invalid ([#1549](https://github.com/adcontextprotocol/adcp-client-python/issues/1549)) ([2db4741](https://github.com/adcontextprotocol/adcp-client-python/commit/2db47417806c8e66ebf9c59c4c279be15db586df))
* **media-buy-actions:** project change_term_id for AdCP 3.3 prereleases ([#1721](https://github.com/adcontextprotocol/adcp-client-python/issues/1721)) ([ac5d410](https://github.com/adcontextprotocol/adcp-client-python/commit/ac5d4100778534cfaf235846f275a05cd7d2283b)), closes [#1668](https://github.com/adcontextprotocol/adcp-client-python/issues/1668)
* **protocol:** serve the composed envelope on compact responses at 3.3.0-beta.3 ([a81b6e4](https://github.com/adcontextprotocol/adcp-client-python/commit/a81b6e42b4a1370894ca9e62459785453e569df2))
* **release:** let a storage contract bump pass the companion gate ([#1948](https://github.com/adcontextprotocol/adcp-client-python/issues/1948)) ([58116d6](https://github.com/adcontextprotocol/adcp-client-python/commit/58116d6e5fcf2f6687e40c02a8bf8981d7bc98a1)), closes [#1947](https://github.com/adcontextprotocol/adcp-client-python/issues/1947)
* **reporting:** deliver notifications while a scheduled worker pass runs ([#1999](https://github.com/adcontextprotocol/adcp-client-python/issues/1999)) ([0c8a775](https://github.com/adcontextprotocol/adcp-client-python/commit/0c8a7753d7e203754f17f3e434388794a3fdf755))
* **reporting:** publish a snapshot only when its content changes ([#1997](https://github.com/adcontextprotocol/adcp-client-python/issues/1997)) ([f19dab4](https://github.com/adcontextprotocol/adcp-client-python/commit/f19dab4b6ad67d001000c4f6b2a9dd0fab35cc74))
* **reporting:** serve a get_reporting_status page in a linear pass over its snapshot ([#1995](https://github.com/adcontextprotocol/adcp-client-python/issues/1995)) ([409c6f4](https://github.com/adcontextprotocol/adcp-client-python/commit/409c6f4ab8ddbd91ca979e370b9bfc65cd8acfc0))
* **reporting:** boot beside running workers without deadlocks, and optionally set aside an unrecoverable generation ([#1993](https://github.com/adcontextprotocol/adcp-client-python/issues/1993)) ([120c985](https://github.com/adcontextprotocol/adcp-client-python/commit/120c985354d64c6c2d9a2c5a5724804ed46e70c6))
* **reporting:** hold a status read at a period close still in progress ([#1990](https://github.com/adcontextprotocol/adcp-client-python/issues/1990)) ([49788c3](https://github.com/adcontextprotocol/adcp-client-python/commit/49788c32dfaf4368e2a3b57b2340a6b86accbedf))
* **reporting:** raise REVISION_UNREADABLE for owed content that cannot be served ([#1991](https://github.com/adcontextprotocol/adcp-client-python/issues/1991)) ([0f28e04](https://github.com/adcontextprotocol/adcp-client-python/commit/0f28e041f843d9a2dbfbfa57a863687bdc5d40aa))
* **reporting:** acknowledge a revision when it is read, not at the consumer-status deadline ([#1985](https://github.com/adcontextprotocol/adcp-client-python/issues/1985)) ([4eaba72](https://github.com/adcontextprotocol/adcp-client-python/commit/4eaba72f18c97acd6378008ad17281e54dbe6cd4))
* **reporting:** pick each obligation's current revision by its own finality ([#1988](https://github.com/adcontextprotocol/adcp-client-python/issues/1988)) ([264c646](https://github.com/adcontextprotocol/adcp-client-python/commit/264c6464919a04c824597c4005adb8c2b8b5a478))
* **reporting:** preserve period timezone in status schedules ([fa324dc](https://github.com/adcontextprotocol/adcp-client-python/commit/fa324dc0258209bd92fa9bb503ccb9d76716a7ab))
* **reporting:** align source timezone days to local midnight ([b72a016](https://github.com/adcontextprotocol/adcp-client-python/commit/b72a016e5dc5d0f9dcad29ca426bce3079120778))
* **reporting:** unblock status webhook bootstrap ([ce0e21a](https://github.com/adcontextprotocol/adcp-client-python/commit/ce0e21ab678f03a6e12e86b344c7702ee9448ae7))
* **reporting:** bind generated handlers to status support ([628dc29](https://github.com/adcontextprotocol/adcp-client-python/commit/628dc29566e46e3891d0938355f2400fe6ecb1f5))
* **reporting:** freeze status snapshots and sanitize resolver logs ([c23d376](https://github.com/adcontextprotocol/adcp-client-python/commit/c23d3761b256011eb90897a56e8f74ee42e6b6d2))
* **reporting:** preserve static lifecycle and opt-in pinning ([499429c](https://github.com/adcontextprotocol/adcp-client-python/commit/499429ca002d6edba0490d6f1113e68c7ee2ee54))
* **reporting:** refresh status lifecycle account iteration ([427fb5d](https://github.com/adcontextprotocol/adcp-client-python/commit/427fb5defc1eda4e9babd761f5d0b491884c3e33))
* **reporting:** resolve dynamic status account readiness ([39a5a0a](https://github.com/adcontextprotocol/adcp-client-python/commit/39a5a0a7895f35bc8d85cf0b6272b4252bd767f6))
* **reporting:** isolate handler registrations for each installation ([#1849](https://github.com/adcontextprotocol/adcp-client-python/issues/1849)) ([5450616](https://github.com/adcontextprotocol/adcp-client-python/commit/5450616ad28f44a61984edc9c319788d4f00d0b8))
* **reporting:** bound each seller read in reconcile; scrub account_requests[] ([#1820](https://github.com/adcontextprotocol/adcp-client-python/issues/1820)) ([f203f26](https://github.com/adcontextprotocol/adcp-client-python/commit/f203f2609bc2d33b16d15f24e03c161cc7240ab5))
* **reporting:** compare set-valued subscription arrays without order on readback ([99abea8](https://github.com/adcontextprotocol/adcp-client-python/commit/99abea8c95851e69c5a57a7ae9e2ba8186fd4303))
* **reporting:** consume the events doorbell before each poll ([25a6e7b](https://github.com/adcontextprotocol/adcp-client-python/commit/25a6e7b0e201b8273831c3dc31944545bf35c389))
* **reporting:** explain periods before an open revocation as owed:withheld ([9eb96a0](https://github.com/adcontextprotocol/adcp-client-python/commit/9eb96a012f48454c3c825e83919bcf5047dd1fde))
* **reporting:** fold whether the period has ended into the trace digest ([f1c23ca](https://github.com/adcontextprotocol/adcp-client-python/commit/f1c23ca5e9237c34a12917c4296aed9ac6eb1c23))
* **reporting:** give each account rejoin a new account.covered event id ([db016f8](https://github.com/adcontextprotocol/adcp-client-python/commit/db016f898fbd49d9e33b2e8b3fc67335c6c726ad))
* **reporting:** isolate a failing receipt commit and state its at-least-once contract ([80cfb79](https://github.com/adcontextprotocol/adcp-client-python/commit/80cfb798439c0df3a6b13d53116bef2f9ae77882))
* **reporting:** keep subscriptions and losses across a partial events poll ([4c64141](https://github.com/adcontextprotocol/adcp-client-python/commit/4c641410944bfd1d02fe82bc0e40ab5d82c06894))
* **reporting:** keep the events loop running after an ack conflict ([cf71c7d](https://github.com/adcontextprotocol/adcp-client-python/commit/cf71c7dfad87e367ec36db0f83f7710ef1286389))
* **reporting:** key status checkpoints by resolved offering ([d490481](https://github.com/adcontextprotocol/adcp-client-python/commit/d49048161de72fe3499da1938ca406a304e278e1))
* **reporting:** list each flight period once in the not-owed audit ([9defc4c](https://github.com/adcontextprotocol/adcp-client-python/commit/9defc4c13f4a32d670d11174c5e2a92cdbf40634))
* **reporting:** make the managed seller pass the SDK's own capability validation ([922fb87](https://github.com/adcontextprotocol/adcp-client-python/commit/922fb8777f8f158f285fa5bd2703b581f25eddec))
* **reporting:** name reporting_revision_id on the not-found answer for an unknown revision ([#1796](https://github.com/adcontextprotocol/adcp-client-python/issues/1796)) ([8cc8818](https://github.com/adcontextprotocol/adcp-client-python/commit/8cc8818a9ecc48e4b364320df0c53daedfd59ece)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **reporting:** read each package offering snapshot from get_media_buys ([131b9ba](https://github.com/adcontextprotocol/adcp-client-python/commit/131b9ba9536755445f13c045500d54f8f5d1007a))
* **reporting:** receipt each materialization once and isolate verifier failures ([b1cc1c4](https://github.com/adcontextprotocol/adcp-client-python/commit/b1cc1c4ba6e2a96e85f937adf872f17118e772a0))
* **reporting:** record the bare inspector code for an unverifiable revision ([cc9b9e0](https://github.com/adcontextprotocol/adcp-client-python/commit/cc9b9e08a577ea52eb2da7e390344088c3c239bd))
* **reporting:** refuse coverage input only where a schedule reads it ([fc370c6](https://github.com/adcontextprotocol/adcp-client-python/commit/fc370c61a7e55f082ac67011fbb2d571828e110a))
* **reporting:** report a failed principal read as a reconcile issue ([d476b42](https://github.com/adcontextprotocol/adcp-client-python/commit/d476b42a721e1545c781ea57c9f1225100dd812c))
* **reporting:** report every owed period before an open revocation as withheld ([e112cc1](https://github.com/adcontextprotocol/adcp-client-python/commit/e112cc11c103fe2febbd71f13007aa3130da3a1c))
* **reporting:** serve gaps in the boundaries of the schedule they removed ([6a41458](https://github.com/adcontextprotocol/adcp-client-python/commit/6a4145829908ad7c235304fb232ad48537889b23))
* **reporting:** validate every kit buyer read except fixture buys ([d69132b](https://github.com/adcontextprotocol/adcp-client-python/commit/d69132b186984cdfffb6d34828424b9173dd9d76))
* **reporting:** count a rejected authorized_at once and refuse buys of the wrong shape ([258b435](https://github.com/adcontextprotocol/adcp-client-python/commit/258b435fa74274ce17c3e09966b3ae42e53736f2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** observe a served account page in one journal write ([5e23835](https://github.com/adcontextprotocol/adcp-client-python/commit/5e23835c3b29465f4faee65b97cf3c1d7304549d)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** observe a served authorization that lists no tasks ([14be044](https://github.com/adcontextprotocol/adcp-client-python/commit/14be0440fbc849e42268310657febe65ee9429f2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** parse wire instants with 1-6 fractional digits on Python 3.10 ([8495b17](https://github.com/adcontextprotocol/adcp-client-python/commit/8495b1788803e990764942ee5d0ff7ece4d0d508)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** run write triggers off the request path and bound platform reads ([a4c9b6b](https://github.com/adcontextprotocol/adcp-client-python/commit/a4c9b6bad811405eb9f4e2e7f017303dcd6d781e)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** serve readback counts the 3.3.0-beta.3 state schema requires ([79e8960](https://github.com/adcontextprotocol/adcp-client-python/commit/79e89606873329977ba16c7df591bd94f7d2e7d7))
* **reporting:** warn on a managed offering whose rows omit account_id ([26f818a](https://github.com/adcontextprotocol/adcp-client-python/commit/26f818a402f717cb3e6d830f1c8d50168b5f6b33))
* **reporting-storage:** read status and capability readiness without the account writer lock ([#1987](https://github.com/adcontextprotocol/adcp-client-python/issues/1987)) ([5cecaa6](https://github.com/adcontextprotocol/adcp-client-python/commit/5cecaa61b043430d84f1df73757a3806990d12dd))
* **reporting-storage:** check for reporting tables in the current schema only ([#1843](https://github.com/adcontextprotocol/adcp-client-python/issues/1843)) ([65d0c54](https://github.com/adcontextprotocol/adcp-client-python/commit/65d0c54e140aedfe6449d59f9a59a414b63268ac)), closes [#1838](https://github.com/adcontextprotocol/adcp-client-python/issues/1838)
* **reporting-storage:** upgrade 0.1.0b4/0.2.0b0 ledgers in place and pin the adcp storage contract ([#1763](https://github.com/adcontextprotocol/adcp-client-python/issues/1763)) ([#1787](https://github.com/adcontextprotocol/adcp-client-python/issues/1787)) ([9cce1ff](https://github.com/adcontextprotocol/adcp-client-python/commit/9cce1ff29cc69261824bfb5c422fe7de7ba9a39d))
* **reporting-storage:** keep adcp free of imports of the storage distribution ([7dc6905](https://github.com/adcontextprotocol/adcp-client-python/commit/7dc6905e75b8d9c4cc346207dc16faaa43dcb115)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **server:** pass HTTP request context to compliance controllers on next ([#1955](https://github.com/adcontextprotocol/adcp-client-python/issues/1955)) ([24b8c4d](https://github.com/adcontextprotocol/adcp-client-python/commit/24b8c4d22b7a194880d8016bc87da76a49a88e13))
* **server:** read the A2A profile's input member, and refuse parameters when the profile is activated ([#1888](https://github.com/adcontextprotocol/adcp-client-python/issues/1888)) ([b78f5a3](https://github.com/adcontextprotocol/adcp-client-python/commit/b78f5a30e0d015cf30bfbd6c78268afaec6cd315))
* **server:** preserve valid creatives in lenient legacy batches on next ([a541585](https://github.com/adcontextprotocol/adcp-client-python/commit/a541585495efb37752be6ce51978e37f14a8be55))
* **server:** return task and workflow handoffs uncached from IdempotencyStore.wrap ([#1794](https://github.com/adcontextprotocol/adcp-client-python/issues/1794)) ([91fe87e](https://github.com/adcontextprotocol/adcp-client-python/commit/91fe87e35195f7884c7ddb6448ab6242d948a6e4)), closes [#1781](https://github.com/adcontextprotocol/adcp-client-python/issues/1781)
* **server:** compact a pinned seller's tools/list and size the client's member bound to the byte budget ([#1701](https://github.com/adcontextprotocol/adcp-client-python/issues/1701)) ([cb2ba54](https://github.com/adcontextprotocol/adcp-client-python/commit/cb2ba54d114e6139201048862948d56992f39059)), closes [#1692](https://github.com/adcontextprotocol/adcp-client-python/issues/1692)
* **server:** let a server's version pin set the release its handlers run on ([#1689](https://github.com/adcontextprotocol/adcp-client-python/issues/1689)) ([24d40e0](https://github.com/adcontextprotocol/adcp-client-python/commit/24d40e0127a0236694f3b261aed74a35fca2c05e))
* **signing:** use public httpcore2 socket option type ([b3cfd65](https://github.com/adcontextprotocol/adcp-client-python/commit/b3cfd6561564f7acb928273764685da3e8de5d96))
* **signing:** match standard Web Bot Auth, and finish the library migration ([#1537](https://github.com/adcontextprotocol/adcp-client-python/issues/1537)) ([09db189](https://github.com/adcontextprotocol/adcp-client-python/commit/09db1893c7b45ca2ca07d6a8db90bb59f05ec089))
* **signing:** use only the directory keys with a valid signature ([#1544](https://github.com/adcontextprotocol/adcp-client-python/issues/1544)) ([56d5e73](https://github.com/adcontextprotocol/adcp-client-python/commit/56d5e7329ff8437933c9cc720520fb78d8427881))
* **signing:** work with http-sf 1.5.0 and http-message-signatures 2.2.0 ([#1568](https://github.com/adcontextprotocol/adcp-client-python/issues/1568)) ([cf97bd2](https://github.com/adcontextprotocol/adcp-client-python/commit/cf97bd26253fcae0c59573bcf33f6f9fb138ee5c))
* **sync:** inherit generated fields on the identity facades and skip the retired generated_poc alias test ([7d8b043](https://github.com/adcontextprotocol/adcp-client-python/commit/7d8b0439e3165ce5d0107a9ba97ae867751bf708))
* **types:** make the domain package roots lazy so a types package imports first in any order ([#1797](https://github.com/adcontextprotocol/adcp-client-python/issues/1797)) ([8331c88](https://github.com/adcontextprotocol/adcp-client-python/commit/8331c88d0a6db6befea155b676872d6503df8e5c)), closes [#1784](https://github.com/adcontextprotocol/adcp-client-python/issues/1784)
* **types:** defer the import-time model rebuilds that cost adcp.client 560 MiB RSS ([#1713](https://github.com/adcontextprotocol/adcp-client-python/issues/1713)) ([ab39d63](https://github.com/adcontextprotocol/adcp-client-python/commit/ab39d63e0333f94fb6879a8419e6680fdf4ccfb4))
* **validation:** keep nested properties named like annotation keywords in MCP schemas ([#1950](https://github.com/adcontextprotocol/adcp-client-python/issues/1950)) ([a381e47](https://github.com/adcontextprotocol/adcp-client-python/commit/a381e47e3ef78469f1a017bd34a7f048a3e98778))
* **version:** retire the 3.3-rc.0 -&gt; 3.3-rc.3 bridge alias ([#1971](https://github.com/adcontextprotocol/adcp-client-python/issues/1971)) ([fcf3525](https://github.com/adcontextprotocol/adcp-client-python/commit/fcf3525e3ad7930255a4b9431f4479fdb9576d98))
* **webhooks:** dispatch async results by task_type and accept schema-valid create_media_buy results ([#2001](https://github.com/adcontextprotocol/adcp-client-python/issues/2001)) ([83eb28e](https://github.com/adcontextprotocol/adcp-client-python/commit/83eb28eedcb7182aca34686abab074c7c68afd2b))
* **webhooks:** comply with challenge schema ([98d6b09](https://github.com/adcontextprotocol/adcp-client-python/commit/98d6b098fa33e40852acb7bc03afbd1088d07fb7))
* **webhooks:** carry the task status on webhook results at 3.3.0-beta.3 ([2a965b6](https://github.com/adcontextprotocol/adcp-client-python/commit/2a965b6fcb0b0f97619853f3e45f8b0d9603193e))
* **webhooks:** drop aggregated_totals from media_buy_delivery webhook results ([#1716](https://github.com/adcontextprotocol/adcp-client-python/issues/1716)) ([875a4fe](https://github.com/adcontextprotocol/adcp-client-python/commit/875a4fed49cba9b92aa92d2007c6c69f3467cc94)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* page get_reporting_status by max_results and size; validate a server's own large responses ([#1967](https://github.com/adcontextprotocol/adcp-client-python/issues/1967)) ([7f89012](https://github.com/adcontextprotocol/adcp-client-python/commit/7f890124458089504909340d4e9ee582cce50c92))
* reporting re-grant chain, adjustment offers and rejected receipts match TS ([#1806](https://github.com/adcontextprotocol/adcp-client-python/issues/1806)) ([7d36906](https://github.com/adcontextprotocol/adcp-client-python/commit/7d369066bdf76a62b2706b11ba65bc02df47af4e))

* **client:** the JSON member bound on agent responses rises from 100,000 to
  524,288 (`adcp._json_bounds.MAX_JSON_MEMBERS`), the 4 MiB response budget
  at eight bytes per member. Keyed JSON — every AdCP task body and every
  JSON Schema in a `tools/list` — cannot average much under eight bytes per
  member (a quoted key, a colon, a value, a separator), so any such document
  inside the byte budget is now inside the member bound too, where 100,000
  was eight times tighter than the byte budget implied and a conforming
  peer's `tools/list` could exceed it at 2.5 MB. It is still a real bound:
  bare-scalar arrays and empty containers (two to three bytes per member)
  are refused at a quarter of what the byte budget alone would admit, and
  the depth bound of 64 is unchanged. `tools/list` deliberately gets the same
  bound as a tool result rather than a larger one: it travels the same
  transport, and a compact listing of every tool is a small fraction of it.
  Inbound webhook and push bodies keep the spec's 100,000
  (`MAX_INBOUND_JSON_MEMBERS`), sized to their 1 MiB cap. Refs #1692.

## 9.x notes (shipped in 9.0.0 through 9.6.x)

These hand-written notes were kept under an "Unreleased" heading during the
9.0 prereleases. Everything below shipped in 9.x (by 9.6.2) and is part of
10.0.0 too; it is not a change between 9.6.x and 10.0.0.

### ⚠ BREAKING CHANGES

* **reporting:** the Reliable Reporting storage implementations ship as a
  separate distribution, `adcp-reporting-storage`, maintained in this
  repository and versioned on its own line (`packages/adcp-reporting-storage`).
  The PostgreSQL ledger, reconciliation, materializer, receipt, feed,
  projection, production, outbox, status, inline-storage and buyer-submission
  stores, the chunked row storage with its filesystem, GCS, S3 and Azure
  providers, the host change feed, period retirement, row migration, the
  caller-ownership migration helpers and `ReliableReportingService.postgres`
  moved out of `adcp.reporting`; the old import paths are gone, with no shims.
  `adcp` keeps the store protocols, the in-memory stores, the producer, the
  handlers, the row encoding and the store-contract errors, and never imports
  the new package. The `adcp[reporting-gcs]`, `[reporting-s3]` and
  `[reporting-azure]` extras are removed; `adcp[pg]` remains for the signing
  and decisioning stores. Install `adcp-reporting-storage[pg]` (plus `gcs`,
  `s3`, `azure`) and import from `adcp_reporting_storage`; the full old-to-new
  table is in [docs/reporting-storage-package-migration.md](docs/reporting-storage-package-migration.md).
  The composition now depends on store protocols
  (`adcp.reporting.production.store.ReportingProductionStore`,
  `adcp.reporting.outbox.durable.ReportingDurableNotificationLedger`,
  `ReportingDurableStatusStore`, `adcp.reporting.ledger.ReportingRowStagingStore`,
  `ReportingSourcePublicationStore`, `ReportingWorkerRetryPolicy`) instead of
  recognizing the PostgreSQL classes by type; `ReliableReportingService` takes
  `staging=`, `seals=` and `initialize_source_storage=`. The public-API
  snapshot now covers `adcp.reporting`, `adcp.reporting.ledger` and
  `adcp_reporting_storage`. Refs #1510, #1490, #1488, #1489.

* **types:** `ProductFormatDeclaration` is a class again — a `Format` subclass
  that reads the root rules of `core/product-format-declaration.json` on every
  validation — rather than an `Annotated` union. Construction,
  `model_validate`, `isinstance` and the `adcp.canonical_formats` projection
  helpers all work on it, and `legacy_format_refs` / `params_as` are reachable;
  `validate_union` and `TypeAdapter` keep working and return the class.
  `get_args()` no longer yields the 16 generated branches and `params` is the
  open bag `Format` declares — read typed parameters with
  `params_as(CanonicalFormatImage)`, or use `LegacyProductFormatDeclaration`
  for the branch union. Enforcement is wider: the root `oneOf` is evaluated as
  well as the `allOf`, so each branch's own schema is graded — a declaration
  such as `{"format_kind": "image", "params": {"width": 300}}` is now refused
  by `image.json`'s size-mode mutex. Refs #1401.

### Features

* **client:** Agent responses are capped at 4 MiB by default on every MCP and
  A2A call path — tool calls, `tools/list`, discovery, the A2A agent card, and
  SSE streams. The budget is enforced while the body is read: an over-cap
  `Content-Length` is refused before the first body byte, decoded (not wire)
  bytes are counted as they arrive, and SSE is capped per event as well as
  cumulatively per call. An oversized response raises the new
  `ADCPResponseTooLargeError` and is never truncated. **This is a behavior
  change for adopters with very large catalogs:** raise
  `AgentConfig.max_response_bytes` for that agent, override one call with
  `TaskOptions(max_response_bytes=...)`, or set
  `AgentConfig.max_response_bytes=None` to opt out entirely. So the decoded
  size stays measurable, the SDK now requests only `gzip`/`deflate` and raises
  the new `ADCPResponseEncodingError` for a response in another content coding.
  MCP's session-lifetime server-push stream is capped per event only, and
  `ADCPClient.from_mcp_client()` sessions are not capped (the caller owns that
  transport). In a multi-agent fan-out an over-cap reply becomes that agent's
  failed `TaskResult` instead of aborting the batch.
  The MCP text-fallback bound follows the same budget: a fixed 1 MiB cap on
  `content[].text` used to be the effective call limit for any server that
  answers with text and no `structuredContent`. **`extract_adcp_success` and
  `extract_adcp_error` now raise `ADCPResponseTooLargeError` where they
  previously returned `None`**, and an over-cap text item surfaces as that
  raised error rather than as `TaskResult(FAILED, "no structured AdCP
  data")` — or, when a later item happened to parse, rather than silently
  vanishing from a call that then succeeded. Both functions take
  `max_response_bytes` (4 MiB default) if you call them directly.
  `ADCPClient.from_mcp_client()` takes it too: an injected session has no
  streaming budget, so this is its only response-size bound. Refs #1503,
  adcontextprotocol/adcp#8190, adcontextprotocol/adcp#8200.

* **auth:** `BearerTokenAuth.resolve_principal` supports sync/async non-bearer
  principal resolution on MCP and A2A using the same metadata-only `AuthRequest`.
  Supplied credential headers always select bearer auth; invalid credentials
  cannot obtain fallback identity. `PrincipalResolverError` provides safe typed
  401/403 denial, resolved identities populate all existing channels, and async
  bearer validators now work on A2A. See [migration and precedence](docs/principal-resolution.md).
  Refs #1304.

### Bug fixes

* **server:** a version-pinned MCP seller — an `adcp_version` pin, or
  `supported_versions`, which pins the server to its newest listed release —
  advertised the *exact* bundled wire schemas in `tools/list`, ignoring
  `schema_mode`. A single `get_products` response resolves about 280
  definitions, and MCP cannot share definitions between tools, so the plain
  eleven-tool seller in #1692 listed 106,250 JSON members (2.5 MB) and every
  SDK 10 client call to it failed with `ADCPResponseTooComplexError` before
  the handler ran, because the MCP client lists tools before each call and
  the client's member bound was 100,000. The default `schema_mode="compact"`
  now compacts the bundled schemas by the rules the unpinned path already
  applied to Pydantic output — every root field with its description and
  rules, every required nested field, every scalar with its constraints, each
  dropped optional nested field re-admitted as `true` — and additionally
  drops nested cross-field rules (`if`/`then`/`else`, `not`), nested `x-`
  metadata, nested `$schema` and definition descriptions, and advertises
  `oneOf` as `anyOf` so a loosened arm can never make a valid response fail
  the client's output-schema check. The issue's seller lists 17,181 members
  (467 KB); every tool the SDK can serve at the largest `supported_versions`
  lists about 74,000 members and 1.9 MB, under half of both buyer bounds, and
  a guard test pins that. `schema_mode="defs"` (and `"inline"`) keep the
  exact bundled schema. The startup size line now reports JSON members as
  well as bytes and warns past half of either bound. Fixes #1692.
* **server:** MCP ``outputSchema`` now honours ``schema_mode`` instead of
  always inlining every ``$ref``. Inlining expands each shared subtree once
  per reference, so ``ListCreativesResponse`` was advertised at 4.8 MB where
  its compact form is 25 KB — and ``examples/seller_agent.py`` served a
  22 MiB ``tools/list`` for 13 tools, which a buyer applying the new 4 MiB
  response budget rejects outright. Output schemas are now compact by
  default, matching input schemas, which have shipped local ``$ref``/``$defs``
  since they were introduced; the reference seller's discovery payload drops
  to 1.29 MiB. Adopters serving clients that do not resolve references keep
  the old shape with ``schema_mode="inline"``. The server also logs its
  ``tools/list`` size at startup and warns past half the buyer budget, and
  ``examples/seller_agent.py`` declares ``advertised_tools``. Refs #1505.

* **signing:** The webhook receiver's `WWW-Authenticate` challenge now carries
  `webhook_target_uri_malformed` instead of rewriting it to
  `webhook_signature_invalid`. A JWKS host that fails DNS resolution in
  `CachingJwksResolver` or `AsyncCachingJwksResolver` now reports the
  transient `request_signature_jwks_unavailable`, not the terminal
  `request_signature_jwks_untrusted`. Refs #1386.

* **auth:** MCP's `allow_unauthenticated` path preserves principal, tenant,
  and metadata established by outer middleware in request state or ContextVars,
  matching A2A. Explicit request state takes precedence, including anonymous
  state. Caller identity headers remain untrusted. Refs #1304 (outer identity).

### Security fixes

* **auth:** MCP and A2A reject conflicting accepted credentials (401),
  including repeated headers; identical decoded duplicates are accepted.
  Empty or malformed accepted headers cannot bypass auth or fall back to an
  alias. Auth diagnostics include reason codes, never credential values or
  validator exception text. During migration, send the same token in every
  accepted carrier, or send only one. Refs #1305.

### Bug Fixes

* **router:** Optional legacy creative and compact lifecycle tools now follow
  child implementation declarations. Eager routers derive the union; lazy and
  registry routers default to none. Sellers exposing these tools should pass
  `optional_methods={"list_creative_formats_legacy", "list_products", ...}` to
  `LazyPlatformRouter` or `TenantRegistry.as_platform()`.

### ⚠ BREAKING CHANGES

* **signing:** Webhook verification emits only the codes the AdCP 3.2.1
  webhook error taxonomy defines. JWKS discovery failures that surfaced as
  `webhook_signature_jwks_unavailable` or `webhook_signature_jwks_untrusted`
  are now `webhook_signature_key_unknown`. An unsigned webhook, or one carrying
  only `Signature` or only `Signature-Input`, is now
  `webhook_signature_header_malformed` (was `webhook_signature_required`), as
  is a duplicated covered component (was
  `webhook_signature_components_unexpected`). `adcp.signing.errors` no longer
  defines `WEBHOOK_SIGNATURE_REQUIRED`, `WEBHOOK_SIGNATURE_COMPONENTS_UNEXPECTED`,
  `WEBHOOK_SIGNATURE_JWKS_UNAVAILABLE` or `WEBHOOK_SIGNATURE_JWKS_UNTRUSTED`;
  match the replacement codes instead, and use the new
  `adcp.signing.errors.WEBHOOK_ERROR_CODES` set for the full list. To keep
  retrying a receiver-side JWKS outage locally, read the new
  `SignatureVerificationError.transient` (or `WebhookOutcome.transient`)
  attribute instead of the code; the precise `request_signature_*` cause stays
  on `exc.__cause__` and in the WARNING log. Refs #1386.

* **server:** Public A2A deployments must configure `allowed_hosts` before
  upgrading. A2A now enforces the same Host/Origin policy as MCP, with a
  loopback-only Host allowlist by default. Requests for other hosts return
  HTTP 421, including AgentCard discovery. Allow only the public hostname
  and any controlled proxy Host values that actually reach the SDK (for
  example, `allowed_hosts=["agent.example.com", "agent.internal:8000"]`).
  Setting a discovery or public URL does not grant trust to its hostname.
  Browser protocol and operational requests need an appropriate
  `allowed_origins` allowlist. Public GET/HEAD discovery accepts any Origin
  and still checks Host; add CORS middleware separately when browsers need
  to read the response. Native requests without Origin continue to work
  when their Host is allowed.
  See [HTTP transport policy](docs/handler-authoring.md#http-host-and-origin-policy)
  for wildcard and port matching rules.

* **types:** Consumer creative and manifest `format_kind` fields remain open
  strings and preserve unknown values. Use string equality and opt into
  `CanonicalFormatKindStr` or `require_canonical_format_kind(vocabulary)` when
  an application boundary needs a closed vocabulary. These helpers do not
  change public consumer defaults. See
  [format-kind migration](docs/canonical-format-kinds-migration.md).

## [9.6.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.6.1...v9.6.2) (2026-11-09)


### Bug Fixes

* **reporting-storage:** let 0.1.x run on an expanded ledger until it is contracted ([#1867](https://github.com/adcontextprotocol/adcp-client-python/issues/1867)) ([915a836](https://github.com/adcontextprotocol/adcp-client-python/commit/915a8369de443aa8d0a0965753a240d843995f18)), closes [#1856](https://github.com/adcontextprotocol/adcp-client-python/issues/1856)
* **reporting-storage:** refuse a ledger upgraded to storage contract 2 with the real remedy ([#1857](https://github.com/adcontextprotocol/adcp-client-python/issues/1857)) ([5eebb53](https://github.com/adcontextprotocol/adcp-client-python/commit/5eebb5386fd09ac23e9727587cc9413ef24fa0af))
* **server:** read the A2A profile's input member, and refuse an activated invocation that carries both members ([#1889](https://github.com/adcontextprotocol/adcp-client-python/issues/1889)) ([e1acde8](https://github.com/adcontextprotocol/adcp-client-python/commit/e1acde847bc82c3404bf443ab84209e12fca8462))

## [9.6.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.6.0...v9.6.1) (2026-11-03)


### Bug Fixes

* **reporting:** isolate handler registrations for each installation ([#1847](https://github.com/adcontextprotocol/adcp-client-python/issues/1847)) ([86302d0](https://github.com/adcontextprotocol/adcp-client-python/commit/86302d09404067410a60d3f9d0f850790038a36f))

## [9.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.5.1...v9.6.0) (2026-11-03)


### Features

* **reporting-storage:** accept 255 character row binding IDs and credential refs ([#1828](https://github.com/adcontextprotocol/adcp-client-python/issues/1828)) ([6bb34df](https://github.com/adcontextprotocol/adcp-client-python/commit/6bb34df00821e11f03aed2a018a0c5a6ccab3cdf))
* **reporting-storage:** collect orphaned row objects by listing with a clone fence ([#1835](https://github.com/adcontextprotocol/adcp-client-python/issues/1835)) ([e004f1b](https://github.com/adcontextprotocol/adcp-client-python/commit/e004f1bc55eff3bc32065a9c785f451af3813f79))
* **reporting-storage:** order the account change feed by xid and seq ([#1827](https://github.com/adcontextprotocol/adcp-client-python/issues/1827)) ([4449bc9](https://github.com/adcontextprotocol/adcp-client-python/commit/4449bc94cdd47900f39e15f5e99a35a9699d0c30))


### Bug Fixes

* **server:** preserve valid creatives in lenient legacy batches ([#1841](https://github.com/adcontextprotocol/adcp-client-python/issues/1841)) ([2bd7751](https://github.com/adcontextprotocol/adcp-client-python/commit/2bd7751cb1312efda5aefc4a11fecdfab0933c9e))


### Performance Improvements

* **reporting-storage:** drop the per-object advisory lock where nothing pairs on it ([#1836](https://github.com/adcontextprotocol/adcp-client-python/issues/1836)) ([536b8f8](https://github.com/adcontextprotocol/adcp-client-python/commit/536b8f870f518e7ceab3c7a1d64aa0b229b75e8e))

## [9.5.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.5.0...v9.5.1) (2026-11-03)


### Bug Fixes

* **ci:** check PR titles without stripping a trailing issue reference ([#1819](https://github.com/adcontextprotocol/adcp-client-python/issues/1819)) ([495593e](https://github.com/adcontextprotocol/adcp-client-python/commit/495593ec319bca75b22174c582fa5417f9730860))

## [9.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.4.0...v9.5.0) (2026-11-02)


### Features

* **decisioning:** let a raised AdcpError reject a request with every error ([#1780](https://github.com/adcontextprotocol/adcp-client-python/issues/1780)) ([#1810](https://github.com/adcontextprotocol/adcp-client-python/issues/1810)) ([272fced](https://github.com/adcontextprotocol/adcp-client-python/commit/272fced52d57632dedf32f2c175cf294100bff63))


### Bug Fixes

* **canonical-formats:** check narrowing on seller-asserted references ([#1758](https://github.com/adcontextprotocol/adcp-client-python/issues/1758)) ([617762e](https://github.com/adcontextprotocol/adcp-client-python/commit/617762e94371b5817f400481bbbc866c760a6a1a))
* **canonical-formats:** read versions from typed legacy formats ([#1757](https://github.com/adcontextprotocol/adcp-client-python/issues/1757)) ([6714203](https://github.com/adcontextprotocol/adcp-client-python/commit/67142036f40e6a68fd9ca3d5c51acaa7bfe402fb))
* **server:** return task and workflow handoffs uncached from IdempotencyStore.wrap ([#1795](https://github.com/adcontextprotocol/adcp-client-python/issues/1795)) ([126f905](https://github.com/adcontextprotocol/adcp-client-python/commit/126f9052ab79399f1e7bab8a53f34e24999ef95e)), closes [#1781](https://github.com/adcontextprotocol/adcp-client-python/issues/1781)
* **types:** make the domain package roots lazy so a types package imports first in any order ([#1798](https://github.com/adcontextprotocol/adcp-client-python/issues/1798)) ([7447d00](https://github.com/adcontextprotocol/adcp-client-python/commit/7447d00ceba97490109c46f0cf2f0ca9d6f8e5f3))

## [9.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.3.1...v9.4.0) (2026-10-31)


### Features

* **adagents:** attribute and verify publisher property claims ([#1719](https://github.com/adcontextprotocol/adcp-client-python/issues/1719)) ([0c0ef92](https://github.com/adcontextprotocol/adcp-client-python/commit/0c0ef92515ec5dfe9d1f045b976194d3d245d4e5))
* **server:** seller helper for wholesale feed versions ([#1718](https://github.com/adcontextprotocol/adcp-client-python/issues/1718)) ([7088ebf](https://github.com/adcontextprotocol/adcp-client-python/commit/7088ebf909852134521ba0ed4796b6f2896a4ad7)), closes [#1676](https://github.com/adcontextprotocol/adcp-client-python/issues/1676)
* **signing:** accept any well-formed adcp_use purpose in keygen ([#1710](https://github.com/adcontextprotocol/adcp-client-python/issues/1710)) ([787cfb2](https://github.com/adcontextprotocol/adcp-client-python/commit/787cfb215cf9207bfef8c28cc34ff0b737cea39b))


### Bug Fixes

* **types:** defer the import-time model rebuilds that cost adcp.client 560 MiB RSS ([#1704](https://github.com/adcontextprotocol/adcp-client-python/issues/1704)) ([aac52ca](https://github.com/adcontextprotocol/adcp-client-python/commit/aac52cac66ecae2d1c2c4e11be23294335a3edd8)), closes [#1694](https://github.com/adcontextprotocol/adcp-client-python/issues/1694)

## [9.3.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.3.0...v9.3.1) (2026-10-29)


### Bug Fixes

* **server:** compact a pinned seller's tools/list so an SDK 10 buyer can call it ([#1702](https://github.com/adcontextprotocol/adcp-client-python/issues/1702)) ([cc11643](https://github.com/adcontextprotocol/adcp-client-python/commit/cc11643352a078b977449f44dcd2d5687ad29bf6)), closes [#1692](https://github.com/adcontextprotocol/adcp-client-python/issues/1692)

## [9.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.2.0...v9.3.0) (2026-10-27)


### Features

* **decisioning:** export media-buy terminal statuses and the observed transition graph ([#1664](https://github.com/adcontextprotocol/adcp-client-python/issues/1664)) ([4b1554e](https://github.com/adcontextprotocol/adcp-client-python/commit/4b1554e14de0e72bf21af8a6a2b3f102a1227a5b)), closes [#1604](https://github.com/adcontextprotocol/adcp-client-python/issues/1604)
* **webhooks:** add PgNotificationOutbox.enqueue_prepared_sync for synchronous business transactions ([#1665](https://github.com/adcontextprotocol/adcp-client-python/issues/1665)) ([e081fe4](https://github.com/adcontextprotocol/adcp-client-python/commit/e081fe431d83c733648921d34ead9420d0cbce4b)), closes [#1607](https://github.com/adcontextprotocol/adcp-client-python/issues/1607)


### Bug Fixes

* **protocol:** adopt signed AdCP 3.2.7 on SDK 9 ([#1657](https://github.com/adcontextprotocol/adcp-client-python/issues/1657)) ([95ed163](https://github.com/adcontextprotocol/adcp-client-python/commit/95ed163d61c40a851997280c647ef8627ada17b0))
* **types:** drop the empty-model arm codegen emits beside a constrained array ([#1658](https://github.com/adcontextprotocol/adcp-client-python/issues/1658)) ([adaf29b](https://github.com/adcontextprotocol/adcp-client-python/commit/adaf29bcb040860d8d4047741735002ea527016f)), closes [#1616](https://github.com/adcontextprotocol/adcp-client-python/issues/1616)
* **webhooks:** send PgWebhookDeliverySupervisor task webhooks and deliver the ones already stuck in the queue ([#1651](https://github.com/adcontextprotocol/adcp-client-python/issues/1651)) ([83a2fe3](https://github.com/adcontextprotocol/adcp-client-python/commit/83a2fe37e8517950c4aa465ad0d5b92a955bf16c))

## [9.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.1.1...v9.2.0) (2026-10-26)


### Features

* **server:** let PrincipalResolverError carry a stable error code ([#1633](https://github.com/adcontextprotocol/adcp-client-python/issues/1633)) ([cf96d57](https://github.com/adcontextprotocol/adcp-client-python/commit/cf96d573ba2240fb5b666dc0f891378f253dfbe4)), closes [#1623](https://github.com/adcontextprotocol/adcp-client-python/issues/1623)


### Bug Fixes

* **adagents:** strip surrounding whitespace in normalize_url ([#1629](https://github.com/adcontextprotocol/adcp-client-python/issues/1629)) ([4e2ae8f](https://github.com/adcontextprotocol/adcp-client-python/commit/4e2ae8fc153a662ec67bbb24ef478621b37570db)), closes [#1624](https://github.com/adcontextprotocol/adcp-client-python/issues/1624)
* **compat:** infer display_tag and every 3.2 asset type from the asset key ([#1628](https://github.com/adcontextprotocol/adcp-client-python/issues/1628)) ([88cf04a](https://github.com/adcontextprotocol/adcp-client-python/commit/88cf04a1cd684595b6ae58712cec42e01590c58f)), closes [#1624](https://github.com/adcontextprotocol/adcp-client-python/issues/1624)
* **compat:** never downgrade into a payload the older schema refuses ([#1630](https://github.com/adcontextprotocol/adcp-client-python/issues/1630)) ([b5234e2](https://github.com/adcontextprotocol/adcp-client-python/commit/b5234e221b539abb7c6797aa278e9c2874ea38fa))
* **decisioning:** project ADCPTaskError from platform methods to its own wire error ([#1632](https://github.com/adcontextprotocol/adcp-client-python/issues/1632)) ([7b95b26](https://github.com/adcontextprotocol/adcp-client-python/commit/7b95b26f0d61b1b35edaae1d192f8f74adc40289)), closes [#1622](https://github.com/adcontextprotocol/adcp-client-python/issues/1622)
* **reporting:** classify pending status and owed history as transient, unresolved references as REFERENCE_NOT_FOUND ([#1631](https://github.com/adcontextprotocol/adcp-client-python/issues/1631)) ([a2ec81c](https://github.com/adcontextprotocol/adcp-client-python/commit/a2ec81c0679042c0a3cb0a0779d03df53311e174)), closes [#1618](https://github.com/adcontextprotocol/adcp-client-python/issues/1618)
* **testing:** stop build_all_models hanging after a generated_poc alias import ([#1626](https://github.com/adcontextprotocol/adcp-client-python/issues/1626)) ([6f61234](https://github.com/adcontextprotocol/adcp-client-python/commit/6f61234cc2717e5e9cff2a824b28d3eb480af6f8)), closes [#1619](https://github.com/adcontextprotocol/adcp-client-python/issues/1619)
* **types:** inherit the generated field on every hand-written redeclaration ([#1625](https://github.com/adcontextprotocol/adcp-client-python/issues/1625)) ([6e0ed68](https://github.com/adcontextprotocol/adcp-client-python/commit/6e0ed688e16c3be94fb117fef5157b4cda08a136))

## [9.1.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.1.0...v9.1.1) (2026-10-25)


### Bug Fixes

* **compat:** log server-side conversion losses at DEBUG with one INFO summary ([#1609](https://github.com/adcontextprotocol/adcp-client-python/issues/1609)) ([f7e4f3a](https://github.com/adcontextprotocol/adcp-client-python/commit/f7e4f3a5f1c8acba40072df0af377927a0af74ec))

## [9.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0...v9.1.0) (2026-10-25)


### Features

* **media-buy:** persist and echo create context on get_media_buys ([#1600](https://github.com/adcontextprotocol/adcp-client-python/issues/1600)) ([4083dc5](https://github.com/adcontextprotocol/adcp-client-python/commit/4083dc52702ddd1d20aa840dd4265bf61dd75ddd)), closes [#1575](https://github.com/adcontextprotocol/adcp-client-python/issues/1575)


### Bug Fixes

* **a2a:** echo request context on unknown-skill and unexpected-error tasks ([#1597](https://github.com/adcontextprotocol/adcp-client-python/issues/1597)) ([7b44d8d](https://github.com/adcontextprotocol/adcp-client-python/commit/7b44d8d5d1627f98fede0ed5660ab3d804f230bd)), closes [#1573](https://github.com/adcontextprotocol/adcp-client-python/issues/1573)
* **a2a:** keep integers integral in echoed context across the protobuf Struct ([#1594](https://github.com/adcontextprotocol/adcp-client-python/issues/1594)) ([bf6d966](https://github.com/adcontextprotocol/adcp-client-python/commit/bf6d96641910ccdaa2e2b95bf7965a564c9e1d9b)), closes [#1572](https://github.com/adcontextprotocol/adcp-client-python/issues/1572)
* **reporting-storage:** surface ownership migration errors from startup ([51365c9](https://github.com/adcontextprotocol/adcp-client-python/commit/51365c9715c3b74c11b3353991525af93d04f392))
* **reporting:** name the cause of a reporting startup failure ([a202a3c](https://github.com/adcontextprotocol/adcp-client-python/commit/a202a3cbeb41ce6f89dcac8db943a0a0f9d72da3)), closes [#1561](https://github.com/adcontextprotocol/adcp-client-python/issues/1561)
* **server:** mirror a raised AdcpError into the payload errors array ([#1592](https://github.com/adcontextprotocol/adcp-client-python/issues/1592)) ([cd0319b](https://github.com/adcontextprotocol/adcp-client-python/commit/cd0319b57d27ab8bbb06ddb091537645dadf887b)), closes [#1558](https://github.com/adcontextprotocol/adcp-client-python/issues/1558)
* **targeting:** bridge package forecast request inputs ([#1598](https://github.com/adcontextprotocol/adcp-client-python/issues/1598)) ([7cd667f](https://github.com/adcontextprotocol/adcp-client-python/commit/7cd667f9e134d958aadffadef1420d0c91c941ef))
* **tasks:** echo the poll's own context on tasks/get ([#1599](https://github.com/adcontextprotocol/adcp-client-python/issues/1599)) ([f1f7593](https://github.com/adcontextprotocol/adcp-client-python/commit/f1f75930152510de374d98bd286f2462af2100bb)), closes [#1574](https://github.com/adcontextprotocol/adcp-client-python/issues/1574)
* **types:** inherit the generated creatives ceiling on PackageRequest ([#1579](https://github.com/adcontextprotocol/adcp-client-python/issues/1579)) ([6f13ce0](https://github.com/adcontextprotocol/adcp-client-python/commit/6f13ce07e69bc24de23ce63b97958875f6866cc7))
* **types:** leave unset optional fields off the wire from any parent ([#1591](https://github.com/adcontextprotocol/adcp-client-python/issues/1591)) ([1086cd9](https://github.com/adcontextprotocol/adcp-client-python/commit/1086cd90f70e760873b445f15db5cdcb0d8aeeed)), closes [#1587](https://github.com/adcontextprotocol/adcp-client-python/issues/1587)

## [9.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0-beta.4...v9.0.0) (2026-10-24)


### ⚠ BREAKING CHANGES

* **reporting:** the PostgreSQL reporting stores, the row storage providers, the change feed, the ownership-migration helpers and `ReliableReportingService.postgres` leave `adcp`; install `adcp-reporting-storage[pg]` (plus `gcs`/`s3`/`azure`) and import them from `adcp_reporting_storage`. The `adcp[reporting-gcs]`, `[reporting-s3]` and `[reporting-azure]` extras are removed. See docs/reporting-storage-package-migration.md.
* **codegen:** a JSON document carrying `null` for an optional property whose schema does not admit `null` is now refused by `model_validate_json` and `TypeAdapter.validate_json`, and the published JSON Schema of such a property has no null arm. A Python `None` is still accepted. JSON produced with `exclude_none=False` must be read back in Python mode (`model_validate(json.loads(...))`).
* **types:** SyncCreativesRequest.creatives is now list[CreativeAsset] | None. Handlers must guard it before iteration or use request.creatives or [] for assignment-only requests.
* **compat:** server handlers receive requests already upgraded to the latest supported minor. A 3.1 buyer's request reaches the handler as `adcp_version: "3.2"`, so reading the version from handler params, including `resolve_requested_adcp_version(params)`, returns the served version, not the buyer's. Read `ToolContext.resolved_adcp_version` for the buyer's negotiated version, and answer in the latest shapes; the SDK converts the response down. Listed after release; see docs/cross-version-conversion.md. ([#1559](https://github.com/adcontextprotocol/adcp-client-python/issues/1559))

### chore

* **release:** leave the beta channel for SDK 9.0.0 GA ([#1567](https://github.com/adcontextprotocol/adcp-client-python/issues/1567)) ([4e9c123](https://github.com/adcontextprotocol/adcp-client-python/commit/4e9c1231600335bb45acada61523050b77dccfc5))


### Features

* **compat:** negotiate and translate AdCP minor versions ([#1559](https://github.com/adcontextprotocol/adcp-client-python/issues/1559)) ([31d7217](https://github.com/adcontextprotocol/adcp-client-python/commit/31d7217e81533e6513cfe4ab28441abb0ed3db77))
* **reporting:** ship the Reliable Reporting storage as adcp-reporting-storage ([#1557](https://github.com/adcontextprotocol/adcp-client-python/issues/1557)) ([d59eee9](https://github.com/adcontextprotocol/adcp-client-python/commit/d59eee9da4d246557bfacf42119729e1d68e78a7))
* **reporting:** sync empty-ledger replacement and owned-ledger rollback for 9.0 adopters ([#1554](https://github.com/adcontextprotocol/adcp-client-python/issues/1554)) ([38d046a](https://github.com/adcontextprotocol/adcp-client-python/commit/38d046a809bab9c684d8c0cac761f8d59a50072d))


### Bug Fixes

* **canonical-formats:** compare every parameter a format reference declares ([#1518](https://github.com/adcontextprotocol/adcp-client-python/issues/1518)) ([d073712](https://github.com/adcontextprotocol/adcp-client-python/commit/d0737127b94b58355221c3ab9b1e7353e66ac2d6)), closes [#1517](https://github.com/adcontextprotocol/adcp-client-python/issues/1517)
* **canonical-formats:** read an omitted pixel_ratio as 1x on the supported side too ([#1553](https://github.com/adcontextprotocol/adcp-client-python/issues/1553)) ([b07adbc](https://github.com/adcontextprotocol/adcp-client-python/commit/b07adbc59c66cef8a7ada8189ab7739fc77c7733))
* **codegen:** refuse a JSON null on optional properties whose schema forbids one ([#1555](https://github.com/adcontextprotocol/adcp-client-python/issues/1555)) ([a40c2f0](https://github.com/adcontextprotocol/adcp-client-python/commit/a40c2f0a71f9110cedc844f125630d3055e209f4))
* **governance:** require crit markers with their claims, and run the signing tests CI skips ([#1539](https://github.com/adcontextprotocol/adcp-client-python/issues/1539)) ([15c85cf](https://github.com/adcontextprotocol/adcp-client-python/commit/15c85cf6e5de6b1b401c688d3e3e8470a47ba449))
* **release:** tighten V9 reporting and CI readiness checks ([#1550](https://github.com/adcontextprotocol/adcp-client-python/issues/1550)) ([41c2be7](https://github.com/adcontextprotocol/adcp-client-python/commit/41c2be73e6851264f71edbab13fcd801d2a94454)), closes [#1383](https://github.com/adcontextprotocol/adcp-client-python/issues/1383) [#1493](https://github.com/adcontextprotocol/adcp-client-python/issues/1493)
* **types:** allow assignment-only creative syncs ([81c2a8b](https://github.com/adcontextprotocol/adcp-client-python/commit/81c2a8b2b0fb221fff3d5d8ddcb96c673b9fbe68)), closes [#1545](https://github.com/adcontextprotocol/adcp-client-python/issues/1545)
* **types:** generate the open asset unions, and derive the vocabulary they route by ([#1501](https://github.com/adcontextprotocol/adcp-client-python/issues/1501)) ([30a72ee](https://github.com/adcontextprotocol/adcp-client-python/commit/30a72ee2a409bccb53fe961816584bdea2518f70))
* **types:** inherit the generated constraints on the canonical creatives field ([#1548](https://github.com/adcontextprotocol/adcp-client-python/issues/1548)) ([69a0f6b](https://github.com/adcontextprotocol/adcp-client-python/commit/69a0f6b9525b400b17b25c1b18294a4650c56afb))
* **types:** refuse a JSON null on reporting_webhook.operation_id too ([#1570](https://github.com/adcontextprotocol/adcp-client-python/issues/1570)) ([9e238f3](https://github.com/adcontextprotocol/adcp-client-python/commit/9e238f34f75870d4d27b07156e26093a11b30151))
* **webhooks:** echo reporting_webhook.operation_id on scheduled delivery reports ([#1552](https://github.com/adcontextprotocol/adcp-client-python/issues/1552)) ([0bac033](https://github.com/adcontextprotocol/adcp-client-python/commit/0bac033511d5b73908f2720d670b84a2642d2dba)), closes [#1092](https://github.com/adcontextprotocol/adcp-client-python/issues/1092)

## [9.0.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0-beta.3...v9.0.0-beta.4) (2026-10-18)


### ⚠ BREAKING CHANGES

* **reporting:** row storage tables, provider inputs and locators are renamed to the AdCP names above, REPORTING_ROW_ENCODING_V1 is replaced by REPORTING_ROW_FORMAT_V1 and REPORTING_ROW_ALGORITHM_V1, and {period_date} renders the source timezone date as YYYY-MM-DD instead of the UTC date as yyyy/MM/dd, and a custom key template without {revision_key} is refused unless its binding is read_only. create_schema migrates existing databases; stop older writers first.

### Features

* **client:** cap agent response size by default ([#1504](https://github.com/adcontextprotocol/adcp-client-python/issues/1504)) ([d5195a9](https://github.com/adcontextprotocol/adcp-client-python/commit/d5195a9525239124416741808addcbcf0f0a8a98))
* **identity:** add experimental AdCP 3.3 agent identity ([#1502](https://github.com/adcontextprotocol/adcp-client-python/issues/1502)) ([3961d1c](https://github.com/adcontextprotocol/adcp-client-python/commit/3961d1cf7a235c4d45673370521b1aec9bc4c496))
* **property-lists:** unify resolution and validate seller inventory ([#1532](https://github.com/adcontextprotocol/adcp-client-python/issues/1532)) ([734bf3a](https://github.com/adcontextprotocol/adcp-client-python/commit/734bf3acde31fb1ea7b96867710c08087384737d))
* **reporting:** add current-revision host reads ([#1473](https://github.com/adcontextprotocol/adcp-client-python/issues/1473)) ([13ca2c5](https://github.com/adcontextprotocol/adcp-client-python/commit/13ca2c502818777bf1eef2f2cd5e8bfbac196dcf))
* **reporting:** add GCS, S3 and Azure Blob row providers ([#1468](https://github.com/adcontextprotocol/adcp-client-python/issues/1468)) ([fde127d](https://github.com/adcontextprotocol/adcp-client-python/commit/fde127db8992bc6f62303ebbfcbf8f0617be33f4))
* **reporting:** add the shared host change feed and registered consumers ([#1472](https://github.com/adcontextprotocol/adcp-client-python/issues/1472)) ([b7012e0](https://github.com/adcontextprotocol/adcp-client-python/commit/b7012e05591f3e7823314ab39d65cb1cc723324a))
* **reporting:** align row storage with AdCP stored names and the period date rule ([#1485](https://github.com/adcontextprotocol/adcp-client-python/issues/1485)) ([47084e8](https://github.com/adcontextprotocol/adcp-client-python/commit/47084e83a4a2cfd879db4127e26c3fb54fd73dd8))
* **reporting:** migrate legacy inline rows to verified chunks ([#1466](https://github.com/adcontextprotocol/adcp-client-python/issues/1466)) ([bf7e3a6](https://github.com/adcontextprotocol/adcp-client-python/commit/bf7e3a62b38975ed037bc8dbd440bfb2ebe440d4))
* **reporting:** retire expired periods with tombstones and holds ([#1474](https://github.com/adcontextprotocol/adcp-client-python/issues/1474)) ([c527b18](https://github.com/adcontextprotocol/adcp-client-python/commit/c527b1866bf544ca0926eb844b316136a2172a5c))
* **reporting:** schedule retention in the production worker ([#1476](https://github.com/adcontextprotocol/adcp-client-python/issues/1476)) ([5c23598](https://github.com/adcontextprotocol/adcp-client-python/commit/5c23598b420725987c3ed0f79c923ead19f1d6be))
* **reporting:** store revision rows as verified chunks in PostgreSQL ([#1464](https://github.com/adcontextprotocol/adcp-client-python/issues/1464)) ([54a133e](https://github.com/adcontextprotocol/adcp-client-python/commit/54a133ed8e1723e20f1d575b68af88e214afede3))
* **reporting:** sweep abandoned uploads and prune expired row sets ([#1469](https://github.com/adcontextprotocol/adcp-client-python/issues/1469)) ([e32daba](https://github.com/adcontextprotocol/adcp-client-python/commit/e32daba5c78b5c49ebeee25730b42acb0a1c72d6))
* **reporting:** write row chunks to object storage with fenced uploads ([#1467](https://github.com/adcontextprotocol/adcp-client-python/issues/1467)) ([83f62c9](https://github.com/adcontextprotocol/adcp-client-python/commit/83f62c9bcef7cca65abae376fe796e6df13eb064))


### Bug Fixes

* **protocol:** adopt signed AdCP 3.2.4 on SDK 9 beta ([#1479](https://github.com/adcontextprotocol/adcp-client-python/issues/1479)) ([0ad2a8f](https://github.com/adcontextprotocol/adcp-client-python/commit/0ad2a8fae218ae927b75ed6ac38ddb5107822350))
* **reporting:** answer unreadable exact revision reads with SERVICE_UNAVAILABLE ([#1471](https://github.com/adcontextprotocol/adcp-client-python/issues/1471)) ([623b2c1](https://github.com/adcontextprotocol/adcp-client-python/commit/623b2c1603d2c59dc3d5429f7e44c469a3550fcb))
* **reporting:** keep feed consumer checkpoints forward-only ([#1515](https://github.com/adcontextprotocol/adcp-client-python/issues/1515)) ([0de3f57](https://github.com/adcontextprotocol/adcp-client-python/commit/0de3f57c7e3a434c6d774e880663ca8c4908841c)), closes [#1509](https://github.com/adcontextprotocol/adcp-client-python/issues/1509)
* **reporting:** keep retention moving past stuck work and make it visible ([#1482](https://github.com/adcontextprotocol/adcp-client-python/issues/1482)) ([4623104](https://github.com/adcontextprotocol/adcp-client-python/commit/462310439d05b92cdfe510b9aac571a8a9f28f0c))
* **reporting:** reject a change page that crossed a concurrent prune ([#1516](https://github.com/adcontextprotocol/adcp-client-python/issues/1516)) ([73d1261](https://github.com/adcontextprotocol/adcp-client-python/commit/73d12611effa9adeb8a588992428a60864e6a006)), closes [#1508](https://github.com/adcontextprotocol/adcp-client-python/issues/1508)
* **reporting:** truncate account feed pages at the first in-flight change and match JS backoff ([#1483](https://github.com/adcontextprotocol/adcp-client-python/issues/1483)) ([21f4216](https://github.com/adcontextprotocol/adcp-client-python/commit/21f4216addc5e39f30b076288889b57f8d1cb455))
* **server:** advertise compact output schemas so discovery is servable ([#1507](https://github.com/adcontextprotocol/adcp-client-python/issues/1507)) ([d908aaa](https://github.com/adcontextprotocol/adcp-client-python/commit/d908aaa98caa88e5b0cd992037eb5010dc009da1))
* **server:** collect stranded defs, memoize the escape hatch, soften a claim ([#1513](https://github.com/adcontextprotocol/adcp-client-python/issues/1513)) ([fc285b0](https://github.com/adcontextprotocol/adcp-client-python/commit/fc285b057406f0e715412d1d53bb86a281503fb2)), closes [#1507](https://github.com/adcontextprotocol/adcp-client-python/issues/1507)
* **types:** model macro_resolution_capabilities on Format ([#1505](https://github.com/adcontextprotocol/adcp-client-python/issues/1505)) ([eb66de8](https://github.com/adcontextprotocol/adcp-client-python/commit/eb66de84c7445abe0de185947d886290b08eb14f))
* **types:** preserve custom targeting validation errors ([#1484](https://github.com/adcontextprotocol/adcp-client-python/issues/1484)) ([275e520](https://github.com/adcontextprotocol/adcp-client-python/commit/275e520822eaa280f28965ade8e20085f78cfd57))


### Performance Improvements

* **types:** reduce canonical creative serialization overhead ([#1521](https://github.com/adcontextprotocol/adcp-client-python/issues/1521)) ([bde770b](https://github.com/adcontextprotocol/adcp-client-python/commit/bde770b76ab9c07fd6e8bb11394dd868ddb09984))


### Reverts

* move experimental AdCP 3.3 identity from main to next ([#1534](https://github.com/adcontextprotocol/adcp-client-python/issues/1534)) ([1e6d4b9](https://github.com/adcontextprotocol/adcp-client-python/commit/1e6d4b99b5340a5862e2429425354a1b70c27e48))

## [9.0.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0-beta.2...v9.0.0-beta.3) (2026-10-10)


### ⚠ BREAKING CHANGES

* **types:** `adcp.types.ProductFormatDeclaration` is a class again rather than an `Annotated` union, so `get_args()` on it no longer yields the 16 generated branches and `params` is the open bag `Format` declares rather than a typed canonical model — use `params_as(CanonicalFormatImage)` for typed parameters, or `LegacyProductFormatDeclaration` for the union. `validate_union` and `TypeAdapter` continue to work and now return the class.
* **signing:** `canonicalize_target_uri` returns `https://host/` for an authority-only URL where it returned `https://host`, so the `@target-uri` signature base changes for the bare-authority, non-default-port, IPv6-literal, default-port and trailing-`?` spellings. A signer on this release and a verifier on an earlier one derive different bases for the same request, and verification fails with `request_signature_invalid`. Dial signed clients at the explicit root path -- `https://host/` canonicalizes the same way before and after, so both ends can then upgrade in any order -- or move an agent URL you cannot respell with its verifier in one window, or hold the affected operation at `warn_for` across that window. Identifier matching on `adagents.json`, `brand.json`, TMP `seller_agent.agent_url`, `format-id.agent_url` and the governance issuer only becomes more permissive: the two spellings converge, so a lookup that refused before can now succeed and none that matched stops matching. Migration note: `MIGRATION_v8_to_v9.md` and `docs/request-signing-migration.md` section 6.

### Features

* **reporting:** add canonical JSONL row encoding for shared row storage ([#1458](https://github.com/adcontextprotocol/adcp-client-python/issues/1458)) ([800125b](https://github.com/adcontextprotocol/adcp-client-python/commit/800125b5441c1c755d875bc8dcbb360cea8061af))
* **reporting:** bind protocol-shape control totals in new revisions ([#1459](https://github.com/adcontextprotocol/adcp-client-python/issues/1459)) ([2565230](https://github.com/adcontextprotocol/adcp-client-python/commit/25652304cca11d6fcd75b6b7f2f40c35c733f906))


### Bug Fixes

* **codegen:** name the JSON Schema keyword an injected check enforces ([#1435](https://github.com/adcontextprotocol/adcp-client-python/issues/1435)) ([9e5c42d](https://github.com/adcontextprotocol/adcp-client-python/commit/9e5c42dfef4e51c1b99162d27083632e5e808542))
* **release:** preserve beta validation and document adoption contracts ([#1461](https://github.com/adcontextprotocol/adcp-client-python/issues/1461)) ([6d632dd](https://github.com/adcontextprotocol/adcp-client-python/commit/6d632dda5bc032ca67c04f37fe4071a6b0fd5f84))
* **signing:** apply canonicalization step 5 whatever the query does ([#1456](https://github.com/adcontextprotocol/adcp-client-python/issues/1456)) ([0830b4e](https://github.com/adcontextprotocol/adcp-client-python/commit/0830b4e2262435ca7b66c256288a1657f3f51dfd))
* **types:** keep ProductFormatDeclaration a class, graded from its schema ([#1447](https://github.com/adcontextprotocol/adcp-client-python/issues/1447)) ([23eb355](https://github.com/adcontextprotocol/adcp-client-python/commit/23eb35545d6f31f93af8a67fc031e06b55fae9e2)), closes [#1401](https://github.com/adcontextprotocol/adcp-client-python/issues/1401)
* **types:** preserve geographic place system map keys ([#1451](https://github.com/adcontextprotocol/adcp-client-python/issues/1451)) ([2a58bf7](https://github.com/adcontextprotocol/adcp-client-python/commit/2a58bf7a9ba645a0f4bad769301c978646ea5440))
* **validation:** sync signed 3.1.27 macro URL schemas ([#1454](https://github.com/adcontextprotocol/adcp-client-python/issues/1454)) ([7d610e1](https://github.com/adcontextprotocol/adcp-client-python/commit/7d610e1ae1f6aedd5b9290857052e86c209b634c))

## [9.0.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0-beta.1...v9.0.0-beta.2) (2026-10-07)

### Migration notes

See [Migrating from SDK 8 to 9](MIGRATION_v8_to_v9.md) before upgrading.

* `ProductFormatDeclaration` now names the 16-branch authoring union. Validate
  it with `validate_union` or `TypeAdapter`; use `Format` for open consumer
  parsing and projection helpers.
* Source requests and manifests bind `identity.consumer_id` to the obligation
  owner. Retained ownerless evidence keeps its canonical hashes. An active
  owned generation cannot replay an ownerless or differently owned frozen
  acquisition; reconcile that state and create a new generation.
* First automatic reads spread after actual offering readiness within a window
  of up to five minutes by default, bounded by delivery/recovery headroom,
  period length and cadence. Set `read_jitter_window=timedelta(0)` on the
  producer, Core service or `ReportingProductionOptions` to opt out.
* Strict format-kind helpers are opt-in; consumer fields remain open strings.
* `supported_versions` restricts each server's dispatch and advertisement.
  Public GET/HEAD discovery accepts foreign Origins while retaining Host
  checks; browser CORS remains separately configured.


### Features

* **reporting:** replace verified empty legacy ledgers atomically ([0f41faa](https://github.com/adcontextprotocol/adcp-client-python/commit/0f41faa59be370c758266809395123851fc78208))
* **reporting:** spread initial source reads across worker turns ([c310a2c](https://github.com/adcontextprotocol/adcp-client-python/commit/c310a2cfb16e7e3aefa8f016cc10ee015fbfa011))
* **server:** select served protocol versions per instance ([ece1f17](https://github.com/adcontextprotocol/adcp-client-python/commit/ece1f17b546d10d71521a901515218b51a8e8072))
* **types:** add cached union and strict format-kind validation helpers ([2efd14f](https://github.com/adcontextprotocol/adcp-client-python/commit/2efd14f344c689a9a4c5b6b5d6878ee531e27510))


### Bug Fixes

* **docs:** skip removed-type modules during API documentation builds ([#1428](https://github.com/adcontextprotocol/adcp-client-python/issues/1428)) ([a3ad8a7](https://github.com/adcontextprotocol/adcp-client-python/commit/a3ad8a76bbcbb11f3e05acf8d32dead9aecde092))
* **migrate:** rewrite generated_poc imports to adcp.types.domains, split-aware ([#1420](https://github.com/adcontextprotocol/adcp-client-python/issues/1420)) ([62a972e](https://github.com/adcontextprotocol/adcp-client-python/commit/62a972e8f1daaa31244c52edfb8066dc120909a2))
* **reporting:** bind source consumers and stagger automatic reads ([c299d42](https://github.com/adcontextprotocol/adcp-client-python/commit/c299d42412aa4436b91121f0ad3841a19729b69a))
* **reporting:** bind source consumers and stagger automatic reads ([#1445](https://github.com/adcontextprotocol/adcp-client-python/issues/1445)) ([c299d42](https://github.com/adcontextprotocol/adcp-client-python/commit/c299d42412aa4436b91121f0ad3841a19729b69a))
* **reporting:** bind source requests to their authenticated consumer ([65e6c8d](https://github.com/adcontextprotocol/adcp-client-python/commit/65e6c8d3bbbc01dcf4d1950c25dec932a84ad53b))
* **reporting:** integrate consumer ownership and automatic read timing ([f52b82b](https://github.com/adcontextprotocol/adcp-client-python/commit/f52b82b356613d5f77d3a7031eecf2182d10b96d))
* **reporting:** integrate recovery retry isolation with source scheduling ([f32686b](https://github.com/adcontextprotocol/adcp-client-python/commit/f32686bfb84e8e565b10e432d0d8652e9e41326b))
* **reporting:** isolate account initialization and recovery failures ([2704d0f](https://github.com/adcontextprotocol/adcp-client-python/commit/2704d0f5f1e92d2b0c2992d22b66e2b01be28533))
* **reporting:** isolate account initialization and recovery failures ([#1405](https://github.com/adcontextprotocol/adcp-client-python/issues/1405)) ([2704d0f](https://github.com/adcontextprotocol/adcp-client-python/commit/2704d0f5f1e92d2b0c2992d22b66e2b01be28533))
* **reporting:** isolate complete queued binding attempts ([36aee4c](https://github.com/adcontextprotocol/adcp-client-python/commit/36aee4c27378d0f61013749a4bd6666d23523fa4))
* **reporting:** isolate invalid contexts during recovery retries ([48bd5bb](https://github.com/adcontextprotocol/adcp-client-python/commit/48bd5bb9ee26260b9cb5dd3077c5342e52b66f85))
* **reporting:** preserve the stopped-worker migration diagnostic ([235d36d](https://github.com/adcontextprotocol/adcp-client-python/commit/235d36d3edc8224d90c215217b46e41b5a651c83))
* **reporting:** preserve worker recovery and frozen SDK fixtures ([fe7f27a](https://github.com/adcontextprotocol/adcp-client-python/commit/fe7f27afb5a0ef045e982712d2ba1fbc4b84ed1c))
* **reporting:** use the frozen acquisition offering readiness ([a2d45a7](https://github.com/adcontextprotocol/adcp-client-python/commit/a2d45a7635207697578a769098d3ab5d96d057aa))
* **reporting:** wait for declared source availability before acquisition ([#1406](https://github.com/adcontextprotocol/adcp-client-python/issues/1406)) ([90e5d3a](https://github.com/adcontextprotocol/adcp-client-python/commit/90e5d3aca964a05a7ce45c5e3811d9582d72a7c3))
* **sdk:** address SDK 9 GA type and server migration gaps ([fe27084](https://github.com/adcontextprotocol/adcp-client-python/commit/fe2708462d0fb158e7c78c9fd07b36329e19f109))
* **sdk:** address SDK 9 GA type and server migration gaps ([#1443](https://github.com/adcontextprotocol/adcp-client-python/issues/1443)) ([fe27084](https://github.com/adcontextprotocol/adcp-client-python/commit/fe2708462d0fb158e7c78c9fd07b36329e19f109))
* **server:** allow cross-origin public discovery reads ([11c6019](https://github.com/adcontextprotocol/adcp-client-python/commit/11c601908c1aa04720f8fd2736ebbd35e267834e))
* **types:** declare the canonical list overrides precisely for every checker ([#1419](https://github.com/adcontextprotocol/adcp-client-python/issues/1419)) ([43910ce](https://github.com/adcontextprotocol/adcp-client-python/commit/43910ce9fe22ca87e6b2e79dc549f4bf31198a19))
* **validation:** isolate cached validators across threads ([#1442](https://github.com/adcontextprotocol/adcp-client-python/issues/1442)) ([b83a0c5](https://github.com/adcontextprotocol/adcp-client-python/commit/b83a0c50e8d39a3bb97c53648ea7f4b351dffbe4))

## [9.0.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0...v9.0.0-beta.1) (2026-10-06)


### ⚠ BREAKING CHANGES

* **types:** public canonical creative models are real subclasses of the generated classes they refine, and canonical_creative.pyi is deleted, so mypy now enforces previously hidden required fields (ListCreativesResponse requires query_summary and pagination) and generated validators now apply (CreativeManifest requires format_id or format_kind)
* **types:** format_kind and format_kinds are open str on every generated and canonical model and no value is refused; compare with == instead of `is CanonicalFormatKind.x` and check the vocabulary with adcp.types.is_canonical_format_kind
* **types:** adcp_version and adcp_major_version are plain str and int on AcceptProposalRequest, BuyProductsRequest, ControlMediaBuyRequest, DeclineProposalsRequest, ListProductsRequest, RefineProposalsRequest, RequestProposalsRequest and SyncReportingStatusRequest (drop .root), and every task request and response gains AdcpRequest or AdcpResponse as its first base
* **codegen:** generated models are defined at adcp.types.domains.<domain>.<schema>, and adcp.types.generated_poc.* is now a deprecated alias of the same module objects (DeprecationWarning, removed in v10); migrate with the prefix rename adcp.types.generated_poc. -> adcp.types.domains.
* **codegen:** the 224 generated types whose JSON Schema root is a scalar, 18 of them exported from adcp, are str/int/float subclasses instead of RootModel subclasses. Two consequences for callers.
* **types:** the 224 generated types whose JSON Schema root is a scalar, 18 of them exported from adcp, are str/int/float subclasses instead of RootModel subclasses. Two consequences for callers.
* **codegen:** the 224 generated types whose JSON Schema root is a scalar, 18 of them exported from adcp, are str/int/float subclasses instead of RootModel subclasses. Two consequences for callers.
* **types:** the 224 generated types whose JSON Schema root is a scalar, 18 of them exported from adcp, are str/int/float subclasses instead of RootModel subclasses. Two consequences for callers.
* **codegen:** 42 generated models reject documents they previously accepted. Each rejection is a document the model's own JSON Schema rejects. Code that constructs one of these models without any of its root required groups raises `ValidationError` where it previously returned a model with every group field `None`.
* **signing:** Webhook verification no longer emits `webhook_signature_jwks_unavailable`, `webhook_signature_jwks_untrusted`, `webhook_signature_required` or `webhook_signature_components_unexpected`; JWKS discovery failures are now `webhook_signature_key_unknown`, and an unsigned webhook (or one carrying only `Signature` or only `Signature-Input`) or a duplicated covered component is now `webhook_signature_header_malformed`. `adcp.signing.errors` no longer defines `WEBHOOK_SIGNATURE_JWKS_UNAVAILABLE`, `WEBHOOK_SIGNATURE_JWKS_UNTRUSTED`, `WEBHOOK_SIGNATURE_REQUIRED` or `WEBHOOK_SIGNATURE_COMPONENTS_UNEXPECTED`: match `WEBHOOK_SIGNATURE_KEY_UNKNOWN` / `WEBHOOK_SIGNATURE_HEADER_MALFORMED` instead, use `WEBHOOK_ERROR_CODES` for the full list, and to keep retrying a receiver-side JWKS outage read `SignatureVerificationError.transient` (or `WebhookOutcome.transient`) rather than the code; the precise `request_signature_*` cause remains on `exc.__cause__` and in the WARNING log.
* **validation:** generated models validate `boolean`, `integer` and `number` fields strictly. A payload relying on pydantic's lax coercion — `"yes"` or `1` for a boolean, `"1"` or `true` for an integer, `"1"` for a number — now raises `ValidationError` instead of being coerced, matching the bundled JSON Schema for the same tool. An integral float for an integer field (`1.0`) is still accepted and narrowed to `int`, because JSON Schema counts it as an integer. The bundled schema validator additionally enforces `format: uri` and `format: hostname`, so a response carrying a malformed URL now fails response validation, which defaults to strict outside production.
* **codegen:** resolving a pointer ref to its target removes the intermediate class the pointer previously generated, so `adcp.types._generated.__all__` goes 3010 -> 2964: 49 names removed, 3 added. The removed names are artifacts of the defect, and the replacement is the shared type the field now points at. No deprecated aliases are provided. See the per-name replacement table above.
* **types:** 114 generated classes stop being `RootModel` subclasses - 107 union roots and 7 single-model roots. A caller that reaches a wrapper's inner model through `.root`, or calls `TypeName.model_validate(...)` on a union root, changes at those sites: use `TypeAdapter(TypeName).validate_python(payload)`, which honors the discriminator, and read the inner value directly instead of through `.root`. A single-model root keeps `TypeName.model_validate(...)`. See the Breaking change section above for the migration.
* **signing:** `adcp.signing.errors` no longer defines WEBHOOK_SIGNATURE_BRAND_JSON_URL_MISSING, WEBHOOK_SIGNATURE_CAPABILITIES_UNREACHABLE, WEBHOOK_SIGNATURE_BRAND_JSON_UNREACHABLE, WEBHOOK_SIGNATURE_BRAND_JSON_MALFORMED, WEBHOOK_SIGNATURE_BRAND_ORIGIN_MISMATCH, WEBHOOK_SIGNATURE_AGENT_NOT_IN_BRAND_JSON, WEBHOOK_SIGNATURE_BRAND_JSON_AMBIGUOUS, WEBHOOK_SIGNATURE_KEY_ORIGIN_MISMATCH or WEBHOOK_SIGNATURE_KEY_ORIGIN_MISSING, so importing any of them raises ImportError; `adcp.signing` never re-exported them. No verifier emitted those strings and the webhook error taxonomy does not define them: replace each import with `WEBHOOK_SIGNATURE_KEY_UNKNOWN` (`"webhook_signature_key_unknown"`), which is the code every webhook key-discovery failure already carried, and read the precise `request_signature_*` hop from `exc.__cause__` or the WARNING log instead of the code. `check_key_origin_consistency(..., code_family="webhook")` now raises `webhook_signature_key_unknown` where it raised `webhook_signature_key_origin_missing` or `webhook_signature_key_origin_mismatch`; match `webhook_signature_key_unknown`, or keep the default `code_family="request"` for the distinct `request_signature_key_origin_*` codes. Codes emitted by `verify_webhook_signature`, `verify_webhook_from_agent_url` and `verify_request_signature` are unchanged.
* **types:** the 224 generated types whose JSON Schema root is a scalar, 18 of them exported from adcp, are str/int/float subclasses instead of RootModel subclasses. `issubclass(X, RootModel)` is now False for those types, and `X.model_dump` / `X.model_validate` / `X.model_json_schema` no longer exist on them because they are no longer Pydantic models — use `TypeAdapter(X)` instead. `.root` reads and `X(root=...)` construction both still work behind a DeprecationWarning, so no existing call site has to change. See the BREAKING CHANGE section above for the migration steps.
* **signing:** `allow_private=True` now admits only RFC 1918, RFC 4193 unique-local and loopback destinations. The IANA special-use ranges it used to admit — link-local, multicast, the unspecified address, RFC 6598 carrier-grade NAT, documentation and benchmarking space, RFC 6890 protocol assignments, 240.0.0.0/4, 6to4, Teredo, NAT64, the IANA anycast and identifier ranges and unallocated IPv6 — are refused unless the caller also passes the new `allow_special_use=True`; cloud metadata addresses stay refused under both. Direct callers of `validate_resolved_ip`, `resolve_and_validate_host`, `validate_jwks_uri`, `build_ip_pinned_transport`, `build_async_ip_pinned_transport` or the deprecated `abuild_ip_pinned_transport` that dial those ranges migrate by adding `allow_special_use=True` next to `allow_private=True`. The higher-level `allow_private_destinations=True` surfaces — webhook delivery and `WebhookSender`, the audit sink, agent and brand.json resolution, and the built-in JWKS and revocation fetchers — forward only `allow_private` and get no special-use relaxation: deployments that reached a special-use address through them must move the destination into RFC 1918, RFC 4193 or loopback space, or supply their own client or transport built with `allow_special_use=True` where that surface accepts one. Loopback, RFC 1918 and RFC 4193 destinations, including the `DockerLocalhostRewrite` targets, are unaffected.
* **auth:** Requests that supply different tokens in multiple accepted credential carriers now return HTTP 401 on both MCP and A2A instead of selecting a preferred carrier. Before upgrading, remove stale proxy/client aliases or send the same decoded token in every accepted carrier. This replaces the prior Authorization-wins/first-nonempty migration behavior documented by #720.
* **types:** Omitted optional boolean const fields now return None instead of True; callers must handle None and explicitly pass True when intended.
* **server:** Public A2A deployments now enforce the SDK Host and Origin policy by default. The default Host allowlist is loopback-only, so deployments serving a public hostname must configure allowed_hosts for their controlled public or proxy Host values before upgrading; otherwise requests including agent-card discovery return HTTP 421. A discovery/public URL does not itself grant Host trust. Configure browser allowed_origins separately when needed. Preserve fail-closed enforcement rather than trusting arbitrary inbound Host values.
* **reporting:** Reporting generation APIs and storage require authenticated caller ownership. Stop reporting readers, admission and workers for the documented maintenance migration and authoritative backfill; unmapped state and inherited work remain quarantined without automatic replay.
* **signing:** Direct brand.json signing-key resolvers require agent_url and select keys by canonical agent URL.
* **accounts:** Account task errors now raise typed buyer-setup exceptions, unknown natural references follow account_policy, and wholesale feed scope is required. ExplicitAccounts.resolve(None) returns None for public discovery. Migration guidance is in docs/account-lifecycle.md.

### chore

* **release:** start SDK 9 beta series ([827d80f](https://github.com/adcontextprotocol/adcp-client-python/commit/827d80f5a7337809fcb4e216b5755318619be356))


### refactor

* **codegen:** generated models are defined at adcp.types.domains.&lt;domain&gt;.&lt;schema&gt;, and adcp.types.generated_poc.* is now a deprecated alias of the same module objects (DeprecationWarning, removed in v10); migrate with the prefix rename adcp.types.generated_poc. -&gt; adcp.types.domains. ([3092340](https://github.com/adcontextprotocol/adcp-client-python/commit/3092340c1a99a40c0b65029d97c155bb553a2836))


### Features

* **accounts:** add provisioning-aware discovery and scoped feeds ([#1288](https://github.com/adcontextprotocol/adcp-client-python/issues/1288)) ([0499d6b](https://github.com/adcontextprotocol/adcp-client-python/commit/0499d6b825c0f9abaada83dc53b4ee855cad3cb1))
* **adagents:** expose typed fetch errors and transport options ([#1330](https://github.com/adcontextprotocol/adcp-client-python/issues/1330)) ([a344195](https://github.com/adcontextprotocol/adcp-client-python/commit/a3441958c875defa6b05c28b7dc1493b2d660787))
* **auth:** resolve non-bearer principals on both transports ([#1328](https://github.com/adcontextprotocol/adcp-client-python/issues/1328)) ([68345b5](https://github.com/adcontextprotocol/adcp-client-python/commit/68345b5043b1cd8bae973c3d2ba0c0e7e53b6294))
* **decisioning:** observe committed task lifecycle transitions ([#1323](https://github.com/adcontextprotocol/adcp-client-python/issues/1323)) ([9a70217](https://github.com/adcontextprotocol/adcp-client-python/commit/9a702174ff4da9ffaa3776fe7b3983cbc4c1d787))
* **idempotency:** commit business writes and replay in explicit reservations ([#1322](https://github.com/adcontextprotocol/adcp-client-python/issues/1322)) ([f4525ad](https://github.com/adcontextprotocol/adcp-client-python/commit/f4525ad2d9fe4f468394ffc3b5124fecd4ee12a6))
* **pg:** lazily resolve decisioning stores on the serving loop ([#1327](https://github.com/adcontextprotocol/adcp-client-python/issues/1327)) ([5987c40](https://github.com/adcontextprotocol/adcp-client-python/commit/5987c40de3d426f7cae8f37e70b204a52f7e1439))
* **server:** add explicit unauthenticated operational routes ([#1336](https://github.com/adcontextprotocol/adcp-client-python/issues/1336)) ([dfeb5f9](https://github.com/adcontextprotocol/adcp-client-python/commit/dfeb5f92936f34a14973ea39f713d5c492f897dc))
* **server:** add typed MCP success text callbacks ([#1337](https://github.com/adcontextprotocol/adcp-client-python/issues/1337)) ([6e676cd](https://github.com/adcontextprotocol/adcp-client-python/commit/6e676cd93891b33caba2c6db617cb49650e4693f))
* **signing:** publish the recovery classification the signing schema mandates ([#1403](https://github.com/adcontextprotocol/adcp-client-python/issues/1403)) ([86ae412](https://github.com/adcontextprotocol/adcp-client-python/commit/86ae412a62241f9979315f8fcdac8a3feb4167e3)), closes [#1400](https://github.com/adcontextprotocol/adcp-client-python/issues/1400)
* **types:** adcp_version and adcp_major_version are plain str and int on AcceptProposalRequest, BuyProductsRequest, ControlMediaBuyRequest, DeclineProposalsRequest, ListProductsRequest, RefineProposalsRequest, RequestProposalsRequest and SyncReportingStatusRequest (drop .root), and every task request and response gains AdcpRequest or AdcpResponse as its first base ([3092340](https://github.com/adcontextprotocol/adcp-client-python/commit/3092340c1a99a40c0b65029d97c155bb553a2836))
* **types:** add statically typed pinned versioned bases ([#1340](https://github.com/adcontextprotocol/adcp-client-python/issues/1340)) ([8d27463](https://github.com/adcontextprotocol/adcp-client-python/commit/8d274639ad0f15f0b61b1169fcf1c03bf1bdda9d))
* **types:** add the AdcpRequest and AdcpResponse markers, AdcpVersionEnvelope on adcp.types.protocol, and the missing Legacy* media-buy response names; LegacyFormatId now resolves to the generated format reference ([3092340](https://github.com/adcontextprotocol/adcp-client-python/commit/3092340c1a99a40c0b65029d97c155bb553a2836))
* **types:** emit a composing schema root as what it composes ([#1353](https://github.com/adcontextprotocol/adcp-client-python/issues/1353)) ([e5c2712](https://github.com/adcontextprotocol/adcp-client-python/commit/e5c2712527f578c1d27f3ec8d9fe162e366f6c2f))
* **types:** emit scalar schema roots as plain scalar subclasses ([#1286](https://github.com/adcontextprotocol/adcp-client-python/issues/1286)) ([9a70503](https://github.com/adcontextprotocol/adcp-client-python/commit/9a7050321d23b25dc0a4ca640fa533e00eaa60ac))
* **types:** export shared legacy asset coercion helpers ([#1334](https://github.com/adcontextprotocol/adcp-client-python/issues/1334)) ([4a84082](https://github.com/adcontextprotocol/adcp-client-python/commit/4a840821d5a7d81ebc2b129ab726d97ff45797c4))
* **types:** format_kind and format_kinds are open str on every generated and canonical model and no value is refused; compare with == instead of `is CanonicalFormatKind.x` and check the vocabulary with adcp.types.is_canonical_format_kind ([3092340](https://github.com/adcontextprotocol/adcp-client-python/commit/3092340c1a99a40c0b65029d97c155bb553a2836))
* **types:** public canonical creative models are real subclasses of the generated classes they refine, and canonical_creative.pyi is deleted, so mypy now enforces previously hidden required fields (ListCreativesResponse requires query_summary and pagination) and generated validators now apply (CreativeManifest requires format_id or format_kind) ([3092340](https://github.com/adcontextprotocol/adcp-client-python/commit/3092340c1a99a40c0b65029d97c155bb553a2836))
* **webhooks:** add transactional PostgreSQL notification outbox ([#1338](https://github.com/adcontextprotocol/adcp-client-python/issues/1338)) ([a0fbee3](https://github.com/adcontextprotocol/adcp-client-python/commit/a0fbee3f3a96a8aefdc9db43864e93bdf6db8fba))
* **webhooks:** prepare validated non-task notifications ([#1335](https://github.com/adcontextprotocol/adcp-client-python/issues/1335)) ([3d4df2b](https://github.com/adcontextprotocol/adcp-client-python/commit/3d4df2ba5a1d045fcc645ace2464d2c0d47994ec))


### Bug Fixes

* **accounts:** restore 8.0 defaults behind opt-in strict modes for 8.1 ([#1348](https://github.com/adcontextprotocol/adcp-client-python/issues/1348)) ([3598d09](https://github.com/adcontextprotocol/adcp-client-python/commit/3598d09ad49db591a0d8644399824916b1e4051c))
* **adagents:** follow bounded ads.txt redirects with per-hop pins ([#1332](https://github.com/adcontextprotocol/adcp-client-python/issues/1332)) ([4c59734](https://github.com/adcontextprotocol/adcp-client-python/commit/4c59734ecd5f6203be039d8033dd7737eb39606b))
* **adagents:** normalize agent matching and expose listing lookup ([#1329](https://github.com/adcontextprotocol/adcp-client-python/issues/1329)) ([decbcdf](https://github.com/adcontextprotocol/adcp-client-python/commit/decbcdf416a106a0c5a9e2ecc88f829f4aa4bc18))
* **adagents:** remove wall-clock sensitivity from two flaky adagents tests ([#1408](https://github.com/adcontextprotocol/adcp-client-python/issues/1408)) ([0d2e61d](https://github.com/adcontextprotocol/adcp-client-python/commit/0d2e61d4e8fe6db2c81e34127403715f3219dd1c))
* **auth:** preserve outer principal on MCP anonymous path ([#1326](https://github.com/adcontextprotocol/adcp-client-python/issues/1326)) ([6bf9565](https://github.com/adcontextprotocol/adcp-client-python/commit/6bf9565cefb76bee24f455842d0eb0b164ebca51))
* **auth:** unify duplicate credential policy across transports ([#1325](https://github.com/adcontextprotocol/adcp-client-python/issues/1325)) ([7f9b670](https://github.com/adcontextprotocol/adcp-client-python/commit/7f9b6700f0cc41df68374ebe60a3147614c478ea))
* **canonical-formats:** accept a generated format reference, and name the parameter a refusal is about ([#1376](https://github.com/adcontextprotocol/adcp-client-python/issues/1376)) ([9c07724](https://github.com/adcontextprotocol/adcp-client-python/commit/9c077241d8ea5c749b43075ed4093124f5c5d65e))
* **ci:** make SDK 14 storyboard lanes pass and gate merges ([#1345](https://github.com/adcontextprotocol/adcp-client-python/issues/1345)) ([a5d56a6](https://github.com/adcontextprotocol/adcp-client-python/commit/a5d56a683661a79d76861ea6d1043a3aceda77f8))
* **ci:** repair bot credentials and scope release metadata validation ([#1390](https://github.com/adcontextprotocol/adcp-client-python/issues/1390)) ([d01636c](https://github.com/adcontextprotocol/adcp-client-python/commit/d01636ca94b461a5ce97d242e62c562359dce7cb))
* **ci:** use cached dependencies for isolated package builds ([#1395](https://github.com/adcontextprotocol/adcp-client-python/issues/1395)) ([59b4922](https://github.com/adcontextprotocol/adcp-client-python/commit/59b49225a21807b705ff0b8dca59b99aaf480a9e))
* **codegen:** enforce root-level anyOf/oneOf required groups ([#1368](https://github.com/adcontextprotocol/adcp-client-python/issues/1368)) ([2224c78](https://github.com/adcontextprotocol/adcp-client-python/commit/2224c78602ac80e08146bb21c5a97fda18190619))
* **codegen:** keep the format-reference agent_url as the wire string ([#1396](https://github.com/adcontextprotocol/adcp-client-python/issues/1396)) ([197bcde](https://github.com/adcontextprotocol/adcp-client-python/commit/197bcde31f3d3a2ddb454f8be77dd35ebda3f6ed))
* **codegen:** make a dead post-generation fix and a stale generated tree fail the build ([#1374](https://github.com/adcontextprotocol/adcp-client-python/issues/1374)) ([a5fe081](https://github.com/adcontextprotocol/adcp-client-python/commit/a5fe08184d8a21d27f1e188fa74e60c6e679be34))
* **codegen:** resolve structural pointer refs to the type they select ([#1371](https://github.com/adcontextprotocol/adcp-client-python/issues/1371)) ([6fa21d2](https://github.com/adcontextprotocol/adcp-client-python/commit/6fa21d24e1325b9dd1bbe5acbd374f20f6f1bc1d))
* **decisioning:** serve account-scoped task polling and listing ([#1320](https://github.com/adcontextprotocol/adcp-client-python/issues/1320)) ([56fefd2](https://github.com/adcontextprotocol/adcp-client-python/commit/56fefd26609b9a9a230692b6300e2a445fb16b86))
* **decisioning:** support dict products and platform-owned property filtering ([#1324](https://github.com/adcontextprotocol/adcp-client-python/issues/1324)) ([3fd42a1](https://github.com/adcontextprotocol/adcp-client-python/commit/3fd42a1323ef0090153782b288eae1c4f9324dbc))
* **deps:** raise dependency floors to the lowest installable working set ([#1389](https://github.com/adcontextprotocol/adcp-client-python/issues/1389)) ([91b0904](https://github.com/adcontextprotocol/adcp-client-python/commit/91b090465eb39a883ce5e0101ad7a70e06e9741b)), closes [#1387](https://github.com/adcontextprotocol/adcp-client-python/issues/1387)
* **idempotency:** coalesce local retries before borrowing lock connections ([#1317](https://github.com/adcontextprotocol/adcp-client-python/issues/1317)) ([a76d81a](https://github.com/adcontextprotocol/adcp-client-python/commit/a76d81a9037e637ab8ce31eee8991f1418e87690))
* **idempotency:** recognize registered wrappers through outer decorators ([#1315](https://github.com/adcontextprotocol/adcp-client-python/issues/1315)) ([03da98a](https://github.com/adcontextprotocol/adcp-client-python/commit/03da98aba7ab41f2ca68ef33c27a229c44d72053))
* **reporting:** isolate generations by authenticated caller ([#1342](https://github.com/adcontextprotocol/adcp-client-python/issues/1342)) ([096a637](https://github.com/adcontextprotocol/adcp-client-python/commit/096a637eedaa6a13897f9c63dffaf1c197ee84c1))
* **reporting:** preserve declared capabilities across lifecycle states ([#1319](https://github.com/adcontextprotocol/adcp-client-python/issues/1319)) ([6e8c3e2](https://github.com/adcontextprotocol/adcp-client-python/commit/6e8c3e2347c4c34e229229e4f69e6b4f4ebd52c6))
* **reporting:** translate installed service errors by recovery policy ([#1316](https://github.com/adcontextprotocol/adcp-client-python/issues/1316)) ([9dfc52c](https://github.com/adcontextprotocol/adcp-client-python/commit/9dfc52c82beb51a42f94a6761175452be9bc46f9))
* **router:** advertise only declared optional implementations ([#1321](https://github.com/adcontextprotocol/adcp-client-python/issues/1321)) ([382954e](https://github.com/adcontextprotocol/adcp-client-python/commit/382954e744d6568fbc2e7404f1ae949b1b878160))
* **router:** validate requests against resolved child annotations ([#1318](https://github.com/adcontextprotocol/adcp-client-python/issues/1318)) ([8a38b64](https://github.com/adcontextprotocol/adcp-client-python/commit/8a38b644b83c5b76e913750b013c4f80bf35b747))
* **sdk:** restore buyer compatibility and error diagnostics ([#1285](https://github.com/adcontextprotocol/adcp-client-python/issues/1285)) ([fa4f945](https://github.com/adcontextprotocol/adcp-client-python/commit/fa4f9450b3d2292d4909786518dae1991e1ab7e3))
* **server:** bind fresh MCP managers and endpoints for each lifespan ([#1333](https://github.com/adcontextprotocol/adcp-client-python/issues/1333)) ([a6e7673](https://github.com/adcontextprotocol/adcp-client-python/commit/a6e7673844dc165354f079e8a0ef6ab86d73521b))
* **server:** enforce shared Host and Origin policy across HTTP transports ([#1331](https://github.com/adcontextprotocol/adcp-client-python/issues/1331)) ([44a07e6](https://github.com/adcontextprotocol/adcp-client-python/commit/44a07e62b13f555e2be7f9aa67c31d796a636192))
* **signing:** align agent resolution and publisher pins with AdCP 3.3 ([#1312](https://github.com/adcontextprotocol/adcp-client-python/issues/1312)) ([6677169](https://github.com/adcontextprotocol/adcp-client-python/commit/6677169e80b6d691dad370c3246a4909d61a14c3))
* **signing:** close three step-1 header rules and export the precheck ([#1369](https://github.com/adcontextprotocol/adcp-client-python/issues/1369)) ([8f23329](https://github.com/adcontextprotocol/adcp-client-python/commit/8f23329e67a8f4624f0f5beb24244a2fac75f1e3))
* **signing:** emit only the webhook taxonomy's codes from webhook verification ([#1388](https://github.com/adcontextprotocol/adcp-client-python/issues/1388)) ([9219573](https://github.com/adcontextprotocol/adcp-client-python/commit/921957394f517d4f449e50cacb141b4e05665e10))
* **signing:** emit the spec WWW-Authenticate challenge from one place ([#1372](https://github.com/adcontextprotocol/adcp-client-python/issues/1372)) ([b4ff04d](https://github.com/adcontextprotocol/adcp-client-python/commit/b4ff04df39d2b5559ea07356d96515d6ad8f0005))
* **signing:** fetch resolver capabilities over the agent protocol ([#1284](https://github.com/adcontextprotocol/adcp-client-python/issues/1284)) ([5e243c9](https://github.com/adcontextprotocol/adcp-client-python/commit/5e243c95fccb9607986191eafbd63e740f0ebe15))
* **signing:** make agent_url optional with a fail-closed 8.0 fallback ([#1350](https://github.com/adcontextprotocol/adcp-client-python/issues/1350)) ([a083a19](https://github.com/adcontextprotocol/adcp-client-python/commit/a083a19accdd8668e0cf1b5acfa6fb8f77e6f25b))
* **signing:** make REQUEST_TO_WEBHOOK_CODE the only webhook code decider ([#1370](https://github.com/adcontextprotocol/adcp-client-python/issues/1370)) ([885cbda](https://github.com/adcontextprotocol/adcp-client-python/commit/885cbda5bc6f4932b62b66fd9064a5177a96ec4a))
* **signing:** report the discovery-chain code the spec assigns each resolver failure ([#1373](https://github.com/adcontextprotocol/adcp-client-python/issues/1373)) ([d8debc0](https://github.com/adcontextprotocol/adcp-client-python/commit/d8debc059a868c6e1b3f5536b1385ec67ef586b8))
* **signing:** ship the IP pin for httpx2 as well as httpx ([#1378](https://github.com/adcontextprotocol/adcp-client-python/issues/1378)) ([6f88af7](https://github.com/adcontextprotocol/adcp-client-python/commit/6f88af75826419f770b4c7b48da9db0f0d501c4d))
* **signing:** stop `allow_private` from admitting IANA special-use ranges ([#1377](https://github.com/adcontextprotocol/adcp-client-python/issues/1377)) ([a287ee2](https://github.com/adcontextprotocol/adcp-client-python/commit/a287ee26c9af161d522ce6da4bf67c7f6bb39bfe))
* **tests:** bound reporting factory work at hour boundaries ([#1391](https://github.com/adcontextprotocol/adcp-client-python/issues/1391)) ([9ca5a22](https://github.com/adcontextprotocol/adcp-client-python/commit/9ca5a22b8f415a02ac1ac47c315ee299eb9f6fad))
* **tests:** isolate caller identity handler registration ([#1344](https://github.com/adcontextprotocol/adcp-client-python/issues/1344)) ([92b6994](https://github.com/adcontextprotocol/adcp-client-python/commit/92b6994438c46e67ae9f5cec15d41cf33a1f4566))
* **types:** defer adapters and prebuild models before freezing time ([#1339](https://github.com/adcontextprotocol/adcp-client-python/issues/1339)) ([357726e](https://github.com/adcontextprotocol/adcp-client-python/commit/357726e9c2fa0950b07cc5afa3267a893b61e456))
* **types:** derive the export surface from the generated modules ([#1367](https://github.com/adcontextprotocol/adcp-client-python/issues/1367)) ([8f989e3](https://github.com/adcontextprotocol/adcp-client-python/commit/8f989e33a23cc2e6d2368d515b8b72b259b64f33))
* **types:** name each export once in __all__ ([#1393](https://github.com/adcontextprotocol/adcp-client-python/issues/1393)) ([d033c36](https://github.com/adcontextprotocol/adcp-client-python/commit/d033c36ab4cda82bd9238ea8542af27ae0a4c754))
* **types:** preserve omission of optional boolean constants ([#1351](https://github.com/adcontextprotocol/adcp-client-python/issues/1351)) ([63bfadb](https://github.com/adcontextprotocol/adcp-client-python/commit/63bfadb4e1b3ef7c20c24dc7ba5c654642ac9a1c))
* **types:** restore opt-in reporting correlation on AdCP 3.2 ([#1349](https://github.com/adcontextprotocol/adcp-client-python/issues/1349)) ([48b1776](https://github.com/adcontextprotocol/adcp-client-python/commit/48b1776f516a8c5b5aa303f4c78dd97fb85f3f79))
* **types:** restore the composed base dropped from the canonical clone ([#1341](https://github.com/adcontextprotocol/adcp-client-python/issues/1341)) ([f4bdda7](https://github.com/adcontextprotocol/adcp-client-python/commit/f4bdda77341bd613e5bae183e169329ed7bf0f14))
* **validation:** make the generated models agree with the bundled schema ([#1375](https://github.com/adcontextprotocol/adcp-client-python/issues/1375)) ([f07db30](https://github.com/adcontextprotocol/adcp-client-python/commit/f07db30464847e3eb078852ed83d6920d598d9e9))
* **validation:** preserve wire version envelopes under unknown-field policies ([#1314](https://github.com/adcontextprotocol/adcp-client-python/issues/1314)) ([07b5d04](https://github.com/adcontextprotocol/adcp-client-python/commit/07b5d048485a7ca24e3ec093caae38a183bf7a84))

## [8.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-rc.3...v8.0.0) (2026-10-01)


### Features

* **protocol:** adopt AdCP 3.2.1 GA for SDK 8.0.0 ([#1270](https://github.com/adcontextprotocol/adcp-client-python/issues/1270)) ([2ffece8](https://github.com/adcontextprotocol/adcp-client-python/commit/2ffece846b5ab3e65d7bcc6af2e1203fbebc3bde))
* **signing:** allow bearer fallback for required signatures ([#1269](https://github.com/adcontextprotocol/adcp-client-python/issues/1269)) ([1fa2b06](https://github.com/adcontextprotocol/adcp-client-python/commit/1fa2b06b0f02ae49b18b1a16c5c3fec0313e8e91))
* **signing:** verify request signatures in the framework before dispatch ([#1266](https://github.com/adcontextprotocol/adcp-client-python/issues/1266)) ([2b29ee1](https://github.com/adcontextprotocol/adcp-client-python/commit/2b29ee1ca06a315bee79db83c01282d9755c0c89))


### Bug Fixes

* **reporting:** back off failed producer slices ([#1259](https://github.com/adcontextprotocol/adcp-client-python/issues/1259)) ([5728a80](https://github.com/adcontextprotocol/adcp-client-python/commit/5728a800569f72c2080413c641bc3c20326c80aa))
* **signing:** reject non-strict-JSON signed bodies at checklist step 14 ([#1265](https://github.com/adcontextprotocol/adcp-client-python/issues/1265)) ([72ec2bf](https://github.com/adcontextprotocol/adcp-client-python/commit/72ec2bf0b3c597dc7842cec8f69252509ad41b02))

## [8.0.0-rc.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-rc.2...v8.0.0-rc.3) (2026-09-30)


### ⚠ BREAKING CHANGES

* **types:** unknown kinds in public creative/input models now raise Pydantic ValidationError. Known strings still normalize to enum members; required creative kinds and optional manifest defaults are unchanged. See docs/canonical-format-kinds-migration.md for the input/readback boundary and migration guidance.
* **reporting:** An exact-support metric that emits unsupported evidence now fails instead of publishing partial. Use MetricEvidence.delayed for pending measurements, or declare the metric support: partial with a reason.

### Features

* **reporting:** integrate reliable service with decisioning platforms ([#1251](https://github.com/adcontextprotocol/adcp-client-python/issues/1251)) ([4ada2d8](https://github.com/adcontextprotocol/adcp-client-python/commit/4ada2d87842ca282a2332d1713542457fd396052))


### Bug Fixes

* **reporting:** allow conditional metrics under full coverage ([3d7f2f5](https://github.com/adcontextprotocol/adcp-client-python/commit/3d7f2f50f7dd4f27fd3f65bff16cafffc4509b84))
* **reporting:** bound PostgreSQL worker lock waits and retries ([#1250](https://github.com/adcontextprotocol/adcp-client-python/issues/1250)) ([2e33361](https://github.com/adcontextprotocol/adcp-client-python/commit/2e33361d3bc91a398cd21877b342012a329f7b6e))
* **server:** bound MCP input schema size ([#1249](https://github.com/adcontextprotocol/adcp-client-python/issues/1249)) ([4608ad2](https://github.com/adcontextprotocol/adcp-client-python/commit/4608ad2fbd93df7a83531c358759b542ff739b60))
* **types:** enforce closed creative format kinds ([227c527](https://github.com/adcontextprotocol/adcp-client-python/commit/227c527d8f596550fe300701949c3b7dcb66dc7f))
* **types:** preserve duration unit alias across schema extraction ([#1213](https://github.com/adcontextprotocol/adcp-client-python/issues/1213)) ([e5bcd23](https://github.com/adcontextprotocol/adcp-client-python/commit/e5bcd23086eb3ab09dd74a58b8f9948848c3591c))

## [8.0.0-rc.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-rc.1...v8.0.0-rc.2) (2026-09-29)


### Bug Fixes

* **deps:** cap httpx below 1.0 for prerelease installs ([#1245](https://github.com/adcontextprotocol/adcp-client-python/issues/1245)) ([cba2bfb](https://github.com/adcontextprotocol/adcp-client-python/commit/cba2bfb13f6d366d89d3f5dd9479175affa1d7c7))
* **types:** retain serialization schema fields ([#1246](https://github.com/adcontextprotocol/adcp-client-python/issues/1246)) ([1131abd](https://github.com/adcontextprotocol/adcp-client-python/commit/1131abd0e26abb38e892941a0f7e0acb9a1358fb))

## [8.0.0-rc.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.18...v8.0.0-rc.1) (2026-09-28)


### docs

* **release:** note the 8.0.0 release candidate ([#1238](https://github.com/adcontextprotocol/adcp-client-python/issues/1238)) ([1a59739](https://github.com/adcontextprotocol/adcp-client-python/commit/1a597394ded26e45fbd756e1af0658c9e788660c))


### Features

* **reporting:** require positive installed artifact interop matrix ([#1230](https://github.com/adcontextprotocol/adcp-client-python/issues/1230)) ([4ceeffe](https://github.com/adcontextprotocol/adcp-client-python/commit/4ceeffe5f93c0b3f85596f3210c818211d36cfd0))

## [8.0.0-beta.18](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.17...v8.0.0-beta.18) (2026-09-28)


### Features

* **reporting:** add public failure and lifecycle test helpers ([#1232](https://github.com/adcontextprotocol/adcp-client-python/issues/1232)) ([ac5e432](https://github.com/adcontextprotocol/adcp-client-python/commit/ac5e43295a448b95ed27bf8cc128ef7bbe72efe5))
* **reporting:** compose PostgreSQL services from adapters ([#1231](https://github.com/adcontextprotocol/adcp-client-python/issues/1231)) ([65be431](https://github.com/adcontextprotocol/adcp-client-python/commit/65be431a809dd2a74297fcc6cc23cdccf8a60728))


### Bug Fixes

* **packaging:** keep release artifacts below PyPI limit ([#1235](https://github.com/adcontextprotocol/adcp-client-python/issues/1235)) ([103885b](https://github.com/adcontextprotocol/adcp-client-python/commit/103885b23a368bd378a247f4dbc1ff220aefc712))

## [8.0.0-beta.17](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.16...v8.0.0-beta.17) (2026-09-27)


### Features

* **protocol:** adopt signed AdCP 3.2 rc.7 as default ([#1229](https://github.com/adcontextprotocol/adcp-client-python/issues/1229)) ([c45a2c7](https://github.com/adcontextprotocol/adcp-client-python/commit/c45a2c768b0d4afac9926930fb62c2ca225138c4))

## [8.0.0-beta.16](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.15...v8.0.0-beta.16) (2026-09-27)


### ⚠ BREAKING CHANGES

* **reporting:** InlineFetchResult currency and provisional_until must be passed by keyword. The six earlier positional arguments retain their order; the source-adapter guide includes the migration example.
* **reporting:** scope configuration generations by account ([#1174](https://github.com/adcontextprotocol/adcp-client-python/issues/1174))
* **protocol:** SyncAccountsAccount brand, operator and status are nullable for the rc.4 reference/error forms, and item error lists must be nonempty. The default reporting contract is rc.4; retained rc.3 walks require an explicit rc.3 mount and client pin. Existing snapshots are not rewritten.

### test

* **reporting:** integrate currency and metric evidence ([#1177](https://github.com/adcontextprotocol/adcp-client-python/issues/1177)) ([5dc746a](https://github.com/adcontextprotocol/adcp-client-python/commit/5dc746a89aebcfc4d9158632cca60668d27c45e9))


### Features

* **protocol:** adopt signed AdCP 3.2.0-rc.4 ([61d6290](https://github.com/adcontextprotocol/adcp-client-python/commit/61d62902f01b8213d057215035c2974f3beafa0a))
* **reporting:** add adapter-first reliable reporting service ([#1210](https://github.com/adcontextprotocol/adcp-client-python/issues/1210)) ([25c297d](https://github.com/adcontextprotocol/adcp-client-python/commit/25c297d663e70287f6abd8a0f954e17a8ab4d340))
* **reporting:** add destination verification and strict revision selection ([5487f2b](https://github.com/adcontextprotocol/adcp-client-python/commit/5487f2bdef23c5102118b305be9e868228f6ce61))
* **reporting:** add destination verification and strict revision selection ([a89f990](https://github.com/adcontextprotocol/adcp-client-python/commit/a89f9900f9e69827161d51c6cd4a4afec74c9107)), closes [#1167](https://github.com/adcontextprotocol/adcp-client-python/issues/1167)
* **reporting:** add transactional notification outbox ([99de6ac](https://github.com/adcontextprotocol/adcp-client-python/commit/99de6acb62ce67679c8d92aa5b64af7295af5f25)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** add transactional notification outbox ([#1178](https://github.com/adcontextprotocol/adcp-client-python/issues/1178)) ([17ee407](https://github.com/adcontextprotocol/adcp-client-python/commit/17ee407ae3978c8a2bb54437287afbf9dafb8130))
* **reporting:** automate source settling windows ([#1209](https://github.com/adcontextprotocol/adcp-client-python/issues/1209)) ([fba5515](https://github.com/adcontextprotocol/adcp-client-python/commit/fba5515825b671c29c969e67ed982a606eab5208))
* **reporting:** compose provisional source lifecycle ([#1225](https://github.com/adcontextprotocol/adcp-client-python/issues/1225)) ([2bfbca4](https://github.com/adcontextprotocol/adcp-client-python/commit/2bfbca4b9c7505e5f7dc37d7c7f17bdb10ecfdd5))
* **reporting:** enable production tier status and ownership ([614d513](https://github.com/adcontextprotocol/adcp-client-python/commit/614d513caf2512b7e2bb56942cbef4251da3f0eb))
* **reporting:** expose durable webhook activity ([198d50e](https://github.com/adcontextprotocol/adcp-client-python/commit/198d50e61c74fb82aedbf2c77e06a0e200b91db6)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** expose durable webhook activity ([#1183](https://github.com/adcontextprotocol/adcp-client-python/issues/1183)) ([0f34c66](https://github.com/adcontextprotocol/adcp-client-python/commit/0f34c666ac1961e9832fce43ef0ef6937b3c1dde))
* **reporting:** ingest receipts with authenticated durable replay ([09fd87f](https://github.com/adcontextprotocol/adcp-client-python/commit/09fd87f79a746665d828dea66b3a1dd9d1fc189e))
* **reporting:** ingest receipts with authenticated durable replay ([3e61150](https://github.com/adcontextprotocol/adcp-client-python/commit/3e611508f0b773286784284e3b545a063c6e2675))
* **reporting:** integrate signed rc6 fixtures and lease progress ([940c95e](https://github.com/adcontextprotocol/adcp-client-python/commit/940c95e0c2d93758ed334b3edff59cbe933362d4))
* **reporting:** materialize revisions with durable fenced work ([3fd6212](https://github.com/adcontextprotocol/adcp-client-python/commit/3fd62121c96a074e3ea458c30c5224d6a586f169))
* **reporting:** materialize revisions with durable fenced work ([f84a4d2](https://github.com/adcontextprotocol/adcp-client-python/commit/f84a4d221140d504096d7445bad0392a0deea8c4)), closes [#1167](https://github.com/adcontextprotocol/adcp-client-python/issues/1167)
* **reporting:** persist authorized frozen reporting feeds ([2d777ac](https://github.com/adcontextprotocol/adcp-client-python/commit/2d777ace7b4bf8be519ce0abd4fd0a25ed4f1da7))
* **reporting:** persist authorized frozen reporting feeds ([4cc4697](https://github.com/adcontextprotocol/adcp-client-python/commit/4cc46970e0a1f04624fb84d9275213571a636b41))
* **reporting:** persist buyer receipt submission intents ([#1219](https://github.com/adcontextprotocol/adcp-client-python/issues/1219)) ([e77a401](https://github.com/adcontextprotocol/adcp-client-python/commit/e77a401309be2397347cc4bd6bb5b6d45ddb33f1))
* **reporting:** persist managed delivery reconciliation records ([eac9b1b](https://github.com/adcontextprotocol/adcp-client-python/commit/eac9b1b000c8faa56c19cc4cd9df83ba1ad688e9))
* **reporting:** persist managed delivery reconciliation records ([#1176](https://github.com/adcontextprotocol/adcp-client-python/issues/1176)) ([4823dff](https://github.com/adcontextprotocol/adcp-client-python/commit/4823dfff7ae94924419a745e0152547460dcdf42))
* **reporting:** persist scheduled provisional observations ([#1221](https://github.com/adcontextprotocol/adcp-client-python/issues/1221)) ([2a45baf](https://github.com/adcontextprotocol/adcp-client-python/commit/2a45bafddd28afe9e6013a715289c2e1d9b208db))
* **reporting:** preserve raw adjustment evidence for receipts ([#1220](https://github.com/adcontextprotocol/adcp-client-python/issues/1220)) ([c67b97e](https://github.com/adcontextprotocol/adcp-client-python/commit/c67b97e02afcb387a5c9b6c06caa0904d43efcd8))
* **reporting:** project durable status notifications ([967b6e2](https://github.com/adcontextprotocol/adcp-client-python/commit/967b6e286301d7e5d089aea6fdbb90bea8ee5a16))
* **reporting:** project durable status notifications ([ac12610](https://github.com/adcontextprotocol/adcp-client-python/commit/ac12610db94068d79264024338792be8b365610c))
* **reporting:** support per-metric source availability evidence ([2037b40](https://github.com/adcontextprotocol/adcp-client-python/commit/2037b40e27965b8546b8c490b67d64707248c720))


### Bug Fixes

* **ci:** install SQLAlchemy with asyncio support ([8e9c7fd](https://github.com/adcontextprotocol/adcp-client-python/commit/8e9c7fd83ed14df84e7d3156a74341553de82f83))
* **ci:** separate receipt rolling inputs before pytest ([624c100](https://github.com/adcontextprotocol/adcp-client-python/commit/624c1001ed42a210462ddb6de76806f9c1a81fc8))
* **decisioning:** integrate reviewed sanitized fallback hygiene ([25e0c72](https://github.com/adcontextprotocol/adcp-client-python/commit/25e0c7278a19493345975881d1578c76fc64dc1b))
* **decisioning:** return sanitized details on narrowing failure ([fe1a1cb](https://github.com/adcontextprotocol/adcp-client-python/commit/fe1a1cbd070bc94ec32685026ad39ec55058dc73))
* **release:** gate publishing on accepted main artifacts ([#1200](https://github.com/adcontextprotocol/adcp-client-python/issues/1200)) ([a9bc11c](https://github.com/adcontextprotocol/adcp-client-python/commit/a9bc11c94e7f188d9a442def20c64f76a11b0cab))
* **release:** restore minimal beta publishing flow ([#1227](https://github.com/adcontextprotocol/adcp-client-python/issues/1227)) ([6b23769](https://github.com/adcontextprotocol/adcp-client-python/commit/6b237696a1d5f627f728040ae65c4d671884b792))
* **release:** verify all protected main policies ([#1201](https://github.com/adcontextprotocol/adcp-client-python/issues/1201)) ([06b16a0](https://github.com/adcontextprotocol/adcp-client-python/commit/06b16a0930573012ac4b969abbe3ab529ed4e5b4))
* **reporting:** adopt rc.6 exact waiver semantics ([00f8b55](https://github.com/adcontextprotocol/adcp-client-python/commit/00f8b5592ff41a057737b572f0a1d69e8d634eb9))
* **reporting:** align receipt fixtures with the rc.6 contract ([c4494c6](https://github.com/adcontextprotocol/adcp-client-python/commit/c4494c63b080dd44c4c36307d2942bc25c899411))
* **reporting:** align signed adoption with integrated rc6 contracts ([b58cc18](https://github.com/adcontextprotocol/adcp-client-python/commit/b58cc1814ab8ee9346cc50ffd3ed17a71883ad30))
* **reporting:** apply rc.3 configuration lifecycle and keep issue returns ([21bf443](https://github.com/adcontextprotocol/adcp-client-python/commit/21bf443e7d850d1800ec8a6f2e4abec1c8f85541)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** bind reconciliation evidence in the database and judge snapshot topology ([3c405a2](https://github.com/adcontextprotocol/adcp-client-python/commit/3c405a21f978ed9d3208611bb4a7a8434a056933))
* **reporting:** bind restatement checkpoints to source transactions ([09ad29c](https://github.com/adcontextprotocol/adcp-client-python/commit/09ad29c1cff1e09b30ac8596f38ecb45a5656d1b))
* **reporting:** bind transport-equivalent numeric feed filters ([44f9e72](https://github.com/adcontextprotocol/adcp-client-python/commit/44f9e72eccc48e5c204e0faf8adc793e8563ac59))
* **reporting:** cache schema proofs and retain safe receipt diagnostics ([e16eb8c](https://github.com/adcontextprotocol/adcp-client-python/commit/e16eb8cf3074cabd45aab42840950f05ad6d2b43))
* **reporting:** cache schema proofs and retain safe receipt diagnostics ([3ae6c33](https://github.com/adcontextprotocol/adcp-client-python/commit/3ae6c330b1f958de7c3d6ea7a5a8da1db015da6c)), closes [#1167](https://github.com/adcontextprotocol/adcp-client-python/issues/1167)
* **reporting:** chain snapshot restatements past an official close ([cc5c097](https://github.com/adcontextprotocol/adcp-client-python/commit/cc5c097c979034de9824ea6b32dce07cf22b2e5b))
* **reporting:** close materializer entry-point diagnostics ([0e22e05](https://github.com/adcontextprotocol/adcp-client-python/commit/0e22e059639b7ca60bd38b8bc4ac0b9846bf3996))
* **reporting:** compose service capabilities outside producer extras ([58c8299](https://github.com/adcontextprotocol/adcp-client-python/commit/58c82997ef82b8b5a5996eaa070c142fa488ba87))
* **reporting:** enforce exact reconciliation graph and isolated feeds ([c44095e](https://github.com/adcontextprotocol/adcp-client-python/commit/c44095e3b457c44931eacc8a0da21ddf442229fd))
* **reporting:** freeze currency on reporting obligations ([7bd5b8f](https://github.com/adcontextprotocol/adcp-client-python/commit/7bd5b8f6a7ad4f74d46ed6d0de8a56dd70316111))
* **reporting:** freeze currency on reporting obligations ([#1175](https://github.com/adcontextprotocol/adcp-client-python/issues/1175)) ([0164f90](https://github.com/adcontextprotocol/adcp-client-python/commit/0164f907f558fc628fc913ff40bc9574856393ec))
* **reporting:** give period-close leasing a durable total fairness order ([74b338d](https://github.com/adcontextprotocol/adcp-client-python/commit/74b338d81653f4f65bc1520e638da10225f199f3)), closes [#1167](https://github.com/adcontextprotocol/adcp-client-python/issues/1167)
* **reporting:** give period-close leasing a durable total fairness order ([b71927a](https://github.com/adcontextprotocol/adcp-client-python/commit/b71927a2a0a9e5ce1dae0cf0a7f62a359c26b722)), closes [#1167](https://github.com/adcontextprotocol/adcp-client-python/issues/1167)
* **reporting:** include settling checkpoints in outbox readiness ([9fc1d53](https://github.com/adcontextprotocol/adcp-client-python/commit/9fc1d53ff0df189ea83de19f093e830297cfe58e))
* **reporting:** integrate production settling and rc6 boundaries ([8b2418a](https://github.com/adcontextprotocol/adcp-client-python/commit/8b2418a542341f804f75beb0c1817dc080c02987))
* **reporting:** integrate reviewed late-account progress ([34cc4b4](https://github.com/adcontextprotocol/adcp-client-python/commit/34cc4b4c1f8886cbe22c1884c650143ad4220a96))
* **reporting:** integrate reviewed publication timestamp correction ([3f4ae61](https://github.com/adcontextprotocol/adcp-client-python/commit/3f4ae61d7988b831e3c7f5507b8a69460539aa3c))
* **reporting:** integrate reviewed reporting and signing corrections ([5fd5433](https://github.com/adcontextprotocol/adcp-client-python/commit/5fd54334e92057c9d7457a7aa87b5dd7d1e49330))
* **reporting:** isolate unresolved currency and partial monetary rows ([ff584b6](https://github.com/adcontextprotocol/adcp-client-python/commit/ff584b6fbe3436e7afa4980a14e2e5e4004a06a3))
* **reporting:** join reviewed currency and metric evidence roots ([6c7ffa5](https://github.com/adcontextprotocol/adcp-client-python/commit/6c7ffa506612e5fa33a6adc4b097987aea2303c5))
* **reporting:** keep an unreachable withdrawal from wedging money totals ([037de4a](https://github.com/adcontextprotocol/adcp-client-python/commit/037de4ac822ecefb2f95d32c15c297fb4c45d683))
* **reporting:** keep legacy control totals when no cell is declared ([7fd88c6](https://github.com/adcontextprotocol/adcp-client-python/commit/7fd88c6710c26211484032bdd0e51fcd1077e6ed))
* **reporting:** keep projection dirty work on public materializations ([1b066a5](https://github.com/adcontextprotocol/adcp-client-python/commit/1b066a5f6bb0dd63d28352a8b6c28437bc1790cc))
* **reporting:** keep settling evidence keyword-only on integration ([8b384af](https://github.com/adcontextprotocol/adcp-client-python/commit/8b384afd45403662097a97d3c6ab4aad5ce6856e))
* **reporting:** make schema fingerprints independent of database locale ([ede1189](https://github.com/adcontextprotocol/adcp-client-python/commit/ede11897b170a17ea0b4d45bc78208df5b50e086))
* **reporting:** order materializer accounts by native timestamps ([8ea0dbe](https://github.com/adcontextprotocol/adcp-client-python/commit/8ea0dbe46aafa356a40bb256dbb97316487c2468))
* **reporting:** pin every frozen-artifact CI job to a C-collated cluster ([7795d2b](https://github.com/adcontextprotocol/adcp-client-python/commit/7795d2bdb5677cbafd69f029e08eff4d7adb8959)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** pin the A/B rolling gate to a C-collated database ([f453c38](https://github.com/adcontextprotocol/adcp-client-python/commit/f453c38a3c049ad6128c235ad73a55b74d129798)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** pin TypeScript interop candidate to rc.48 ([#1226](https://github.com/adcontextprotocol/adcp-client-python/issues/1226)) ([a1b4c73](https://github.com/adcontextprotocol/adcp-client-python/commit/a1b4c737c267bc85bac367d028d8c5de02bc7420))
* **reporting:** preserve incremental boundaries and explicit wire defaults ([e06a6bc](https://github.com/adcontextprotocol/adcp-client-python/commit/e06a6bc0166c9ea24bd5d274e93a2d63abdda833))
* **reporting:** preserve PostgreSQL lease progress and instrument installed gates ([1f953c4](https://github.com/adcontextprotocol/adcp-client-python/commit/1f953c40d761be71d11fde84c78359ff2074fe7c))
* **reporting:** preserve readiness across webhook activity composition ([46191d3](https://github.com/adcontextprotocol/adcp-client-python/commit/46191d308ad949bff21696f04c4b4892e0f6884a))
* **reporting:** preserve status errors and release feed writer locks ([50e35f0](https://github.com/adcontextprotocol/adcp-client-python/commit/50e35f0ae3540f19b40e8fc460f5870dfe018bf9))
* **reporting:** preserve typed selectors and exact feed numbers ([8dc98c7](https://github.com/adcontextprotocol/adcp-client-python/commit/8dc98c7ecaedabaa1612aa6e8744562a6682035a))
* **reporting:** qualify hardening against integrated feed baseline ([ab12e15](https://github.com/adcontextprotocol/adcp-client-python/commit/ab12e1511058f0a9e75a8228f650d9a302423640))
* **reporting:** qualify materializer against integrated baselines ([2fed642](https://github.com/adcontextprotocol/adcp-client-python/commit/2fed6422090ba65bd5dd2a8ed3fde0ac561b8579))
* **reporting:** qualify receipt gates against integrated baselines ([c7c4f09](https://github.com/adcontextprotocol/adcp-client-python/commit/c7c4f09d0fdf6e46e2b9e601d69b639fcf233b28))
* **reporting:** reconcile currency branch with merged main ([8f9dbf5](https://github.com/adcontextprotocol/adcp-client-python/commit/8f9dbf5c6a2f45eab2e8b6604d8e004dd40b7fad))
* **reporting:** reconcile frozen feed gates and fixtures with main ([e7fdb02](https://github.com/adcontextprotocol/adcp-client-python/commit/e7fdb02dd29075154af180e8aab7495ae7dcce88))
* **reporting:** require status conformance in the PG gate ([ee9dd83](https://github.com/adcontextprotocol/adcp-client-python/commit/ee9dd83af66b8175a061c688053af1636d8ba07b))
* **reporting:** restore progress for late materializer accounts ([dba15b6](https://github.com/adcontextprotocol/adcp-client-python/commit/dba15b6b0dd8063d38c2df4196491ae64d9720ae))
* **reporting:** retain unversioned feed continuations ([bb29216](https://github.com/adcontextprotocol/adcp-client-python/commit/bb2921619762175adcc101ca09c74bd52cc196a8))
* **reporting:** reuse staged payloads across source observations ([#1224](https://github.com/adcontextprotocol/adcp-client-python/issues/1224)) ([02a1961](https://github.com/adcontextprotocol/adcp-client-python/commit/02a1961d1966f2a1fe98eddee9f11edfe2a0fd75))
* **reporting:** roll back rejected default-off issue scope moves ([8b19e8a](https://github.com/adcontextprotocol/adcp-client-python/commit/8b19e8a1973c76f7e684b0c9ed312e8a8a5dd217)), closes [#1168](https://github.com/adcontextprotocol/adcp-client-python/issues/1168)
* **reporting:** rotate in-memory period-close leases across accounts ([6c74a45](https://github.com/adcontextprotocol/adcp-client-python/commit/6c74a458b8ee2a34c47c154186b950faed50f4fa))
* **reporting:** scope configuration generations by account ([91fa278](https://github.com/adcontextprotocol/adcp-client-python/commit/91fa2786efdd3117ce2c1a875ede7431767d7e87))
* **reporting:** scope configuration generations by account ([#1174](https://github.com/adcontextprotocol/adcp-client-python/issues/1174)) ([6c5ee7b](https://github.com/adcontextprotocol/adcp-client-python/commit/6c5ee7b29ef9d548ae2bb3665032e0c53a8146ac))
* **reporting:** settle service lifecycle before resource cleanup ([#1218](https://github.com/adcontextprotocol/adcp-client-python/issues/1218)) ([a9719c6](https://github.com/adcontextprotocol/adcp-client-python/commit/a9719c6ba78f68b8a83ee143a7eff58989978030))
* **reporting:** stop and diagnose failed production workers ([e3a44d2](https://github.com/adcontextprotocol/adcp-client-python/commit/e3a44d281d019ebf6aec738c2cfe18f8bba97462))
* **reporting:** surface caller-argument errors instead of unknown effects ([d1d3b13](https://github.com/adcontextprotocol/adcp-client-python/commit/d1d3b1330f13f777426b65aff46d6a3921fa591b))
* **reporting:** timestamp revisions after source acquisition ([26151fc](https://github.com/adcontextprotocol/adcp-client-python/commit/26151fc50ef4f3e24308f6cef1304b8faf8603d0))
* **reporting:** use shipped signing fixtures and scoped generator imports ([a124afd](https://github.com/adcontextprotocol/adcp-client-python/commit/a124afd3b72f3fb81e30e40b298222a683e71d5f))
* **reporting:** validate buyer frozen histories ([#1222](https://github.com/adcontextprotocol/adcp-client-python/issues/1222)) ([d300c61](https://github.com/adcontextprotocol/adcp-client-python/commit/d300c61a8812400363b8cd5812f88fa2b66a6a02))
* **server:** settle lifespan cleanup after startup failures ([#1223](https://github.com/adcontextprotocol/adcp-client-python/issues/1223)) ([7c5a123](https://github.com/adcontextprotocol/adcp-client-python/commit/7c5a12397a27041bd76fce07e9ffafec4efa2295))
* **signing:** classify revocation checker trust failures ([ccb7713](https://github.com/adcontextprotocol/adcp-client-python/commit/ccb7713fdef0baa87931b3640757f57a6a47808f))
* **signing:** emit webhook signatures as unpadded Base64URL ([b203bbc](https://github.com/adcontextprotocol/adcp-client-python/commit/b203bbcff51cb648c1fd605224fb74e5a3465a8f))
* **signing:** integrate reviewed revocation checker classification ([7af5699](https://github.com/adcontextprotocol/adcp-client-python/commit/7af569985174235739be4007e693d10ccb604817))
* **signing:** reject mixed webhook signature alphabets before verification ([ddaa474](https://github.com/adcontextprotocol/adcp-client-python/commit/ddaa474705b332943f10cc0e74baa637ee90a4df))
* **types:** restore targeting overlay input compatibility ([#1190](https://github.com/adcontextprotocol/adcp-client-python/issues/1190)) ([f6e9c15](https://github.com/adcontextprotocol/adcp-client-python/commit/f6e9c15333db8e657ba96a79d806194dfc0e0447))


### Performance Improvements

* **schema:** reuse immutable MCP materializations ([decfb4e](https://github.com/adcontextprotocol/adcp-client-python/commit/decfb4eb53845c22b019466b4167293f6c6181c7))

## [8.0.0-beta.15](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.14...v8.0.0-beta.15) (2026-09-15)


### ⚠ BREAKING CHANGES

* validate brand domains in signing authorization ([#1139](https://github.com/adcontextprotocol/adcp-client-python/issues/1139))

### Features

* **compat:** coordinate media-buy lifecycle across AdCP 3.x ([#1148](https://github.com/adcontextprotocol/adcp-client-python/issues/1148)) ([1db063b](https://github.com/adcontextprotocol/adcp-client-python/commit/1db063bfd662e27685749ea669063b0d16930712))
* **exceptions:** expose buyer_reason + recovery on ADCPTaskError ([77760fd](https://github.com/adcontextprotocol/adcp-client-python/commit/77760fd530abfdba69e8273a3d4c0e08eed79a2a))
* **exceptions:** expose buyer_reason + recovery on ADCPTaskError ([f528713](https://github.com/adcontextprotocol/adcp-client-python/commit/f52871346420bb5ea96a56b0f70007e4b612523b))
* **protocol:** adopt AdCP 3.2.0-rc.2 ([#1159](https://github.com/adcontextprotocol/adcp-client-python/issues/1159)) ([b3030a4](https://github.com/adcontextprotocol/adcp-client-python/commit/b3030a45ed6e227a8be23cabd2b0f366a939fb5c))
* **protocol:** adopt AdCP 3.2.0-rc.3 ([#1162](https://github.com/adcontextprotocol/adcp-client-python/issues/1162)) ([42f89c5](https://github.com/adcontextprotocol/adcp-client-python/commit/42f89c595342647af0cf6dfec793ed14d9e0abb7))
* **reporting:** add the reporting.core obligation ledger and producer ([#1153](https://github.com/adcontextprotocol/adcp-client-python/issues/1153)) ([17ac107](https://github.com/adcontextprotocol/adcp-client-python/commit/17ac107f305dc3c4e9e8177531e78c1f9c82f75d))
* **reporting:** add the seller-side reporting source contract ([#1149](https://github.com/adcontextprotocol/adcp-client-python/issues/1149)) ([c95de93](https://github.com/adcontextprotocol/adcp-client-python/commit/c95de93bac6b907b7f9b54d86a6b5f2a87e4c205))
* **reporting:** rc.3 buyer-side reconciler for the consumer-status loop ([#1165](https://github.com/adcontextprotocol/adcp-client-python/issues/1165)) ([c6c3655](https://github.com/adcontextprotocol/adcp-client-python/commit/c6c3655c685a83a4b59fb3b597ad1077c715fb2a))
* **reporting:** rc.3 consumer-status hardening in the seller ledger ([#1164](https://github.com/adcontextprotocol/adcp-client-python/issues/1164)) ([9369bd0](https://github.com/adcontextprotocol/adcp-client-python/commit/9369bd09bf94bf7c0745d4f56552706c3e4ce132))
* **reporting:** wrap an existing delivery fetch into a conforming source ([#1160](https://github.com/adcontextprotocol/adcp-client-python/issues/1160)) ([2dab93d](https://github.com/adcontextprotocol/adcp-client-python/commit/2dab93dd05f7cf30617283d1786393ee7799e0f9))
* validate brand domains in signing authorization ([#1139](https://github.com/adcontextprotocol/adcp-client-python/issues/1139)) ([49aaa43](https://github.com/adcontextprotocol/adcp-client-python/commit/49aaa43a84df20941bd1e96336475034748b6e3c))


### Bug Fixes

* **ci:** retire superseded Ladon change requests ([#1135](https://github.com/adcontextprotocol/adcp-client-python/issues/1135)) ([00096e7](https://github.com/adcontextprotocol/adcp-client-python/commit/00096e72055395cbd47f1b351a067f00ec16be95))
* **codegen:** inherit root allOf ProtocolEnvelope on every response arm ([#1144](https://github.com/adcontextprotocol/adcp-client-python/issues/1144)) ([b4d2a89](https://github.com/adcontextprotocol/adcp-client-python/commit/b4d2a89b945541ca8614e0a0a0a73028949ae3d7)), closes [#1136](https://github.com/adcontextprotocol/adcp-client-python/issues/1136)
* **codegen:** keep required nullable response fields nullable ([#1143](https://github.com/adcontextprotocol/adcp-client-python/issues/1143)) ([b57d43c](https://github.com/adcontextprotocol/adcp-client-python/commit/b57d43c00ea1a69b8b94d7e802895c5b0df2336a)), closes [#1137](https://github.com/adcontextprotocol/adcp-client-python/issues/1137)
* **codegen:** restore downstream model contracts ([#1134](https://github.com/adcontextprotocol/adcp-client-python/issues/1134)) ([64725d7](https://github.com/adcontextprotocol/adcp-client-python/commit/64725d7db86b52a6e62c27d5044e689295133247))
* **codegen:** upgrade to secure generator 0.64 ([#1132](https://github.com/adcontextprotocol/adcp-client-python/issues/1132)) ([f70de79](https://github.com/adcontextprotocol/adcp-client-python/commit/f70de79a5a9b3171cb77ec46d5feab82c6b12e2b))
* **errors:** align recovery defaults with published metadata ([d961fd6](https://github.com/adcontextprotocol/adcp-client-python/commit/d961fd62c1083a9130c53472e34663fdb9d12e07))
* **exceptions:** clamp retry_after to spec range + address review nits ([d2e3a7b](https://github.com/adcontextprotocol/adcp-client-python/commit/d2e3a7b6820ffc81608680b5a1e60e52d3ff5934))
* **media-buy:** carry rc.3 null-clear and aggregate frequency-cap intent ([#1166](https://github.com/adcontextprotocol/adcp-client-python/issues/1166)) ([501aabb](https://github.com/adcontextprotocol/adcp-client-python/commit/501aabb1315185b00e7d1fa552765a65adcbb64c))
* **media-buy:** preserve explicit control mutation intent ([#1161](https://github.com/adcontextprotocol/adcp-client-python/issues/1161)) ([09382bb](https://github.com/adcontextprotocol/adcp-client-python/commit/09382bb47e8c03f340c6cf4370f9f65be09dce62))
* **server:** preserve compact response envelopes ([#1157](https://github.com/adcontextprotocol/adcp-client-python/issues/1157)) ([e4cbdba](https://github.com/adcontextprotocol/adcp-client-python/commit/e4cbdbae6fada4f08b4f9bd7268f1a43d813dc58))
* **types:** bind public AuthorizedAgents symbols to raw adagents variants ([#1145](https://github.com/adcontextprotocol/adcp-client-python/issues/1145)) ([39e2741](https://github.com/adcontextprotocol/adcp-client-python/commit/39e27419a6c64d7f27bf4304a6940e1af19add97))
* **types:** disambiguate rc.2 provenance and macro name collisions ([fcdcc25](https://github.com/adcontextprotocol/adcp-client-python/commit/fcdcc25530f812b1aa18a1d34379daafea9387b1))
* **types:** preserve open canonical format kinds ([#1142](https://github.com/adcontextprotocol/adcp-client-python/issues/1142)) ([0fe7143](https://github.com/adcontextprotocol/adcp-client-python/commit/0fe714348c1286594d40294c3163ebc84b2fde3b))

## [8.0.0-beta.14](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.13...v8.0.0-beta.14) (2026-09-05)


### Features

* **protocol:** adopt AdCP 3.2 rc.1 and switch SDK prerelease channel to rc ([#1128](https://github.com/adcontextprotocol/adcp-client-python/issues/1128)) ([c599ba1](https://github.com/adcontextprotocol/adcp-client-python/commit/c599ba13167fe1f723c93f16091a57e7c6dc7cc5))


### Bug Fixes

* **ci:** prevent IPR check eviction ([#1124](https://github.com/adcontextprotocol/adcp-client-python/issues/1124)) ([28801db](https://github.com/adcontextprotocol/adcp-client-python/commit/28801dbc2e739541dd40ed2431dcf5aec74f408f))
* **server:** sanitize legacy adapter failures ([#1127](https://github.com/adcontextprotocol/adcp-client-python/issues/1127)) ([46a424e](https://github.com/adcontextprotocol/adcp-client-python/commit/46a424e81a76924d58819de027128b1ef7f28d1c))

## [8.0.0-beta.13](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.12...v8.0.0-beta.13) (2026-09-04)


### Features

* **protocol:** adopt AdCP 3.2 rc.0 ([#1123](https://github.com/adcontextprotocol/adcp-client-python/issues/1123)) ([6314f45](https://github.com/adcontextprotocol/adcp-client-python/commit/6314f459f5cdcff6231dd4fd5546d966258e70bb))
* **sdk:** add principal, reporting, and controller support ([#1121](https://github.com/adcontextprotocol/adcp-client-python/issues/1121)) ([19c600e](https://github.com/adcontextprotocol/adcp-client-python/commit/19c600eff48c08fda20c3409848d154ca8a47eb2))

## [8.0.0-beta.12](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.11...v8.0.0-beta.12) (2026-09-03)


### Features

* **protocol:** adopt AdCP 3.2 beta.11 ([#1114](https://github.com/adcontextprotocol/adcp-client-python/issues/1114)) ([fb7fa9f](https://github.com/adcontextprotocol/adcp-client-python/commit/fb7fa9fb9bf5de0ec1be9ffa6c0184be0d8371af))
* **reporting:** add reliable ledger reconciliation ([#1095](https://github.com/adcontextprotocol/adcp-client-python/issues/1095)) ([6505229](https://github.com/adcontextprotocol/adcp-client-python/commit/6505229fbe9dd59c2126c33eaf72a60f29adf951))


### Bug Fixes

* **codegen:** make regeneration atomic and deterministic ([#1115](https://github.com/adcontextprotocol/adcp-client-python/issues/1115)) ([3687219](https://github.com/adcontextprotocol/adcp-client-python/commit/3687219c27c2cae1e68423e2c9e5044ddc617449))
* **packaging:** include beta 11 schemas in sdists ([#1120](https://github.com/adcontextprotocol/adcp-client-python/issues/1120)) ([9f4044b](https://github.com/adcontextprotocol/adcp-client-python/commit/9f4044b9424489831f5e07bf899e1bce224ed9ca))
* **packaging:** include schemas in VCS-built wheels ([#1118](https://github.com/adcontextprotocol/adcp-client-python/issues/1118)) ([5216119](https://github.com/adcontextprotocol/adcp-client-python/commit/5216119ad194549160a5f098e202e34e378ce730))
* **types:** preserve public model composability ([#1116](https://github.com/adcontextprotocol/adcp-client-python/issues/1116)) ([2d48974](https://github.com/adcontextprotocol/adcp-client-python/commit/2d489742cd75665718b53e27515704b731da64ae))
* **validation:** enforce canonical schema boundaries ([#1117](https://github.com/adcontextprotocol/adcp-client-python/issues/1117)) ([0e003a5](https://github.com/adcontextprotocol/adcp-client-python/commit/0e003a5f5685e7ddf9c20c319b553e680e12f463))

## [8.0.0-beta.11](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.10...v8.0.0-beta.11) (2026-09-02)


### ⚠ BREAKING CHANGES

* **schema:** ReportingWebhook.operation_id is no longer required or exposed by the current generated model, matching canonical AdCP beta.9 and beta.10.

### Features

* **examples:** add durable seller production wiring ([2bd5193](https://github.com/adcontextprotocol/adcp-client-python/commit/2bd5193c15540ed5d2c430c593df4a2f7b1c0798))
* **protocol:** adopt AdCP 3.2 beta.10 ([#1112](https://github.com/adcontextprotocol/adcp-client-python/issues/1112)) ([52045bc](https://github.com/adcontextprotocol/adcp-client-python/commit/52045bc7a308bba8ec68f8370cd947778ebcf94d))


### Bug Fixes

* **ci:** pin repaired Ladon reviewer ([#1113](https://github.com/adcontextprotocol/adcp-client-python/issues/1113)) ([458fd43](https://github.com/adcontextprotocol/adcp-client-python/commit/458fd43aedc5916883b2e8625205b851a940dcc6))
* **examples:** harden durable workflow finalization ([#1109](https://github.com/adcontextprotocol/adcp-client-python/issues/1109)) ([86db240](https://github.com/adcontextprotocol/adcp-client-python/commit/86db240b55b9ad2bda4edd46cafd6f5dfa79fb47))
* **schema:** remove obsolete reporting webhook patches ([#1111](https://github.com/adcontextprotocol/adcp-client-python/issues/1111)) ([c3e72c9](https://github.com/adcontextprotocol/adcp-client-python/commit/c3e72c9f85d84c65d553d16cddc77a4d7411e314))

## [8.0.0-beta.10](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.9...v8.0.0-beta.10) (2026-08-28)


### ⚠ BREAKING CHANGES

* **webhooks:** honor durable authentication and operation IDs ([#1094](https://github.com/adcontextprotocol/adcp-client-python/issues/1094))

### Features

* **media-buy:** add action rights assessment ([#1098](https://github.com/adcontextprotocol/adcp-client-python/issues/1098)) ([453cfd3](https://github.com/adcontextprotocol/adcp-client-python/commit/453cfd3964be1746092e4ab3df4131747d203c4b))
* **media-buy:** resolve acceptance policy catalogs ([#1097](https://github.com/adcontextprotocol/adcp-client-python/issues/1097)) ([dcda500](https://github.com/adcontextprotocol/adcp-client-python/commit/dcda500cdff7fe82d772e6c6c068ffbc2a0120cc))
* **protocol:** adopt AdCP 3.2 beta.9 ([5580279](https://github.com/adcontextprotocol/adcp-client-python/commit/5580279dc22418c2aba687070727f207376374fb))


### Bug Fixes

* **sdk:** complete object union and structured error handling ([#1093](https://github.com/adcontextprotocol/adcp-client-python/issues/1093)) ([337d0d8](https://github.com/adcontextprotocol/adcp-client-python/commit/337d0d853a50355e1e86fc28f48388703127ef8b))
* **webhooks:** honor durable authentication and operation IDs ([#1094](https://github.com/adcontextprotocol/adcp-client-python/issues/1094)) ([a8ea8f7](https://github.com/adcontextprotocol/adcp-client-python/commit/a8ea8f741b83016ab81768475f971957699f20de))
* **webhooks:** validate outbox worker configuration ([e1d3b45](https://github.com/adcontextprotocol/adcp-client-python/commit/e1d3b45a787c42106a203a1b461b339330204ea9))
* **webhooks:** validate outbox worker configuration ([8a8d98d](https://github.com/adcontextprotocol/adcp-client-python/commit/8a8d98dc5d59a4aa9b2279cdd19b0bccd47485f4))

## [8.0.0-beta.9](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.8...v8.0.0-beta.9) (2026-08-25)


### ⚠ BREAKING CHANGES

* **types:** AccountReference, PostalArea, and SignalRef are now composable union aliases. Use TypeAdapter(Alias).validate_python(...) instead of Alias.model_validate(...).

### Features

* **webhooks:** support tenant-scoped signing senders ([#1085](https://github.com/adcontextprotocol/adcp-client-python/issues/1085)) ([04c99e2](https://github.com/adcontextprotocol/adcp-client-python/commit/04c99e2c2a3ee9129e03a3b1ccfffc082e73ae82))


### Bug Fixes

* **types:** export structured error details ([#1082](https://github.com/adcontextprotocol/adcp-client-python/issues/1082)) ([6174159](https://github.com/adcontextprotocol/adcp-client-python/commit/617415935501d5da8a80528d1a7a7080d15ba632))
* **types:** expose object unions without RootModel ([#1084](https://github.com/adcontextprotocol/adcp-client-python/issues/1084)) ([4175ed7](https://github.com/adcontextprotocol/adcp-client-python/commit/4175ed7006ec05b9e6d18e7e687ed023986220c6))

## [8.0.0-beta.8](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.7...v8.0.0-beta.8) (2026-08-25)


### Features

* adopt AdCP 3.2.0-beta.6 ([#1070](https://github.com/adcontextprotocol/adcp-client-python/issues/1070)) ([d682cba](https://github.com/adcontextprotocol/adcp-client-python/commit/d682cbaefbfe8e832a0fae78078d6fb6b199dd15))
* **client:** add per-call task deadlines ([#1076](https://github.com/adcontextprotocol/adcp-client-python/issues/1076)) ([38d62ad](https://github.com/adcontextprotocol/adcp-client-python/commit/38d62ad5b08e690c1935a8facd9e0accc0abd3d7))
* **governance:** enforce cross-role authorization ([#1072](https://github.com/adcontextprotocol/adcp-client-python/issues/1072)) ([5c9ba8d](https://github.com/adcontextprotocol/adcp-client-python/commit/5c9ba8d94142a92da6cda6561f944040f16f6c0f))
* **negotiation:** complete proposal refinement workflow ([#1073](https://github.com/adcontextprotocol/adcp-client-python/issues/1073)) ([fc37f4e](https://github.com/adcontextprotocol/adcp-client-python/commit/fc37f4eacd3a2c4f9a580f75a7d98270f0e1f597))
* **oauth:** add secure buyer authorization helpers ([#1079](https://github.com/adcontextprotocol/adcp-client-python/issues/1079)) ([d4a8df9](https://github.com/adcontextprotocol/adcp-client-python/commit/d4a8df913479e1ecf69c074bf0b8263163ba994a))
* **observability:** add optional OpenTelemetry tracing ([#1078](https://github.com/adcontextprotocol/adcp-client-python/issues/1078)) ([9d3aa4c](https://github.com/adcontextprotocol/adcp-client-python/commit/9d3aa4c98b117e9d675a43a1219cd69b94bcfcb7))
* **sdk:** harden A2A transport, codegen, and negotiation ([#1071](https://github.com/adcontextprotocol/adcp-client-python/issues/1071)) ([cd3b7a0](https://github.com/adcontextprotocol/adcp-client-python/commit/cd3b7a02152442c087b3afed89c8408c9bfd0819))
* **webhooks:** add durable task webhook outbox ([#1066](https://github.com/adcontextprotocol/adcp-client-python/issues/1066)) ([c372d58](https://github.com/adcontextprotocol/adcp-client-python/commit/c372d5879ff908dad222fb84dab9177bb16e0c58))


### Bug Fixes

* **registry:** allowlist error detail metadata ([#1075](https://github.com/adcontextprotocol/adcp-client-python/issues/1075)) ([5e48c93](https://github.com/adcontextprotocol/adcp-client-python/commit/5e48c93a42e96389b3a384f04d65587f7491b46d))
* **registry:** bound response body buffering ([#1074](https://github.com/adcontextprotocol/adcp-client-python/issues/1074)) ([7da7a23](https://github.com/adcontextprotocol/adcp-client-python/commit/7da7a23729c142e2f4dee8c3a4b9048f0a208f5b))

## [8.0.0-beta.7](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.6...v8.0.0-beta.7) (2026-08-22)


### ⚠ BREAKING CHANGES

* **protocol:** add AdCP 3.2 beta.5 parity ([#1064](https://github.com/adcontextprotocol/adcp-client-python/issues/1064))
* **task webhooks:** MCP push registrations now require a buyer-supplied
  `operation_id`. Publishers advertising webhook delivery must retain an
  immutable payload/idempotency binding and retry state for the advertised
  1–7 day horizon; Submitted responses must be registry-backed. See
  `MIGRATION_v7_to_v8.md` for the beta.6 → beta.7 rollout paths.

### Features

* **protocol:** add AdCP 3.2 beta.5 parity ([#1064](https://github.com/adcontextprotocol/adcp-client-python/issues/1064)) ([384ad03](https://github.com/adcontextprotocol/adcp-client-python/commit/384ad0386cfb445a5ef6c72de9e4de01147fe649))

## [8.0.0-beta.6](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.5...v8.0.0-beta.6) (2026-08-21)


### Features

* **compat:** add legacy purchase continuation coordinator ([#1059](https://github.com/adcontextprotocol/adcp-client-python/issues/1059)) ([f2f1dc0](https://github.com/adcontextprotocol/adcp-client-python/commit/f2f1dc027e712e8b75c9118bb0db937eb0a1d720))
* **compat:** harden continuation ledger lifecycle ([#1061](https://github.com/adcontextprotocol/adcp-client-python/issues/1061)) ([930368e](https://github.com/adcontextprotocol/adcp-client-python/commit/930368ee3e02fc1a3f8d3b76597116e3aaed830d))


### Bug Fixes

* **compat:** harden legacy purchase continuation recovery ([#1060](https://github.com/adcontextprotocol/adcp-client-python/issues/1060)) ([fb89aa0](https://github.com/adcontextprotocol/adcp-client-python/commit/fb89aa0824151a51cb97ed8dd1052c974b82ae58))
* **compat:** preserve continuation replay fences ([#1062](https://github.com/adcontextprotocol/adcp-client-python/issues/1062)) ([be71316](https://github.com/adcontextprotocol/adcp-client-python/commit/be713161efb93b343e1be1b60a68b568bdcbd722))
* **compat:** reject unfingerprinted continuation writes ([#1063](https://github.com/adcontextprotocol/adcp-client-python/issues/1063)) ([e813092](https://github.com/adcontextprotocol/adcp-client-python/commit/e8130924ce8319e11b616ad0877031e5fa14c06a))
* **sdk:** address beta testing and migration gaps ([#1056](https://github.com/adcontextprotocol/adcp-client-python/issues/1056)) ([16e6bbb](https://github.com/adcontextprotocol/adcp-client-python/commit/16e6bbb3165b6277902cbaae079a00d3bc82ba85))

## [8.0.0-beta.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.4...v8.0.0-beta.5) (2026-08-19)


### Features

* **protocol:** support AdCP 3.2.0 beta.3 ([#1053](https://github.com/adcontextprotocol/adcp-client-python/issues/1053)) ([c9870e7](https://github.com/adcontextprotocol/adcp-client-python/commit/c9870e70c7c63bfb1a445dd3771c0cf512cff9ac))
* **sdk:** add version-pinned server and model surfaces ([#1048](https://github.com/adcontextprotocol/adcp-client-python/issues/1048)) ([c044aba](https://github.com/adcontextprotocol/adcp-client-python/commit/c044abae204e7be737adfb8fc005257fd814508c))
* **substitution:** translate universal macros ([#1052](https://github.com/adcontextprotocol/adcp-client-python/issues/1052)) ([bd8d640](https://github.com/adcontextprotocol/adcp-client-python/commit/bd8d640f0af31f1dea8a368966465da2715992bd))
* **types:** provide version-scoped Pydantic extension base ([eb64dc2](https://github.com/adcontextprotocol/adcp-client-python/commit/eb64dc298e311aaa8ef7647147063701e495b509)), closes [#1050](https://github.com/adcontextprotocol/adcp-client-python/issues/1050)

## [8.0.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.3...v8.0.0-beta.4) (2026-08-19)


### Bug Fixes

* **ci:** skip Ladon for release bot PRs ([#1030](https://github.com/adcontextprotocol/adcp-client-python/issues/1030)) ([07ca85b](https://github.com/adcontextprotocol/adcp-client-python/commit/07ca85ba29f42fce5485a0cafa65f68a9700e9fe))


### Performance Improvements

* **server:** reduce MCP schema expansion cost ([#1043](https://github.com/adcontextprotocol/adcp-client-python/issues/1043)) ([a81adc7](https://github.com/adcontextprotocol/adcp-client-python/commit/a81adc78b4b36bf6bdb77e4cdf3ba40da65ce43f))

## [8.0.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.2...v8.0.0-beta.3) (2026-08-18)

SDK 8 beta release notes are cumulative. Adopters upgrading from SDK 7 should
read both `MIGRATION_v7_to_v8.md` and `MIGRATION_ADCP_3.1_TO_3.2.md`.

### ⚠ BREAKING CHANGES

* **webhooks (beta.1):** `ADCPClient.handle_webhook()` no longer accepts unsigned MCP callbacks by default. Configure `webhook_secret` for the legacy HMAC path or use `WebhookReceiver` for RFC 9421 verification and delivery deduplication.
* **protocol (beta.3):** Low-level `sign_request()` and `async_sign_request()` calls now require an explicit `signing_profile_version`. `ADCPClient` derives the profile from its trusted AdCP version pin.

### Added across beta.1–beta.3

* **beta.1:** Align safety and asset APIs with JavaScript SDK v13, including the public `AssetInstance` discriminated union and stable Python `*Content` variant names. ([#1032](https://github.com/adcontextprotocol/adcp-client-python/pull/1032))
* **beta.2:** Bundle AdCP `3.2.0-beta.0` and add the complete compact/proposal lifecycle: `list_products`, `request_proposals`, `refine_proposals`, `decline_proposals`, `buy_products`, `accept_proposal`, and `control_media_buy`. ([#1034](https://github.com/adcontextprotocol/adcp-client-python/pull/1034))
* **beta.3:** Add public `adcp.types.v30`, `v31`, and `v32` model namespaces plus version-pinned portable MCP schemas, so 3.0/3.1 integrations do not inherit 3.2 wire semantics. ([#1038](https://github.com/adcontextprotocol/adcp-client-python/pull/1038))
* **beta.3:** Add the semantic `BrandIdentity` export, align signing with negotiated versions, and ensure MCP advertisement and omitted-envelope dispatch use the same configured protocol pin.

### Proposal support boundary

The beta exposes lifecycle primitives and transport/server dispatch. Higher-level
proposal lineage, digest, constraint, rollback, and orchestration helpers remain
tracked in [#1023](https://github.com/adcontextprotocol/adcp-client-python/issues/1023).

## [8.0.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v8.0.0-beta.1...v8.0.0-beta.2) (2026-08-17)


### Features

* **protocol:** support AdCP 3.2 beta lifecycle ([#1034](https://github.com/adcontextprotocol/adcp-client-python/issues/1034)) ([dece72e](https://github.com/adcontextprotocol/adcp-client-python/commit/dece72ebd9ad5133f8973f6baa5e693daabdddf5))

## [8.0.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.2...v8.0.0-beta.1) (2026-08-17)


### ⚠ BREAKING CHANGES

* **client:** align safety and asset APIs with JavaScript v13 ([#1032](https://github.com/adcontextprotocol/adcp-client-python/issues/1032))

### Features

* **client:** align safety and asset APIs with JavaScript v13 ([#1032](https://github.com/adcontextprotocol/adcp-client-python/issues/1032)) ([0b8bebc](https://github.com/adcontextprotocol/adcp-client-python/commit/0b8bebc6e21a328793e578932f235bfa7a65c57e))

## [7.0.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.1...v7.0.2) (2026-08-16)


### Bug Fixes

* **protocol:** support AdCP 3.1.15 schemas ([#1028](https://github.com/adcontextprotocol/adcp-client-python/issues/1028)) ([28af948](https://github.com/adcontextprotocol/adcp-client-python/commit/28af948335347dfb5a9f67991c2b8636e3f0802b))

## [7.0.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.0...v7.0.1) (2026-08-16)


### Bug Fixes

* **protocol:** support AdCP 3.1.14 schemas ([#1026](https://github.com/adcontextprotocol/adcp-client-python/issues/1026)) ([a2d4f07](https://github.com/adcontextprotocol/adcp-client-python/commit/a2d4f07fcedc965348f31502cfc7d961e9b58b01))

## [7.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.0-rc.2...v7.0.0) (2026-08-16)


### ⚠ BREAKING CHANGES

* **identity:** create_roster_account_store now requires an authorize callback.
* **decisioning:** a custom executor now requires an explicit timed_sync_get_products_limit.
* **signing:** PostgreSQL-backed idempotency now requires a distinct lock pool.

### Bug Fixes

* **identity:** enforce tenant and credential isolation ([#1001](https://github.com/adcontextprotocol/adcp-client-python/issues/1001)) ([95a3a6e](https://github.com/adcontextprotocol/adcp-client-python/commit/95a3a6e0540bd89ce6a34c055072ca96ef21513e))
* **release:** harden version 7 for stable release ([6fca33c](https://github.com/adcontextprotocol/adcp-client-python/commit/6fca33c9f13af41b1b3b698792e54437fc52e445))

## [7.0.0-rc.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.0-rc.1...v7.0.0-rc.2) (2026-08-13)


### Features

* **protocol:** support AdCP 3.1.13 schemas ([#1021](https://github.com/adcontextprotocol/adcp-client-python/issues/1021)) ([71a45b4](https://github.com/adcontextprotocol/adcp-client-python/commit/71a45b48442d5ab72d1190f44039595ba548d992))


### Bug Fixes

* **ci:** harden privileged workflows ([#1003](https://github.com/adcontextprotocol/adcp-client-python/issues/1003)) ([688b3e4](https://github.com/adcontextprotocol/adcp-client-python/commit/688b3e4c6f4551f7f04d4ce68f6a69a5ee943523))
* **decisioning:** disable sync task webhooks by default ([#1020](https://github.com/adcontextprotocol/adcp-client-python/issues/1020)) ([46c464a](https://github.com/adcontextprotocol/adcp-client-python/commit/46c464a33780bbce2424438cab99e5cf900df899))
* **security:** harden external sinks and callbacks ([#1002](https://github.com/adcontextprotocol/adcp-client-python/issues/1002)) ([e27c6a7](https://github.com/adcontextprotocol/adcp-client-python/commit/e27c6a7a8b9831806540f69101f2ad4e33c3a162))

## [7.0.0-rc.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v7.0.0-rc...v7.0.0-rc.1) (2026-08-05)


### Features

* **protocol:** support AdCP 3.1.10 schemas ([#1012](https://github.com/adcontextprotocol/adcp-client-python/issues/1012)) ([dbf3df8](https://github.com/adcontextprotocol/adcp-client-python/commit/dbf3df881d46421e494171b64cf4a5cf10a9103c))


### Migration Notes

* **Experimental Trusted Match/TMPX:** AdCP 3.1.10 replaces provider-supplied `tmpx_macros`/`macros` with publisher-owned `tmpx_slots`/`chunks`. `IdentityMatchResponse` now models the router-to-publisher response shape; its import alias remains available, but old-shape payloads no longer validate.


### Bug Fixes

* **client:** preserve canonical format options ([#1006](https://github.com/adcontextprotocol/adcp-client-python/issues/1006)) ([96396b9](https://github.com/adcontextprotocol/adcp-client-python/commit/96396b93bdd6680c2ba06207ad18f61de744620c))
* **release:** compare normalized prerelease versions ([#1015](https://github.com/adcontextprotocol/adcp-client-python/issues/1015)) ([87140b4](https://github.com/adcontextprotocol/adcp-client-python/commit/87140b4aa76b67d26b57a5abb13d21dad06e0b47))

## [7.0.0-rc](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.6.0...v7.0.0-rc) (2026-07-29)


### ⚠ BREAKING CHANGES

* **creative:** FormatId is removed from the normal root API in favor of LegacyFormatId and explicit legacy modules. BuildCreativeRequest/Response and PreviewCreativeRequest/Response variants are renamed to Legacy*; ADCPClient build_creative/preview_creative and list_creative_formats move to *_legacy methods. Product and creative filters no longer expose format_ids, and generic primary execution rejects legacy-only creative tasks.

### Features

* **creative:** make canonical models primary in v7 ([#994](https://github.com/adcontextprotocol/adcp-client-python/issues/994)) ([b5c6f16](https://github.com/adcontextprotocol/adcp-client-python/commit/b5c6f1644cb5ecbd9377145051092dab69e1741b))
* **protocol:** support AdCP 3.1.8 schemas ([#992](https://github.com/adcontextprotocol/adcp-client-python/issues/992)) ([0efb159](https://github.com/adcontextprotocol/adcp-client-python/commit/0efb1590dd5efaee4f2659a46a5a839b442502c8))


### Bug Fixes

* **security:** harden SDK auth transports ([a2610a5](https://github.com/adcontextprotocol/adcp-client-python/commit/a2610a5b4f8e0d0d1d500fc3908be1d6862b0764))
* **server:** unify divergent host normalizers behind one helper ([#997](https://github.com/adcontextprotocol/adcp-client-python/issues/997)) ([6fb1b72](https://github.com/adcontextprotocol/adcp-client-python/commit/6fb1b72d45ec8adfc2be93c5232464d6ff1c69e3))
* **signing:** block CGNAT and 6to4 relay ranges in SSRF validation ([#974](https://github.com/adcontextprotocol/adcp-client-python/issues/974)) ([0207429](https://github.com/adcontextprotocol/adcp-client-python/commit/020742979cabb5e721ab33c41caddb6b9849074a))
* **signing:** canonicalize both origins in the brand.json jwks gate ([#998](https://github.com/adcontextprotocol/adcp-client-python/issues/998)) ([b7ef1df](https://github.com/adcontextprotocol/adcp-client-python/commit/b7ef1dfcff2bf116e1c18586fd26a497669cdc41))
* **signing:** idna-normalize hosts in etld+1 binding ([#995](https://github.com/adcontextprotocol/adcp-client-python/issues/995)) ([827e4f4](https://github.com/adcontextprotocol/adcp-client-python/commit/827e4f4e9c259137e92124b0f309233685c43d51)), closes [#988](https://github.com/adcontextprotocol/adcp-client-python/issues/988)
* **signing:** preserve a trailing empty query in [@target-uri](https://github.com/target-uri) ([#987](https://github.com/adcontextprotocol/adcp-client-python/issues/987)) ([afa0454](https://github.com/adcontextprotocol/adcp-client-python/commit/afa0454598320a118f8753b79737f0a320b7afe2))
* **signing:** reject malformed authorities, convert IDN hosts to A-labels ([#985](https://github.com/adcontextprotocol/adcp-client-python/issues/985)) ([be233e4](https://github.com/adcontextprotocol/adcp-client-python/commit/be233e4b514f6cd34d3aadd3311675821b2e8290))
* **signing:** reject malformed structured-field input at step 1 ([#993](https://github.com/adcontextprotocol/adcp-client-python/issues/993)) ([6518c2d](https://github.com/adcontextprotocol/adcp-client-python/commit/6518c2d88d0bd5055caeb39350a24a3b34c45abc))
* **webhooks:** bracket and structurally validate DockerLocalhostRewrite rewrite_to ([#996](https://github.com/adcontextprotocol/adcp-client-python/issues/996)) ([013c06c](https://github.com/adcontextprotocol/adcp-client-python/commit/013c06cf30aa62046a2ce2f316057f577c214f1a))

## [6.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.5.0...v6.6.0) (2026-07-01)


### Features

* **protocol:** support AdCP 3.1.1 schemas ([22ae047](https://github.com/adcontextprotocol/adcp-client-python/commit/22ae0472a22f8e0111456d8e0660d242c77bff23))


### Bug Fixes

* **adagents:** follow safe well-known redirects ([fbb91c1](https://github.com/adcontextprotocol/adcp-client-python/commit/fbb91c113bfeb003f0c182ae0f6457fc65df07ba))

## [6.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.4.1...v6.5.0) (2026-06-28)


### Features

* **types:** lazy, typed public surface with curated partial modules ([#963](https://github.com/adcontextprotocol/adcp-client-python/issues/963)) ([cad9840](https://github.com/adcontextprotocol/adcp-client-python/commit/cad9840e2662ee063f0df385ada07e289a2b2cf7))

## [6.4.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.4.0...v6.4.1) (2026-06-28)


### Performance Improvements

* **types:** defer pydantic core-schema builds to cut import memory ([#959](https://github.com/adcontextprotocol/adcp-client-python/issues/959)) ([f418961](https://github.com/adcontextprotocol/adcp-client-python/commit/f4189611740fdc4eaf4e7e514a16e6f17d07598e))

## [6.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.1...v6.4.0) (2026-06-20)


### Features

* **server/auth:** allow_unauthenticated for network-trust deployments ([f41764e](https://github.com/adcontextprotocol/adcp-client-python/commit/f41764e2a25bc77a268c2b6519f49b64aa1e8de3))

## [6.3.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0...v6.3.1) (2026-06-18)


### Bug Fixes

* **packaging:** trim prerelease schema bundles ([2db8bd1](https://github.com/adcontextprotocol/adcp-client-python/commit/2db8bd12461136d280c23906bb34b3d8c9cbd5d9))

## [6.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.9...v6.3.0) (2026-06-18)


### Features

* **protocol:** support AdCP 3.1.0-rc.13
* **server:** project native postal capabilities to legacy booleans for AdCP 3.0 callers


### Bug Fixes

* **protocol:** pin AdCP 3.1 stable
* **schemas:** stamp primary latest fallback caches with the requested prerelease version

## [6.3.0-beta.9](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.8...v6.3.0-beta.9) (2026-06-07)


### ⚠ BREAKING CHANGES

* RegistryClient.create_adagents now returns a CreateAdagentsResponse Pydantic model instead of dict[str, Any]. Callers using subscript access (result["success"], result["data"]) must switch to attribute access (result.success, result.data). The model matches the /api/adagents/create wire contract (adcp#5385).

### Features

* add FeedMirror client-side wholesale feed mirror ([#940](https://github.com/adcontextprotocol/adcp-client-python/issues/940)) ([64ce9ba](https://github.com/adcontextprotocol/adcp-client-python/commit/64ce9bae48d5c01f43d9f40bb6b15c256cbd4ce5))
* **codegen:** fail consolidate on unallowlisted name collisions ([#919](https://github.com/adcontextprotocol/adcp-client-python/issues/919)) ([d9367a0](https://github.com/adcontextprotocol/adcp-client-python/commit/d9367a0b20d2884146f207b13b11e3a0820911a8))
* **decisioning:** async (handoff) discovery for get_products / get_signals ([#930](https://github.com/adcontextprotocol/adcp-client-python/issues/930)) ([76fa4fa](https://github.com/adcontextprotocol/adcp-client-python/commit/76fa4fa26d10ffdd22aa10526e292f7a84aa8632))
* **protocol:** support AdCP 3.1.0-rc.10 ([#944](https://github.com/adcontextprotocol/adcp-client-python/issues/944)) ([65e4368](https://github.com/adcontextprotocol/adcp-client-python/commit/65e4368fa5536248e64dd554e3bae452a9ef103a))
* **registry:** community-mirror lifecycle + upsert client (JS [#2183](https://github.com/adcontextprotocol/adcp-client-python/issues/2183)/[#2187](https://github.com/adcontextprotocol/adcp-client-python/issues/2187) parity) ([#929](https://github.com/adcontextprotocol/adcp-client-python/issues/929)) ([11e5cda](https://github.com/adcontextprotocol/adcp-client-python/commit/11e5cda9821bc6ce3b99d031b661121caaaa2e37))
* **server:** lazy idempotency backend wrapper (JS [#2136](https://github.com/adcontextprotocol/adcp-client-python/issues/2136) parity) ([#928](https://github.com/adcontextprotocol/adcp-client-python/issues/928)) ([1ee6f5b](https://github.com/adcontextprotocol/adcp-client-python/commit/1ee6f5b2613766160fb87a3fbc7b184bbb82ee8a))
* **server:** response_enhancer callback (JS [#2161](https://github.com/adcontextprotocol/adcp-client-python/issues/2161) parity) ([#933](https://github.com/adcontextprotocol/adcp-client-python/issues/933)) ([659cd7c](https://github.com/adcontextprotocol/adcp-client-python/commit/659cd7cb525db1a1aa5a1556eccdcea91baecc42))
* **testing:** reference UpstreamRecorder middleware for query_upstream_traffic ([#939](https://github.com/adcontextprotocol/adcp-client-python/issues/939)) ([5ca5758](https://github.com/adcontextprotocol/adcp-client-python/commit/5ca5758faecce74e84d948b18c94732319a687c1))
* type RegistryClient.create_adagents return as CreateAdagentsResponse ([#937](https://github.com/adcontextprotocol/adcp-client-python/issues/937)) ([8e6018b](https://github.com/adcontextprotocol/adcp-client-python/commit/8e6018baa66f129696a6c80875c42b12c113de98))
* **types:** disambiguated aliases for high-traffic colliding type names ([#941](https://github.com/adcontextprotocol/adcp-client-python/issues/941)) ([6c058f0](https://github.com/adcontextprotocol/adcp-client-python/commit/6c058f03f8bbbd791774d9599d3713883b643a51))


### Bug Fixes

* **adagents:** pin DNS to close rebinding TOCTOU on SSRF gate ([#920](https://github.com/adcontextprotocol/adcp-client-python/issues/920)) ([51de333](https://github.com/adcontextprotocol/adcp-client-python/commit/51de3336dc0a6a79d3dbfbfc51462a9c67ffc266)), closes [#757](https://github.com/adcontextprotocol/adcp-client-python/issues/757)
* **codegen:** rewrite compact ConfigDict extra in place ([#935](https://github.com/adcontextprotocol/adcp-client-python/issues/935)) ([4d3303f](https://github.com/adcontextprotocol/adcp-client-python/commit/4d3303f6e51f77fead2b932d967febeb6708c7a8))
* **decisioning:** gate async-completion webhook on SPEC_WEBHOOK_TASK_TYPES ([#932](https://github.com/adcontextprotocol/adcp-client-python/issues/932)) ([c23b406](https://github.com/adcontextprotocol/adcp-client-python/commit/c23b406493870a671322d5d3656ff18f71f4fee9)), closes [#931](https://github.com/adcontextprotocol/adcp-client-python/issues/931)
* **server:** centralize pre-validation hooks and attribute chain failures ([#938](https://github.com/adcontextprotocol/adcp-client-python/issues/938)) ([3859131](https://github.com/adcontextprotocol/adcp-client-python/commit/3859131159b7e2bedc2ead3dc1dcd7dbc766ac9a)), closes [#859](https://github.com/adcontextprotocol/adcp-client-python/issues/859) [#882](https://github.com/adcontextprotocol/adcp-client-python/issues/882)
* **types:** derive response arms from schemas ([#922](https://github.com/adcontextprotocol/adcp-client-python/issues/922)) ([70abb5a](https://github.com/adcontextprotocol/adcp-client-python/commit/70abb5aca884a5af3b9339b3d9da73832bf22034))

## [6.3.0-beta.8](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.7...v6.3.0-beta.8) (2026-06-05)


### ⚠ BREAKING CHANGES

* **server:** Debug endpoints now fail closed when enable_debug_endpoints=True unless callers pass debug_validate_request= or explicitly set debug_public=True for local/test deployments.

### Features

* **protocol:** support AdCP 3.1.0-rc.8 ([#912](https://github.com/adcontextprotocol/adcp-client-python/issues/912)) ([9782830](https://github.com/adcontextprotocol/adcp-client-python/commit/9782830499d2ac8dbec62a4070b866bfc173b804))
* **registry:** update rc9 capabilities ([#916](https://github.com/adcontextprotocol/adcp-client-python/issues/916)) ([432e2a5](https://github.com/adcontextprotocol/adcp-client-python/commit/432e2a5152fc96e3d36a35e3c7f758f72a2fec4b))
* **server:** harden MCP session lifecycle ([#908](https://github.com/adcontextprotocol/adcp-client-python/issues/908)) ([caa2735](https://github.com/adcontextprotocol/adcp-client-python/commit/caa273531422f20298192f5dd7e33f36b8e02db4))


### Bug Fixes

* **types:** generate schema enums as StrEnum ([#915](https://github.com/adcontextprotocol/adcp-client-python/issues/915)) ([6ad4fe4](https://github.com/adcontextprotocol/adcp-client-python/commit/6ad4fe4e7db413b4be15c797d34d5d9670abdc7e))

## [6.3.0-beta.7](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.6...v6.3.0-beta.7) (2026-05-30)

### Features

* **client:** add explicit MCP Streamable HTTP session termination helper ([#903](https://github.com/adcontextprotocol/adcp-client-python/issues/903))
* **server:** expose opt-in MCP session debug snapshots ([#903](https://github.com/adcontextprotocol/adcp-client-python/issues/903))

### Breaking changes

* **server:** `enable_debug_endpoints=True` now fails closed unless callers also pass `debug_validate_request=` or explicitly opt into unauthenticated local/test access with `debug_public=True`.
* **brand:** Successful `verify_brand_claim` and `verify_brand_claims` responses now require `signed_response`. Brand-agent handlers must return the payload-envelope JWS alongside the unsigned success fields; error responses are unchanged.

### Security

* **server:** debug endpoints are no longer exposed unauthenticated by default; use a validator such as an `X-Debug-Token` check for network-reachable deployments.

### Bug Fixes

* **server:** guard stateful MCP sessions ([#904](https://github.com/adcontextprotocol/adcp-client-python/issues/904)) ([cb11a95](https://github.com/adcontextprotocol/adcp-client-python/commit/cb11a95487c067d9a844f2e954de95dfab7d55d5))
* **types:** update AdCP rc4 schemas ([71c45e5](https://github.com/adcontextprotocol/adcp-client-python/commit/71c45e588d9626962f45e0e303cff665f2780727))

## [6.3.0-beta.6](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.5...v6.3.0-beta.6) (2026-05-28)


### Bug Fixes

* **validation:** bundle schemas before wheel builds ([0cdcf29](https://github.com/adcontextprotocol/adcp-client-python/commit/0cdcf29b6902961b9b81150049fda9eb3628130e))

## [6.3.0-beta.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.3.0-beta.4...v6.3.0-beta.5) (2026-05-28)


### Features

* add creative format compatibility helpers ([#887](https://github.com/adcontextprotocol/adcp-client-python/issues/887)) ([7f26ad1](https://github.com/adcontextprotocol/adcp-client-python/commit/7f26ad19d6bcef0140feeecfe8244d5975202821))
* **canonical-formats:** add canonical reference resolver ([#891](https://github.com/adcontextprotocol/adcp-client-python/issues/891)) ([d5706cd](https://github.com/adcontextprotocol/adcp-client-python/commit/d5706cdbc184a48f58a8a3a6ae89f4f435b26bd1))


### Bug Fixes

* **ci:** block agent PR title prefixes ([#893](https://github.com/adcontextprotocol/adcp-client-python/issues/893)) ([79a979d](https://github.com/adcontextprotocol/adcp-client-python/commit/79a979dd2fc27c351c9c5d08a63fefa4cd372be6))
* **types:** support AdCP 3.1 beta 7 ([3eee8d5](https://github.com/adcontextprotocol/adcp-client-python/commit/3eee8d52101f5fe062c0d8de9f8fd9f26c4e5d51))

## [6.3.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.2.0-beta.4...v6.3.0-beta.4) (2026-05-26)


### Features

* allow externally managed webhook signing capabilities ([#876](https://github.com/adcontextprotocol/adcp-client-python/issues/876)) ([3c312a0](https://github.com/adcontextprotocol/adcp-client-python/commit/3c312a0dacea1c99535dac0bac68db54a6301d26))

## [6.2.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.2.0-beta.3...v6.2.0-beta.4) (2026-05-26)


### Features

* **decisioning:** add request-scoped capabilities hook ([#869](https://github.com/adcontextprotocol/adcp-client-python/issues/869)) ([23fb317](https://github.com/adcontextprotocol/adcp-client-python/commit/23fb3176a6d88f6986f5c81f185bc2fd848f822d))
* **server:** negotiate media buy version handling and update actions ([#871](https://github.com/adcontextprotocol/adcp-client-python/issues/871)) ([5a89d86](https://github.com/adcontextprotocol/adcp-client-python/commit/5a89d86ffaf006ce79352eeb05365517b6f7791c))
* support AdCP 3.1 Beta 4 ([#872](https://github.com/adcontextprotocol/adcp-client-python/issues/872)) ([1bae6e8](https://github.com/adcontextprotocol/adcp-client-python/commit/1bae6e895a125080158b06f758803ed17a071a25))

## [6.2.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.1.1-beta.2...v6.2.0-beta.3) (2026-05-26)


### Features

* **adagents:** add permissive property resolver ([#863](https://github.com/adcontextprotocol/adcp-client-python/issues/863)) ([7f45742](https://github.com/adcontextprotocol/adcp-client-python/commit/7f457422beec2912e10a84f7e3eed665bbc458af))
* **decisioning:** add full stack registry factory ([#862](https://github.com/adcontextprotocol/adcp-client-python/issues/862)) ([28c4f64](https://github.com/adcontextprotocol/adcp-client-python/commit/28c4f6490a89fb9af413e6d3df7328878f60d94c))
* **decisioning:** add registry observer removal ([#861](https://github.com/adcontextprotocol/adcp-client-python/issues/861)) ([2657a8b](https://github.com/adcontextprotocol/adcp-client-python/commit/2657a8ba0c72556aea027bb5a32a3897d299944f))
* **handlers:** expose sync_catalogs through sales-catalog-driven specialism ([#838](https://github.com/adcontextprotocol/adcp-client-python/issues/838)) ([6fdcb77](https://github.com/adcontextprotocol/adcp-client-python/commit/6fdcb7758e6d7123ffc9493c9a1c89ea24a3fc3d))
* **server:** add unknown-field policy and hook composition ([#860](https://github.com/adcontextprotocol/adcp-client-python/issues/860)) ([7b830c3](https://github.com/adcontextprotocol/adcp-client-python/commit/7b830c3ccd124729e28471ec753243cc10d8cc55))


### Bug Fixes

* **adagents:** raise AdagentsAccessBlockedError on 403 + cf-mitigated: challenge ([#837](https://github.com/adcontextprotocol/adcp-client-python/issues/837)) ([bc4111f](https://github.com/adcontextprotocol/adcp-client-python/commit/bc4111f7f26b63a08b5d2e324abbbc7a39b6dbe1))
* **decisioning:** project malformed-JSON 2xx responses to AdcpError ([#836](https://github.com/adcontextprotocol/adcp-client-python/issues/836)) ([c547dfe](https://github.com/adcontextprotocol/adcp-client-python/commit/c547dfe66148d393f705443f8a4c2dac50f6e749)), closes [#453](https://github.com/adcontextprotocol/adcp-client-python/issues/453)
* expose requested AdCP version resolver ([#855](https://github.com/adcontextprotocol/adcp-client-python/issues/855)) ([f1d88bc](https://github.com/adcontextprotocol/adcp-client-python/commit/f1d88bc8746beb372f8155f494942006291f8d78))
* **types:** add update media buy response coercion ([#864](https://github.com/adcontextprotocol/adcp-client-python/issues/864)) ([c111ba6](https://github.com/adcontextprotocol/adcp-client-python/commit/c111ba6a04467c06eb8d8a57d814bdb0b91d93da))
* **webhooks:** promote McpWebhookPayload.token from extras shim to typed field ([#835](https://github.com/adcontextprotocol/adcp-client-python/issues/835)) ([3832433](https://github.com/adcontextprotocol/adcp-client-python/commit/383243357e30c9fdb0b67a69b354676ace38efe7)), closes [#638](https://github.com/adcontextprotocol/adcp-client-python/issues/638)

## [6.1.1-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.1.0-beta.2...v6.1.1-beta.2) (2026-05-25)


### Bug Fixes

* **codegen:** preserve regenerated response aliases ([#854](https://github.com/adcontextprotocol/adcp-client-python/issues/854)) ([56d65fd](https://github.com/adcontextprotocol/adcp-client-python/commit/56d65fd1187a90ed9128a691a359e862eea00e13))
* seller SDK version compatibility ([#852](https://github.com/adcontextprotocol/adcp-client-python/issues/852)) ([e4b716d](https://github.com/adcontextprotocol/adcp-client-python/commit/e4b716d05462eabf49262222376e8ad7d95198c1))

## [6.1.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.1.0-beta.1...v6.1.0-beta.2) (2026-05-24)


### ⚠ BREAKING CHANGES

* read `media_buy_status` for lifecycle; `status` is now the task envelope.

### Features

* add webhook proof-of-control helper ([#843](https://github.com/adcontextprotocol/adcp-client-python/issues/843)) ([232f7ef](https://github.com/adcontextprotocol/adcp-client-python/commit/232f7ef6d08e16234b6227ac34f5ba091043a51e))
* align media-buy responses with AdCP 3.1 ([391dae6](https://github.com/adcontextprotocol/adcp-client-python/commit/391dae6c9c8a753a790aa049970c80205a14309d))
* **canonical-formats:** public API + v2→v1 projection ([#741](https://github.com/adcontextprotocol/adcp-client-python/issues/741), half 1 of 2) ([#841](https://github.com/adcontextprotocol/adcp-client-python/issues/841)) ([b455e2a](https://github.com/adcontextprotocol/adcp-client-python/commit/b455e2a8dd8197499404d546dfc512da1814e7c4))
* **canonical-formats:** v1↔v2 reverse + pixel_tracker + narrowing ([#741](https://github.com/adcontextprotocol/adcp-client-python/issues/741), half 2 of 2) ([#845](https://github.com/adcontextprotocol/adcp-client-python/issues/845)) ([37e9225](https://github.com/adcontextprotocol/adcp-client-python/commit/37e92256891892c923e303acf73a5a9fee904090))
* **examples:** dual-emit v1 format_ids + v2 format_options on reference seller ([#847](https://github.com/adcontextprotocol/adcp-client-python/issues/847)) ([7731f53](https://github.com/adcontextprotocol/adcp-client-python/commit/7731f53dc0ec82d60938b8467b16cce63f91e1c1)), closes [#741](https://github.com/adcontextprotocol/adcp-client-python/issues/741)


### Bug Fixes

* harden media buy response normalization ([5defa15](https://github.com/adcontextprotocol/adcp-client-python/commit/5defa15a51ad12cb89b0efbded726dbc2568bf40))
* harden media buy response normalization ([532459a](https://github.com/adcontextprotocol/adcp-client-python/commit/532459aed2fb4e5da9be58bdee43585529e5dbbf))

## [6.1.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v6.0.0-beta.1...v6.1.0-beta.1) (2026-05-23)


### Features

* add webhook URL policy and wholesale feed sender ([65f84d2](https://github.com/adcontextprotocol/adcp-client-python/commit/65f84d2ea74775c08b067bd393ab82127c558918))

## [6.0.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.7.0...v6.0.0-beta.1) (2026-05-23)


### Features

* **testing:** make SellerA2AClient event drain configurable ([#829](https://github.com/adcontextprotocol/adcp-client-python/issues/829)) ([62515d8](https://github.com/adcontextprotocol/adcp-client-python/commit/62515d85fe3753dcbfde8737c33f42a4a7829bb1))


### Bug Fixes

* send AAO directory pagination cursor as cursor ([#811](https://github.com/adcontextprotocol/adcp-client-python/issues/811)) ([da91183](https://github.com/adcontextprotocol/adcp-client-python/commit/da9118338856e78d00f08d12b0fd3178d819cfe5))


### Documentation

* add MIGRATION_v5_to_v6 stub for the 6.0-beta line ([#823](https://github.com/adcontextprotocol/adcp-client-python/issues/823)) ([c3837af](https://github.com/adcontextprotocol/adcp-client-python/commit/c3837af96f58dc37c22dbef47a02a2bbcaad3bf2)), closes [#802](https://github.com/adcontextprotocol/adcp-client-python/issues/802)
* **types:** refresh import-architecture references (closes [#807](https://github.com/adcontextprotocol/adcp-client-python/issues/807)) ([#828](https://github.com/adcontextprotocol/adcp-client-python/issues/828)) ([169bc80](https://github.com/adcontextprotocol/adcp-client-python/commit/169bc80d435c5f441960a0fc03687b6a126abd2d))

## [5.7.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.6.0...v5.7.0) (2026-05-22)


### Features

* **adagents:** divergence detector + ?include=properties for directory inverse-lookup ([#749](https://github.com/adcontextprotocol/adcp-client-python/issues/749) Part 3, adcp[#4894](https://github.com/adcontextprotocol/adcp-client-python/issues/4894)) ([#752](https://github.com/adcontextprotocol/adcp-client-python/issues/752)) ([1281076](https://github.com/adcontextprotocol/adcp-client-python/commit/128107638aaea1927e99db3fe67614d9e951f8c8))
* **adagents:** fetch_agent_authorizations_from_directory for AAO inverse lookup ([#769](https://github.com/adcontextprotocol/adcp-client-python/issues/769)) ([1c4e57d](https://github.com/adcontextprotocol/adcp-client-python/commit/1c4e57d47ee774b0be8f77540df1b3b60953a175))
* **adagents:** publisher_domains compact form, revoked_publisher_domains, streaming fetch caps (closes [#729](https://github.com/adcontextprotocol/adcp-client-python/issues/729)) ([#753](https://github.com/adcontextprotocol/adcp-client-python/issues/753)) ([352d1bb](https://github.com/adcontextprotocol/adcp-client-python/commit/352d1bb6719cfd20bf4a703d1d6bd0d1077a0c47))
* **decisioning:** emit AGENT_SUSPENDED / AGENT_BLOCKED dedicated codes (closes [#409](https://github.com/adcontextprotocol/adcp-client-python/issues/409)) ([#748](https://github.com/adcontextprotocol/adcp-client-python/issues/748)) ([12f8ffe](https://github.com/adcontextprotocol/adcp-client-python/commit/12f8ffe7fa4318affeb2ad728296db4ac88a452b))
* **decisioning:** Tier 3 brand-authz dispatch gate ([#350](https://github.com/adcontextprotocol/adcp-client-python/issues/350) stage 5, closes [#350](https://github.com/adcontextprotocol/adcp-client-python/issues/350)) ([#785](https://github.com/adcontextprotocol/adcp-client-python/issues/785)) ([1ad6df9](https://github.com/adcontextprotocol/adcp-client-python/commit/1ad6df907c5b81c98f079900cb8adf394bc6cbb1))
* **decisioning:** wire create_media_buy_store into PlatformHandler dispatch (closes [#462](https://github.com/adcontextprotocol/adcp-client-python/issues/462)) ([#773](https://github.com/adcontextprotocol/adcp-client-python/issues/773)) ([062c6f0](https://github.com/adcontextprotocol/adcp-client-python/commit/062c6f03e34dd47f818251c9b0382d3a7537b5dc))
* **examples:** handle @adcp/sdk@7.10.x storyboard scenarios (closes [#782](https://github.com/adcontextprotocol/adcp-client-python/issues/782)) ([#788](https://github.com/adcontextprotocol/adcp-client-python/issues/788)) ([7ef1b1a](https://github.com/adcontextprotocol/adcp-client-python/commit/7ef1b1a520b0059f6c8759f33fdb487cf727d36d))
* pick up beta 3 wholesale products and signals ([#799](https://github.com/adcontextprotocol/adcp-client-python/issues/799)) ([0deeaeb](https://github.com/adcontextprotocol/adcp-client-python/commit/0deeaebfd7269d9100185e9d842dedb071f3a991))
* **preview:** opt-in v3.1.0-beta.1 client surface ([#4761](https://github.com/adcontextprotocol/adcp-client-python/issues/4761), [#4762](https://github.com/adcontextprotocol/adcp-client-python/issues/4762), [#4763](https://github.com/adcontextprotocol/adcp-client-python/issues/4763)) ([#747](https://github.com/adcontextprotocol/adcp-client-python/issues/747)) ([35fdd47](https://github.com/adcontextprotocol/adcp-client-python/commit/35fdd47f9a3319b4325a8dc3597ab6a1a4dfc74f))
* **schemas:** patches/ post-process infra + restore [#753](https://github.com/adcontextprotocol/adcp-client-python/issues/753)/[#792](https://github.com/adcontextprotocol/adcp-client-python/issues/792) hand-edits ([#795](https://github.com/adcontextprotocol/adcp-client-python/issues/795)) ([4e6a722](https://github.com/adcontextprotocol/adcp-client-python/commit/4e6a722a70820fbdad50f38b0e15dc6b646daddb))
* **signing:** BrandAuthorizationResolver (Tier 3, [#350](https://github.com/adcontextprotocol/adcp-client-python/issues/350) stages 1-3) ([#770](https://github.com/adcontextprotocol/adcp-client-python/issues/770)) ([9028a88](https://github.com/adcontextprotocol/adcp-client-python/commit/9028a880adbd1b16b5fbc67f8b0c58f124f0add1))
* **signing:** verifier key_origins check + IDNA-2008 canonicalization (closes [#776](https://github.com/adcontextprotocol/adcp-client-python/issues/776), [#777](https://github.com/adcontextprotocol/adcp-client-python/issues/777)) ([#789](https://github.com/adcontextprotocol/adcp-client-python/issues/789)) ([31354b4](https://github.com/adcontextprotocol/adcp-client-python/commit/31354b4d813116d55e255c2b5f28fa599a09b0e7))
* **translation:** list known keys in TranslationMap KeyError ([#768](https://github.com/adcontextprotocol/adcp-client-python/issues/768)) ([7545424](https://github.com/adcontextprotocol/adcp-client-python/commit/75454245f1752d232fa7e52a38c8f201e9cbd3fe))
* **types:** auto-enforce publisher-selector XOR at Pydantic parse time (closes [#759](https://github.com/adcontextprotocol/adcp-client-python/issues/759)) ([#761](https://github.com/adcontextprotocol/adcp-client-python/issues/761)) ([e973864](https://github.com/adcontextprotocol/adcp-client-python/commit/e9738644b2016f57ebd55345fc7cc06775aa5a03))
* **validation:** validate_publisher_properties_item accepts Pydantic models ([#756](https://github.com/adcontextprotocol/adcp-client-python/issues/756)) ([01c6491](https://github.com/adcontextprotocol/adcp-client-python/commit/01c649119b3af5b8d39ce2e018559a01a6e96540))


### Bug Fixes

* **adagents:** disable follow_redirects on ads.txt MANAGERDOMAIN fetch ([#754](https://github.com/adcontextprotocol/adcp-client-python/issues/754)) ([76a679f](https://github.com/adcontextprotocol/adcp-client-python/commit/76a679fdf2f9aa7fd3d1ccfe36340e9750a95d15))
* **adagents:** inline-resolution path for publisher_properties selectors + publisher_domains[] fan-out ([#750](https://github.com/adcontextprotocol/adcp-client-python/issues/750)) ([659135f](https://github.com/adcontextprotocol/adcp-client-python/commit/659135f4c18af31d74bf2c7ef90cdb610b741011))
* **adagents:** resolve-and-validate gate against DNS-based SSRF ([#757](https://github.com/adcontextprotocol/adcp-client-python/issues/757), partial) ([#760](https://github.com/adcontextprotocol/adcp-client-python/issues/760)) ([969f373](https://github.com/adcontextprotocol/adcp-client-python/commit/969f373873cd187bc08e542122c71bd76a4072a2))
* allow owned signals discovery without activation ([#792](https://github.com/adcontextprotocol/adcp-client-python/issues/792)) ([46ae0c9](https://github.com/adcontextprotocol/adcp-client-python/commit/46ae0c9cc3a817c9630f232e6eb5fcc8dbe175a2))
* **decisioning:** timing-oracle defense on PERMISSION_DENIED branches ([#772](https://github.com/adcontextprotocol/adcp-client-python/issues/772)) ([#774](https://github.com/adcontextprotocol/adcp-client-python/issues/774)) ([c23c9d5](https://github.com/adcontextprotocol/adcp-client-python/commit/c23c9d524ed6ba390cce0ad224d809408160a8ef))
* preserve full sync_accounts request for account stores ([#796](https://github.com/adcontextprotocol/adcp-client-python/issues/796)) ([2b7ad01](https://github.com/adcontextprotocol/adcp-client-python/commit/2b7ad01dc19f0d7146dcb6a6dd5734e3ed7220d5))
* **signing:** Argus follow-ups on [#789](https://github.com/adcontextprotocol/adcp-client-python/issues/789) — IDNA + IP literals, Protocol contract, misconfig warnings, diagnostic hygiene ([#798](https://github.com/adcontextprotocol/adcp-client-python/issues/798)) ([fcb64fc](https://github.com/adcontextprotocol/adcp-client-python/commit/fcb64fcfae8b42822bdf92c289dcb771191419c4))


### Reverts

* **preview:** remove opt-in v3.1 preview surface ([#747](https://github.com/adcontextprotocol/adcp-client-python/issues/747)) ([#755](https://github.com/adcontextprotocol/adcp-client-python/issues/755)) ([6947870](https://github.com/adcontextprotocol/adcp-client-python/commit/6947870bb2d3a5746ab174b3dee747a50e9c63fc))


### Documentation

* **agents:** behaviour → behavior (Argus smoke test) ([#766](https://github.com/adcontextprotocol/adcp-client-python/issues/766)) ([e7c0815](https://github.com/adcontextprotocol/adcp-client-python/commit/e7c0815595f9839f065323f9e90f087b71773d5b))

## [5.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.5.0...v5.6.0) (2026-05-19)


### Features

* **auth:** per-instance discovery_tools override for BearerTokenAuth ([#743](https://github.com/adcontextprotocol/adcp-client-python/issues/743)) ([76d0673](https://github.com/adcontextprotocol/adcp-client-python/commit/76d067344390693f811d412b7d4deea64e0e2633))


### Bug Fixes

* **types:** open Format.assets discriminated union with UnknownFormatAsset fallback arm (issue [#742](https://github.com/adcontextprotocol/adcp-client-python/issues/742)) ([#744](https://github.com/adcontextprotocol/adcp-client-python/issues/744)) ([7904f85](https://github.com/adcontextprotocol/adcp-client-python/commit/7904f85ca0a9241977fb70e782a687425a4a7565))
* **types:** resolve capability sub-models via field annotation, not numbered names ([#745](https://github.com/adcontextprotocol/adcp-client-python/issues/745)) ([b63c7e6](https://github.com/adcontextprotocol/adcp-client-python/commit/b63c7e6bf4df453ad40760e70fd638080deecdfa))


### Documentation

* **decisioning:** document AccountStore.resolve() as the multi-tenant encoding seam ([#739](https://github.com/adcontextprotocol/adcp-client-python/issues/739)) ([0b30743](https://github.com/adcontextprotocol/adcp-client-python/commit/0b30743818c0b3c85ce2ddb05f4305badbe6504f))

## [5.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.4.0...v5.5.0) (2026-05-14)


### Features

* **agents:** adopt shared .agents/roles/ layout from adcp[#4500](https://github.com/adcontextprotocol/adcp-client-python/issues/4500) ([#730](https://github.com/adcontextprotocol/adcp-client-python/issues/730)) ([fe02c17](https://github.com/adcontextprotocol/adcp-client-python/commit/fe02c173bfc5a33bfdd378f12f01bea5f2663876))
* **agents:** Phase 3 — weekly sync workflow from adcp ([#731](https://github.com/adcontextprotocol/adcp-client-python/issues/731)) ([884873a](https://github.com/adcontextprotocol/adcp-client-python/commit/884873a12d51adafef51c298220f21dae6096d4b))
* **decisioning:** PgProposalStore + framework package derivation ([#727](https://github.com/adcontextprotocol/adcp-client-python/issues/727)) ([#732](https://github.com/adcontextprotocol/adcp-client-python/issues/732)) ([c41d4a8](https://github.com/adcontextprotocol/adcp-client-python/commit/c41d4a8e01148e71bbf7e97df95e4f241fe11bf1))


### Bug Fixes

* **v3-ref-seller:** run alembic upgrade head at boot ([#421](https://github.com/adcontextprotocol/adcp-client-python/issues/421)) ([#733](https://github.com/adcontextprotocol/adcp-client-python/issues/733)) ([ffa3c8c](https://github.com/adcontextprotocol/adcp-client-python/commit/ffa3c8c49ebaba3735721c92176086807782cdbf))


### Documentation

* response-extension import path guidance for context-specific schema variants ([#644](https://github.com/adcontextprotocol/adcp-client-python/issues/644)) ([61fb835](https://github.com/adcontextprotocol/adcp-client-python/commit/61fb835fb7c141ddec95b6e890eb804024b21edb))

## [5.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.3.0...v5.4.0) (2026-05-13)


### Features

* **decisioning:** LazyPlatformRouter.proposal_stores= + proposal_store_factory= ([#722](https://github.com/adcontextprotocol/adcp-client-python/issues/722)) ([#724](https://github.com/adcontextprotocol/adcp-client-python/issues/724)) ([a65185e](https://github.com/adcontextprotocol/adcp-client-python/commit/a65185e83637bfe039c9d349b468a8e90cecb1ee))
* **decisioning:** ProposalCapabilities.auto_commit_on_put_draft ([#723](https://github.com/adcontextprotocol/adcp-client-python/issues/723)) ([#725](https://github.com/adcontextprotocol/adcp-client-python/issues/725)) ([5567e2b](https://github.com/adcontextprotocol/adcp-client-python/commit/5567e2b91e979697091641039092a8ee5c5586cf))
* **idempotency:** inject 'replayed: true' on cache hit ([#714](https://github.com/adcontextprotocol/adcp-client-python/issues/714)) ([#717](https://github.com/adcontextprotocol/adcp-client-python/issues/717)) ([b511e01](https://github.com/adcontextprotocol/adcp-client-python/commit/b511e010fff3c336a6308e01139642c1c689bbd8))
* **server:** on_startup / on_shutdown hooks on serve(transport='both') ([#713](https://github.com/adcontextprotocol/adcp-client-python/issues/713)) ([aca625e](https://github.com/adcontextprotocol/adcp-client-python/commit/aca625edf18b7f62f44c829a2317fc770a72ee05))
* **types:** SchemaVariant marker + mypy plugin for cross-class overrides ([#710](https://github.com/adcontextprotocol/adcp-client-python/issues/710)) ([#718](https://github.com/adcontextprotocol/adcp-client-python/issues/718)) ([0b53cc9](https://github.com/adcontextprotocol/adcp-client-python/commit/0b53cc9187cbe40da28db666d31030ebd6ff0d83))


### Bug Fixes

* **decisioning:** async-safe create_adcp_server_from_platform ([#700](https://github.com/adcontextprotocol/adcp-client-python/issues/700)) ([#719](https://github.com/adcontextprotocol/adcp-client-python/issues/719)) ([056714f](https://github.com/adcontextprotocol/adcp-client-python/commit/056714f8669aad0c3dd2f0a1b545a3d8c1682826))
* **server:** Authorization: Bearer always accepted; legacy headers additive ([#720](https://github.com/adcontextprotocol/adcp-client-python/issues/720)) ([#721](https://github.com/adcontextprotocol/adcp-client-python/issues/721)) ([dd6503e](https://github.com/adcontextprotocol/adcp-client-python/commit/dd6503ecf36094d2e00ec042b26ac1f8465f344e))
* **server:** emit WWW-Authenticate on every 401 (RFC 6750 §3) [#712](https://github.com/adcontextprotocol/adcp-client-python/issues/712) ([#715](https://github.com/adcontextprotocol/adcp-client-python/issues/715)) ([ce707d3](https://github.com/adcontextprotocol/adcp-client-python/commit/ce707d3b2a08e7b2a73ecbee53b361821e393dba))

## [5.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.2.0...v5.3.0) (2026-05-12)


### Features

* **adagents:** add validate_adagents_structure helper ([#708](https://github.com/adcontextprotocol/adcp-client-python/issues/708)) ([ccd1955](https://github.com/adcontextprotocol/adcp-client-python/commit/ccd19559b97417f9b6a0141e857d2c23cb78289f))
* **adagents:** ads.txt MANAGERDOMAIN fallback discovery ([#704](https://github.com/adcontextprotocol/adcp-client-python/issues/704)) ([#705](https://github.com/adcontextprotocol/adcp-client-python/issues/705)) ([fddea1a](https://github.com/adcontextprotocol/adcp-client-python/commit/fddea1ab2f44db12fc932767b505009a457f2540))
* **buyer-agent-registry:** with_caching factory auto-invalidates on mutations ([#692](https://github.com/adcontextprotocol/adcp-client-python/issues/692)) ([de65957](https://github.com/adcontextprotocol/adcp-client-python/commit/de65957e26209befd9a1e3cca34df9ca5361de50))
* **server:** boot validator for webhook_signing.supported capability invariant ([#695](https://github.com/adcontextprotocol/adcp-client-python/issues/695)) ([7e9a734](https://github.com/adcontextprotocol/adcp-client-python/commit/7e9a73491feeacc9b1b595178c01733c88a2da1f))
* **testing:** add SellerA2AClient for in-process A2A handler testing ([#694](https://github.com/adcontextprotocol/adcp-client-python/issues/694)) ([2d1ae2f](https://github.com/adcontextprotocol/adcp-client-python/commit/2d1ae2faa7cb6526b56a9311db3667eff9cb6f89))
* **testing:** add SellerTestClient for in-process handler testing ([#666](https://github.com/adcontextprotocol/adcp-client-python/issues/666)) ([965eeda](https://github.com/adcontextprotocol/adcp-client-python/commit/965eeda0b8253580da923c5b322618ea6d6d1aa6))
* **types:** Sequence[T] on response-only list fields for covariant adoption ([#635](https://github.com/adcontextprotocol/adcp-client-python/issues/635)) ([19be8db](https://github.com/adcontextprotocol/adcp-client-python/commit/19be8dbff689066b85e7145447f1ef582b710bfb))


### Bug Fixes

* **ci:** v3 reference seller storyboard job actually asserts on results ([#693](https://github.com/adcontextprotocol/adcp-client-python/issues/693)) ([27a5866](https://github.com/adcontextprotocol/adcp-client-python/commit/27a58661d661dfe2dbea7f84b9108a98dacd8ffe))
* **compat:** extract hostname from brand_manifest URLs with paths ([#679](https://github.com/adcontextprotocol/adcp-client-python/issues/679)) ([6bb2c26](https://github.com/adcontextprotocol/adcp-client-python/commit/6bb2c2624fd044bec443281b88f636388754b9ec)), closes [#677](https://github.com/adcontextprotocol/adcp-client-python/issues/677)
* **compat:** handle inline BrandManifest object in v2.5 adapters ([#685](https://github.com/adcontextprotocol/adcp-client-python/issues/685)) ([edd7d0a](https://github.com/adcontextprotocol/adcp-client-python/commit/edd7d0a62ebb5ca06b285ba9a0db3d264de0e53a))
* **compat:** warn on non-standard brand_manifest path in inline-object branch ([#688](https://github.com/adcontextprotocol/adcp-client-python/issues/688)) ([840e6b3](https://github.com/adcontextprotocol/adcp-client-python/commit/840e6b30ec42c09e9a9de3592b0756fb1f776053)), closes [#687](https://github.com/adcontextprotocol/adcp-client-python/issues/687)
* **compat:** warn when brand_manifest non-standard path is flattened to domain ([#686](https://github.com/adcontextprotocol/adcp-client-python/issues/686)) ([0568d2e](https://github.com/adcontextprotocol/adcp-client-python/commit/0568d2eafea58a66b96ebd38afef218558f06edf))
* **server:** preserve Starlette lifespan when public_url is callable ([#680](https://github.com/adcontextprotocol/adcp-client-python/issues/680)) ([8632847](https://github.com/adcontextprotocol/adcp-client-python/commit/86328470ff9b53f6837368edd14851c16032efa7)), closes [#676](https://github.com/adcontextprotocol/adcp-client-python/issues/676)

## [5.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.1.0...v5.2.0) (2026-05-11)


### Features

* **client:** server_version constructor scaffold (stage 7-lite) ([#674](https://github.com/adcontextprotocol/adcp-client-python/issues/674)) ([5c7acb4](https://github.com/adcontextprotocol/adcp-client-python/commit/5c7acb4be3e86d55f039e0643758605383c8c098))
* **client:** surface structured adcp_error on TaskResult ([#675](https://github.com/adcontextprotocol/adcp-client-python/issues/675)) ([fe66335](https://github.com/adcontextprotocol/adcp-client-python/commit/fe66335006d188fdc77194403e77f08b44bfce6b))
* **compat:** AdapterPair pattern + v2.5 sync_creatives (stage 4) ([#665](https://github.com/adcontextprotocol/adcp-client-python/issues/665)) ([0e47dcc](https://github.com/adcontextprotocol/adcp-client-python/commit/0e47dcc1cf19c2d6b31b90749af1b6733891694e))
* **compat:** server-side shape-based v2.5 detection (stage 6) ([#673](https://github.com/adcontextprotocol/adcp-client-python/issues/673)) ([d6210cc](https://github.com/adcontextprotocol/adcp-client-python/commit/d6210cce69ae04a64536a5f35edc45d1bd0d67cc))
* **compat:** v2.5 create_media_buy + update_media_buy adapters (stage 5c) ([#669](https://github.com/adcontextprotocol/adcp-client-python/issues/669)) ([4e3473a](https://github.com/adcontextprotocol/adcp-client-python/commit/4e3473a3a35b478bb6a6ef174af6790725d62a27))
* **compat:** v2.5 get_products adapter (stage 5b) ([#668](https://github.com/adcontextprotocol/adcp-client-python/issues/668)) ([2025520](https://github.com/adcontextprotocol/adcp-client-python/commit/2025520985063303c162b46d68546734344f309a))
* **compat:** v2.5 list_creative_formats + preview_creative adapters; deprecate spec_compat_hooks ([#667](https://github.com/adcontextprotocol/adcp-client-python/issues/667)) ([fec91d6](https://github.com/adcontextprotocol/adcp-client-python/commit/fec91d67cd0192b74470aa52c04688dbc34b37f4))
* **schemas:** fetch + bundle v2.5 schemas from pinned upstream SHA (stage 4b1) ([#670](https://github.com/adcontextprotocol/adcp-client-python/issues/670)) ([bd6837f](https://github.com/adcontextprotocol/adcp-client-python/commit/bd6837fcab043b3a4cf3b6000daf2e5a92d96b6f))
* **server:** pre-adapter validation against legacy schema (stage 4b2) ([#671](https://github.com/adcontextprotocol/adcp-client-python/issues/671)) ([4ef032b](https://github.com/adcontextprotocol/adcp-client-python/commit/4ef032b2c153296616ab51ab0fe06489be5587ab))
* **server:** route validation by wire adcp_version (stage 3) ([#664](https://github.com/adcontextprotocol/adcp-client-python/issues/664)) ([d2ffac7](https://github.com/adcontextprotocol/adcp-client-python/commit/d2ffac70d9a71d1360ad2e1056acdcdf5381df45))
* **validation:** per-version validator loader (stage 2 of versioned validation) ([#659](https://github.com/adcontextprotocol/adcp-client-python/issues/659)) ([6311a9a](https://github.com/adcontextprotocol/adcp-client-python/commit/6311a9a8ea4b14af9c2abc6991231e21585cbea7))

## [5.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v5.0.0...v5.1.0) (2026-05-11)


### Features

* **a2a:** per-request agent-card URL resolution via callable public_url ([#650](https://github.com/adcontextprotocol/adcp-client-python/issues/650)) ([1b4f3e0](https://github.com/adcontextprotocol/adcp-client-python/commit/1b4f3e05bd075b65b334a289fa05403008918796))
* **server:** add spec_compat_hooks() for pre-v3 / pre-4.4 buyer compatibility ([#648](https://github.com/adcontextprotocol/adcp-client-python/issues/648)) ([30690e5](https://github.com/adcontextprotocol/adcp-client-python/commit/30690e54a0298960489e8595c3f5480a401ad00f))
* **server:** TenantRegistry.as_platform() adapter for serve() integration ([#649](https://github.com/adcontextprotocol/adcp-client-python/issues/649)) ([0e396ca](https://github.com/adcontextprotocol/adcp-client-python/commit/0e396ca778ea0a4def1f44d315b0d69b6cc00443))
* **testing:** forward pre_validation_hooks through build_asgi_app ([#655](https://github.com/adcontextprotocol/adcp-client-python/issues/655)) ([2df49c0](https://github.com/adcontextprotocol/adcp-client-python/commit/2df49c03d4c34902c0869a6f25e65488ad303968))


### Bug Fixes

* **decisioning:** wrap pydantic.ValidationError from delegates as INVALID_REQUEST ([#656](https://github.com/adcontextprotocol/adcp-client-python/issues/656)) ([976ab4f](https://github.com/adcontextprotocol/adcp-client-python/commit/976ab4f611c93fcfe461cb5e5028b1a13bb90f0a))

## [5.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.6.1...v5.0.0) (2026-05-10)


### ⚠ BREAKING CHANGES

* **types:** callers passing `affected_packages` into a function typed `def f(x: list[Package])` will see a mypy error and need to migrate to `Sequence[Package]`. Runtime behavior is unchanged; the change is annotation-only.
* **types:** Subclasses that add fields without Field(exclude=True) will now have those fields appear in model_dump() output where they were previously dropped by Pydantic's declared-schema firewall. Audit each subclass and mark internal fields with Field(exclude=True). To restore the prior behavior at a specific call site, pass serialize_as_any=False explicitly.
* **webhooks:** `domain` kwarg removed from `create_mcp_webhook_payload` and `WebhookSender.send_mcp`. Migrate to `protocol` (kebab-case string or `AdcpProtocol` enum value).
* **webhooks:** `create_mcp_webhook_payload` returns a Pydantic model, not a dict; `task_type` is now required.

### Features

* **a2a:** add public_url param to agent card for production deployments ([#621](https://github.com/adcontextprotocol/adcp-client-python/issues/621)) ([14d294c](https://github.com/adcontextprotocol/adcp-client-python/commit/14d294c7922ad0fa91b30ad1f03de75ff9c7b694))
* **server:** add TenantRegistry with per-tenant health tracking ([#628](https://github.com/adcontextprotocol/adcp-client-python/issues/628)) ([ae687b6](https://github.com/adcontextprotocol/adcp-client-python/commit/ae687b6be5b0807717fd61e3a8dbb0e34ef5ac93))
* **server:** default MCP streamable-http to stateful with idle eviction ([#636](https://github.com/adcontextprotocol/adcp-client-python/issues/636)) ([3173a54](https://github.com/adcontextprotocol/adcp-client-python/commit/3173a545ade4c97a7da593279604359f48e40eff))
* **server:** expose RequestContext.transport and current_transport ContextVar ([#627](https://github.com/adcontextprotocol/adcp-client-python/issues/627)) ([20e5d53](https://github.com/adcontextprotocol/adcp-client-python/commit/20e5d53fa6eff6d7ea047c62d5a2a02e7f9a2c8e))
* **server:** pre-validation request hook for spec-default injection ([#614](https://github.com/adcontextprotocol/adcp-client-python/issues/614)) ([#629](https://github.com/adcontextprotocol/adcp-client-python/issues/629)) ([05d4cd8](https://github.com/adcontextprotocol/adcp-client-python/commit/05d4cd8617440aaa638086ffa5cabc0bf61b403f))
* **testing:** adopter type-checking test suite with zero-ignore contract ([#634](https://github.com/adcontextprotocol/adcp-client-python/issues/634)) ([20e496c](https://github.com/adcontextprotocol/adcp-client-python/commit/20e496c1cf49ae3febf5d3f85930d4c962dd5238))
* **testing:** extend build_asgi_app with full serve-layer kwargs ([#626](https://github.com/adcontextprotocol/adcp-client-python/issues/626)) ([8679a95](https://github.com/adcontextprotocol/adcp-client-python/commit/8679a9565b43d9bc3cda3bde032ac666684c5845))
* **types:** default serialize_as_any=True in AdCPBaseModel.model_dump ([#639](https://github.com/adcontextprotocol/adcp-client-python/issues/639)) ([3160ace](https://github.com/adcontextprotocol/adcp-client-python/commit/3160ace6fed398b738d24d3d101e82a54caedc93)), closes [#615](https://github.com/adcontextprotocol/adcp-client-python/issues/615)
* **types:** widen extension-point list[X] to Sequence[X] ([#624](https://github.com/adcontextprotocol/adcp-client-python/issues/624)) ([#640](https://github.com/adcontextprotocol/adcp-client-python/issues/640)) ([96ccfd4](https://github.com/adcontextprotocol/adcp-client-python/commit/96ccfd48da0a1d1f86a23119b2313a0fe5338416))
* **webhooks:** create_mcp_webhook_payload returns McpWebhookPayload ([#632](https://github.com/adcontextprotocol/adcp-client-python/issues/632)) ([9eb962c](https://github.com/adcontextprotocol/adcp-client-python/commit/9eb962c38eb06e9e76290dcd0830edefd0c6a778))
* **webhooks:** replace `domain` kwarg with typed `protocol` (AdcpProtocol enum) ([#637](https://github.com/adcontextprotocol/adcp-client-python/issues/637)) ([fdd4053](https://github.com/adcontextprotocol/adcp-client-python/commit/fdd405386e8a6d08c55d6b3f43c1b619b6541c86))


### Bug Fixes

* **server:** register /.well-known/agent.json alias route in create_a2a_server ([#613](https://github.com/adcontextprotocol/adcp-client-python/issues/613)) ([2989101](https://github.com/adcontextprotocol/adcp-client-python/commit/29891019daa7e5c201045f69affd982e41cd459c))
* **server:** strip None-valued asset fields from dict-based response builder output ([#631](https://github.com/adcontextprotocol/adcp-client-python/issues/631)) ([c02ea84](https://github.com/adcontextprotocol/adcp-client-python/commit/c02ea842ada85570b1c953d2f0ec989cba61b8de)), closes [#622](https://github.com/adcontextprotocol/adcp-client-python/issues/622)
* **types:** widen canceled Literal[True]=True to Literal[True]|None=None on request types ([#643](https://github.com/adcontextprotocol/adcp-client-python/issues/643)) ([120ae3b](https://github.com/adcontextprotocol/adcp-client-python/commit/120ae3b690f3ec5ae70d0f825ff4e19506205ead))


### Documentation

* **types:** document Field(exclude=True) and [@model](https://github.com/model)_serializer for nested wire isolation ([#630](https://github.com/adcontextprotocol/adcp-client-python/issues/630)) ([4912af9](https://github.com/adcontextprotocol/adcp-client-python/commit/4912af9f3f3fb65588281e5bb96885cf3d955fd9))

## [4.6.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.6.0...v4.6.1) (2026-05-10)


### Bug Fixes

* **decisioning:** wire sync_accounts/list_accounts dispatch to AccountStore Protocols ([#610](https://github.com/adcontextprotocol/adcp-client-python/issues/610)) ([dabf4fb](https://github.com/adcontextprotocol/adcp-client-python/commit/dabf4fb77cb8d64ff1984aa52ae74aac6230b8a1))

## [4.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.5.0...v4.6.0) (2026-05-09)


### Features

* **webhooks:** public to_wire_dict() serialization seam ([#602](https://github.com/adcontextprotocol/adcp-client-python/issues/602)) ([6a06e88](https://github.com/adcontextprotocol/adcp-client-python/commit/6a06e888a6114c083d6bcf76c53b56d8433e3f99))


### Bug Fixes

* **decisioning:** re-validate params through platform method's stricter subclass annotation ([#597](https://github.com/adcontextprotocol/adcp-client-python/issues/597)) ([3d269f5](https://github.com/adcontextprotocol/adcp-client-python/commit/3d269f5c2ddd1624e6f6caf0a370214b4ab1751d))
* **webhooks:** add canceled/rejected/auth-required to A2A status map; fail fast on unknowns ([#606](https://github.com/adcontextprotocol/adcp-client-python/issues/606)) ([89f9491](https://github.com/adcontextprotocol/adcp-client-python/commit/89f949105fa99c9fd2da4e0d3bef207be4471242))
* **webhooks:** correct type annotations for extract_webhook_result_data and payload builders ([#600](https://github.com/adcontextprotocol/adcp-client-python/issues/600)) ([e624b5c](https://github.com/adcontextprotocol/adcp-client-python/commit/e624b5c4e72754f0f5b3fd6b6bebc8abddefef5e))
* **webhooks:** reject unknown AdCP status in create_a2a_webhook_payload ([#605](https://github.com/adcontextprotocol/adcp-client-python/issues/605)) ([37d2cda](https://github.com/adcontextprotocol/adcp-client-python/commit/37d2cdacc609f7506d1c3556f2b5aa4b7fd95153))


### Documentation

* **contributing:** document PR title format to prevent silent CHANGELOG drops ([#580](https://github.com/adcontextprotocol/adcp-client-python/issues/580)) ([2c5ec64](https://github.com/adcontextprotocol/adcp-client-python/commit/2c5ec64a8e3a7109e0834bbbe7aa761ac87eebd1))

## [4.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.4.3...v4.5.0) (2026-05-07)


### Features

* **auth:** per-leg header config + agent-card bearerAuth scheme ([#595](https://github.com/adcontextprotocol/adcp-client-python/issues/595)) ([52f45ef](https://github.com/adcontextprotocol/adcp-client-python/commit/52f45efbc4e2ba20bbb824e3b86b17d171d7570b))


### Bug Fixes

* **client:** preserve agent_uri trailing slash; widen MCP URL fallbacks ([#582](https://github.com/adcontextprotocol/adcp-client-python/issues/582)) ([1db3ce3](https://github.com/adcontextprotocol/adcp-client-python/commit/1db3ce3d585bdc8af2425078981b53e69f1f49ce))

## [4.4.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.4.2...v4.4.3) (2026-05-05)


### Bug Fixes

* **server:** A2A auth middleware populates current_principal contextvars ([#592](https://github.com/adcontextprotocol/adcp-client-python/issues/592)) ([5430942](https://github.com/adcontextprotocol/adcp-client-python/commit/543094270f97685034e7e390199e1909222a451b))

## [4.4.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.4.1...v4.4.2) (2026-05-05)


### Bug Fixes

* **deps:** re-pin a2a-sdk&lt;1.0.2, add protobuf&gt;=6 floor + matrix canary ([#588](https://github.com/adcontextprotocol/adcp-client-python/issues/588)) ([1e16d6f](https://github.com/adcontextprotocol/adcp-client-python/commit/1e16d6f3523aee060d1912c9608127caed4190ea))

## [4.4.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.4.0...v4.4.1) (2026-05-05)


### Bug Fixes

* **client:** add extra_headers escape hatch for multi-tenant servers ([#585](https://github.com/adcontextprotocol/adcp-client-python/issues/585)) ([66b7456](https://github.com/adcontextprotocol/adcp-client-python/commit/66b745692cb5e3d1099424efdaed8e4ab0faa3a3))
* **deps:** bump a2a-sdk to &gt;=1.0.2,&lt;1.1 ([#586](https://github.com/adcontextprotocol/adcp-client-python/issues/586)) ([2fd640c](https://github.com/adcontextprotocol/adcp-client-python/commit/2fd640ce762eaaa0370869a01355da1f4afb8e35))

## [4.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.3.0...v4.4.0) (2026-05-04)


### Features

* **auth:** header_name + bearer_prefix_required on BearerTokenAuthMiddleware ([#545](https://github.com/adcontextprotocol/adcp-client-python/issues/545)) ([b16d18f](https://github.com/adcontextprotocol/adcp-client-python/commit/b16d18f88f4c905843e297c06341e475a89a991b))
* **buyer-agent-registry:** caching + rate-limit + audit emission ([#380](https://github.com/adcontextprotocol/adcp-client-python/issues/380)) ([#407](https://github.com/adcontextprotocol/adcp-client-python/issues/407)) ([5a1e6b6](https://github.com/adcontextprotocol/adcp-client-python/commit/5a1e6b620c86da88259f7477f91179762c4a04e2))
* **client:** looks_like_v3_capabilities — drop the v2-downgrade footgun on capabilities-validation failure ([#475](https://github.com/adcontextprotocol/adcp-client-python/issues/475)) ([385dc80](https://github.com/adcontextprotocol/adcp-client-python/commit/385dc80f9c2043d175b7420dda7cfa3a8d387403))
* **decisioning:** Account v3 projection helpers — bank-details write-only guard ([#356](https://github.com/adcontextprotocol/adcp-client-python/issues/356)) ([#366](https://github.com/adcontextprotocol/adcp-client-python/issues/366)) ([5d898b6](https://github.com/adcontextprotocol/adcp-client-python/commit/5d898b6dda23db54e56d155a1de151a14721cf56))
* **decisioning:** Account.mode + sandbox-authority gate for comply_test_controller (Phase 1) ([#483](https://github.com/adcontextprotocol/adcp-client-python/issues/483)) ([f5cd8cf](https://github.com/adcontextprotocol/adcp-client-python/commit/f5cd8cf7f4f2e03425302b5945d109c5f90cf2f9))
* **decisioning:** adopt structured capabilities in v3 reference seller ([8316105](https://github.com/adcontextprotocol/adcp-client-python/commit/83161053ecda45f10b2d263e902c628a6b158ef5)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** advertise_all kwarg + handler.get_advertised_tools ([#529](https://github.com/adcontextprotocol/adcp-client-python/issues/529)) ([8b1b384](https://github.com/adcontextprotocol/adcp-client-python/commit/8b1b384f410818ae0a35ad4bcaf1a496d706f3c6))
* **decisioning:** align AccountStore.resolution literal with JS + Tier 1 docs ([#330](https://github.com/adcontextprotocol/adcp-client-python/issues/330)) ([6490948](https://github.com/adcontextprotocol/adcp-client-python/commit/6490948ae5d9abb668775db50652c36b989a80e0))
* **decisioning:** AuthInfo.from_verified_signer — bridge to RFC 9421 verifier ([#365](https://github.com/adcontextprotocol/adcp-client-python/issues/365)) ([5ae109b](https://github.com/adcontextprotocol/adcp-client-python/commit/5ae109b893cedc998ffb0fa50699cb8af7cc8839))
* **decisioning:** boot-time capabilities response shape validation ([#422](https://github.com/adcontextprotocol/adcp-client-python/issues/422)) ([#446](https://github.com/adcontextprotocol/adcp-client-python/issues/446)) ([127f164](https://github.com/adcontextprotocol/adcp-client-python/commit/127f164faa18b51e24e050e934d9dbd41956c9e2))
* **decisioning:** boot-time validator for declared idempotency vs wired [@wrap](https://github.com/wrap) ([#543](https://github.com/adcontextprotocol/adcp-client-python/issues/543)) ([7657ad4](https://github.com/adcontextprotocol/adcp-client-python/commit/7657ad446b9bfd449b0170be7659838e093dc363))
* **decisioning:** BrandRights/ContentStandards/PropertyLists/CollectionLists Protocols (breadth sprint Batch 4 — FINAL) ([#335](https://github.com/adcontextprotocol/adcp-client-python/issues/335)) ([aeb2543](https://github.com/adcontextprotocol/adcp-client-python/commit/aeb25434847828928bca45644769e77e22a09905))
* **decisioning:** built-in fields projection on get_products responses ([#503](https://github.com/adcontextprotocol/adcp-client-python/issues/503)) ([06aaf51](https://github.com/adcontextprotocol/adcp-client-python/commit/06aaf5193890f96ab5730574498346e7380aeffb))
* **decisioning:** CampaignGovernancePlatform Protocol (breadth sprint Batch 3) ([#334](https://github.com/adcontextprotocol/adcp-client-python/issues/334)) ([2ca828a](https://github.com/adcontextprotocol/adcp-client-python/commit/2ca828a6ab84f49521b819aecd917924c02d80b0))
* **decisioning:** composeMethod + security composer helpers ([#466](https://github.com/adcontextprotocol/adcp-client-python/issues/466)) ([ddad4b9](https://github.com/adcontextprotocol/adcp-client-python/commit/ddad4b9853fb0df022eae5be3dec5ee660b76dc7))
* **decisioning:** comprehensive Emma DX follow-up (P0/P1/P2 + examples) ([#339](https://github.com/adcontextprotocol/adcp-client-python/issues/339)) ([985dcd9](https://github.com/adcontextprotocol/adcp-client-python/commit/985dcd9a287a89d1fb79e321f856075c3b31af71))
* **decisioning:** create_tenant_store — opinionated multi-tenant AccountStore with fail-closed isolation ([#473](https://github.com/adcontextprotocol/adcp-client-python/issues/473)) ([8dd5dab](https://github.com/adcontextprotocol/adcp-client-python/commit/8dd5dabc06f38f7045ec000190f6c8ad6565baa7))
* **decisioning:** createOAuthPassthroughResolver — Shape B account resolver factory ([#472](https://github.com/adcontextprotocol/adcp-client-python/issues/472)) ([defa022](https://github.com/adcontextprotocol/adcp-client-python/commit/defa022b5325d89a23c595521bd969eb2482d0dd))
* **decisioning:** createUpstreamHttpClient + createTranslationMap ([#464](https://github.com/adcontextprotocol/adcp-client-python/issues/464)) ([7e5f2c4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e5f2c4fad15ce5ce8d14b19955fafb66513e329))
* **decisioning:** CreativeBuilderPlatform + CreativeAdServerPlatform (breadth sprint Batch 2) ([#333](https://github.com/adcontextprotocol/adcp-client-python/issues/333)) ([5921949](https://github.com/adcontextprotocol/adcp-client-python/commit/592194904ee70424d50f8421cf57812c0668a010))
* **decisioning:** credential-leak strip on every echo path + ctx_metadata guidance ([#481](https://github.com/adcontextprotocol/adcp-client-python/issues/481)) ([52b15fa](https://github.com/adcontextprotocol/adcp-client-python/commit/52b15fa2f252b4e213f2dd2a5795dba08700019e))
* **decisioning:** cursor-based pagination helper for list responses ([#499](https://github.com/adcontextprotocol/adcp-client-python/issues/499)) ([524c608](https://github.com/adcontextprotocol/adcp-client-python/commit/524c608fb1ea2fdf9c8c7659172bec731f4a2ff3))
* **decisioning:** F12 — auto-emit completion webhook on sync mutating responses ([#331](https://github.com/adcontextprotocol/adcp-client-python/issues/331)) ([9d29754](https://github.com/adcontextprotocol/adcp-client-python/commit/9d29754e310e370ca8b9730d61070513640d1e45))
* **decisioning:** handoff_to_workflow — externally-completed task primitive ([#336](https://github.com/adcontextprotocol/adcp-client-python/issues/336)) ([bff48ab](https://github.com/adcontextprotocol/adcp-client-python/commit/bff48abbc26a33a7649ca0264329bcba294dc6fa))
* **decisioning:** LazyPlatformRouter for tenant-on-first-request construction ([#552](https://github.com/adcontextprotocol/adcp-client-python/issues/552)) ([98fd456](https://github.com/adcontextprotocol/adcp-client-python/commit/98fd4566c57925da84a34cabca37281901882350))
* **decisioning:** mock-mode upstream URL routing — Account.metadata['mock_upstream_url'] + DecisioningPlatform.upstream_for (Phase 2) ([#487](https://github.com/adcontextprotocol/adcp-client-python/issues/487)) ([5c605b4](https://github.com/adcontextprotocol/adcp-client-python/commit/5c605b463c2fa48bc079ed301cffc5608a5b001c))
* **decisioning:** MockAdServer Protocol + /_debug/traffic counters ([#383](https://github.com/adcontextprotocol/adcp-client-python/issues/383)) ([#405](https://github.com/adcontextprotocol/adcp-client-python/issues/405)) ([53d8b8c](https://github.com/adcontextprotocol/adcp-client-python/commit/53d8b8cbe7be5208e3d1250a7e1068f93c33ca28))
* **decisioning:** PgBuyerAgentRegistry — durable Tier 2 commercial-identity store ([#364](https://github.com/adcontextprotocol/adcp-client-python/issues/364)) ([fbdcb31](https://github.com/adcontextprotocol/adcp-client-python/commit/fbdcb31f2e4d18a8cff6875aa6ad5fd7b5643e5f))
* **decisioning:** PlatformRouter + multi-platform proof ([#477](https://github.com/adcontextprotocol/adcp-client-python/issues/477)) ([#490](https://github.com/adcontextprotocol/adcp-client-python/issues/490)) ([786e6a2](https://github.com/adcontextprotocol/adcp-client-python/commit/786e6a2708522e4b6308b91534b1f412ca58ae9d))
* **decisioning:** PostgresTaskRegistry — durable HITL task state (v6.1) ([#361](https://github.com/adcontextprotocol/adcp-client-python/issues/361)) ([e01eef0](https://github.com/adcontextprotocol/adcp-client-python/commit/e01eef0a3f4e3d4eb3acfb66f22d9486f101d54f))
* **decisioning:** ProductConfigStore lookup helper for create_media_buy ([#498](https://github.com/adcontextprotocol/adcp-client-python/issues/498)) ([59f3b6e](https://github.com/adcontextprotocol/adcp-client-python/commit/59f3b6e2968fb5b2ece8f745e6af386a8bf4cf2a))
* **decisioning:** project full capability blocks via DecisioningCapabilities ([c09433c](https://github.com/adcontextprotocol/adcp-client-python/commit/c09433c2526d3a7635ea6cb7a975f840e03dc82d)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** project full get_adcp_capabilities response schema into DecisioningCapabilities ([55613f8](https://github.com/adcontextprotocol/adcp-client-python/commit/55613f8def13d0c388f131709262c9003b26add1))
* **decisioning:** property_list resolver + intersection helper for get_products ([#500](https://github.com/adcontextprotocol/adcp-client-python/issues/500)) ([1dfdcd5](https://github.com/adcontextprotocol/adcp-client-python/commit/1dfdcd5e00242e3e79faba6f4a255fe822194cb0))
* **decisioning:** ProposalManager v1 — Protocol + MockProposalManager forwarder + tenant binding ([#504](https://github.com/adcontextprotocol/adcp-client-python/issues/504)) ([fe8e5b0](https://github.com/adcontextprotocol/adcp-client-python/commit/fe8e5b0382324365a5b86bd4467853b6284f354a))
* **decisioning:** ProposalManager v1.5 — primitives, capability validation, lifecycle helpers ([#538](https://github.com/adcontextprotocol/adcp-client-python/issues/538)-impl) ([#550](https://github.com/adcontextprotocol/adcp-client-python/issues/550)) ([c7c317e](https://github.com/adcontextprotocol/adcp-client-python/commit/c7c317eb1f466c32d696ff135de1d55d8f074889))
* **decisioning:** re-export SignalsFeatures + ContentStandards capability sub-models ([74671d0](https://github.com/adcontextprotocol/adcp-client-python/commit/74671d0efe20fb3f1abcd28650eb8fc121163292)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** refine[] flow scaffold for get_products ([#496](https://github.com/adcontextprotocol/adcp-client-python/issues/496)) ([#505](https://github.com/adcontextprotocol/adcp-client-python/issues/505)) ([b584e70](https://github.com/adcontextprotocol/adcp-client-python/commit/b584e70e8563044434898d0b78c3ca00d3c13eea))
* **decisioning:** retype DecisioningCapabilities.specialisms to Specialism enum union ([9fb7fc9](https://github.com/adcontextprotocol/adcp-client-python/commit/9fb7fc93a9cbc6602cffe0ee88d7d8e118390b77)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** SignalsPlatform + AudiencePlatform Protocols (breadth sprint Batch 1) ([#332](https://github.com/adcontextprotocol/adcp-client-python/issues/332)) ([c66ff72](https://github.com/adcontextprotocol/adcp-client-python/commit/c66ff72688bee46d6e34aad08840938b278dc8fe))
* **decisioning:** state-machine helpers + typed exception classes + ref_account_id ([#465](https://github.com/adcontextprotocol/adcp-client-python/issues/465)) ([9301acf](https://github.com/adcontextprotocol/adcp-client-python/commit/9301acf01576b24ae79718a9792bee385e9d7717))
* **decisioning:** surface capability sub-models via adcp.decisioning.capabilities ([bc5bb9a](https://github.com/adcontextprotocol/adcp-client-python/commit/bc5bb9af06a6c189aa3219221d2fac4078cc5706)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** TaskHandoff create_media_buy on_complete + on_failure hooks ([#561](https://github.com/adcontextprotocol/adcp-client-python/issues/561)) ([3072c6e](https://github.com/adcontextprotocol/adcp-client-python/commit/3072c6e0675a707ec8c933c5c20e49efb3927fff))
* **decisioning:** Tier 2 — BuyerAgentRegistry + dispatch wire-up + AuthInfo v3 fields ([#349](https://github.com/adcontextprotocol/adcp-client-python/issues/349)) ([#359](https://github.com/adcontextprotocol/adcp-client-python/issues/359)) ([9dad22c](https://github.com/adcontextprotocol/adcp-client-python/commit/9dad22c94f15052777cddf4652b007a44d2f1136))
* **decisioning:** time_budget deadline wrapper + incomplete projection on get_products ([#501](https://github.com/adcontextprotocol/adcp-client-python/issues/501)) ([bc6ad13](https://github.com/adcontextprotocol/adcp-client-python/commit/bc6ad13ee18454c2091f5d8951574761ca1c0df0))
* **decisioning:** UserWarning when sales-* required methods missing ([#423](https://github.com/adcontextprotocol/adcp-client-python/issues/423)) ([#445](https://github.com/adcontextprotocol/adcp-client-python/issues/445)) ([5349ddc](https://github.com/adcontextprotocol/adcp-client-python/commit/5349ddc91b0299f18b96e7fb75383971c7446136))
* **decisioning:** v6.0 DecisioningPlatform foundation (skeleton + design) ([#316](https://github.com/adcontextprotocol/adcp-client-python/issues/316)) ([3539359](https://github.com/adcontextprotocol/adcp-client-python/commit/353935951a7358ea749519a702b2bb5b54355a1c))
* **decisioning:** warn when compliance_testing capability is declared without test_controller wired ([37f42a7](https://github.com/adcontextprotocol/adcp-client-python/commit/37f42a76402bcb4a8dbcf90a1af6cf7481fbd4e7)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** warn when supported_protocols is auto-derived from specialisms ([a0eb1e2](https://github.com/adcontextprotocol/adcp-client-python/commit/a0eb1e265562f7a5d8e0fc1ee84b76c44e157d85)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** WebhookDeliverySupervisor + SQLAlchemy A2A stores example ([#348](https://github.com/adcontextprotocol/adcp-client-python/issues/348)) ([73a7512](https://github.com/adcontextprotocol/adcp-client-python/commit/73a7512cd3d5c3fcee265455f7e54d7738c77124))
* **decisioning:** widen DecisioningCapabilities with structured wire fields ([5a5219e](https://github.com/adcontextprotocol/adcp-client-python/commit/5a5219e2f6fb965ff489f5ae19feaaf10c953e3c)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **examples:** v3 reference seller — runnable Tier 2 + v3 wiring ([#357](https://github.com/adcontextprotocol/adcp-client-python/issues/357)) ([#373](https://github.com/adcontextprotocol/adcp-client-python/issues/373)) ([cda07f9](https://github.com/adcontextprotocol/adcp-client-python/commit/cda07f997ce9b5cca40f6149b439e7ac0769ddb3))
* **migrate:** --auto-apply mode for mechanically-rewritable codemod findings ([#540](https://github.com/adcontextprotocol/adcp-client-python/issues/540)) ([d19e71e](https://github.com/adcontextprotocol/adcp-client-python/commit/d19e71e0deed2514fd87a6e30f0e8d145a2e1efb))
* **migrate:** flag MediaBuyStatus.pending_activation split in v3-to-v4 codemod ([#523](https://github.com/adcontextprotocol/adcp-client-python/issues/523)) ([d0659c7](https://github.com/adcontextprotocol/adcp-client-python/commit/d0659c759dbc79f8086ee02a377609c172ea57a2))
* **schemas:** bundle adcp-agents.json as adcp.schemas package, eliminate inlined test copy ([#442](https://github.com/adcontextprotocol/adcp-client-python/issues/442)) ([9a8fef1](https://github.com/adcontextprotocol/adcp-client-python/commit/9a8fef13f74371e13b39e92da9828e0e348229d4))
* **server:** /.well-known/adcp-agents.json discovery endpoint ([#381](https://github.com/adcontextprotocol/adcp-client-python/issues/381)) ([#406](https://github.com/adcontextprotocol/adcp-client-python/issues/406)) ([e6dfaad](https://github.com/adcontextprotocol/adcp-client-python/commit/e6dfaad8679d58f25c417c313ff054aff8b87499))
* **server/a2a:** structured error parity with MCP — emit field/details/retry_after, catch decisioning AdcpError (closes [#530](https://github.com/adcontextprotocol/adcp-client-python/issues/530)) ([#536](https://github.com/adcontextprotocol/adcp-client-python/issues/536)) ([423d975](https://github.com/adcontextprotocol/adcp-client-python/commit/423d9758e654664a1eb8094757679d52b27f394d))
* **server/idempotency:** complete PgBackend for multi-worker durable replay ([#555](https://github.com/adcontextprotocol/adcp-client-python/issues/555)) ([1123458](https://github.com/adcontextprotocol/adcp-client-python/commit/11234586f87d36aa2cdf9e1bd192a60a80913788))
* **server:** Account v3 wire fields + AccountStore.upsert/list/syncGovernance receive ResolveContext ([#469](https://github.com/adcontextprotocol/adcp-client-python/issues/469)) ([62b58dc](https://github.com/adcontextprotocol/adcp-client-python/commit/62b58dc3e211e69814a4993ab32726ed514c297e))
* **server:** add asgi_middleware param to serve() ([#441](https://github.com/adcontextprotocol/adcp-client-python/issues/441)) ([69211a3](https://github.com/adcontextprotocol/adcp-client-python/commit/69211a3e17efc8b8fd7512e501c164e83ec9c222))
* **server:** AuditSink Protocol + LoggingAuditSink/SlackAlertSink reference impls ([#362](https://github.com/adcontextprotocol/adcp-client-python/issues/362)) ([66c3c57](https://github.com/adcontextprotocol/adcp-client-python/commit/66c3c57a70d29d778069665e1e0fb3b93966b1ae))
* **server:** CallableSubdomainTenantRouter for DB-backed tenant lookups ([#544](https://github.com/adcontextprotocol/adcp-client-python/issues/544)) ([80876c1](https://github.com/adcontextprotocol/adcp-client-python/commit/80876c165fa492799c804f44def23d12289a36ac))
* **server:** createMediaBuyStore — opt-in targeting_overlay echo for property-lists / collection-lists sellers ([#474](https://github.com/adcontextprotocol/adcp-client-python/issues/474)) ([4ba19fc](https://github.com/adcontextprotocol/adcp-client-python/commit/4ba19fc199ca715adc54d885c00b6a33b90ca94f))
* **server:** createRosterAccountStore — Shape C explicit AccountStore for publisher-curated rosters ([#471](https://github.com/adcontextprotocol/adcp-client-python/issues/471)) ([7f919cc](https://github.com/adcontextprotocol/adcp-client-python/commit/7f919cc0c13c219b2a183adeb14caaa14964901d))
* **server:** default validation=strict in serve() — wire-conformance by default ([#439](https://github.com/adcontextprotocol/adcp-client-python/issues/439)) ([a29b61f](https://github.com/adcontextprotocol/adcp-client-python/commit/a29b61f944732cdee8bff3f11310a67035349edb))
* **server:** introduce ServeConfig dataclass to consolidate serve() kwargs ([#437](https://github.com/adcontextprotocol/adcp-client-python/issues/437)) ([07db849](https://github.com/adcontextprotocol/adcp-client-python/commit/07db849d51e95df4809dd47d404fa95c5469e5b1))
* **server:** MCP error responses populate structuredContent.adcp_error (closes [#509](https://github.com/adcontextprotocol/adcp-client-python/issues/509)) ([#525](https://github.com/adcontextprotocol/adcp-client-python/issues/525)) ([b50a87a](https://github.com/adcontextprotocol/adcp-client-python/commit/b50a87ad63a5f00d53e03398d8ee7d9b055879d2))
* **server:** SubdomainTenantRouter middleware for multi-tenant deployments ([#355](https://github.com/adcontextprotocol/adcp-client-python/issues/355)) ([#368](https://github.com/adcontextprotocol/adcp-client-python/issues/368)) ([1e27dad](https://github.com/adcontextprotocol/adcp-client-python/commit/1e27dad86787cfa09155e937fa0c3b2e7d169911))
* **server:** synthesize host:* siblings for bare allowed_hosts ([#537](https://github.com/adcontextprotocol/adcp-client-python/issues/537)) ([2733423](https://github.com/adcontextprotocol/adcp-client-python/commit/2733423bb8286ee809f9003804de096ce9fd9e0f))
* **server:** transport="both" — host MCP and A2A on a single binary ([#354](https://github.com/adcontextprotocol/adcp-client-python/issues/354)) ([#370](https://github.com/adcontextprotocol/adcp-client-python/issues/370)) ([1d5d907](https://github.com/adcontextprotocol/adcp-client-python/commit/1d5d9074bc4868a6573fe1e2d862a660767dfab7))
* **signing:** async_resolve_agent — bootstrap to JWKS via brand.json ([#389](https://github.com/adcontextprotocol/adcp-client-python/issues/389)) ([0d78bd1](https://github.com/adcontextprotocol/adcp-client-python/commit/0d78bd137391207313281f5abf0f364c5200e85e))
* **signing:** v3-identity Tier 1 — BrandJsonJwksResolver + CapabilityCache (port from JS) ([#345](https://github.com/adcontextprotocol/adcp-client-python/issues/345)) ([a016eca](https://github.com/adcontextprotocol/adcp-client-python/commit/a016eca80bfa9ee3db90d62045a847cb29004c8a))
* **signing:** verify_from_agent_url — single-call resolver+verifier factory ([#401](https://github.com/adcontextprotocol/adcp-client-python/issues/401)) ([5931921](https://github.com/adcontextprotocol/adcp-client-python/commit/5931921a483fa2b1126e13c71da2e882812a16f7))
* **storyboards:** require full proposal_finalize chain after @adcp/sdk@6.10.0 ([#565](https://github.com/adcontextprotocol/adcp-client-python/issues/565)) ([b1fe9d5](https://github.com/adcontextprotocol/adcp-client-python/commit/b1fe9d572253cab28ce6362d0bee7abb8ffb7fed))
* **testing:** add build_test_client async context manager ([#554](https://github.com/adcontextprotocol/adcp-client-python/issues/554)) ([5f038e5](https://github.com/adcontextprotocol/adcp-client-python/commit/5f038e5cc442173ed3e2726e38f856610d898473))
* **testing:** make_request_context + build_asgi_app helpers ([#535](https://github.com/adcontextprotocol/adcp-client-python/issues/535)) ([6869976](https://github.com/adcontextprotocol/adcp-client-python/commit/68699763e917980f6d7ad75e4a1364a2dc188715))
* **testing:** storyboard runner matrix entry for v3 reference seller ([#410](https://github.com/adcontextprotocol/adcp-client-python/issues/410)) ([#426](https://github.com/adcontextprotocol/adcp-client-python/issues/426)) ([f047c23](https://github.com/adcontextprotocol/adcp-client-python/commit/f047c23616250dc12631a953e9c0f0b65b502af6))
* **types,decisioning:** close salesagent migration export gaps ([#511](https://github.com/adcontextprotocol/adcp-client-python/issues/511)) ([97a52e8](https://github.com/adcontextprotocol/adcp-client-python/commit/97a52e8412319e1693415af21dec47fcf788b3fd))
* **types:** Account v3 projection helpers — bank-details write-only guard ([#371](https://github.com/adcontextprotocol/adcp-client-python/issues/371)) ([e4415e3](https://github.com/adcontextprotocol/adcp-client-python/commit/e4415e3f7aec181100b8b2581d71e0a54d1a4728))
* **types:** narrow discriminated-union errors (Stability AI Emma P2) ([#340](https://github.com/adcontextprotocol/adcp-client-python/issues/340)) ([ad8b520](https://github.com/adcontextprotocol/adcp-client-python/commit/ad8b5206c6ef7eac088f335b00902a16c4eacd3d))
* **v3-ref-seller:** broaden sales surface + sync_accounts + invoice_recipient ([#408](https://github.com/adcontextprotocol/adcp-client-python/issues/408)) ([f1e325b](https://github.com/adcontextprotocol/adcp-client-python/commit/f1e325bd9682e2792d9234ceb5adb31b8d77ab48))
* **v3-ref-seller:** enable server validation + declare account.supported_billing ([#402](https://github.com/adcontextprotocol/adcp-client-python/issues/402)) ([ac7a61f](https://github.com/adcontextprotocol/adcp-client-python/commit/ac7a61fae0f41b2bf51b5e560edc118437f07638))
* **v3-ref-seller:** translator pattern with JS mock-server upstream ([#447](https://github.com/adcontextprotocol/adcp-client-python/issues/447)) ([4185ced](https://github.com/adcontextprotocol/adcp-client-python/commit/4185cedce4cb27dbe6cfc0e104398d6811a48ccc))
* **validation:** ADCP_VALIDATION_MODE env var + outputSchema on tools/list ([#391](https://github.com/adcontextprotocol/adcp-client-python/issues/391)) ([fa35bfb](https://github.com/adcontextprotocol/adcp-client-python/commit/fa35bfb5f4a17d97df6ce038e8b15cb54e88334e))
* **validation:** oneOf near-miss validator hints + issues[].hint on every VALIDATION_ERROR ([#476](https://github.com/adcontextprotocol/adcp-client-python/issues/476)) ([9985086](https://github.com/adcontextprotocol/adcp-client-python/commit/9985086c23cbab80cf67348e0c84177f749f733f))
* **webhook:** PgWebhookDeliverySupervisor — Postgres-backed multi-worker delivery ([#360](https://github.com/adcontextprotocol/adcp-client-python/issues/360)) ([5f1f3a0](https://github.com/adcontextprotocol/adcp-client-python/commit/5f1f3a0fca2162547dda0c24c6f4723daced6b0b))
* **webhooks:** HMAC/bearer/Docker/Standard Webhooks delivery modes ([#482](https://github.com/adcontextprotocol/adcp-client-python/issues/482)) ([5d2c220](https://github.com/adcontextprotocol/adcp-client-python/commit/5d2c2208016b2355fbd0350a9ce039398abffb8d))


### Bug Fixes

* **auth:** populate ctx.auth_principal from bearer ContextVar ([#574](https://github.com/adcontextprotocol/adcp-client-python/issues/574)) ([6c49b31](https://github.com/adcontextprotocol/adcp-client-python/commit/6c49b319b3a994eee475f45c8122b96bc10cf984))
* **ci:** add --extra dev to pre-commit mypy hook so types-protobuf stubs are present ([#431](https://github.com/adcontextprotocol/adcp-client-python/issues/431)) ([254d0e2](https://github.com/adcontextprotocol/adcp-client-python/commit/254d0e2173c300598919e9fc1203fe141e934e7c))
* **ci:** add concurrency group to cancel superseded runs on force-push ([#444](https://github.com/adcontextprotocol/adcp-client-python/issues/444)) ([272fb01](https://github.com/adcontextprotocol/adcp-client-python/commit/272fb0106a1b85ab40f5621e7dcd209a4cffca10)), closes [#413](https://github.com/adcontextprotocol/adcp-client-python/issues/413)
* **ci:** align pre-commit mypy with CI — install mypy in uv dev group ([#427](https://github.com/adcontextprotocol/adcp-client-python/issues/427)) ([d3d8f7b](https://github.com/adcontextprotocol/adcp-client-python/commit/d3d8f7bb048b9c328550003d10aa4705f6e21a93))
* **ci:** pre-install @adcp/client + bump readiness window for v3 storyboard ([#448](https://github.com/adcontextprotocol/adcp-client-python/issues/448)) ([6b89599](https://github.com/adcontextprotocol/adcp-client-python/commit/6b89599ca25a948f378c2df214e8d4a7c8f6791f))
* **decisioning:** address expert review — major_versions passthrough, supported_protocols default, nested re-exports ([b72b744](https://github.com/adcontextprotocol/adcp-client-python/commit/b72b74485a5fb1c6800bc2659e0ec22740c90fc0)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** apply 3.10 mock-target fix to second compliance_testing test ([d086aa8](https://github.com/adcontextprotocol/adcp-client-python/commit/d086aa88d8a709a7e8a5b2876b9079dba540fc8f)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** fire legacy-field DeprecationWarnings at construction ([679709b](https://github.com/adcontextprotocol/adcp-client-python/commit/679709b1a269cbe4510264dad0c8bb8588ab48ee)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** handle Specialism|str union in create_media_buy_store ([6f3faa0](https://github.com/adcontextprotocol/adcp-client-python/commit/6f3faa0447c328ca82ee29e03e52ee6a4f2a5140)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** handler shims for every non-sales wire tool ([#337](https://github.com/adcontextprotocol/adcp-client-python/issues/337)) ([a51c5a4](https://github.com/adcontextprotocol/adcp-client-python/commit/a51c5a49d99132a51f1b95721f5d4329110fe164))
* **decisioning:** mock target Python 3.10 import-resolution compat ([40b4517](https://github.com/adcontextprotocol/adcp-client-python/commit/40b4517f57054e3fa1115c1e8d2d0a4e1d2abdcc)), closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)
* **decisioning:** post-[#484](https://github.com/adcontextprotocol/adcp-client-python/issues/484) capabilities-projection polish (closes [#485](https://github.com/adcontextprotocol/adcp-client-python/issues/485)) ([87bacfb](https://github.com/adcontextprotocol/adcp-client-python/commit/87bacfbe708b5eca8f56b151572541c934bb7f97))
* **decisioning:** TaskHandoff registry.fail/complete echo request context ([#569](https://github.com/adcontextprotocol/adcp-client-python/issues/569)) ([b73b899](https://github.com/adcontextprotocol/adcp-client-python/commit/b73b8999c229287a5c1ba3364b17b4233c2aa438))
* **decisioning:** three Emma cross-cutting findings + matrix runner ([#341](https://github.com/adcontextprotocol/adcp-client-python/issues/341)) ([4938ee1](https://github.com/adcontextprotocol/adcp-client-python/commit/4938ee1f913c37ecd5ac3b6f2c9a368b0364e405))
* **decisioning:** Tier 2 codes → spec-conformant PERMISSION_DENIED ([#375](https://github.com/adcontextprotocol/adcp-client-python/issues/375)) ([#393](https://github.com/adcontextprotocol/adcp-client-python/issues/393)) ([870e98a](https://github.com/adcontextprotocol/adcp-client-python/commit/870e98ad6657a0dd2214d695765e3b5bc6b7228b))
* **decisioning:** Tier 2 expert-review fix-pack ([#372](https://github.com/adcontextprotocol/adcp-client-python/issues/372)) ([9605f44](https://github.com/adcontextprotocol/adcp-client-python/commit/9605f44518c79c544d3ff1539395234c3f8b73a8))
* **decisioning:** update v3 reference seller smoke tests for Specialism|str union ([09c5669](https://github.com/adcontextprotocol/adcp-client-python/commit/09c5669d1f1f9669adc3a21b47c47e63169528ab)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **decisioning:** wire-path dispatch + F12 silent no-op (Emma sales-direct P0s) ([#338](https://github.com/adcontextprotocol/adcp-client-python/issues/338)) ([50c985e](https://github.com/adcontextprotocol/adcp-client-python/commit/50c985eda951fa9a720ad9c5ff0bb758efdd812f))
* **examples/multi_platform_seller:** align mocks with wire contract; storyboard gate now blocking ([#508](https://github.com/adcontextprotocol/adcp-client-python/issues/508)) ([863bb93](https://github.com/adcontextprotocol/adcp-client-python/commit/863bb933f88d12b987bc64aeff109636986c639a))
* **examples/multi_platform_seller:** list_creatives populates query_summary (closes [#510](https://github.com/adcontextprotocol/adcp-client-python/issues/510)) ([#521](https://github.com/adcontextprotocol/adcp-client-python/issues/521)) ([c7cfe6f](https://github.com/adcontextprotocol/adcp-client-python/commit/c7cfe6fb05622cb68fb194f24dfef4dea8fc317b))
* **idempotency:** @IdempotencyStore.wrap supports arg-projected methods ([#567](https://github.com/adcontextprotocol/adcp-client-python/issues/567)) ([1abdae6](https://github.com/adcontextprotocol/adcp-client-python/commit/1abdae676c8f3bcf2bef48ea5a6d192a5da7de92))
* **migrate:** per-symbol replacement for generated_poc reach-ins ([#329](https://github.com/adcontextprotocol/adcp-client-python/issues/329)) ([100680b](https://github.com/adcontextprotocol/adcp-client-python/commit/100680beba6ea99d5bca606d4582c4e7b6559d34))
* **server:** BearerTokenAuthMiddleware now populates ctx.auth_info for bearer flows ([#579](https://github.com/adcontextprotocol/adcp-client-python/issues/579)) ([901aa53](https://github.com/adcontextprotocol/adcp-client-python/commit/901aa53e6b86b3d8bde92ff4a434cd19dbc9f1f3))
* **server:** echo request context on AdcpError error envelopes ([#560](https://github.com/adcontextprotocol/adcp-client-python/issues/560)) ([2e351b0](https://github.com/adcontextprotocol/adcp-client-python/commit/2e351b0d20c73c8483deeaa4c0efa89d3c453af7))
* **server:** protocol-polish follow-ups from PR [#341](https://github.com/adcontextprotocol/adcp-client-python/issues/341) ([#342](https://github.com/adcontextprotocol/adcp-client-python/issues/342)) ([5a37adc](https://github.com/adcontextprotocol/adcp-client-python/commit/5a37adca7364f8c0892d991540444caf024eda0c))
* **testing:** make a2a_compat_shim resilient to wrong a2a-sdk in /tmp worktrees ([#433](https://github.com/adcontextprotocol/adcp-client-python/issues/433)) ([c5c581d](https://github.com/adcontextprotocol/adcp-client-python/commit/c5c581dedb591d37565f52fff69d5f5e13619164))
* **types:** CreateMediaBuy handler return type covers all 3 branches + add Submitted alias ([#575](https://github.com/adcontextprotocol/adcp-client-python/issues/575)) ([f7960ed](https://github.com/adcontextprotocol/adcp-client-python/commit/f7960ed5778e6d96299eaa7246afa8a03682de9f))


### Performance Improvements

* **ci:** cache ~/.npm + drop per-invocation npx for storyboard runners ([#450](https://github.com/adcontextprotocol/adcp-client-python/issues/450)) ([386cb15](https://github.com/adcontextprotocol/adcp-client-python/commit/386cb15071673a7340a54b31db07bd07ac448300))
* **server:** lazy-load Pydantic schema generation to fix storyboard readiness flake ([#435](https://github.com/adcontextprotocol/adcp-client-python/issues/435)) ([8664ea3](https://github.com/adcontextprotocol/adcp-client-python/commit/8664ea37a4468646a1caef3238d7eb3d3b28a9f5))


### Documentation

* **adcp:** document git worktree isolation pattern for parallel agents ([#428](https://github.com/adcontextprotocol/adcp-client-python/issues/428)) ([117d4f2](https://github.com/adcontextprotocol/adcp-client-python/commit/117d4f2f4bd1979123d91d4e590aebab8969b814))
* **adcp:** fix a2a-sdk 1.0.x symbol guidance in v3→v4 migration guide ([#524](https://github.com/adcontextprotocol/adcp-client-python/issues/524)) ([57cb4e5](https://github.com/adcontextprotocol/adcp-client-python/commit/57cb4e51261e5b929d056005ed6138fbc8d5722d)), closes [#514](https://github.com/adcontextprotocol/adcp-client-python/issues/514)
* **agents:** add parallel agent coordination protocol to CLAUDE.md ([#430](https://github.com/adcontextprotocol/adcp-client-python/issues/430)) ([abf0d65](https://github.com/adcontextprotocol/adcp-client-python/commit/abf0d65563f3cde45d907950214fbd16d3a2857f))
* **decisioning:** adopter guide for declaring capabilities ([f2e8f9a](https://github.com/adcontextprotocol/adcp-client-python/commit/f2e8f9acbe598ed4b9b02fe5afebdc3fac80bd7a)), closes [#479](https://github.com/adcontextprotocol/adcp-client-python/issues/479)
* **examples:** Alembic migration scaffold for v3 reference seller ([#390](https://github.com/adcontextprotocol/adcp-client-python/issues/390)) ([3035c25](https://github.com/adcontextprotocol/adcp-client-python/commit/3035c25ba906680facb685c66df784cab6d3de49))
* **examples:** expand hello_seller.py to full 9-method sales-non-guaranteed surface ([#531](https://github.com/adcontextprotocol/adcp-client-python/issues/531)) ([7d21302](https://github.com/adcontextprotocol/adcp-client-python/commit/7d213026414038e4a92e4318ba8a3c9194e04ea1))
* **examples:** webhook wiring recipe — handler-authoring section + expanded hello_seller + new with_webhooks example ([#551](https://github.com/adcontextprotocol/adcp-client-python/issues/551)) ([6cf71cb](https://github.com/adcontextprotocol/adcp-client-python/commit/6cf71cbb7fed2169f43c847fc28f5685c29a995f))
* **migration:** anchor v3→v4 adopter numbers to v4.0 release, point to live codemod ([#522](https://github.com/adcontextprotocol/adcp-client-python/issues/522)) ([11732c8](https://github.com/adcontextprotocol/adcp-client-python/commit/11732c87bd494874801ec55ae139634a7a604fa6))
* **proposals:** product architecture — layered model + two-platform composition ([#502](https://github.com/adcontextprotocol/adcp-client-python/issues/502)) ([69c585c](https://github.com/adcontextprotocol/adcp-client-python/commit/69c585c962c2e531fd7d5d76d9be0a326ca7eea7))
* **proposals:** ProposalManager v1.5 design — session cache, finalize, expires_at, capability validation, recipe lifecycle ([#538](https://github.com/adcontextprotocol/adcp-client-python/issues/538)) ([8ea85ad](https://github.com/adcontextprotocol/adcp-client-python/commit/8ea85ad992b5571b84c88ab7b5a24e824339e575))
* **proposals:** when to use which proposal surface ([#533](https://github.com/adcontextprotocol/adcp-client-python/issues/533)) ([a9fd18a](https://github.com/adcontextprotocol/adcp-client-python/commit/a9fd18aa8aba806204a054c315797ea8da1beb9e))

## [4.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.2.0...v4.3.0) (2026-04-30)


### Features

* **server:** public register_handler_tools seam + advertised_tools class attr ([#318](https://github.com/adcontextprotocol/adcp-client-python/issues/318)) ([d96822a](https://github.com/adcontextprotocol/adcp-client-python/commit/d96822a64b54289c23e143b39d5e95808b65c1c2))
* **signing:** SigningProvider Protocol for KMS-backed signing ([#283](https://github.com/adcontextprotocol/adcp-client-python/issues/283)) ([#323](https://github.com/adcontextprotocol/adcp-client-python/issues/323)) ([4de648e](https://github.com/adcontextprotocol/adcp-client-python/commit/4de648e27f0df522269e9cfb28a5b40aa8138527))


### Bug Fixes

* **examples:** close last 5 storyboard fixture-dependent failures ([#319](https://github.com/adcontextprotocol/adcp-client-python/issues/319)) ([#322](https://github.com/adcontextprotocol/adcp-client-python/issues/322)) ([d92cfb1](https://github.com/adcontextprotocol/adcp-client-python/commit/d92cfb13839fa26a4ab69ae2db941c752db054a1))
* **examples:** seed_product complete defaults + format_ids agent_url normalization ([#319](https://github.com/adcontextprotocol/adcp-client-python/issues/319)) ([#321](https://github.com/adcontextprotocol/adcp-client-python/issues/321)) ([046b15e](https://github.com/adcontextprotocol/adcp-client-python/commit/046b15e429b40412a284d50e9d28bf884355c80f))


### Documentation

* **handler-authoring:** expand with salesagent migration production patterns ([#326](https://github.com/adcontextprotocol/adcp-client-python/issues/326)) ([ce4c5df](https://github.com/adcontextprotocol/adcp-client-python/commit/ce4c5df50fa156f3ff318c6a4c6376019adff540))

## [4.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.1.0...v4.2.0) (2026-04-30)


### Features

* **examples:** DemoStore overrides for force_create_media_buy_arm, force_task_completion, and seed_* scenarios ([#313](https://github.com/adcontextprotocol/adcp-client-python/issues/313)) ([e2a2707](https://github.com/adcontextprotocol/adcp-client-python/commit/e2a270778960a891cdb8afa8d30d00e3570afd4d))
* **sdk:** per-instance adcp_version pin + wire emission (Stage 2 + 3a) ([#294](https://github.com/adcontextprotocol/adcp-client-python/issues/294)) ([4aa7a6d](https://github.com/adcontextprotocol/adcp-client-python/commit/4aa7a6d1a19a6ff681b13d773e55cfb09bab495f))
* **server:** add force_create_media_buy_arm + force_task_completion controller scenarios ([#282](https://github.com/adcontextprotocol/adcp-client-python/issues/282)) ([9818250](https://github.com/adcontextprotocol/adcp-client-python/commit/9818250c75bc08deaf43af5c829c78eabb1cd342))
* **test-controller:** add seed_creative_format scenario; advertise force_session_status in capabilities ([#315](https://github.com/adcontextprotocol/adcp-client-python/issues/315)) ([ce7e9ab](https://github.com/adcontextprotocol/adcp-client-python/commit/ce7e9ab2c9569a69a39601b224278c0b7a349b1e))


### Bug Fixes

* **examples:** seller_agent.py AdCP 3.0.1 storyboard compliance (items 1-6 of [#304](https://github.com/adcontextprotocol/adcp-client-python/issues/304)) ([#310](https://github.com/adcontextprotocol/adcp-client-python/issues/310)) ([04966d7](https://github.com/adcontextprotocol/adcp-client-python/commit/04966d7183811238d57e28a3aebc63e6de135a32))
* **server:** comply_test_controller returns dict to fix controller_detected: false ([#317](https://github.com/adcontextprotocol/adcp-client-python/issues/317)) ([9244d46](https://github.com/adcontextprotocol/adcp-client-python/commit/9244d464e756dcef969ebdb3f9b49369c06a1f58))
* **server:** fix streamable-http ASGI error, host binding, and AdCP 3.0.1 scenario gaps ([#296](https://github.com/adcontextprotocol/adcp-client-python/issues/296)) ([6be0232](https://github.com/adcontextprotocol/adcp-client-python/commit/6be02328be979ccd32ac2914d8b5e04c0923dd02))

## [4.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v4.0.0...v4.1.0) (2026-04-30)


### ⚠ BREAKING CHANGES

* **migration:** ``FormatId.__name__`` and ``__qualname__`` change from ``"FormatId"`` to ``"FormatReferenceStructuredObject"`` because AdCP 3.0.1 polished the schema title on ``core/format-id.json``. The public ``adcp.FormatId`` alias keeps working — ``Format(format_id= FormatId(...))`` and ``isinstance(x, FormatId)`` are unchanged. Two niche cases break: pickled ``FormatId`` instances from 4.0 fail to unpickle on 4.1, and snapshot tests / log scrapers asserting on ``__name__`` see the rename. See MIGRATION_v4.0_to_v4.1.md.
* **a2a:** `ADCPClient.pending_task_id` is now `ADCPClient.active_task_id` (same for `A2AAdapter`). The constructor's `context_id=` kwarg and `reset_context()` now raise `TypeError` (was `ValueError`) on non-A2A protocols — the string value is fine, the operation doesn't apply to MCP.

### Features

* **a2a:** checkpoint/from_checkpoint API, harden context-id retention ([a17ffb3](https://github.com/adcontextprotocol/adcp-client-python/commit/a17ffb382aa1d777e5e98fdc26c6cc9efd4898c0))
* **a2a:** expose peer protocol versions, add force_a2a_version pin ([3898c53](https://github.com/adcontextprotocol/adcp-client-python/commit/3898c536fb08dd088ff1074216a8c56ae727dc63))
* **a2a:** migrate to a2a-sdk 1.0 with 0.3 wire-compat shim ([c07db7d](https://github.com/adcontextprotocol/adcp-client-python/commit/c07db7df96b1744b0660ecf367375178ef87defc))
* **a2a:** migrate to a2a-sdk 1.0 with 0.3 wire-compat shim (Release-As: 4.1.0) ([28a4a13](https://github.com/adcontextprotocol/adcp-client-python/commit/28a4a13867adb039504fde59ceab48e2d961380a))
* **adcp:** support ADCP_BASE_URL env override in sync_schemas.py ([#285](https://github.com/adcontextprotocol/adcp-client-python/issues/285)) ([a2bc977](https://github.com/adcontextprotocol/adcp-client-python/commit/a2bc9770dfb86a5b2cca94b671af8cb899224ce5))
* **adcp:** sync canonical agent skills from protocol tarball ([#275](https://github.com/adcontextprotocol/adcp-client-python/issues/275)) ([5312f05](https://github.com/adcontextprotocol/adcp-client-python/commit/5312f05df25d8b6ad240f497e88a4c15f58990a8))
* **agents:** /claude-triage comment nudge ([5af8b47](https://github.com/adcontextprotocol/adcp-client-python/commit/5af8b4736516b986045717d62da94e700aa57cca))
* **agents:** /claude-triage comment nudge ([d3b8b28](https://github.com/adcontextprotocol/adcp-client-python/commit/d3b8b28d8dc9cbf1ab2df86b1a0c7f619ad3c332))
* **agents:** add Claude Code routines scaffolding ([aa23ef3](https://github.com/adcontextprotocol/adcp-client-python/commit/aa23ef3d35de8b7740924b4ae1ec6ec7b8a832a7))
* **agents:** add Claude Code routines scaffolding ([d312abf](https://github.com/adcontextprotocol/adcp-client-python/commit/d312abff8e63af7a36b23073e33d8976dd9214aa))
* **agents:** add silent-triage path to triage prompt ([6abb495](https://github.com/adcontextprotocol/adcp-client-python/commit/6abb49529d79a3947fd95c675c9f48852c8adff3))
* **agents:** commit .claude/agents/ experts for cloud routine access ([55144f2](https://github.com/adcontextprotocol/adcp-client-python/commit/55144f273513479ba64f3c95682a84ef69847815))
* **agents:** migrate manual triage nudge to /triage slash-command-dispatch ([#267](https://github.com/adcontextprotocol/adcp-client-python/issues/267)) ([6bd434d](https://github.com/adcontextprotocol/adcp-client-python/commit/6bd434d488f480eb75f8dba075a22fcfa544d44a))
* **agents:** security + product review fixes for triage routine ([cbafef5](https://github.com/adcontextprotocol/adcp-client-python/commit/cbafef5c76d2c59328139e743194c216a5dc5d51))
* **agents:** switch triage nudge prefix to [@claude-triage](https://github.com/claude-triage) ([#265](https://github.com/adcontextprotocol/adcp-client-python/issues/265)) ([77bfce2](https://github.com/adcontextprotocol/adcp-client-python/commit/77bfce298e7fc879ea409dc97f6975e72511dd1e))
* **agents:** triage bundles ready items, never splits issues ([#266](https://github.com/adcontextprotocol/adcp-client-python/issues/266)) ([2227a6b](https://github.com/adcontextprotocol/adcp-client-python/commit/2227a6bb23e4c7486388c3663f9b87611d39914f))
* **agents:** triage default — execute when outcome is clear ([e3f8a6c](https://github.com/adcontextprotocol/adcp-client-python/commit/e3f8a6c8787f623881d3b3a2c9e8df43b126c4c5))
* **agents:** triage defer subtypes + partial-rollout linkage rule ([#273](https://github.com/adcontextprotocol/adcp-client-python/issues/273)) ([c97aa95](https://github.com/adcontextprotocol/adcp-client-python/commit/c97aa95e1e9e8325802a71f92f807306128556e5))
* **agents:** triage fires on comments + claude-triaging lifecycle label ([#277](https://github.com/adcontextprotocol/adcp-client-python/issues/277)) ([604d795](https://github.com/adcontextprotocol/adcp-client-python/commit/604d79587be99af4a08e815c1dddc527d3b36721))
* **agents:** triage PR ergonomics — refs adcp[#3121](https://github.com/adcontextprotocol/adcp-client-python/issues/3121) ([#279](https://github.com/adcontextprotocol/adcp-client-python/issues/279)) ([31606eb](https://github.com/adcontextprotocol/adcp-client-python/commit/31606eb2230267fe9de7c5149ac716af239ff33a))
* **agents:** triage prompt handles RFC/epic/scope bucket/milestone ([cac3525](https://github.com/adcontextprotocol/adcp-client-python/commit/cac35250b8a57a978bb481aa5134f38d1731fe5f))
* **agents:** triage runs pre-PR build+test gate before expert review ([#271](https://github.com/adcontextprotocol/adcp-client-python/issues/271)) ([8fcc5ee](https://github.com/adcontextprotocol/adcp-client-python/commit/8fcc5ee220a0f4792fec9b724e7b602b99596024))
* **agents:** triage runs pre-PR expert review on diff before opening PR ([#269](https://github.com/adcontextprotocol/adcp-client-python/issues/269)) ([46dd708](https://github.com/adcontextprotocol/adcp-client-python/commit/46dd708f7dcc6a241b655745ab281001b6a1dbc7))
* **agents:** triage v2 — expert consultation + race + coverage ([bf6e18b](https://github.com/adcontextprotocol/adcp-client-python/commit/bf6e18bdacebdf69f959bb7c915ef34cd6333a13))
* **client:** ADCPClient.from_mcp_client() factory for in-process MCP transport ([#293](https://github.com/adcontextprotocol/adcp-client-python/issues/293)) ([d83aa53](https://github.com/adcontextprotocol/adcp-client-python/commit/d83aa53981c80b9e50a84b5a745e85d5837e0d1a))
* **signing:** close 4 SSRF gaps and add opt-in port hardening (foundation audit) ([84b837e](https://github.com/adcontextprotocol/adcp-client-python/commit/84b837e0e093dff041254781bb12b4a416150bd2))
* **signing:** default replay store, signed-fetch preset, migration guide ([#272](https://github.com/adcontextprotocol/adcp-client-python/issues/272)) ([52019b8](https://github.com/adcontextprotocol/adcp-client-python/commit/52019b8942383ca9ec79a4bd4c0f7579f7aa1ffc))
* **signing:** drain three foundation-audit deferreds ([#298](https://github.com/adcontextprotocol/adcp-client-python/issues/298), [#299](https://github.com/adcontextprotocol/adcp-client-python/issues/299), [#300](https://github.com/adcontextprotocol/adcp-client-python/issues/300)) ([072998a](https://github.com/adcontextprotocol/adcp-client-python/commit/072998a8fd7b33097b7e6ab0496c2ecadf33a691))
* **validation:** schema-driven validation with client hooks and opt-in server middleware ([5cbac87](https://github.com/adcontextprotocol/adcp-client-python/commit/5cbac871e222eaf037346632fd4ddf1354bfd6ee))
* **validation:** schema-driven validation with client hooks and opt-in server middleware ([a38ff57](https://github.com/adcontextprotocol/adcp-client-python/commit/a38ff57c934eded647ac84a470bb79a4a1b8bca6))


### Bug Fixes

* **a2a:** address expert-review feedback on 1.0 migration ([7e54b97](https://github.com/adcontextprotocol/adcp-client-python/commit/7e54b97859321b8c9ed43bd87e899820cafcfc3d))
* **adcp:** skip eager httpx.AsyncClient alloc in WebhookSender.__aenter__ on owned-client path ([#301](https://github.com/adcontextprotocol/adcp-client-python/issues/301)) ([4bd45d1](https://github.com/adcontextprotocol/adcp-client-python/commit/4bd45d1c059ceeddfd184793a3f477f915c98446)), closes [#300](https://github.com/adcontextprotocol/adcp-client-python/issues/300)
* **agents:** already-engaged check + tighten label creation ([02baa89](https://github.com/adcontextprotocol/adcp-client-python/commit/02baa891ad0ccfd6ec392ae0350dd07671d65a0c))
* **agents:** triage already-engaged + ship-more (missed in [#259](https://github.com/adcontextprotocol/adcp-client-python/issues/259)) ([ca42d29](https://github.com/adcontextprotocol/adcp-client-python/commit/ca42d2911bc07108e726bc6227e666ff97eb6724))
* **agents:** webhook-miss sweep grace period (no double-fire) ([#280](https://github.com/adcontextprotocol/adcp-client-python/issues/280)) ([3a5f1c2](https://github.com/adcontextprotocol/adcp-client-python/commit/3a5f1c2a25f59ae485f90a5aa47c3e7119ad11ad))
* **deps:** add types-protobuf to pip dev extras ([801ac16](https://github.com/adcontextprotocol/adcp-client-python/commit/801ac1688309497d71823163098a7449e5c082e4))
* **handlers:** sync MEDIA_BUY_STATE_MACHINE with spec v3 enum ([#289](https://github.com/adcontextprotocol/adcp-client-python/issues/289)) ([54fd18b](https://github.com/adcontextprotocol/adcp-client-python/commit/54fd18b45cbef587db0d6ce48531c5b35e3c302b))
* **signing:** validate-before-sign symmetry in deliver() + HMAC SSRF coverage + 4.1 migration notes ([bc8da3a](https://github.com/adcontextprotocol/adcp-client-python/commit/bc8da3aa52a8eae61fab20da6a57359dfb96a2f2))
* **triage:** drop apostrophe from MODE text (port of adcp[#3325](https://github.com/adcontextprotocol/adcp-client-python/issues/3325)) ([#287](https://github.com/adcontextprotocol/adcp-client-python/issues/287)) ([2efa423](https://github.com/adcontextprotocol/adcp-client-python/commit/2efa4238006b2feccfa253099d1cc6bf4dd07b84))
* **validation:** address code + security review feedback ([5bf9434](https://github.com/adcontextprotocol/adcp-client-python/commit/5bf9434da477140768a9aa55cde493e89adfcf0e))


### Documentation

* **migration:** add v4.0 → v4.1 migration guide ([#302](https://github.com/adcontextprotocol/adcp-client-python/issues/302)) ([01a1068](https://github.com/adcontextprotocol/adcp-client-python/commit/01a106891df33e8409bf95a63f11eec08ebbcf15))
* **readme:** note AAO IPR Policy requirement for contributors ([43d77f9](https://github.com/adcontextprotocol/adcp-client-python/commit/43d77f9d4e1fc35bd6579f985f7907fbb430ed25))
* **readme:** note AAO IPR Policy requirement for contributors ([ba03ecb](https://github.com/adcontextprotocol/adcp-client-python/commit/ba03ecbf3e6c3132003a6646af9ad623779c5e92))

## [4.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.12.0...v4.0.0) (2026-04-22)


### ⚠ BREAKING CHANGES

* **types:** rename <Type>Asset content types to <Type>Content
* **server:** pluggable TaskStore on A2A — unblock production A2A adoption
* **server:** expert-review followups — tenant-scoped idempotency, A2A context_factory, ContextVar safety
* **types:** AssetsNN semantic aliases + format_category shim + downstream smoke
* **sdk:** ResolvedBrand.brand_manifest removed. Use .brand. CreateMediaBuyRequest.brand_manifest removed. Use brand. BrandManifest, FormatCategory, DeliverTo, PromotedProducts, PromotedOfferings, Pricing, PackageStatus imports now raise ImportError. See MIGRATION_v3_to_v4.md.
* **webhooks:** ADCPClient webhook verification now requires raw_body to be passed through from the HTTP handler. Callers that relied on the implicit re-serialize-from-payload fallback will start seeing ADCPWebhookSignatureError until they plumb the raw body through from their framework's pre-parse hook. Fix path:
* **webhooks:** get_adcp_signed_headers_for_webhook now signs the compact-separator JSON form of the payload. Callers that previously hand-serialized spaced JSON and POSTed it with content= will see signature mismatches after this change. The fix is to also serialize with separators=(",", ":") or switch to httpx json= which already uses that form.
* serve(mount=...) kwarg removed.
* ``Budget.authority_level`` is removed. Migrate to ``reallocation_threshold`` / ``reallocation_unlimited`` on ``plan.budget``, and set ``plan.human_review_required`` for decisions affecting data subjects. See the rc.4 migration section in README.md.

### Features

* A2A server support in serve() ([d0c3015](https://github.com/adcontextprotocol/adcp-client-python/commit/d0c3015db1ff691964a1791414c3abedeaed225f))
* A2A server support in serve() ([4e5db4f](https://github.com/adcontextprotocol/adcp-client-python/commit/4e5db4f71839efc3db61f4c415e315f7c091dbbf)), closes [#175](https://github.com/adcontextprotocol/adcp-client-python/issues/175)
* **a2a:** auto-retain contextId + taskId across multi-turn calls ([0564635](https://github.com/adcontextprotocol/adcp-client-python/commit/056463547e88dde2919d644d2dbc32e13dea947a))
* **a2a:** auto-retain contextId + taskId across multi-turn calls ([8a084ec](https://github.com/adcontextprotocol/adcp-client-python/commit/8a084ecd1e8cf3e31c57fbe6f6c25f673b6cbe07))
* ADCP 3.0 server DX helpers, type guards, and schema sync ([de4a079](https://github.com/adcontextprotocol/adcp-client-python/commit/de4a079e6319994ca3a122815337be88be2c52e6))
* ADCP 3.0 server DX helpers, type guards, and schema sync to latest ([bf0d81d](https://github.com/adcontextprotocol/adcp-client-python/commit/bf0d81d4d2b399cb6a33c0b32562a798ca78bde4))
* AdCP RFC 9421 request-signing profile ([ba53961](https://github.com/adcontextprotocol/adcp-client-python/commit/ba5396181715ef514c6e0df11b675a516d24244b))
* add collection_list and sync_governance task methods ([2dbeac1](https://github.com/adcontextprotocol/adcp-client-python/commit/2dbeac1b6bb452a18674bf21ab67a547818b69ff))
* address PR review — real-world transforms and SDK error types ([cfaa9c5](https://github.com/adcontextprotocol/adcp-client-python/commit/cfaa9c505d7e82eed5c40f7651094e6dac703f91))
* AssetsNN aliases, format_category shim, MCP adoption hooks — unblock salesagent ([ed7d30a](https://github.com/adcontextprotocol/adcp-client-python/commit/ed7d30a8508b00c970247165191c0d9c83255d64))
* auto-inject context passthrough in create_tool_caller ([4d4fe5e](https://github.com/adcontextprotocol/adcp-client-python/commit/4d4fe5e556e66b4e1bd6f8543d6c6f4ce2f109ae))
* bump to 4.0.0b1 with test fixtures updated for new schema shape ([dcd6709](https://github.com/adcontextprotocol/adcp-client-python/commit/dcd670987d4853930e5f66773309cae2b4504880))
* bundle-based schema sync + Sigstore verify + 4.0.0b1 on latest ([755071a](https://github.com/adcontextprotocol/adcp-client-python/commit/755071a8e24f079c2e0b305a96d495fa654e362f))
* error translation helper for multi-transport servers ([7825ed6](https://github.com/adcontextprotocol/adcp-client-python/commit/7825ed60bc3ff0078c7050673bc169429e066487))
* error translation helper for multi-transport servers ([#176](https://github.com/adcontextprotocol/adcp-client-python/issues/176)) ([88126d1](https://github.com/adcontextprotocol/adcp-client-python/commit/88126d111c10d860d8e14d27d700e193c29b3c31))
* **examples:** add seller_agent.py reference impl ([40341c9](https://github.com/adcontextprotocol/adcp-client-python/commit/40341c90fea23df5a67ff3196bc68ed4026e3347))
* idempotency_key auto-injection, typed errors, and capability gate ([af9dd2d](https://github.com/adcontextprotocol/adcp-client-python/commit/af9dd2d18a5a78e500a8fdb9808f0c5c5c2c7f25))
* idempotency_key auto-injection, typed errors, and capability gate ([12cc983](https://github.com/adcontextprotocol/adcp-client-python/commit/12cc983b9126f4a816ffc69e2db45a84af169342))
* implement AdCP RFC 9421 request-signing profile ([fc995e9](https://github.com/adcontextprotocol/adcp-client-python/commit/fc995e9f084aecc910dc279d9d7b0bc64fe7737d))
* MCP response + error extraction per AdCP spec ([d991b1e](https://github.com/adcontextprotocol/adcp-client-python/commit/d991b1ef7bab7db596e721267ff396ef0bb99f45))
* MCP response + error extraction per AdCP spec ([896beb8](https://github.com/adcontextprotocol/adcp-client-python/commit/896beb8415d4142f25b9e6008ddbeedae17ed570))
* **mcp:** auto-generate sync_governance inputSchema from Pydantic ([ac1edb3](https://github.com/adcontextprotocol/adcp-client-python/commit/ac1edb3fda6f9848b95c40539c5bcfde03442cbe))
* **mcp:** inline \$defs in generated inputSchema (closes [#208](https://github.com/adcontextprotocol/adcp-client-python/issues/208)) ([8eaeb4d](https://github.com/adcontextprotocol/adcp-client-python/commit/8eaeb4d085d7fd3f5268a818d11e339eda950b26))
* **mcp:** inline $defs in generated inputSchema (closes [#208](https://github.com/adcontextprotocol/adcp-client-python/issues/208)) ([ffa58e5](https://github.com/adcontextprotocol/adcp-client-python/commit/ffa58e594130d400e3f300edead1ea04cb0361ca))
* **migrate+types:** v3-&gt;v4 codemod, strict-validation flag, version helpers, subclass test ([0f50d39](https://github.com/adcontextprotocol/adcp-client-python/commit/0f50d39ba6481f4a5bfcee11a82d16bfacb0f716))
* **migrate+types:** v3-&gt;v4 codemod, strict-validation flag, version helpers, subclass test ([32bfbeb](https://github.com/adcontextprotocol/adcp-client-python/commit/32bfbeb88f7be83e690adaf78a60aa753be88c25))
* salesagent review feedback - typed error codes, state machine export, missing types ([8ef8161](https://github.com/adcontextprotocol/adcp-client-python/commit/8ef8161bd51f886bea7eaeaf71bd010f60d1dc8c))
* **schemas:** regen for AdCP 3.0 GA — custom pricing + experimental_features ([4dfaffe](https://github.com/adcontextprotocol/adcp-client-python/commit/4dfaffe867cefb4e91183542ab0e5a03d451ee6c))
* **schemas:** regen for AdCP 3.0 GA — custom pricing + experimental_features ([db913ba](https://github.com/adcontextprotocol/adcp-client-python/commit/db913ba311ebba79e8401fe16e6674bb51bec9ef)), closes [#204](https://github.com/adcontextprotocol/adcp-client-python/issues/204)
* **sdk:** 4.0 beta cleanup — version wiring, brand_manifest drop, migration guide ([ebaab12](https://github.com/adcontextprotocol/adcp-client-python/commit/ebaab126db21877f27ceb5413ced02b315bc8dd3))
* **server+migrate:** round-1 feedback followups ([dbbc390](https://github.com/adcontextprotocol/adcp-client-python/commit/dbbc390fd30b78060e72108a01d45b09035e4cf6))
* **server+migrate:** round-1 feedback followups ([0fe9cb5](https://github.com/adcontextprotocol/adcp-client-python/commit/0fe9cb56daf01cd1cee6cb5fb16e3a94f51d03d4))
* **server:** AccountAwareToolContext + multi-tenant contract doc ([69fd3da](https://github.com/adcontextprotocol/adcp-client-python/commit/69fd3dab019c822d62fd1b4ac17b2628c3a36182))
* **server:** AccountAwareToolContext + multi-tenant contract doc ([3747939](https://github.com/adcontextprotocol/adcp-client-python/commit/3747939427e77b391bd9444beaa60c8b2f72e425))
* **server:** context_factory, tenant_id, DISCOVERY_TOOLS — unblock MCP adoption ([2203c1d](https://github.com/adcontextprotocol/adcp-client-python/commit/2203c1d162649096ee3d32886666d2d5e4ef0d4b))
* **server:** DISCOVERY_METHODS + document tools/list pre-auth posture (closes [#222](https://github.com/adcontextprotocol/adcp-client-python/issues/222)) ([a26c948](https://github.com/adcontextprotocol/adcp-client-python/commit/a26c94876226b17abee706c2e1df725af141d0c0))
* **server:** DISCOVERY_METHODS + lock tools/list pre-auth posture (closes [#222](https://github.com/adcontextprotocol/adcp-client-python/issues/222)) ([ba2de29](https://github.com/adcontextprotocol/adcp-client-python/commit/ba2de2964547f38105a9354a81a7c4bddad49762))
* **server:** gate tools/list on method overrides ([#220](https://github.com/adcontextprotocol/adcp-client-python/issues/220)) ([816d22c](https://github.com/adcontextprotocol/adcp-client-python/commit/816d22ccd809a0e9cf45c05789eea7e0c8178464))
* **server:** gate tools/list on method overrides (closes [#220](https://github.com/adcontextprotocol/adcp-client-python/issues/220)) ([fc1a788](https://github.com/adcontextprotocol/adcp-client-python/commit/fc1a7885325d3587a1066140c4838f4e46f8b9c8))
* **server:** idempotency middleware per AdCP [#2315](https://github.com/adcontextprotocol/adcp-client-python/issues/2315) spec ([101713c](https://github.com/adcontextprotocol/adcp-client-python/commit/101713c231598e07175b5350c98acb404c72d3ea))
* **server:** idempotency middleware per AdCP [#2315](https://github.com/adcontextprotocol/adcp-client-python/issues/2315) spec ([f708ed2](https://github.com/adcontextprotocol/adcp-client-python/commit/f708ed2312f13a1d8a82014901a0b4b2223342fe))
* **server:** middleware parity, auth, A2A parser hook, startup log ([549d190](https://github.com/adcontextprotocol/adcp-client-python/commit/549d190cf4ed9b82611f14e2a432d9dd43b870c3))
* **server:** middleware parity, auth, A2A parser hook, startup log ([c9d7bbc](https://github.com/adcontextprotocol/adcp-client-python/commit/c9d7bbc14717e0710cc848cf74f11445b4d3f870))
* **server:** per-skill middleware hook in ADCPAgentExecutor ([#226](https://github.com/adcontextprotocol/adcp-client-python/issues/226)) ([4e95764](https://github.com/adcontextprotocol/adcp-client-python/commit/4e95764984f54498f16699f8d7ed288c4e77bc3b))
* **server:** per-skill middleware hook in ADCPAgentExecutor (closes [#226](https://github.com/adcontextprotocol/adcp-client-python/issues/226)) ([6f9bd26](https://github.com/adcontextprotocol/adcp-client-python/commit/6f9bd26981af36cfa7f17731c683cf521a65732a))
* **server:** pluggable PushNotificationConfigStore on A2A ([#225](https://github.com/adcontextprotocol/adcp-client-python/issues/225)) ([ea21864](https://github.com/adcontextprotocol/adcp-client-python/commit/ea21864fc8d490dc28b9d5a433d6baabc1518f4b))
* **server:** pluggable PushNotificationConfigStore on A2A (closes [#225](https://github.com/adcontextprotocol/adcp-client-python/issues/225)) ([4f64c8d](https://github.com/adcontextprotocol/adcp-client-python/commit/4f64c8d0a87aee8875af1ffe27211bf766778ead))
* **server:** pluggable TaskStore on A2A — unblock production A2A adoption ([69ebccd](https://github.com/adcontextprotocol/adcp-client-python/commit/69ebccd81eccf2970321c379c244cbc0e27873b2))
* **server:** propagate caller_identity from transport into ToolContext ([b4a4c93](https://github.com/adcontextprotocol/adcp-client-python/commit/b4a4c9336f7207c2765c9cfd771e4c124fe3e566))
* **server:** propagate caller_identity from transport into ToolContext ([1f3cf8f](https://github.com/adcontextprotocol/adcp-client-python/commit/1f3cf8f44ce92ede4cb48b125e057494cefe5e89))
* **server:** request-body size cap middleware (closes [#239](https://github.com/adcontextprotocol/adcp-client-python/issues/239)) ([21249a5](https://github.com/adcontextprotocol/adcp-client-python/commit/21249a5032c8afa4f59033dec0b896e6cc4b637d))
* **server:** request-body size cap middleware (closes [#239](https://github.com/adcontextprotocol/adcp-client-python/issues/239)) ([9ccf960](https://github.com/adcontextprotocol/adcp-client-python/commit/9ccf9601182e248861bf0683fbfe55408f76e93f))
* **server:** thread ToolContext through TestControllerStore (closes [#227](https://github.com/adcontextprotocol/adcp-client-python/issues/227)) ([a4c6489](https://github.com/adcontextprotocol/adcp-client-python/commit/a4c6489285ba76b1e57caf09bf561c3aa1461ecf))
* **server:** thread ToolContext through TestControllerStore (closes [#227](https://github.com/adcontextprotocol/adcp-client-python/issues/227)) ([a0d89e3](https://github.com/adcontextprotocol/adcp-client-python/commit/a0d89e3be1a60fa29aa7b1dfd81d4f8b79f9132d))
* **server:** typed handler params via Pydantic annotation (closes [#214](https://github.com/adcontextprotocol/adcp-client-python/issues/214)) ([dcc2c87](https://github.com/adcontextprotocol/adcp-client-python/commit/dcc2c876215546fa5e15d8db4ff7e6ba32c5b442))
* **server:** typed handler params via Pydantic annotation (closes [#214](https://github.com/adcontextprotocol/adcp-client-python/issues/214)) ([4e86e1a](https://github.com/adcontextprotocol/adcp-client-python/commit/4e86e1a55cc09793d18e312f97124622b761feff))
* **server:** TypeVar-bound ADCPHandler for typed ToolContext subclasses ([#223](https://github.com/adcontextprotocol/adcp-client-python/issues/223)) ([d737527](https://github.com/adcontextprotocol/adcp-client-python/commit/d737527027fcf5b77ba40c4502251449633f059d))
* **server:** TypeVar-bound ADCPHandler for typed ToolContext subclasses (closes [#223](https://github.com/adcontextprotocol/adcp-client-python/issues/223)) ([e1eb923](https://github.com/adcontextprotocol/adcp-client-python/commit/e1eb92350e9872cfadbff4bff6a274a49af59c83))
* **server:** wire idempotency errors to wire + capability helper + DX polish ([5b8f353](https://github.com/adcontextprotocol/adcp-client-python/commit/5b8f3531905af238d47f4c0503cce42d6852700e))
* **signing:** async revocation-list + JWKS fetchers ([55a8fd4](https://github.com/adcontextprotocol/adcp-client-python/commit/55a8fd45c7b4b9520c105a7e1e555bc247146e6a))
* **signing:** async revocation-list + JWKS fetchers ([1c2e676](https://github.com/adcontextprotocol/adcp-client-python/commit/1c2e67624f313416b85d1f10b659eb0e84021f3d))
* **signing:** auto-sign outgoing requests via ADCPClient signing kwarg ([551aaf8](https://github.com/adcontextprotocol/adcp-client-python/commit/551aaf8fe97c8b10d8dfef540925d1528c80ec00))
* **signing:** auto-sign outgoing requests via ADCPClient signing kwarg ([c07c946](https://github.com/adcontextprotocol/adcp-client-python/commit/c07c946ff50cdd3ef32db263877ed6aada40e964))
* **signing:** full-wire e2e + DX fixes from integrator walkthrough ([a44896b](https://github.com/adcontextprotocol/adcp-client-python/commit/a44896b743ac4d0694be9b99dce2df103c2cfb0a))
* **signing:** generate_signing_keypair() programmatic API (closes [#217](https://github.com/adcontextprotocol/adcp-client-python/issues/217)) ([dd2b961](https://github.com/adcontextprotocol/adcp-client-python/commit/dd2b9614957d65787868b5effddb2775b74afae9))
* **signing:** generate_signing_keypair() programmatic API (closes [#217](https://github.com/adcontextprotocol/adcp-client-python/issues/217)) ([c6d5505](https://github.com/adcontextprotocol/adcp-client-python/commit/c6d5505c8d6025961f0bd9d6af1041102b4bee82))
* **signing:** IP-pinned httpx transport closes DNS-rebinding TOCTOU ([9a7ee9c](https://github.com/adcontextprotocol/adcp-client-python/commit/9a7ee9c3185e6e7945f06bd27872363f24e164fd))
* **signing:** IP-pinned httpx transport closes DNS-rebinding TOCTOU ([1fa0820](https://github.com/adcontextprotocol/adcp-client-python/commit/1fa082003acd317b9743099fb83dc898614db573))
* **signing:** keygen --encrypt flag and adcp-keygen entry point ([01c0c5d](https://github.com/adcontextprotocol/adcp-client-python/commit/01c0c5d49ffff416144708213f953a6b0cedd5ca))
* **signing:** live revocation-list fetcher with signed JWS verification ([249b79d](https://github.com/adcontextprotocol/adcp-client-python/commit/249b79d956f7962637314042be1116c8f5076cbb))
* **signing:** live revocation-list fetcher with signed JWS verification ([fbe3e90](https://github.com/adcontextprotocol/adcp-client-python/commit/fbe3e909a04b04068acc644413ad78155aa0a6df))
* **signing:** module rename + keygen --encrypt + adcp-keygen entry point ([7bce09a](https://github.com/adcontextprotocol/adcp-client-python/commit/7bce09aa2841a15a7b4461fd707b59bd78156dbd))
* **signing:** PostgreSQL-backed PgReplayStore for multi-instance verifiers ([8118033](https://github.com/adcontextprotocol/adcp-client-python/commit/811803396e13b185f6626c7011b449823b6a1e20))
* **signing:** PostgreSQL-backed PgReplayStore for multi-instance verifiers ([3ad3951](https://github.com/adcontextprotocol/adcp-client-python/commit/3ad395189c44807d48bb6381ef16e591ca1ca5fe))
* strip bogus Literal['reuse'] subclasses from datamodel-codegen ([3684227](https://github.com/adcontextprotocol/adcp-client-python/commit/36842278e3a0085372f14496f4737fba632cc408))
* switch ADCP_VERSION to latest, remap aliases for schema redesign ([253be88](https://github.com/adcontextprotocol/adcp-client-python/commit/253be88ba17cb16723fcae014e9ded288ffe848c))
* sync rc.4 schemas + wire update_rights task ([67119bf](https://github.com/adcontextprotocol/adcp-client-python/commit/67119bf303553ebf2251931ccce4bac5f9c3de50))
* sync rc.4 schemas + wire update_rights task ([6c0e0e9](https://github.com/adcontextprotocol/adcp-client-python/commit/6c0e0e9e3037bd6a59b9f184d9a8fa347cc4fe20))
* sync schemas from protocol bundle with Sigstore verification ([66b9fb1](https://github.com/adcontextprotocol/adcp-client-python/commit/66b9fb1efb7c64d1d7a3e188433fdcef755244d0))
* ToolAnnotations and agent-facing descriptions for all 56 MCP tools ([66729ee](https://github.com/adcontextprotocol/adcp-client-python/commit/66729ee02982b21425a7731de0d17f9c724846d5))
* **types:** AssetsNN semantic aliases + format_category shim + downstream smoke ([f5c6b18](https://github.com/adcontextprotocol/adcp-client-python/commit/f5c6b18cef8b8df5e9e7e77d4a6eb8b4945ce3b4))
* **types:** regenerate schemas + inject Literal-discriminator defaults ([27468aa](https://github.com/adcontextprotocol/adcp-client-python/commit/27468aa358295bdfdeb10af722e422aa6eef9d6b))
* **types:** regenerate schemas + inject Literal-discriminator defaults ([a4bd6d8](https://github.com/adcontextprotocol/adcp-client-python/commit/a4bd6d85bb7ab8799096d58c2f37414f7f7c995f))
* **types:** rename &lt;Type&gt;Asset content types to &lt;Type&gt;Content ([7d0679f](https://github.com/adcontextprotocol/adcp-client-python/commit/7d0679f0884e893f1b691ee41fe8d19edfcd9f0e))
* **webhooks:** adcp.webhooks.deliver() + A2A artifacts conformance ([493f219](https://github.com/adcontextprotocol/adcp-client-python/commit/493f2197f1618b3a626f2f8b99187985dc4a2fab))
* **webhooks:** adcp.webhooks.deliver() one-shot legacy-auth dispatcher ([3bf663d](https://github.com/adcontextprotocol/adcp-client-python/commit/3bf663da780ee4db3d08eaf04ca68ee37dccd281))
* **webhooks:** add from_pem and sign_legacy_webhook helpers ([19a8ab3](https://github.com/adcontextprotocol/adcp-client-python/commit/19a8ab389878013e6901d1ecf15d5d931842131b))
* **webhooks:** RFC 9421 signing + idempotency_key + sender/receiver UX ([63732c8](https://github.com/adcontextprotocol/adcp-client-python/commit/63732c89a3c4955cf79963a139e7627061a4a6f3))
* **webhooks:** RFC 9421 signing + required idempotency_key + sender/receiver UX ([c640b8c](https://github.com/adcontextprotocol/adcp-client-python/commit/c640b8c2d0908f2ba21665e1a8acb4125a50cc6e))


### Bug Fixes

* CI failures - noqa F401 on guard re-exports, dynamic model_rebuild ([378ac50](https://github.com/adcontextprotocol/adcp-client-python/commit/378ac504db796eee0ef9c32bc72f4453324e9c81))
* CI failures and review findings ([9089711](https://github.com/adcontextprotocol/adcp-client-python/commit/90897117e8d59a9881d88dc249418228f589ac8d))
* CI lint - sort imports in types/__init__.py, pin ADCP_VERSION ([cfbdca1](https://github.com/adcontextprotocol/adcp-client-python/commit/cfbdca1ace226782c12e4ec83de36d66da2bad2c))
* CI lint (noqa F401 re-exports) and pin ADCP_VERSION to 3.0.0-rc.3 ([5959e7b](https://github.com/adcontextprotocol/adcp-client-python/commit/5959e7b76f36d6ae584df842b4a84ce164cf4a43))
* **example:** derive port and AGENT_URL from ADCP_PORT env ([1df2306](https://github.com/adcontextprotocol/adcp-client-python/commit/1df230638359ba2cbc1b7d26f1ef5af769e1f811))
* **harness,server:** surface partial/failing storyboards, reuse port on rerun, default list_creatives timestamps ([3b27001](https://github.com/adcontextprotocol/adcp-client-python/commit/3b2700147058fe2b770e387046d3972f64d34147))
* **idempotency:** honor new required Idempotency.supported field in strict gate ([9ff08c9](https://github.com/adcontextprotocol/adcp-client-python/commit/9ff08c9b1a3578e4ff9d240b8df9f1736e5c989c))
* make ergonomic codegen resilient to datamodel-codegen variant suffix shifts ([138179b](https://github.com/adcontextprotocol/adcp-client-python/commit/138179b2b666ef631c4a7ce0e0cab59d09f989a6))
* **migrate+types:** PR [#247](https://github.com/adcontextprotocol/adcp-client-python/issues/247) expert-review followups ([ac505c0](https://github.com/adcontextprotocol/adcp-client-python/commit/ac505c028741ce61efac741a34afdfecddc43eb2))
* mypy override errors in subclass handlers ([d35bc63](https://github.com/adcontextprotocol/adcp-client-python/commit/d35bc6310119c88a9205eae9e7961be674e030d7))
* mypy valid-type in generated code, subclass handler param types ([eb4e027](https://github.com/adcontextprotocol/adcp-client-python/commit/eb4e027664529e9236ec6db2f0a13ae396359bda))
* noqa F401 on new re-exports (TRANSIENT_CODES, MEDIA_BUY_STATE_MACHINE, PaginationResponse) ([b4059c5](https://github.com/adcontextprotocol/adcp-client-python/commit/b4059c5763d1972635f36dc1f74345dbcb546196))
* resolve CI failures from latest-tracking regeneration ([8b49e1a](https://github.com/adcontextprotocol/adcp-client-python/commit/8b49e1a47335222688ee811abe8173c2a97c9db3))
* **sdk:** remove stray noqa, correct capabilities_response docstring ([05ac689](https://github.com/adcontextprotocol/adcp-client-python/commit/05ac68914d608fbbcffa3f3576355eebfc7bc9fc))
* **sdk:** SDK cheap fixes for DX Stream B1 ([e67e8ed](https://github.com/adcontextprotocol/adcp-client-python/commit/e67e8ed9643c117b8545143b26b5904da56285b1))
* **sdk:** three cleanups from round-4 validator findings ([d7e93f7](https://github.com/adcontextprotocol/adcp-client-python/commit/d7e93f73171f3c4f9d153e1cc207747120ed5ee9))
* **seller:** declare compliance_testing block and add missing force_creative_status scenario ([5de1c61](https://github.com/adcontextprotocol/adcp-client-python/commit/5de1c61062ee628e9dcfe786c948db58e5727fb8))
* **server:** expert-review followups — tenant-scoped idempotency, A2A context_factory, ContextVar safety ([5f053af](https://github.com/adcontextprotocol/adcp-client-python/commit/5f053af8aa4eca0369a3355d6c7dd498a155713f))
* **server:** PR [#230](https://github.com/adcontextprotocol/adcp-client-python/issues/230) expert-review followups — cross-tenant isolation + hardening ([bb2bc67](https://github.com/adcontextprotocol/adcp-client-python/commit/bb2bc67abb5d470fa126a27c232fea2343f9495e))
* **server:** PR [#232](https://github.com/adcontextprotocol/adcp-client-python/issues/232) expert-review followups — scope_provider injection, loud anonymous fallback, SSRF/secret-storage docs ([5d3eff8](https://github.com/adcontextprotocol/adcp-client-python/commit/5d3eff8140ab7825947b72c4f04bda9ffc9ae8f0))
* **server:** PR [#233](https://github.com/adcontextprotocol/adcp-client-python/issues/233) expert-review followups — security docs + retry/transform tests ([afbbfac](https://github.com/adcontextprotocol/adcp-client-python/commit/afbbfac5c87581cd0096d525c1dbf264356020ea))
* **server:** PR [#234](https://github.com/adcontextprotocol/adcp-client-python/issues/234) expert-review followups — TypeVar tests & docs ([df5898c](https://github.com/adcontextprotocol/adcp-client-python/commit/df5898ca7dead3acb25fc7d5571ae1f88c55a52e))
* **server:** PR [#237](https://github.com/adcontextprotocol/adcp-client-python/issues/237) expert-review followups ([a415786](https://github.com/adcontextprotocol/adcp-client-python/commit/a415786b6fdf02bf43c19996a41488c881b81f68))
* **server:** PR [#238](https://github.com/adcontextprotocol/adcp-client-python/issues/238) expert-review followups ([a198656](https://github.com/adcontextprotocol/adcp-client-python/commit/a1986562eb0e36bf1ec3a4e2136082c93b994698))
* **server:** PR [#238](https://github.com/adcontextprotocol/adcp-client-python/issues/238) review round 2 — MCP field surfacing + custom-validator doc ([4d4e2e7](https://github.com/adcontextprotocol/adcp-client-python/commit/4d4e2e7784bbb970e5d7cd8505d36f5570c96c4e))
* **server:** PR [#241](https://github.com/adcontextprotocol/adcp-client-python/issues/241) expert-review followups ([ce189f8](https://github.com/adcontextprotocol/adcp-client-python/commit/ce189f84f5392f45964fa3e5e355436e675222e9))
* **server:** PR [#244](https://github.com/adcontextprotocol/adcp-client-python/issues/244) expert-review followups ([6af9a7d](https://github.com/adcontextprotocol/adcp-client-python/commit/6af9a7d00bdcda5378b8225de2531f99cea1d1a2))
* **server:** PR [#245](https://github.com/adcontextprotocol/adcp-client-python/issues/245) code-review followups — fail loudly on silent-skip paths ([a0a3077](https://github.com/adcontextprotocol/adcp-client-python/commit/a0a3077b9d99f60f2aed2300de139aebd7fc0e41))
* **server:** Threat 3 merge-blocker on advertised-tools gate ([11abb3b](https://github.com/adcontextprotocol/adcp-client-python/commit/11abb3b7cced61611d856763e42995a9c32966b1))
* **signing:** PR [#206](https://github.com/adcontextprotocol/adcp-client-python/issues/206) reviewer fixes — IDN normalization, HTTPS_PROXY, fail-closed reuse ([b432b03](https://github.com/adcontextprotocol/adcp-client-python/commit/b432b03003c5cf2d1afa393d7dd5d714e0785405))
* **signing:** PR [#243](https://github.com/adcontextprotocol/adcp-client-python/issues/243) expert-review followups ([e616307](https://github.com/adcontextprotocol/adcp-client-python/commit/e6163077b84a73523b89c653154694d250124ea2))
* **signing:** round-2 review — harden identifier check, drop invalid SQL ([4ea1d8f](https://github.com/adcontextprotocol/adcp-client-python/commit/4ea1d8fa0cd3e3f44130dcbc02ec9c0079116978))
* **signing:** round-2 review — harden issuer/Last-Modified, slide next_update on 304 ([8dbcbc5](https://github.com/adcontextprotocol/adcp-client-python/commit/8dbcbc521ce4d3e3a064583b130488ade388d317))
* sort TYPE_CHECKING imports in base.py and mcp_tools.py (I001) ([71f7448](https://github.com/adcontextprotocol/adcp-client-python/commit/71f7448a2f91203dcfc3516ae0f74dda6739910f))
* suppress E501 in mcp_tools.py (tool descriptions are long strings) ([9eea1d9](https://github.com/adcontextprotocol/adcp-client-python/commit/9eea1d9f79df6f4752337eaa9e7a6c914e9e270f))
* **webhooks,seller,signals:** round-6 P1+P2 DX fixes ([6e51519](https://github.com/adcontextprotocol/adcp-client-python/commit/6e515192b9eac96f90cd1e0923425b3121201f62))
* **webhooks:** align deliver() with canonical compact-separator on-wire form ([92240d5](https://github.com/adcontextprotocol/adcp-client-python/commit/92240d5c481f743569447c1c63d8ef1637c53436))
* **webhooks:** re-apply compact-separator signer after rebase onto 3.0 GA ([166aa1b](https://github.com/adcontextprotocol/adcp-client-python/commit/166aa1b46e63c11eb5438f41a937e8dcd60114a6))
* **webhooks:** sign compact-separator JSON to match httpx wire format ([1c2a527](https://github.com/adcontextprotocol/adcp-client-python/commit/1c2a52798bf8415fac6b9d920d3d984410e02114))
* **webhooks:** verifier fails closed when raw_body missing (adcp[#2478](https://github.com/adcontextprotocol/adcp-client-python/issues/2478)) ([9a906a9](https://github.com/adcontextprotocol/adcp-client-python/commit/9a906a9466cda28f4043f1fa05895401385fccba))


### Documentation

* **creative:** fix NameError in build_creative fallback ([afe6afb](https://github.com/adcontextprotocol/adcp-client-python/commit/afe6afbae671594e185c236dda6f0aa25123f8df))
* **creative:** remove anti-patterns from build-creative-agent skill ([9e42039](https://github.com/adcontextprotocol/adcp-client-python/commit/9e42039cc7da9191dee1efe0737fb2f642337ba0))
* **design:** FastMCP native registration investigation ([#209](https://github.com/adcontextprotocol/adcp-client-python/issues/209)) ([d32694f](https://github.com/adcontextprotocol/adcp-client-python/commit/d32694f00fa7aef27d54b0671233646c6fdf5bbf))
* **design:** FastMCP native registration investigation (closes [#209](https://github.com/adcontextprotocol/adcp-client-python/issues/209)) ([ba3cb73](https://github.com/adcontextprotocol/adcp-client-python/commit/ba3cb733ddd4e4d60aad8c5a2296acd02d98b9ad))
* fix DX gaps in skill docs from real-world agent builds ([dc63f8b](https://github.com/adcontextprotocol/adcp-client-python/commit/dc63f8bdb7f4a1fb9eb3eac3e529219d3d26fe29))
* **generative-seller:** fix invalid enums and document generative tools ([99e9f2e](https://github.com/adcontextprotocol/adcp-client-python/commit/99e9f2e2e366c48b578cc3f7dd38e66093c09357))
* link upstream codegen bug in post_generate_fixes ([ee6f52c](https://github.com/adcontextprotocol/adcp-client-python/commit/ee6f52c745ae44e692cc544c25a21779558ace3f))
* **retail:** fix invalid capability enum and storyboard invocation ([249acb1](https://github.com/adcontextprotocol/adcp-client-python/commit/249acb1b5c2a4f926e786bf4a5dda70b8b9dd2e8))
* **seller,retail:** teach proposal refine schema and webhook emission ([9723eef](https://github.com/adcontextprotocol/adcp-client-python/commit/9723eefe687571a5de1bd2da2472b9c293edf612))
* **seller:** correct invalid schema claims and serve() signature ([f3a77c6](https://github.com/adcontextprotocol/adcp-client-python/commit/f3a77c65d0b7efa2ae36c3a9f561be0d074e62fe))
* **seller:** replace false compliance_testing auto-wire with explicit kwarg ([8d74805](https://github.com/adcontextprotocol/adcp-client-python/commit/8d74805c1acf9868a13d1edfce03ab46970dcde7))
* **signals,generative:** correct idempotency.wrap decorator usage ([3ba41e6](https://github.com/adcontextprotocol/adcp-client-python/commit/3ba41e61d7f5c18b5ac5a489d8c29e4897eabe0d))
* **signals,seller:** round-2 validator findings ([2b941d0](https://github.com/adcontextprotocol/adcp-client-python/commit/2b941d0c49dbfb4ccd85f9e93836b1832ceb14c2))
* **signals:** tighten signal_ids filter, idempotency, validation command ([e0fb6d6](https://github.com/adcontextprotocol/adcp-client-python/commit/e0fb6d650adf4db90ad3d86716b08606b59c6103))
* **skills,examples:** align webhook + proposal examples with real SDK and schema ([a9e2a63](https://github.com/adcontextprotocol/adcp-client-python/commit/a9e2a63f8d8df6bd61a0e35124097017148e22c6))
* **skills:** round-8 DX polish — scope seller, self-contain signals ([3686e38](https://github.com/adcontextprotocol/adcp-client-python/commit/3686e38e5adbe8921dfca8cc14b8862ada9a1eb5))
* **skills:** round-8 DX polish — scope seller, self-contain signals ([8b5075c](https://github.com/adcontextprotocol/adcp-client-python/commit/8b5075c68d37fe5771ee758752e8db835edff4c8))


### Miscellaneous Chores

* mark 4.0 breaking change for release-please ([8d0c430](https://github.com/adcontextprotocol/adcp-client-python/commit/8d0c4302a4cd35beb070827082305c729bc0dd78))

## [4.0.0b1] — 2026-04-20

First 4.0 beta. See [MIGRATION_v3_to_v4.md](MIGRATION_v3_to_v4.md) for upgrade
instructions and before/after examples.

### Breaking changes

* **Removed types (no replacement stubs):** `BrandManifest`, `FormatCategory`,
  `DeliverTo`, `PromotedProducts`, `PromotedOfferings`, `Pricing`,
  `PackageStatus`. These were removed upstream from the AdCP spec. Inline any
  dict payloads, or use the spec-current replacements (`BrandReference` for
  `BrandManifest`; `MediaBuyStatus` for the former `PackageStatus`).
* **`ResolvedBrand.brand_manifest` field removed.** Use `ResolvedBrand.brand`.
  The cross-populate validator that mirrored `brand` ↔ `brand_manifest` is gone.
* **`CreateMediaBuyRequest.brand_manifest` → `brand`**, matching the spec. The
  request now takes a `BrandReference`, not an inline brand manifest dict.
* **Numbered discriminated-union classes renumbered.** `Assets5…Assets14`
  from 3.x now correspond to higher-numbered variants (`Assets57…Assets149`
  depending on the response). Import via semantic aliases from `adcp.types`
  (e.g., `CreateMediaBuySuccessResponse`) instead of numbered classes. Raw
  `Assets*` imports are unsupported — they are code-generation artifacts and
  will shift again.
* **Asset-content types renamed `<Type>Asset` → `<Type>Content`** (issue
  #221). The payload-describing types (`AudioAsset`, `CssAsset`, `HtmlAsset`,
  `ImageAsset`, `JavascriptAsset`, `TextAsset`, `UrlAsset`, `VideoAsset`,
  `WebhookAsset`) are renamed to `AudioContent`, `CssContent`, `HtmlContent`,
  `ImageContent`, `JavascriptContent`, `TextContent`, `UrlContent`,
  `VideoContent`, `WebhookContent`. This disambiguates payload types from
  the slot-describing `<Type>FormatAsset` family (`VideoContent` describes
  what a creative delivers; `VideoFormatAsset` is a slot inside a format
  definition). The old names are no longer exported from `adcp.types`. See
  `MIGRATION_v3_to_v4.md` for a search-and-replace.

### Non-breaking

* `__version__` is now sourced from installed distribution metadata
  (`importlib.metadata.version("adcp")`) so it always matches `pyproject.toml`.
* Added top-level re-exports: `TargetingOverlay`, `AdvertiserIndustry`,
  `KellerType`, `BrandSource`. Any generated type not on the top-level
  surface is available from `adcp.types` — `adcp.types.generated_poc.*`
  is internal and not supported for direct import.

## [3.12.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.11.0...v3.12.0) (2026-04-16)


### Features

* skill-based agent generation with storyboard validation ([e0eef4c](https://github.com/adcontextprotocol/adcp-client-python/commit/e0eef4c35a7a8bb2149e1cf67d2fc81ec9bbfafe))
* skill-based agent generation with storyboard validation ([d9d8778](https://github.com/adcontextprotocol/adcp-client-python/commit/d9d8778826a5d415798605f3dd94482318b0499c))


### Bug Fixes

* authorization_type takes precedence over stale properties key ([3fc9ed0](https://github.com/adcontextprotocol/adcp-client-python/commit/3fc9ed00b5641d69065c31cde0de9b8b2d9ba3f0))
* resolve property_ids and property_tags in get_all_properties() ([ef55dcb](https://github.com/adcontextprotocol/adcp-client-python/commit/ef55dcba4e177cd09f574bf9387c8585c57ed5ad))
* resolve property_ids and property_tags in get_all_properties() ([eca6bd7](https://github.com/adcontextprotocol/adcp-client-python/commit/eca6bd7383f0d9440233300d8d9415cfba5680f5)), closes [#172](https://github.com/adcontextprotocol/adcp-client-python/issues/172)
* SSRF protections for authoritative_location redirects ([6d1c962](https://github.com/adcontextprotocol/adcp-client-python/commit/6d1c9628d22993cb4f74206edbf084baab3608ac))

## [3.11.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.10.0...v3.11.0) (2026-04-04)


### Features

* ADCP 3.0.0-rc3 spec + full registry support ([c3f6937](https://github.com/adcontextprotocol/adcp-client-python/commit/c3f6937356bb7c37d7de665e2e674fb4a590da25))
* implement ADCP 3.0.0-rc3 spec with full registry support ([edc9578](https://github.com/adcontextprotocol/adcp-client-python/commit/edc95783be1b71c662a4b1df5878ffd1cc51ee15))
* remove all backward-compat type stubs for clean 3.0.0 surface ([a45cdf5](https://github.com/adcontextprotocol/adcp-client-python/commit/a45cdf568d40b10c7c6660f5858b6c712abcf0dd))


### Bug Fixes

* add backward-compat FormatCategory/FormatType enum stub ([756ed50](https://github.com/adcontextprotocol/adcp-client-python/commit/756ed50cf192754c1b03a1a15f1e9757a81f9480))
* clean up formatting in registry_sync and property_registry ([44a1914](https://github.com/adcontextprotocol/adcp-client-python/commit/44a191446bc55a0213873846835d1f5358f58cff))
* remove accidental cursor file, add to .gitignore ([2650f8e](https://github.com/adcontextprotocol/adcp-client-python/commit/2650f8e1138122a39bc6fbb50bd052596ab99e54))
* remove stale buyer_campaign_ref from MCP tool schemas ([3c7a2c8](https://github.com/adcontextprotocol/adcp-client-python/commit/3c7a2c89f3d84523810be2bdde9e8f22f7d75bab))

## [3.10.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.9.1...v3.10.0) (2026-03-17)


### Features

* add feature capability validation API (supports/require) ([d550c08](https://github.com/adcontextprotocol/adcp-client-python/commit/d550c081617fa6535b3ed896279f62e11b589283))
* add RC2 governance support and full spec coverage ([523ea20](https://github.com/adcontextprotocol/adcp-client-python/commit/523ea204d3a137480681cbf13dd0005517e3a3d9))
* feature capability validation API (supports/require) ([f86f6c4](https://github.com/adcontextprotocol/adcp-client-python/commit/f86f6c4b880fe26fa73da026609b9a9f5154c27c))
* filter MCP tools by handler type, add webhook replay protection ([ae7f378](https://github.com/adcontextprotocol/adcp-client-python/commit/ae7f3781069b09e9f583bb010c3848c6ba7b19a2))


### Bug Fixes

* address PR review feedback (FieldModel collision, handler boilerplate, deprecation aliases) ([b9eac61](https://github.com/adcontextprotocol/adcp-client-python/commit/b9eac61a1a76a295c7a2cd31fb92d40487dfee7d))
* replace TypeAdapter with model_validate, tighten slug regex ([103d616](https://github.com/adcontextprotocol/adcp-client-python/commit/103d6168374feeace1630eb442e8df7f5469a426))
* require webhook headers when secret configured, restrict unknown handler tools ([12f1080](https://github.com/adcontextprotocol/adcp-client-python/commit/12f1080106cdd2e962bc7cf544b6c9bb23cb42dd))
* walk MRO for tool filtering, add tool name validation ([39985e5](https://github.com/adcontextprotocol/adcp-client-python/commit/39985e51153c125866ee354ac5862f0eb525362f))

## [3.9.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.9.0...v3.9.1) (2026-03-16)


### Bug Fixes

* flatten validation-only oneOf schemas for consumer subclassing ([3171a95](https://github.com/adcontextprotocol/adcp-client-python/commit/3171a953b41dc770098998179aed9381064bc773))
* flatten validation-only oneOf schemas to single subclassable classes ([c242a7d](https://github.com/adcontextprotocol/adcp-client-python/commit/c242a7d09b652dab8f761136b771b76617078cf3))

## [3.9.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.8.0...v3.9.0) (2026-03-13)


### Features

* add RootModel __getattr__ proxy and minimal sales agent example ([#150](https://github.com/adcontextprotocol/adcp-client-python/issues/150)) ([f1c3990](https://github.com/adcontextprotocol/adcp-client-python/commit/f1c39902eada08c3dc0ff9128649a8fde6d2b49a)), closes [#145](https://github.com/adcontextprotocol/adcp-client-python/issues/145) [#148](https://github.com/adcontextprotocol/adcp-client-python/issues/148)


### Bug Fixes

* add raw_body support for verification and use Unix timestamps ([4a663e5](https://github.com/adcontextprotocol/adcp-client-python/commit/4a663e5406bbf2ce533842fdd74c749a79f802d1)), closes [#151](https://github.com/adcontextprotocol/adcp-client-python/issues/151)
* set AdCPBaseModel extra='ignore' and remove obsolete generate_models.py ([#157](https://github.com/adcontextprotocol/adcp-client-python/issues/157)) ([21077d9](https://github.com/adcontextprotocol/adcp-client-python/commit/21077d91136088ad170a81800dd2446925f20591))
* unwrap RootModel unions for consumer subclassing ([#156](https://github.com/adcontextprotocol/adcp-client-python/issues/156)) ([8fd7b92](https://github.com/adcontextprotocol/adcp-client-python/commit/8fd7b92bbd13c9d5922fd40dea51cc37c155a776))
* use default JSON separators for webhook HMAC signing ([2223f6e](https://github.com/adcontextprotocol/adcp-client-python/commit/2223f6ed5a2d32cdc000a273f591d30e3cfe2e65))
* use default JSON separators for webhook HMAC signing ([0dd495f](https://github.com/adcontextprotocol/adcp-client-python/commit/0dd495fd83c0c0d4df99fe794d878d0f98735cc8)), closes [#151](https://github.com/adcontextprotocol/adcp-client-python/issues/151)

## [3.8.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.7.0...v3.8.0) (2026-03-01)


### Features

* sync schemas to AdCP 3.0.0-rc.1 ([#141](https://github.com/adcontextprotocol/adcp-client-python/issues/141)) ([b0497a3](https://github.com/adcontextprotocol/adcp-client-python/commit/b0497a3f673ce3b11b4f6c29d8b49953c1d5afd0))


### Bug Fixes

* resolve CI failures from GetSignalsRequest union alias ([#144](https://github.com/adcontextprotocol/adcp-client-python/issues/144)) ([f135651](https://github.com/adcontextprotocol/adcp-client-python/commit/f13565106931f471b0304e58b4c182679777676b))

## [3.7.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.6.0...v3.7.0) (2026-02-28)


### Features

* sync upstream schemas from PR 1252 ([#139](https://github.com/adcontextprotocol/adcp-client-python/issues/139)) ([6cb2b6c](https://github.com/adcontextprotocol/adcp-client-python/commit/6cb2b6cb994f5c0ae2f440768f9b1b90009c4337))

## [3.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.5.0...v3.6.0) (2026-02-23)


### Features

* sync upstream schemas and add get_media_buys ([#136](https://github.com/adcontextprotocol/adcp-client-python/issues/136)) ([3625a2b](https://github.com/adcontextprotocol/adcp-client-python/commit/3625a2ba085bf35b26f899915d104d9f53508724))

## [3.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.4.0...v3.5.0) (2026-02-22)


### Features

* sync upstream catalog schemas and add catalog type support ([#134](https://github.com/adcontextprotocol/adcp-client-python/issues/134)) ([9de1eda](https://github.com/adcontextprotocol/adcp-client-python/commit/9de1eda9bb056dc16122000c2affedab63e323e9))

## [3.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.3.0...v3.4.0) (2026-02-20)


### Features

* add brand and property registry lookup methods ([#130](https://github.com/adcontextprotocol/adcp-client-python/issues/130)) ([9bfb0fb](https://github.com/adcontextprotocol/adcp-client-python/commit/9bfb0fb2f02890883ccdb0e052a6bf3c4ae86317)), closes [#129](https://github.com/adcontextprotocol/adcp-client-python/issues/129)
* export PromotedOfferingsRequirement and PromotedOfferingsAssetRequirements, sync latest schemas ([#133](https://github.com/adcontextprotocol/adcp-client-python/issues/133)) ([9216ea7](https://github.com/adcontextprotocol/adcp-client-python/commit/9216ea799f21f508feb86484dcac7c05d732495d))
* sync ADCP schemas to latest, add brand compat and AAO member API ([#132](https://github.com/adcontextprotocol/adcp-client-python/issues/132)) ([0dca021](https://github.com/adcontextprotocol/adcp-client-python/commit/0dca021f5c9a1b8e46326cb9cfcea314bfb28710))

## [3.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.2.0...v3.3.0) (2026-02-12)


### Features

* sync ADCP schema to 3.0.0-beta.3 with new operations and forecasting ([#127](https://github.com/adcontextprotocol/adcp-client-python/issues/127)) ([bb611c3](https://github.com/adcontextprotocol/adcp-client-python/commit/bb611c3ad011990bc85f7562cf764ba7e5eb06c1))

## [3.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.1.0...v3.2.0) (2026-02-04)


### Features

* export A2UI types from public API ([#125](https://github.com/adcontextprotocol/adcp-client-python/issues/125)) ([acc2239](https://github.com/adcontextprotocol/adcp-client-python/commit/acc223961e8b0f3108e9b14dd90b3376533269cc))

## [3.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v3.0.0...v3.1.0) (2026-01-26)


### Features

* export PricingOption and other union type aliases from main package ([#121](https://github.com/adcontextprotocol/adcp-client-python/issues/121)) ([a1c61e7](https://github.com/adcontextprotocol/adcp-client-python/commit/a1c61e7e5be8d79353c532c710586598fc562bc8)), closes [#120](https://github.com/adcontextprotocol/adcp-client-python/issues/120)

## [3.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.19.0...v3.0.0) (2026-01-26)


### ⚠ BREAKING CHANGES

* CpmAuctionPricingOption, CpmFixedRatePricingOption, VcpmAuctionPricingOption, VcpmFixedRatePricingOption have been consolidated into CpmPricingOption and VcpmPricingOption respectively.

### Features

* add V3 protocol support (Governance, Content Standards, SI, CLI) ([#117](https://github.com/adcontextprotocol/adcp-client-python/issues/117)) ([dfec179](https://github.com/adcontextprotocol/adcp-client-python/commit/dfec179ac58eb14f9a69ce939d4d5fe048bb6b04))

## [2.19.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.18.0...v2.19.0) (2026-01-14)


### Features

* fix PackageRequest schema inconsistency in adcp ([de2b4bf](https://github.com/adcontextprotocol/adcp-client-python/commit/de2b4bf144d2fc698410714cd0365eb99b427562))
* sync schemas with ADCP 2.6 package updates ([a6c55db](https://github.com/adcontextprotocol/adcp-client-python/commit/a6c55dbe269010909a19fb0ef8cff4652d68aca0))

## [2.18.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.17.0...v2.18.0) (2026-01-09)


### Features

* add deprecated field metadata injection and CLI warnings ([8947090](https://github.com/adcontextprotocol/adcp-client-python/commit/89470901617eece1bb9e6bb3ca6d78d69b4d0813))
* add format asset utilities and deprecation warnings for assets_required migration ([c3c379a](https://github.com/adcontextprotocol/adcp-client-python/commit/c3c379aaf47a62be29e310de5df59299ab5983c0))
* upgrade to AdCP protocol 2.6.0 ([245a7d3](https://github.com/adcontextprotocol/adcp-client-python/commit/245a7d3dd40d139e52da336305d4c82db23726b4))


### Bug Fixes

* rename format_ to format in FieldModel enum ([1a6ab9a](https://github.com/adcontextprotocol/adcp-client-python/commit/1a6ab9a1528da3c37e7dce8b7ad72cfd416c190b))
* resolve import sorting lint error in generated _ergonomic.py ([45350d1](https://github.com/adcontextprotocol/adcp-client-python/commit/45350d1a33b8fe6823b883bccb5bff07d388f596))
* resolve linter errors (import sorting, line length) ([4a53e33](https://github.com/adcontextprotocol/adcp-client-python/commit/4a53e33dd34254b34a39737bba9e0ea0c6b9960c))
* shorten comment line to pass lint ([7a2e30e](https://github.com/adcontextprotocol/adcp-client-python/commit/7a2e30ed4b9ab5ef6141662356196e9f7bc0b8c7))

## [2.17.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.16.0...v2.17.0) (2025-12-30)


### Features

* add protocol field extraction for A2A responses ([#110](https://github.com/adcontextprotocol/adcp-client-python/issues/110)) ([ae71b65](https://github.com/adcontextprotocol/adcp-client-python/commit/ae71b65bec03f7f1634d1d4eb6a45c58a657a0b2))

## [2.16.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.15.0...v2.16.0) (2025-12-21)


### Features

* extend type ergonomics to response types ([#106](https://github.com/adcontextprotocol/adcp-client-python/issues/106)) ([d31c4d8](https://github.com/adcontextprotocol/adcp-client-python/commit/d31c4d8295c9652f54889dc2d4f2e8038f03a812))

## [2.15.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.14.0...v2.15.0) (2025-12-21)


### Features

* improve type ergonomics for library consumers ([#103](https://github.com/adcontextprotocol/adcp-client-python/issues/103)) ([75dec68](https://github.com/adcontextprotocol/adcp-client-python/commit/75dec68ac467e9fca250acb53af8ade4e326d066))

## [2.14.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.13.0...v2.14.0) (2025-12-19)


### Features

* add IPR agreement workflow using centralized AdCP signatures ([#101](https://github.com/adcontextprotocol/adcp-client-python/issues/101)) ([a33c5d6](https://github.com/adcontextprotocol/adcp-client-python/commit/a33c5d6d235546bef8b3858ceb6cd90148377228))
* update schemas ([436f754](https://github.com/adcontextprotocol/adcp-client-python/commit/436f75414e954476f3cf69a0106a3e8f54458a64))
* update webhook handling ([874d170](https://github.com/adcontextprotocol/adcp-client-python/commit/874d170145cea29a88d93bec320dccdef35ba748))


### Bug Fixes

* apply PR suggestion ([cecc2dc](https://github.com/adcontextprotocol/adcp-client-python/commit/cecc2dcc0ff926d1d9d978ed9ffce578f85186dc))
* drop --collapse-root-models option from type gen. Regenerate types ([6cba9ef](https://github.com/adcontextprotocol/adcp-client-python/commit/6cba9efc3b9cdb54835a0c2c35c6eed28efb0bb0))
* format ([aabb322](https://github.com/adcontextprotocol/adcp-client-python/commit/aabb322f98c5565d8d29f1e1a104f16b02656bda))
* format ([1dca6f1](https://github.com/adcontextprotocol/adcp-client-python/commit/1dca6f1bd26ee5046eb7594a5995da600b6d9394))
* format ([83da78d](https://github.com/adcontextprotocol/adcp-client-python/commit/83da78d752efeb27c163a52c383fc6039827bfec))
* handle all authorization types in get_properties_by_agent ([#100](https://github.com/adcontextprotocol/adcp-client-python/issues/100)) ([934f437](https://github.com/adcontextprotocol/adcp-client-python/commit/934f437c9ed260fbd748a2c74a3b4cd0c3bb0bc9))
* regenerate schemas ([4ab4f53](https://github.com/adcontextprotocol/adcp-client-python/commit/4ab4f53be009faf2c7e3e07312d97e0ceebfa7d9))
* tests ([e1664aa](https://github.com/adcontextprotocol/adcp-client-python/commit/e1664aa825b667aa7d0f0f9b3a6daae2a32ffd0e))
* update MCP SDK to &gt;=1.23.2 for streaming stability ([#94](https://github.com/adcontextprotocol/adcp-client-python/issues/94)) ([3c25822](https://github.com/adcontextprotocol/adcp-client-python/commit/3c258225e4e609e018b14dd9c32f9f1d6fcb7b68))
* update verify signature function to work with timestamp ([aaa7c8b](https://github.com/adcontextprotocol/adcp-client-python/commit/aaa7c8be915f890de3129268851ec32e3ec42e63))
* utility functions ([bc47233](https://github.com/adcontextprotocol/adcp-client-python/commit/bc47233e6465f9d23fd6a6c93f5c3af31b7b4173))

## [2.13.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.12.2...v2.13.0) (2025-12-07)


### Features

* add __str__ methods and filter params tests ([#92](https://github.com/adcontextprotocol/adcp-client-python/issues/92)) ([6358542](https://github.com/adcontextprotocol/adcp-client-python/commit/6358542df3db2bf465b7bb342c2c49be6d455a15))

## [2.12.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.12.1...v2.12.2) (2025-11-29)


### Bug Fixes

* handle BaseExceptionGroup with CancelledError during cleanup ([#89](https://github.com/adcontextprotocol/adcp-client-python/issues/89)) ([940e6ee](https://github.com/adcontextprotocol/adcp-client-python/commit/940e6eef57c9ffdfde2981fe8d3a36d66ddb76b2))
* handle ExceptionGroup and CancelledError in MCP error flow ([#87](https://github.com/adcontextprotocol/adcp-client-python/issues/87)) ([27ff0ae](https://github.com/adcontextprotocol/adcp-client-python/commit/27ff0ae9e2451540bbba7d7d0cbc4133c0c7d223))
* use official A2A SDK for spec-compliant client implementation ([#90](https://github.com/adcontextprotocol/adcp-client-python/issues/90)) ([d1b55cf](https://github.com/adcontextprotocol/adcp-client-python/commit/d1b55cfbb19675c286336d6a484efa797b8df1c9))

## [2.12.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.12.0...v2.12.1) (2025-11-24)


### Bug Fixes

* correct ADCP_VERSION packaging for PyPI ([#85](https://github.com/adcontextprotocol/adcp-client-python/issues/85)) ([161656d](https://github.com/adcontextprotocol/adcp-client-python/commit/161656d97af9651cd76332935a3421ddf07acf55))

## [2.12.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.11.1...v2.12.0) (2025-11-22)


### Features

* align A2A adapter with canonical response format ([#83](https://github.com/adcontextprotocol/adcp-client-python/issues/83)) ([f7062f2](https://github.com/adcontextprotocol/adcp-client-python/commit/f7062f2857c5a1cb32d40407766992b4ea272c23))

## [2.11.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.11.0...v2.11.1) (2025-11-21)


### Bug Fixes

* trigger release for PropertyTag/PropertyId schema updates ([#81](https://github.com/adcontextprotocol/adcp-client-python/issues/81)) ([f9556c5](https://github.com/adcontextprotocol/adcp-client-python/commit/f9556c5ab7319761844643175f0c588e717f1417))

## [2.11.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.10.0...v2.11.0) (2025-11-21)


### Features

* sync AdCP schema updates and simplify type architecture ([#78](https://github.com/adcontextprotocol/adcp-client-python/issues/78)) ([58e0d24](https://github.com/adcontextprotocol/adcp-client-python/commit/58e0d2441eac43858573f69c7d4f51e0dc8658bc))

## [2.10.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.9.0...v2.10.0) (2025-11-20)


### Features

* add create_media_buy, update_media_buy, and build_creative to SimpleAPI ([#74](https://github.com/adcontextprotocol/adcp-client-python/issues/74)) ([5545071](https://github.com/adcontextprotocol/adcp-client-python/commit/55450715ee1bfd6e01a886488c5d13b5f4da514e))

## [2.9.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.8.0...v2.9.0) (2025-11-20)


### Features

* add missing AdCP protocol methods to CLI and client ([#71](https://github.com/adcontextprotocol/adcp-client-python/issues/71)) ([f9432a3](https://github.com/adcontextprotocol/adcp-client-python/commit/f9432a34d49ac250e7fb3c2d626cd889c4ef0e6c))
* integrate AdCP schema improvements (PR [#222](https://github.com/adcontextprotocol/adcp-client-python/issues/222) + [#223](https://github.com/adcontextprotocol/adcp-client-python/issues/223)) ([#73](https://github.com/adcontextprotocol/adcp-client-python/issues/73)) ([d61ca33](https://github.com/adcontextprotocol/adcp-client-python/commit/d61ca33c68848ffa951e05b85c969cd6685f8fc6))

## [2.8.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.7.0...v2.8.0) (2025-11-19)


### Features

* expose all types through stable public API ([#69](https://github.com/adcontextprotocol/adcp-client-python/issues/69)) ([3abef14](https://github.com/adcontextprotocol/adcp-client-python/commit/3abef1489813b663bfa5c4b3ab7cca755dc63b53))

## [2.7.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.6.0...v2.7.0) (2025-11-19)


### Features

* export FormatId, PackageRequest, PushNotificationConfig, and PriceGuidance from stable API ([#68](https://github.com/adcontextprotocol/adcp-client-python/issues/68)) ([654f882](https://github.com/adcontextprotocol/adcp-client-python/commit/654f8826455bf67f5b9cfb5717c6cd1af84b648e))


### Bug Fixes

* trigger 2.6.1 release for import boundary enforcement ([#66](https://github.com/adcontextprotocol/adcp-client-python/issues/66)) ([ee8017a](https://github.com/adcontextprotocol/adcp-client-python/commit/ee8017a455e6fb4bdb8c0928214c41f33a59f529))

## [2.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.5.0...v2.6.0) (2025-11-19)


### Features

* complete semantic alias coverage for discriminated unions ([#63](https://github.com/adcontextprotocol/adcp-client-python/issues/63)) ([ab49c98](https://github.com/adcontextprotocol/adcp-client-python/commit/ab49c98b584cc75fccb7cf9b5810b5c883b16ce4))

## [2.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.4.1...v2.5.0) (2025-11-18)


### Features

* Add API reference documentation with pdoc3 ([#59](https://github.com/adcontextprotocol/adcp-client-python/issues/59)) ([6f7fdf1](https://github.com/adcontextprotocol/adcp-client-python/commit/6f7fdf164eb2e1f9c0b471392cf94b43296765fc))


### Bug Fixes

* resolve Package type name collision with semantic aliases ([#62](https://github.com/adcontextprotocol/adcp-client-python/issues/62)) ([b4028b7](https://github.com/adcontextprotocol/adcp-client-python/commit/b4028b714eebcb3bf035529fa1f8320e568df287))

## [2.4.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.4.0...v2.4.1) (2025-11-18)


### Bug Fixes

* remove stale generated files and improve type generation ([#58](https://github.com/adcontextprotocol/adcp-client-python/issues/58)) ([574ec90](https://github.com/adcontextprotocol/adcp-client-python/commit/574ec9080c5d79b39ad857f940ca666e3e67fa5e))

## [2.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.3.0...v2.4.0) (2025-11-18)


### Features

* Add is_fixed discriminator to pricing types ([#56](https://github.com/adcontextprotocol/adcp-client-python/issues/56)) ([e47ff66](https://github.com/adcontextprotocol/adcp-client-python/commit/e47ff66e0b1a58132fe8e940f4bfc8917642113d))

## [2.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.2.0...v2.3.0) (2025-11-17)


### Features

* Add publisher authorization discovery API ([#54](https://github.com/adcontextprotocol/adcp-client-python/issues/54)) ([e7d0696](https://github.com/adcontextprotocol/adcp-client-python/commit/e7d06963c7d9538177798d31b8cb60a9775312b7))


### Bug Fixes

* Move email-validator to runtime dependencies ([#51](https://github.com/adcontextprotocol/adcp-client-python/issues/51)) ([6ce1535](https://github.com/adcontextprotocol/adcp-client-python/commit/6ce15357dda673125a48335a3c30774865b617ba))

## [2.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.1.0...v2.2.0) (2025-11-16)


### Features

* Add semantic type aliases for discriminated unions ([#49](https://github.com/adcontextprotocol/adcp-client-python/issues/49)) ([d776bc6](https://github.com/adcontextprotocol/adcp-client-python/commit/d776bc65277f34f3cdf85b72ec95f9759fd006a3))

## [2.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v2.0.0...v2.1.0) (2025-11-16)


### Features

* Add ergonomic type aliases and public API exports ([#47](https://github.com/adcontextprotocol/adcp-client-python/issues/47)) ([5c63dec](https://github.com/adcontextprotocol/adcp-client-python/commit/5c63decdd12c9d565c1b0fced0b3ed4348e1bd75))

## [2.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.6.1...v2.0.0) (2025-11-15)


### ⚠ BREAKING CHANGES

*

### Features

* Migrate to datamodel-code-generator for type generation ([#45](https://github.com/adcontextprotocol/adcp-client-python/issues/45)) ([8844d69](https://github.com/adcontextprotocol/adcp-client-python/commit/8844d694e758c47a670fd9fcd8c1eeaaee7b6b29))

## [1.6.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.6.0...v1.6.1) (2025-11-13)


### Bug Fixes

* context field for custom injected types ([e37c095](https://github.com/adcontextprotocol/adcp-client-python/commit/e37c095ffcca8e8586aeea84a854721c64f990d1))
* context field for custom injected types ([8e96c6e](https://github.com/adcontextprotocol/adcp-client-python/commit/8e96c6e06782eab3c78effbfc2e16f40fd2f7466))
* mypy failures ([c186472](https://github.com/adcontextprotocol/adcp-client-python/commit/c186472304eb494dda95fd713993a289269a43f2))
* ruff check ([b8296e5](https://github.com/adcontextprotocol/adcp-client-python/commit/b8296e52da0c3d1d9f4cd524946a47519cfd802a))

## [1.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.5.0...v1.6.0) (2025-11-13)


### Features

* add adagents.json validation and discovery ([#42](https://github.com/adcontextprotocol/adcp-client-python/issues/42)) ([4ea16a1](https://github.com/adcontextprotocol/adcp-client-python/commit/4ea16a141a52aa1996420b9d8042d3f8d9d8ddd6))
* add AdCPBaseModel with exclude_none serialization ([#40](https://github.com/adcontextprotocol/adcp-client-python/issues/40)) ([c3cd590](https://github.com/adcontextprotocol/adcp-client-python/commit/c3cd5902d1ea9ad62e3e61b6e843b64e768feead))

## [1.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.4.1...v1.5.0) (2025-11-13)


### Features

* generate type adcp context field ([38600f2](https://github.com/adcontextprotocol/adcp-client-python/commit/38600f2f10a922efb3d9e05b81e37bafe219baa9))
* generate type adcp context field ([92e90c9](https://github.com/adcontextprotocol/adcp-client-python/commit/92e90c96f5d757d119cc6e3ddb7f77078f8e979c))

## [1.4.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.4.0...v1.4.1) (2025-11-11)


### Bug Fixes

* handle MCP error responses without structuredContent ([#34](https://github.com/adcontextprotocol/adcp-client-python/issues/34)) ([52956bc](https://github.com/adcontextprotocol/adcp-client-python/commit/52956bccb86c649024c4b111a890ac43e30d321b))

## [1.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.3.1...v1.4.0) (2025-11-10)


### Features

* add ergonomic .simple accessor to all ADCPClient instances ([#32](https://github.com/adcontextprotocol/adcp-client-python/issues/32)) ([5404325](https://github.com/adcontextprotocol/adcp-client-python/commit/54043251e86b44264070c37025d5bd9407bb906b))

## [1.3.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.3.0...v1.3.1) (2025-11-10)


### Bug Fixes

* export no-auth test helpers from main module ([#30](https://github.com/adcontextprotocol/adcp-client-python/issues/30)) ([fb2459d](https://github.com/adcontextprotocol/adcp-client-python/commit/fb2459da396ee1dfd01bfa437130b0042f8360e7))

## [1.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.2.1...v1.3.0) (2025-11-10)


### Features

* add no-auth test agent helpers ([#29](https://github.com/adcontextprotocol/adcp-client-python/issues/29)) ([baa5608](https://github.com/adcontextprotocol/adcp-client-python/commit/baa56082d8cac5f3fc48da5905eeaabb7cf0473a))
* add test helpers for quick testing ([#27](https://github.com/adcontextprotocol/adcp-client-python/issues/27)) ([80dee92](https://github.com/adcontextprotocol/adcp-client-python/commit/80dee92c93635d0b6665393eacc5a1d36e4480bd))

## [1.2.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.2.0...v1.2.1) (2025-11-09)


### Documentation

* add Python version requirement note to README ([#25](https://github.com/adcontextprotocol/adcp-client-python/issues/25)) ([b2e5233](https://github.com/adcontextprotocol/adcp-client-python/commit/b2e5233a482d48251df875e77a70523972bfc988))

## [1.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.1.0...v1.2.0) (2025-11-08)


### Features

* improve type generation with discriminated union support ([#21](https://github.com/adcontextprotocol/adcp-client-python/issues/21)) ([54da596](https://github.com/adcontextprotocol/adcp-client-python/commit/54da5967f0962b814460ce53fc35494af2f023b6))

## [1.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.5...v1.1.0) (2025-11-07)


### Features

* batch preview API with 5-10x performance improvement ([#18](https://github.com/adcontextprotocol/adcp-client-python/issues/18)) ([813df8a](https://github.com/adcontextprotocol/adcp-client-python/commit/813df8a5c27e44cccf832552ad331c364c27925f))


### Bug Fixes

* improve MCP adapter cleanup on connection failures ([#19](https://github.com/adcontextprotocol/adcp-client-python/issues/19)) ([40d83f3](https://github.com/adcontextprotocol/adcp-client-python/commit/40d83f3ac727126a329784638a98094670ab3b45))

## [1.0.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.4...v1.0.5) (2025-11-07)


### Bug Fixes

* return both message and structured content in MCP responses ([#16](https://github.com/adcontextprotocol/adcp-client-python/issues/16)) ([696a3aa](https://github.com/adcontextprotocol/adcp-client-python/commit/696a3aa94dd44ee303577efceefb038ac3bac06a))

## [1.0.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.3...v1.0.4) (2025-11-07)


### Bug Fixes

* handle Pydantic TextContent objects in MCP response parser ([#14](https://github.com/adcontextprotocol/adcp-client-python/issues/14)) ([6b60365](https://github.com/adcontextprotocol/adcp-client-python/commit/6b60365ffd0c084b3989d38e548e0d2de8c85c57))

## [1.0.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.2...v1.0.3) (2025-11-07)


### Bug Fixes

* parse list_creative_formats response into structured type ([#12](https://github.com/adcontextprotocol/adcp-client-python/issues/12)) ([15b5395](https://github.com/adcontextprotocol/adcp-client-python/commit/15b53950ed2ed1f208fb93b73f0743725fb0e718))

## [1.0.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.1...v1.0.2) (2025-11-06)


### Bug Fixes

* correct tool name in list_creative_formats method ([#10](https://github.com/adcontextprotocol/adcp-client-python/issues/10)) ([d9eff68](https://github.com/adcontextprotocol/adcp-client-python/commit/d9eff68df85a018eefd3b1a0d1a4d763d9aa106b))

## [1.0.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v1.0.0...v1.0.1) (2025-11-06)


### Bug Fixes

* use correct PYPY_API_TOKEN secret for PyPI publishing ([#8](https://github.com/adcontextprotocol/adcp-client-python/issues/8)) ([b48a33a](https://github.com/adcontextprotocol/adcp-client-python/commit/b48a33aaafa9f407b375036b7e656e63ed37544a))

## [1.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v0.1.2...v1.0.0) (2025-11-06)


### ⚠ BREAKING CHANGES

* All client methods now require typed request objects. The legacy kwargs API has been removed for a cleaner, more type-safe interface.
* All client methods now require typed request objects. The legacy kwargs API has been removed for a cleaner, more type-safe interface.
* All client methods now require typed request objects. The legacy kwargs API has been removed for a cleaner, more type-safe interface.

### Features

* complete Python AdCP SDK with typed API and auto-generated types ([#5](https://github.com/adcontextprotocol/adcp-client-python/issues/5)) ([bc8ebc9](https://github.com/adcontextprotocol/adcp-client-python/commit/bc8ebc957349550887b0d329fba02d5222a311ef))


### Bug Fixes

* correct PyPI API token secret name ([#6](https://github.com/adcontextprotocol/adcp-client-python/issues/6)) ([eae30ce](https://github.com/adcontextprotocol/adcp-client-python/commit/eae30ceb9538a4ff2baf0a0a9a944b9e5ae0c5a0))


### Reverts

* restore correct PYPY_API_TOKEN secret name ([#7](https://github.com/adcontextprotocol/adcp-client-python/issues/7)) ([330f484](https://github.com/adcontextprotocol/adcp-client-python/commit/330f48449dce18356e94bf1f95c8e4e4d4c59178))


### Documentation

* update PyPI setup guide with correct secret name and current status ([085b961](https://github.com/adcontextprotocol/adcp-client-python/commit/085b961ef6d49050a9dc4bcdd956ff29d2955aed))

## [0.1.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v0.1.1...v0.1.2) (2025-11-05)


### Bug Fixes

* correct secret name from PYPI_API_TOKEN to PYPY_API_TOKEN ([0b7599d](https://github.com/adcontextprotocol/adcp-client-python/commit/0b7599d09321c8a12e934a249817816f60b92372))

## [0.1.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v0.1.0...v0.1.1) (2025-11-05)


### Bug Fixes

* remove deprecated package-name parameter from release-please config ([28d8154](https://github.com/adcontextprotocol/adcp-client-python/commit/28d8154a8185e6c841804b39e7381f6bb22bde03))

## 0.1.0 (2025-11-05)


### Features

* add automated versioning and PyPI publishing ([e7f8bbb](https://github.com/adcontextprotocol/adcp-client-python/commit/e7f8bbba5169a642f05b99d018c17491f4a86982))


### Documentation

* add comprehensive PyPI publishing setup guide ([dcc8135](https://github.com/adcontextprotocol/adcp-client-python/commit/dcc81354ca322eed92b879c3aa26a78d1f8ba3de))
