# Changelog

## Unreleased

* **reporting:** Ordinary PostgreSQL workers schedule bounded status-walk pruning every 60 seconds. Production support checks pruning after its producer and materializer turn, no more often than its maintenance interval, so its actual cadence may be slower. Each pass commits batches of at most 20 walks with bounded lock, statement and total wait times, and reports row or time limits reached. A service with no scheduled worker or `maintenance_seconds=None` must schedule `PgReportingLedgerStore.prune_expired_status_walks()` every 60 seconds; expired cursors remain unreadable while their rows await deletion.
* **reporting:** Let services configure how long status walks remain available for cursor continuations.
* **reporting:** Reuse indexed obligation and mismatch outcomes across status deadline projections.
* **reporting:** Bound cold status walks and status-notification capability proofs for large accounts.

## [10.7.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.6.1...v10.7.0) (2027-01-02)


### Features

* **server:** expose test controller dispatch and scenario discovery ([#2203](https://github.com/adcontextprotocol/adcp-client-python/issues/2203)) ([f3cd0c2](https://github.com/adcontextprotocol/adcp-client-python/commit/f3cd0c2d4a552d6b572bd1b831bbaaf18537d259)), closes [#2195](https://github.com/adcontextprotocol/adcp-client-python/issues/2195)


### Bug Fixes

* **reporting-storage:** batch baseline checkpoint updates under the account lock ([#2182](https://github.com/adcontextprotocol/adcp-client-python/issues/2182)) ([ab6516e](https://github.com/adcontextprotocol/adcp-client-python/commit/ab6516edc1c9f313fb761cc8801acc4aa5b0f1c0))
* **server:** refuse with FORBIDDEN in the test controller sandbox gate ([#2199](https://github.com/adcontextprotocol/adcp-client-python/issues/2199)) ([4e210f5](https://github.com/adcontextprotocol/adcp-client-python/commit/4e210f587f47a9509dbacca17bb9b64cff4563ff))
* **signing:** accept a bodyless signed request without content-digest ([#2192](https://github.com/adcontextprotocol/adcp-client-python/issues/2192)) ([53d52f8](https://github.com/adcontextprotocol/adcp-client-python/commit/53d52f851170113be86170fe013e6bd2681d2a86))

## [10.6.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.6.0...v10.6.1) (2026-12-27)


### Bug Fixes

* **packaging:** ship the 3.2.0-beta.6 schemas that adcp.types.v32 loads ([#2179](https://github.com/adcontextprotocol/adcp-client-python/issues/2179)) ([c49c50c](https://github.com/adcontextprotocol/adcp-client-python/commit/c49c50c81059e107d2bf7a79909a23faf1f4165f))
* **reporting-storage:** isolate scope expansion and checkpoint decoding in the projection process ([#2163](https://github.com/adcontextprotocol/adcp-client-python/issues/2163)) ([e6f877c](https://github.com/adcontextprotocol/adcp-client-python/commit/e6f877c8594b2e901daba1f8d301938b839f2951))
* **reporting-storage:** require adcp 10.6.0 for storage contract 6 ([#2158](https://github.com/adcontextprotocol/adcp-client-python/issues/2158)) ([e861d23](https://github.com/adcontextprotocol/adcp-client-python/commit/e861d23436349ff6bfb6d7e3a5d62dc55974568b))
* **reporting-storage:** reuse projected scopes when loading status checkpoints ([#2161](https://github.com/adcontextprotocol/adcp-client-python/issues/2161)) ([a6c932a](https://github.com/adcontextprotocol/adcp-client-python/commit/a6c932a7ac72f468388d18c3e5c6c1da03fb023d))
* **reporting:** amortize consumer status projection across bounded chunks ([c967880](https://github.com/adcontextprotocol/adcp-client-python/commit/c967880f256a59f4a468387f3d1ab1d79f7a0d2a))
* **reporting:** answer legacy positions and receipt refusals with their recovery hint ([#2181](https://github.com/adcontextprotocol/adcp-client-python/issues/2181)) ([3fde264](https://github.com/adcontextprotocol/adcp-client-python/commit/3fde2643faae5c61a3dac3e22864401c6b180942))
* **reporting:** bound consumer status sync on next ([b2f3b99](https://github.com/adcontextprotocol/adcp-client-python/commit/b2f3b9927a1016503b496bcdd37366dd91bed2a2))
* **reporting:** bound large status batches with planned writes ([fcaf50e](https://github.com/adcontextprotocol/adcp-client-python/commit/fcaf50e12e2b97bd31162e0fc5725eec881ec885))
* **reporting:** key daily periods in source timezone ([#2170](https://github.com/adcontextprotocol/adcp-client-python/issues/2170)) ([e3419c7](https://github.com/adcontextprotocol/adcp-client-python/commit/e3419c755c1e0cbdd11e2c93bb66ad4d5716e5f7))
* **reporting:** persist status walks in compressed pages ([#2173](https://github.com/adcontextprotocol/adcp-client-python/issues/2173)) ([f4d9759](https://github.com/adcontextprotocol/adcp-client-python/commit/f4d97598d436ec844f90d867858968b67f8c3157))
* **reporting:** plan consumer status projection off lock ([a2fe01f](https://github.com/adcontextprotocol/adcp-client-python/commit/a2fe01f391c58b96da1f5ca9d55c7d4c9d8cc5f7))
* **reporting:** plan consumer status projection off lock ([09ff15e](https://github.com/adcontextprotocol/adcp-client-python/commit/09ff15ef8531e9ac6a9a4a9aeb2bd36cb9d88b35))
* **reporting:** require psycopg 3.3.7 so a cancelled status batch stays retryable ([#2183](https://github.com/adcontextprotocol/adcp-client-python/issues/2183)) ([0009f19](https://github.com/adcontextprotocol/adcp-client-python/commit/0009f190a36cd12927c8575e896d1d305d669155))
* **reporting:** reserve status read capacity during consumer ingests ([#2172](https://github.com/adcontextprotocol/adcp-client-python/issues/2172)) ([b0cead5](https://github.com/adcontextprotocol/adcp-client-python/commit/b0cead51979217f9632d55975b99a8447aab5963))
* **reporting:** restart the status walk on a cursor snapshot mismatch ([#2180](https://github.com/adcontextprotocol/adcp-client-python/issues/2180)) ([881edcd](https://github.com/adcontextprotocol/adcp-client-python/commit/881edcd370793abf16a70d655b664dcb0687d3f0))
* **reporting:** surface snapshot-held change feeds ([#2176](https://github.com/adcontextprotocol/adcp-client-python/issues/2176)) ([6657bab](https://github.com/adcontextprotocol/adcp-client-python/commit/6657babe4a8354a8d88c7efbce1a43c0f8081d69))


### Performance Improvements

* **reporting:** reduce cold snapshot JSON conversion ([#2174](https://github.com/adcontextprotocol/adcp-client-python/issues/2174)) ([2df8502](https://github.com/adcontextprotocol/adcp-client-python/commit/2df850293e2639186dbe20a540627c7f8be6f111))
* **reporting:** reduce cold status first-page latency ([#2177](https://github.com/adcontextprotocol/adcp-client-python/issues/2177)) ([bb8c535](https://github.com/adcontextprotocol/adcp-client-python/commit/bb8c535d9a1990994363236e89f0f8bf2a5b37a8))

## [10.6.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.5.1...v10.6.0) (2026-12-20)


### Features

* **reporting:** settle not-owed coverage in Python producer ([#2095](https://github.com/adcontextprotocol/adcp-client-python/issues/2095)) ([20f4760](https://github.com/adcontextprotocol/adcp-client-python/commit/20f47609145efcbcfe471ba2824e9b8d1b7c8ec2))


### Bug Fixes

* **reporting-storage:** accept baselines completed by a concurrent worker ([#2157](https://github.com/adcontextprotocol/adcp-client-python/issues/2157)) ([f512342](https://github.com/adcontextprotocol/adcp-client-python/commit/f51234219cb46d7742b85bdfd6e29446a8c1b5b1))
* **reporting-storage:** keep pool capacity available for exact revision reads ([#2156](https://github.com/adcontextprotocol/adcp-client-python/issues/2156)) ([9fd9229](https://github.com/adcontextprotocol/adcp-client-python/commit/9fd922921f7c47940fdfea756ed110859b885e95))
* **reporting:** bound producer lock waits for latest-period closes ([#2151](https://github.com/adcontextprotocol/adcp-client-python/issues/2151)) ([368322a](https://github.com/adcontextprotocol/adcp-client-python/commit/368322a031bc08168eec9ef23fdba17502d26d2f))

## [10.5.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.5.0...v10.5.1) (2026-12-20)


### Bug Fixes

* **reporting:** exclude consumer mismatches from obligation issue lookups ([#2152](https://github.com/adcontextprotocol/adcp-client-python/issues/2152)) ([07f027b](https://github.com/adcontextprotocol/adcp-client-python/commit/07f027b0a153050a9a25988e4d5702843e020e92))

## [10.5.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.11...v10.5.0) (2026-12-19)


### Features

* **reporting:** log status-page render phase timings ([#2145](https://github.com/adcontextprotocol/adcp-client-python/issues/2145)) ([ba5561a](https://github.com/adcontextprotocol/adcp-client-python/commit/ba5561a1c2b7b8c0ab941b11413f8e2ac87b8071))


### Bug Fixes

* **reporting:** let services set the status walk TTL ([#2150](https://github.com/adcontextprotocol/adcp-client-python/issues/2150)) ([1501097](https://github.com/adcontextprotocol/adcp-client-python/commit/1501097dbed979dae80e094141172ec8109ed330))
* **reporting:** prove status retention per generation ([#2148](https://github.com/adcontextprotocol/adcp-client-python/issues/2148)) ([c5c8525](https://github.com/adcontextprotocol/adcp-client-python/commit/c5c85255304086a26bfda2a189d1390b186562c7))
* **reporting:** reduce first-page status projection CPU ([#2144](https://github.com/adcontextprotocol/adcp-client-python/issues/2144)) ([4864554](https://github.com/adcontextprotocol/adcp-client-python/commit/48645543068ad5e72d342ff721e7a635f246ecd4))


### Performance Improvements

* **reporting:** project only changed and due outbox scopes ([#2149](https://github.com/adcontextprotocol/adcp-client-python/issues/2149)) ([40cf375](https://github.com/adcontextprotocol/adcp-client-python/commit/40cf375d4bed4d5e9312116043d9232cd5e9b64b))

## [10.4.11](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.10...v10.4.11) (2026-12-19)


### Bug Fixes

* **reporting:** render only the requested status walk page ([#2140](https://github.com/adcontextprotocol/adcp-client-python/issues/2140)) ([6411c23](https://github.com/adcontextprotocol/adcp-client-python/commit/6411c23013f905783293ce1264381642d526d10a))
* **reporting:** sort projected issues by their unique IDs ([#2143](https://github.com/adcontextprotocol/adcp-client-python/issues/2143)) ([e7274a1](https://github.com/adcontextprotocol/adcp-client-python/commit/e7274a1c88ecc6594bb8e234e7d3b1faef4028b0))

## [10.4.10](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.9...v10.4.10) (2026-12-18)


### Bug Fixes

* **reporting-storage:** bound status snapshot transfer ([#2139](https://github.com/adcontextprotocol/adcp-client-python/issues/2139)) ([27ab420](https://github.com/adcontextprotocol/adcp-client-python/commit/27ab420ebafc8f5ef588994b20ef4fa29074e21b))
* **reporting-storage:** plan issue escalations off the event loop ([#2134](https://github.com/adcontextprotocol/adcp-client-python/issues/2134)) ([44a4b6c](https://github.com/adcontextprotocol/adcp-client-python/commit/44a4b6c676edf819d8e821fd1d095fb9e40ed0d7))
* **reporting-storage:** release status connections before projection ([#2132](https://github.com/adcontextprotocol/adcp-client-python/issues/2132)) ([37b222f](https://github.com/adcontextprotocol/adcp-client-python/commit/37b222fc3f2ff8a0b9d0484466f4b9c24e417246))
* **reporting:** render issue events off the worker event loop ([#2133](https://github.com/adcontextprotocol/adcp-client-python/issues/2133)) ([3e1e00a](https://github.com/adcontextprotocol/adcp-client-python/commit/3e1e00a8434d626b3903b0049c6816dbcc5a61cc))
* **reporting:** scope status reads to the requested buys ([#2135](https://github.com/adcontextprotocol/adcp-client-python/issues/2135)) ([0b7fa00](https://github.com/adcontextprotocol/adcp-client-python/commit/0b7fa002ee59bbbad133a12bfdeec790f7ba4cc7))

## [10.4.9](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.8...v10.4.9) (2026-12-18)


### Bug Fixes

* **reporting:** bound cold status walks ([#2129](https://github.com/adcontextprotocol/adcp-client-python/issues/2129)) ([5649e29](https://github.com/adcontextprotocol/adcp-client-python/commit/5649e2993dc46dcaac2505cfe1e8bf5cf2ad0df2))

## [10.4.8](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.7...v10.4.8) (2026-12-18)


### Bug Fixes

* **reporting:** close subday obligations before starting publication ([#2126](https://github.com/adcontextprotocol/adcp-client-python/issues/2126)) ([e4e6d8d](https://github.com/adcontextprotocol/adcp-client-python/commit/e4e6d8d9c688a8ad0e30ab5afaa468a9521cd374))
* **reporting:** keep status projection responsive ([#2125](https://github.com/adcontextprotocol/adcp-client-python/issues/2125)) ([87722c8](https://github.com/adcontextprotocol/adcp-client-python/commit/87722c8791f7200e0966d35927ff9a978cef3eac))

## [10.4.7](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.6...v10.4.7) (2026-12-17)


### Bug Fixes

* **reporting:** keep daily production responsive ([#2122](https://github.com/adcontextprotocol/adcp-client-python/issues/2122)) ([7bef559](https://github.com/adcontextprotocol/adcp-client-python/commit/7bef559b3220126eb3d163dfd18831b5423bb96c))

## [10.4.6](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.5...v10.4.6) (2026-12-16)


### Bug Fixes

* **reporting:** keep due daily turns ahead of latest sub-day catch-up
* **reporting-storage:** bound pool checkout for status capability probes ([#2118](https://github.com/adcontextprotocol/adcp-client-python/issues/2118)) ([a76b33a](https://github.com/adcontextprotocol/adcp-client-python/commit/a76b33a51f86760faecfe311f8d22df5a3189401))
* **reporting-storage:** decode status snapshots off the event loop ([#2114](https://github.com/adcontextprotocol/adcp-client-python/issues/2114)) ([a95b015](https://github.com/adcontextprotocol/adcp-client-python/commit/a95b01513d35ffd2dda6f9ee8c120308327f1a5d))
* **reporting-storage:** defer contended status baselines and projections ([#2111](https://github.com/adcontextprotocol/adcp-client-python/issues/2111)) ([2719cd4](https://github.com/adcontextprotocol/adcp-client-python/commit/2719cd4187ea2540fdf3113c42abb796c00eeb8d))
* **reporting-storage:** isolate status projection CPU ([#2110](https://github.com/adcontextprotocol/adcp-client-python/issues/2110)) ([e30ae9e](https://github.com/adcontextprotocol/adcp-client-python/commit/e30ae9e3a80c5df343fac7bf0522af0e4fdd23e6))
* **reporting:** prioritize due daily obligations ([#2116](https://github.com/adcontextprotocol/adcp-client-python/issues/2116)) ([9943ed4](https://github.com/adcontextprotocol/adcp-client-python/commit/9943ed42e7996da4982bfafcdc7393b7d80219f2))
* **reporting:** recover overdue sub-day obligation gaps ([#2113](https://github.com/adcontextprotocol/adcp-client-python/issues/2113)) ([d5d1594](https://github.com/adcontextprotocol/adcp-client-python/commit/d5d159406e5bb357920c2eb05c99db8a0b1cb25b))

## [10.4.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.4...v10.4.5) (2026-12-16)


### Bug Fixes

* **reporting-storage:** defer busy account sweeps across prepared commits ([#2105](https://github.com/adcontextprotocol/adcp-client-python/issues/2105)) ([d3bb931](https://github.com/adcontextprotocol/adcp-client-python/commit/d3bb9315b34649870083ad06dde4fc8aa41bbc66))
* **reporting:** target exact sub-day periods by generation ([#2108](https://github.com/adcontextprotocol/adcp-client-python/issues/2108)) ([be7d151](https://github.com/adcontextprotocol/adcp-client-python/commit/be7d1515c93bf54d7527e71beee0c14b1326f3fc))


### Performance Improvements

* **reporting:** time producer acquisition subphases ([#2107](https://github.com/adcontextprotocol/adcp-client-python/issues/2107)) ([c7cd6e8](https://github.com/adcontextprotocol/adcp-client-python/commit/c7cd6e8702e77ef6cad9608f2358bec499b6b0a1))

## [10.4.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.3...v10.4.4) (2026-12-15)


### Bug Fixes

* **reporting:** prioritize due daily publication before sub-day catch-up
* **reporting-storage:** batch status checkpoint updates under the account lock ([#2098](https://github.com/adcontextprotocol/adcp-client-python/issues/2098)) ([f1e387e](https://github.com/adcontextprotocol/adcp-client-python/commit/f1e387efb882feb87298da37cf91808e64d3c4bd))
* **reporting:** reuse snapshot lookups across status scopes ([#2103](https://github.com/adcontextprotocol/adcp-client-python/issues/2103)) ([1043d88](https://github.com/adcontextprotocol/adcp-client-python/commit/1043d8876df04501de979536a861bcd0a17aa4ea))

## [10.4.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.2...v10.4.3) (2026-12-14)


### Bug Fixes

* **reporting:** bound status projection render work ([#2096](https://github.com/adcontextprotocol/adcp-client-python/issues/2096)) ([7ea7e7a](https://github.com/adcontextprotocol/adcp-client-python/commit/7ea7e7af3f7d9969a9f258005e4627358affb3f9))
* **storage:** keep reporting status walks stable across ledger commits ([#2093](https://github.com/adcontextprotocol/adcp-client-python/issues/2093)) ([52b8685](https://github.com/adcontextprotocol/adcp-client-python/commit/52b868521304a71c868ad6aba05a134edb8349cf))
* **storage:** require SDK with cutover schedule helper ([#2089](https://github.com/adcontextprotocol/adcp-client-python/issues/2089)) ([92387cb](https://github.com/adcontextprotocol/adcp-client-python/commit/92387cbb3c67698c257d1a179899d8c6102f7ab1))

## [10.4.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.1...v10.4.2) (2026-12-14)


### Bug Fixes

* **reporting:** render large status periods without repeated configuration scans ([#2086](https://github.com/adcontextprotocol/adcp-client-python/issues/2086)) ([1f9ff0d](https://github.com/adcontextprotocol/adcp-client-python/commit/1f9ff0d13bef85225d7d82db4a271ea6758cd6a9))

## [10.4.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.4.0...v10.4.1) (2026-12-13)


### Bug Fixes

* **reporting:** stop superseded obligations at cutover on next ([#2082](https://github.com/adcontextprotocol/adcp-client-python/issues/2082)) ([09d7626](https://github.com/adcontextprotocol/adcp-client-python/commit/09d7626f47785d487a782039a577e8c109983a98))

## [10.4.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.3.3...v10.4.0) (2026-12-12)


### Features

* **reporting:** publish latest closed subday periods ([#2073](https://github.com/adcontextprotocol/adcp-client-python/issues/2073)) ([39e4a88](https://github.com/adcontextprotocol/adcp-client-python/commit/39e4a882c83249157e9bd5c2a2c53bb1b66593f7))


### Bug Fixes

* **reporting-storage:** scope ledger page candidates in SQL ([#2070](https://github.com/adcontextprotocol/adcp-client-python/issues/2070)) ([a57e519](https://github.com/adcontextprotocol/adcp-client-python/commit/a57e519babe81d223e3649eb3d731285db962435))
* **reporting:** publish zero-buy Official revisions ([#2072](https://github.com/adcontextprotocol/adcp-client-python/issues/2072)) ([e28ab96](https://github.com/adcontextprotocol/adcp-client-python/commit/e28ab9679021637038fb12ce9286d2fd79ab3b0f))
* **validation:** refresh AdCP 3.2 schemas to 3.2.12 ([#2068](https://github.com/adcontextprotocol/adcp-client-python/issues/2068)) ([ff3723a](https://github.com/adcontextprotocol/adcp-client-python/commit/ff3723a7848799e70e191b18bfe4ab186934f61b))


### Performance Improvements

* **reporting-storage:** persist status walks in one statement ([#2075](https://github.com/adcontextprotocol/adcp-client-python/issues/2075)) ([649e0c5](https://github.com/adcontextprotocol/adcp-client-python/commit/649e0c5b0679c51562795f55d897fcaa6bec4772))
* **reporting:** reuse status obligation projections ([#2074](https://github.com/adcontextprotocol/adcp-client-python/issues/2074)) ([47dd77c](https://github.com/adcontextprotocol/adcp-client-python/commit/47dd77cd9ec46bbd9daf1c24a26462118f30175e))

## [10.3.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.3.2...v10.3.3) (2026-12-10)


### Bug Fixes

* **reporting-storage:** bound provisional producer lock waits ([#2060](https://github.com/adcontextprotocol/adcp-client-python/issues/2060)) ([15276c6](https://github.com/adcontextprotocol/adcp-client-python/commit/15276c6b2fb301c91150c0b8da20bb4a55df0948))
* **reporting-storage:** project account status outside account lock ([#2063](https://github.com/adcontextprotocol/adcp-client-python/issues/2063)) ([3047be2](https://github.com/adcontextprotocol/adcp-client-python/commit/3047be2a55c3e3b81019e97d3e04233268c75268))
* **reporting-storage:** shorten consumer status lock hold ([#2065](https://github.com/adcontextprotocol/adcp-client-python/issues/2065)) ([2fb5f4e](https://github.com/adcontextprotocol/adcp-client-python/commit/2fb5f4e8321cf5b523b1447f1a134f064ac87ca5))
* **reporting:** prevent historical retries from starving current periods ([#2066](https://github.com/adcontextprotocol/adcp-client-python/issues/2066)) ([2935dea](https://github.com/adcontextprotocol/adcp-client-python/commit/2935deae44096aba389d729d2dcf76807243ed09))

## [10.3.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.3.1...v10.3.2) (2026-12-09)


### Bug Fixes

* **reporting-storage:** bound status notification catch-up ([#2046](https://github.com/adcontextprotocol/adcp-client-python/issues/2046)) ([24e4398](https://github.com/adcontextprotocol/adcp-client-python/commit/24e43985fc53fbb5f09b62475d4738f9da28bc03))
* **reporting:** acquire pending revisions after roster deadline ([#2053](https://github.com/adcontextprotocol/adcp-client-python/issues/2053)) ([321f68e](https://github.com/adcontextprotocol/adcp-client-python/commit/321f68e7442a38b0c8e41ccb3b47d4afb6387822))
* **reporting:** batch period membership resolution ([#2054](https://github.com/adcontextprotocol/adcp-client-python/issues/2054)) ([adf8a5c](https://github.com/adcontextprotocol/adcp-client-python/commit/adf8a5ce08c04f0c916ec917651ff839d0872101))
* **reporting:** commit a status unit that outlives its sweeper lease ([#2052](https://github.com/adcontextprotocol/adcp-client-python/issues/2052)) ([0fa72ce](https://github.com/adcontextprotocol/adcp-client-python/commit/0fa72ce7b6ac6126cd4ba83b609f77dc1b0951a0)), closes [#2051](https://github.com/adcontextprotocol/adcp-client-python/issues/2051)
* **reporting:** point-read exact revision metadata ([#2055](https://github.com/adcontextprotocol/adcp-client-python/issues/2055)) ([8984c02](https://github.com/adcontextprotocol/adcp-client-python/commit/8984c022864a32843cf5a1f4d2350c691848b2c5))
* **reporting:** preserve required history issue under status cap ([#2056](https://github.com/adcontextprotocol/adcp-client-python/issues/2056)) ([9653a9a](https://github.com/adcontextprotocol/adcp-client-python/commit/9653a9ac3f2c599fa5bf10567e47409bf463f188))
* **reporting:** skip existing table locks for status walk migration ([#2048](https://github.com/adcontextprotocol/adcp-client-python/issues/2048)) ([7aa6874](https://github.com/adcontextprotocol/adcp-client-python/commit/7aa68748a77ba75f003d9c37f969d98ff86ab11d))

## [10.3.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.3.0...v10.3.1) (2026-12-08)


### Bug Fixes

* **reporting-storage:** require SDK 10.3.0 for contract 5 ([#2043](https://github.com/adcontextprotocol/adcp-client-python/issues/2043)) ([bb70855](https://github.com/adcontextprotocol/adcp-client-python/commit/bb7085504864f2a8cfa9d16492c992c60e607a8b))
* **server:** echo served version on task results ([#2045](https://github.com/adcontextprotocol/adcp-client-python/issues/2045)) ([d355635](https://github.com/adcontextprotocol/adcp-client-python/commit/d355635d5e74ef8a28d22bfb803911ee332adc10))

## [10.3.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.2.1...v10.3.0) (2026-12-07)


### Features

* **adagents:** match authorized_agents URLs under the AdCP 3.3 rules ([#2035](https://github.com/adcontextprotocol/adcp-client-python/issues/2035)) ([ea1047b](https://github.com/adcontextprotocol/adcp-client-python/commit/ea1047b676f0bdf2566470dfd18151555264e1b7))


### Bug Fixes

* **decisioning:** name the failing fields in capabilities validation errors ([#2037](https://github.com/adcontextprotocol/adcp-client-python/issues/2037)) ([90d3fb6](https://github.com/adcontextprotocol/adcp-client-python/commit/90d3fb6cdd95fd702e814db27fe4b2e8a412fc27)), closes [#1896](https://github.com/adcontextprotocol/adcp-client-python/issues/1896)
* **negotiation:** support extend_hold in refine_proposals preflight and verification ([#2036](https://github.com/adcontextprotocol/adcp-client-python/issues/2036)) ([52625cb](https://github.com/adcontextprotocol/adcp-client-python/commit/52625cb51a598b77edc81ec61fc93557c5fdfd43)), closes [#1904](https://github.com/adcontextprotocol/adcp-client-python/issues/1904)
* **reporting:** correct contract 5 release guidance ([#2042](https://github.com/adcontextprotocol/adcp-client-python/issues/2042)) ([acb46d3](https://github.com/adcontextprotocol/adcp-client-python/commit/acb46d3452dd979bea36baacbb8b8368dba88f38))
* **reporting:** expose uncommitted periods in status ([#2031](https://github.com/adcontextprotocol/adcp-client-python/issues/2031)) ([2f2b9ab](https://github.com/adcontextprotocol/adcp-client-python/commit/2f2b9ab8fbd1b7d6e7cf0254245423c7c998df56))
* **reporting:** materialize paged status walks ([#2032](https://github.com/adcontextprotocol/adcp-client-python/issues/2032)) ([68940f6](https://github.com/adcontextprotocol/adcp-client-python/commit/68940f6f48010e2469491fa01bde5ff62fc55154))
* **reporting:** prevent account status work from starving publication ([#2039](https://github.com/adcontextprotocol/adcp-client-python/issues/2039)) ([8f628cc](https://github.com/adcontextprotocol/adcp-client-python/commit/8f628cc85f9bc44f5333a284894497df597c0c1a))
* **reporting:** suppress empty first snapshot status notifications ([#2040](https://github.com/adcontextprotocol/adcp-client-python/issues/2040)) ([b91f772](https://github.com/adcontextprotocol/adcp-client-python/commit/b91f77237ea2a7647356b2c83fa9eea3431820b6))

## [10.2.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.2.0...v10.2.1) (2026-12-06)


### Bug Fixes

* **client:** negotiate from the release a seller served when it omits supported_versions ([#2025](https://github.com/adcontextprotocol/adcp-client-python/issues/2025)) ([17bb846](https://github.com/adcontextprotocol/adcp-client-python/commit/17bb8469ba14ec13a3f74cf3e7395dc6b15c153d))
* **reporting-storage:** raise the adcp floor to 10.2.0 for storage contract 4 ([#2027](https://github.com/adcontextprotocol/adcp-client-python/issues/2027)) ([628a3d2](https://github.com/adcontextprotocol/adcp-client-python/commit/628a3d28165a1f3cfc809a35de490e8d06796ee6))
* **reporting:** correct sub-day grids and snapshot notifications ([#2029](https://github.com/adcontextprotocol/adcp-client-python/issues/2029)) ([5de3260](https://github.com/adcontextprotocol/adcp-client-python/commit/5de32606bcbe4f69cf0183b9a9c0d3fe638d165e))

## [10.2.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.1.1...v10.2.0) (2026-12-06)


### Features

* **reporting:** support sub-daily reliable reporting ([#2021](https://github.com/adcontextprotocol/adcp-client-python/issues/2021)) ([bd4e331](https://github.com/adcontextprotocol/adcp-client-python/commit/bd4e331218d43e0a8d608642747a063374aaed5b))

## [10.1.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.1.0...v10.1.1) (2026-12-06)


### Bug Fixes

* **reporting:** cap status issues at the schema limit ([#2020](https://github.com/adcontextprotocol/adcp-client-python/issues/2020)) ([de62e5e](https://github.com/adcontextprotocol/adcp-client-python/commit/de62e5e3900854b3cfa710c7dc72a02b600870fb))
* **reporting:** skip zero-buy source acquisition ([#2019](https://github.com/adcontextprotocol/adcp-client-python/issues/2019)) ([69aac10](https://github.com/adcontextprotocol/adcp-client-python/commit/69aac10dca97415b104bd5c01db0cce14969ecfe))

## [10.1.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0...v10.1.0) (2026-12-05)


### Features

* **server:** accept and advertise 3.3-rc.3 by default as a built-in alias of 3.3, deprecated and removed in 11.0; a seller that must refuse rc.3 passes an explicit supported_versions that omits it ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))
* **server:** run star pre-validation hooks for every tool except comply_test_controller ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))
* **server:** serve extra wire versions through version_aliases ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))
* **server:** wildcard and callable Host matching, and a loopback-only policy warning ([#2015](https://github.com/adcontextprotocol/adcp-client-python/issues/2015)) ([7e4cee5](https://github.com/adcontextprotocol/adcp-client-python/commit/7e4cee5c6ad93d54d471d50b0d1bcd2eb052d513))


### Bug Fixes

* **client:** negotiate a seller's 3.3-rc.3 as AdCP 3.3; responses from such a seller are checked against the 3.3.0 bounds, strict by default and warn under ADCP_ENV=production ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))
* **server:** never echo adcp_version into a response schema that forbids it ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))
* **server:** report the served versions, aliases included, in VERSION_UNSUPPORTED ([7e8d7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/7e8d7e48a351ccf0f69cd7ca680d3ec99fa3aaaa))

## [10.0.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.9...v10.0.0) (2026-12-04)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK pins AdCP 3.3.0 and speaks "3.3". It no longer advertises or accepts 3.3-rc.3: get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3 and 3.2-rc.7; an adcp_version pin of 3.3-rc.3 or 3.3.0-rc.3 raises ConfigurationError, and a peer that advertises only 3.3-rc.3 negotiates down to 3.2. Re-pin to 3.3 or omit the pin. The generated models enforce the 3.3.0 maxItems/maxLength bounds on new and experimental fields, so payloads over them fail validation. find_declaration_by_kind raises FormatOptionRefRequiredError when several declarations share the kind and no format_option_id is given. core.reporting_subscription.AccountId7 is removed; destination overrides use AccountId.

### chore

* **release:** leave the rc channel for SDK 10.0.0 GA on next ([#2003](https://github.com/adcontextprotocol/adcp-client-python/issues/2003)) ([db4d651](https://github.com/adcontextprotocol/adcp-client-python/commit/db4d6515a107594ea5684ed9d3c596bbd8d41934))


### Features

* **protocol:** adopt the signed AdCP 3.3.0 bundle ([#2002](https://github.com/adcontextprotocol/adcp-client-python/issues/2002)) ([a52e164](https://github.com/adcontextprotocol/adcp-client-python/commit/a52e164279aa0e97c5230186eb827f6920ce6e5d))


### Bug Fixes

* **webhooks:** dispatch async results by task_type and accept schema-valid create_media_buy results ([#2001](https://github.com/adcontextprotocol/adcp-client-python/issues/2001)) ([83eb28e](https://github.com/adcontextprotocol/adcp-client-python/commit/83eb28eedcb7182aca34686abab074c7c68afd2b))

## [10.0.0-rc.9](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.8...v10.0.0-rc.9) (2026-12-01)


### Bug Fixes

* **reporting:** deliver notifications while a scheduled worker pass runs ([#1999](https://github.com/adcontextprotocol/adcp-client-python/issues/1999)) ([0c8a775](https://github.com/adcontextprotocol/adcp-client-python/commit/0c8a7753d7e203754f17f3e434388794a3fdf755))

## [10.0.0-rc.8](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.7...v10.0.0-rc.8) (2026-12-01)


### Bug Fixes

* **reporting:** publish a snapshot only when its content changes ([#1997](https://github.com/adcontextprotocol/adcp-client-python/issues/1997)) ([f19dab4](https://github.com/adcontextprotocol/adcp-client-python/commit/f19dab4b6ad67d001000c4f6b2a9dd0fab35cc74))

## [10.0.0-rc.7](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.6...v10.0.0-rc.7) (2026-12-01)


### Bug Fixes

* **reporting:** serve a get_reporting_status page in a linear pass over its snapshot ([#1995](https://github.com/adcontextprotocol/adcp-client-python/issues/1995)) ([409c6f4](https://github.com/adcontextprotocol/adcp-client-python/commit/409c6f4ab8ddbd91ca979e370b9bfc65cd8acfc0))

## [10.0.0-rc.6](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.5...v10.0.0-rc.6) (2026-12-01)


### Bug Fixes

* **reporting:** boot beside running workers without deadlocks, and optionally set aside an unrecoverable generation ([#1993](https://github.com/adcontextprotocol/adcp-client-python/issues/1993)) ([120c985](https://github.com/adcontextprotocol/adcp-client-python/commit/120c985354d64c6c2d9a2c5a5724804ed46e70c6))
* **reporting:** hold a status read at a period close still in progress ([#1990](https://github.com/adcontextprotocol/adcp-client-python/issues/1990)) ([49788c3](https://github.com/adcontextprotocol/adcp-client-python/commit/49788c32dfaf4368e2a3b57b2340a6b86accbedf))
* **reporting:** raise REVISION_UNREADABLE for owed content that cannot be served ([#1991](https://github.com/adcontextprotocol/adcp-client-python/issues/1991)) ([0f28e04](https://github.com/adcontextprotocol/adcp-client-python/commit/0f28e041f843d9a2dbfbfa57a863687bdc5d40aa))

## [10.0.0-rc.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.4...v10.0.0-rc.5) (2026-11-30)


### Bug Fixes

* **reporting-storage:** read status and capability readiness without the account writer lock ([#1987](https://github.com/adcontextprotocol/adcp-client-python/issues/1987)) ([5cecaa6](https://github.com/adcontextprotocol/adcp-client-python/commit/5cecaa61b043430d84f1df73757a3806990d12dd))
* **reporting:** acknowledge a revision when it is read, not at the consumer-status deadline ([#1985](https://github.com/adcontextprotocol/adcp-client-python/issues/1985)) ([4eaba72](https://github.com/adcontextprotocol/adcp-client-python/commit/4eaba72f18c97acd6378008ad17281e54dbe6cd4))
* **reporting:** pick each obligation's current revision by its own finality ([#1988](https://github.com/adcontextprotocol/adcp-client-python/issues/1988)) ([264c646](https://github.com/adcontextprotocol/adcp-client-python/commit/264c6464919a04c824597c4005adb8c2b8b5a478))

## [10.0.0-rc.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.3...v10.0.0-rc.4) (2026-11-28)


### Features

* **reporting:** resolve live offerings per serving agent ([#1982](https://github.com/adcontextprotocol/adcp-client-python/issues/1982)) ([bdaa362](https://github.com/adcontextprotocol/adcp-client-python/commit/bdaa362b186ee9066d926bdf770e8ef3ae5a5c9d))

## [10.0.0-rc.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.2...v10.0.0-rc.3) (2026-11-27)


### Features

* **reporting:** Bind account offerings per configuration generation ([#1962](https://github.com/adcontextprotocol/adcp-client-python/issues/1962)) ([530572b](https://github.com/adcontextprotocol/adcp-client-python/commit/530572b309c087a5907dc338a32137f1d6cc4758))

## [10.0.0-rc.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-rc.1...v10.0.0-rc.2) (2026-11-27)


### Features

* **reporting:** port policy-bound official finality to 10.x ([#1960](https://github.com/adcontextprotocol/adcp-client-python/issues/1960)) ([e70d0c1](https://github.com/adcontextprotocol/adcp-client-python/commit/e70d0c1d94e89643233bffab20eaa8bde73d19bc))


### Bug Fixes

* **compat:** preserve installment collection identity on downgrade ([#1956](https://github.com/adcontextprotocol/adcp-client-python/issues/1956)) ([ddf83c5](https://github.com/adcontextprotocol/adcp-client-python/commit/ddf83c5ca1b01e379b6494e1f83424b6e002c6aa))
* **server:** pass HTTP request context to compliance controllers on next ([#1955](https://github.com/adcontextprotocol/adcp-client-python/issues/1955)) ([24b8c4d](https://github.com/adcontextprotocol/adcp-client-python/commit/24b8c4d22b7a194880d8016bc87da76a49a88e13))

## [10.0.0-rc.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.27...v10.0.0-rc.1) (2026-11-26)


### ⚠ BREAKING CHANGES

* **accounts:** NaturalKeyAccounts(loader, ...) without loader_by_id raises TypeError, and NaturalKeyAccounts.resolves_account_ids is removed. ADCPClient sends account_id references to 3.3 sellers once provisioned.
* **server:** MCP tools/list omits outputSchema unless advertise_output_schemas=True, and the default schema_mode is "lean".
* **types:** `IdentityMatchTmpxMacro`, `ProviderRegistrationTmpxMacro`, `trusted_match.identity_match_response.TmpxMacro` and `trusted_match.provider_registration.TmpxMacro` are removed. See MIGRATION_v9_to_v10.md for the 3.1.10 replacements.
* **adagents:** code that read `fetch_failed` or `domain_limit` from `CrossDomainVerification.unverified` reads `undetermined`. The result shape is new in the 10.0 betas.

### ci

* **release:** cut 10.0.0-rc.N release candidates from next ([#1976](https://github.com/adcontextprotocol/adcp-client-python/issues/1976)) ([6db5d24](https://github.com/adcontextprotocol/adcp-client-python/commit/6db5d24d20ec2d27bebb2f874f983e2835471803))


### Features

* **accounts:** reference accounts by account_id under AdCP 3.3 ([#1954](https://github.com/adcontextprotocol/adcp-client-python/issues/1954)) ([6bc872e](https://github.com/adcontextprotocol/adcp-client-python/commit/6bc872e18a37e894a9661e350c5df999d2678e22))
* **adagents:** report unchecked cross-domain claims in undetermined ([#1951](https://github.com/adcontextprotocol/adcp-client-python/issues/1951)) ([47ec1ea](https://github.com/adcontextprotocol/adcp-client-python/commit/47ec1eaee582d016c30d36fef474507ac72a6993))
* emit platform_id and seller_id together on event sources and audiences ([#1953](https://github.com/adcontextprotocol/adcp-client-python/issues/1953)) ([97a8731](https://github.com/adcontextprotocol/adcp-client-python/commit/97a8731e46ad72b71ccf60b604de37c3cad81f5d))
* **reporting:** refuse revisions outside an obligation's frozen coverage ([#1974](https://github.com/adcontextprotocol/adcp-client-python/issues/1974)) ([e5503cd](https://github.com/adcontextprotocol/adcp-client-python/commit/e5503cd12da3ed62307284a2bc4f92575a1c6240)), closes [#1973](https://github.com/adcontextprotocol/adcp-client-python/issues/1973)
* **reporting:** serve 1.2 report definitions only to AdCP 3.3 callers ([#1959](https://github.com/adcontextprotocol/adcp-client-python/issues/1959)) ([9034062](https://github.com/adcontextprotocol/adcp-client-python/commit/9034062f32a775e20c766af293069a93973f98ce))
* **server:** keep MCP tools/list under the 128 KiB discovery target by default ([#1958](https://github.com/adcontextprotocol/adcp-client-python/issues/1958)) ([16efbf5](https://github.com/adcontextprotocol/adcp-client-python/commit/16efbf5fd6bea278f2ff6c792271f32b48943f5a))
* **types:** remove the deprecated 3.1.8 TmpxMacro compatibility classes ([#1952](https://github.com/adcontextprotocol/adcp-client-python/issues/1952)) ([c4d398d](https://github.com/adcontextprotocol/adcp-client-python/commit/c4d398dedef7fec735dbb7f4db5bf0eaff640150))


### Bug Fixes

* **validation:** keep nested properties named like annotation keywords in MCP schemas ([#1950](https://github.com/adcontextprotocol/adcp-client-python/issues/1950)) ([a381e47](https://github.com/adcontextprotocol/adcp-client-python/commit/a381e47e3ef78469f1a017bd34a7f048a3e98778))

## [10.0.0-beta.27](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.26...v10.0.0-beta.27) (2026-11-25)


### Bug Fixes

* page get_reporting_status by max_results and size; validate a server's own large responses ([#1967](https://github.com/adcontextprotocol/adcp-client-python/issues/1967)) ([7f89012](https://github.com/adcontextprotocol/adcp-client-python/commit/7f890124458089504909340d4e9ee582cce50c92))
* **version:** retire the 3.3-rc.0 -&gt; 3.3-rc.3 bridge alias ([#1971](https://github.com/adcontextprotocol/adcp-client-python/issues/1971)) ([fcf3525](https://github.com/adcontextprotocol/adcp-client-python/commit/fcf3525e3ad7930255a4b9431f4479fdb9576d98))

## [10.0.0-beta.26](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.25...v10.0.0-beta.26) (2026-11-25)


### Features

* **version:** accept 3.3-rc.0 as an explicit alias for 3.3-rc.3 ([#1964](https://github.com/adcontextprotocol/adcp-client-python/issues/1964)) ([64dfa3c](https://github.com/adcontextprotocol/adcp-client-python/commit/64dfa3c97526273519e8e6031e185596c15edc75))

## [10.0.0-beta.25](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.24...v10.0.0-beta.25) (2026-11-24)


### Features

* **reporting:** publish allow_partial periods over the covered denominator ([#1963](https://github.com/adcontextprotocol/adcp-client-python/issues/1963)) ([ab27a72](https://github.com/adcontextprotocol/adcp-client-python/commit/ab27a72e6c9315362d4c34af6206fbabbe5e50c7)), closes [#1961](https://github.com/adcontextprotocol/adcp-client-python/issues/1961)


### Bug Fixes

* **release:** let a storage contract bump pass the companion gate ([#1948](https://github.com/adcontextprotocol/adcp-client-python/issues/1948)) ([58116d6](https://github.com/adcontextprotocol/adcp-client-python/commit/58116d6e5fcf2f6687e40c02a8bf8981d7bc98a1)), closes [#1947](https://github.com/adcontextprotocol/adcp-client-python/issues/1947)

## [10.0.0-beta.24](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.23...v10.0.0-beta.24) (2026-11-24)


### Features

* **reporting:** support reporting scope all_media_buys for sellers ([#1945](https://github.com/adcontextprotocol/adcp-client-python/issues/1945)) ([f386ba7](https://github.com/adcontextprotocol/adcp-client-python/commit/f386ba7fdf35ad7d321e4957059a66ed1f20caf8))

## [10.0.0-beta.23](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.22...v10.0.0-beta.23) (2026-11-22)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-rc.0. get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3-rc.3 and 3.2-rc.7; an adcp_version pin of 3.3-rc.0 or 3.3.0-rc.0 raises ConfigurationError, and a peer that advertises only 3.3-rc.0 for the 3.3 line negotiates down to 3.2. Re-pin to 3.3-rc.3 or omit the pin. metric_id is removed from PerformanceStandard, CanonicalPerformanceStandard and RequiredPerformanceStandard, and the generated postal classes in adcp.types.domains.core.postal_area and postal_country_system are renumbered (PostalArea11-121 to PostalArea401-4021, System1/2/3/9 to System41/42/43/49, System11/12/13/19 to System51/52/53/59).

### Features

* **protocol:** adopt the signed AdCP 3.3.0-rc.3 bundle ([#1941](https://github.com/adcontextprotocol/adcp-client-python/issues/1941)) ([aa0d8bb](https://github.com/adcontextprotocol/adcp-client-python/commit/aa0d8bb4896bde20c81f6affc5e341873b81ebcb))

## [10.0.0-beta.22](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.21...v10.0.0-beta.22) (2026-11-22)


### Features

* **reporting:** freeze flat package coverage at period close ([beebb36](https://github.com/adcontextprotocol/adcp-client-python/commit/beebb368457856a2de2c6e9a0244b1863626e4fe))


### Bug Fixes

* **codegen:** find postal union arms by shape and pin their names ([#1939](https://github.com/adcontextprotocol/adcp-client-python/issues/1939)) ([1ce27d9](https://github.com/adcontextprotocol/adcp-client-python/commit/1ce27d929b5d14da5dc8438c7fedb75f54940390)), closes [#1935](https://github.com/adcontextprotocol/adcp-client-python/issues/1935)
* **reporting:** preserve period timezone in status schedules ([fa324dc](https://github.com/adcontextprotocol/adcp-client-python/commit/fa324dc0258209bd92fa9bb503ccb9d76716a7ab))
* **reporting:** preserve period timezone in status schedules ([adb6abe](https://github.com/adcontextprotocol/adcp-client-python/commit/adb6abecfcd53981c84e21f909fa54856dfff261))

## [10.0.0-beta.21](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.20...v10.0.0-beta.21) (2026-11-20)


### Bug Fixes

* **reporting:** align source timezone days to local midnight ([b72a016](https://github.com/adcontextprotocol/adcp-client-python/commit/b72a016e5dc5d0f9dcad29ca426bce3079120778))
* **reporting:** align source timezone days to local midnight ([353bf3d](https://github.com/adcontextprotocol/adcp-client-python/commit/353bf3de71bac280df3cdd94e265d425871c80fb))

## [10.0.0-beta.20](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.19...v10.0.0-beta.20) (2026-11-17)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.6. get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3-rc.0 and 3.2-rc.7; an adcp_version pin of 3.3-beta.6 or 3.3.0-beta.6 raises ConfigurationError, and a peer that advertises only 3.3-beta.6 for the 3.3 line negotiates down to 3.2. Re-pin to 3.3-rc.0 or omit the pin. The experimental values input_required, click_through and underdelivery are renamed with no alias, and fetch_publisher_signing_pins now returns the union of every matching entry's pins, or None when any matching entry is unpinned.

### Features

* **protocol:** adopt the signed AdCP 3.3.0-rc.0 bundle ([#1919](https://github.com/adcontextprotocol/adcp-client-python/issues/1919)) ([2f46153](https://github.com/adcontextprotocol/adcp-client-python/commit/2f4615392a65730a6ee832674cd4e6860b02b387))

## [10.0.0-beta.19](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.18...v10.0.0-beta.19) (2026-11-16)


### Bug Fixes

* **reporting:** unblock status webhook bootstrap ([ce0e21a](https://github.com/adcontextprotocol/adcp-client-python/commit/ce0e21ab678f03a6e12e86b344c7702ee9448ae7))
* **reporting:** unblock status webhook bootstrap ([9d73b47](https://github.com/adcontextprotocol/adcp-client-python/commit/9d73b47387e33a1e970cd6eeec0b9779455a4244))
* **signing:** use public httpcore2 socket option type ([b3cfd65](https://github.com/adcontextprotocol/adcp-client-python/commit/b3cfd6561564f7acb928273764685da3e8de5d96))
* **signing:** use public httpcore2 socket option type ([2d44e5e](https://github.com/adcontextprotocol/adcp-client-python/commit/2d44e5e0ba9f4984c402483b5e13c131584471e9))

## [10.0.0-beta.18](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.17...v10.0.0-beta.18) (2026-11-15)


### Features

* **reporting:** resolve dynamic status account surfaces ([37a610a](https://github.com/adcontextprotocol/adcp-client-python/commit/37a610ad092eed89c432728cb0a81ba9ec8bd775))


### Bug Fixes

* **reporting:** bind generated handlers to status support ([628dc29](https://github.com/adcontextprotocol/adcp-client-python/commit/628dc29566e46e3891d0938355f2400fe6ecb1f5))
* **reporting:** freeze status snapshots and sanitize resolver logs ([c23d376](https://github.com/adcontextprotocol/adcp-client-python/commit/c23d3761b256011eb90897a56e8f74ee42e6b6d2))
* **reporting:** preserve static lifecycle and opt-in pinning ([499429c](https://github.com/adcontextprotocol/adcp-client-python/commit/499429ca002d6edba0490d6f1113e68c7ee2ee54))
* **reporting:** refresh status lifecycle account iteration ([427fb5d](https://github.com/adcontextprotocol/adcp-client-python/commit/427fb5defc1eda4e9babd761f5d0b491884c3e33))
* **reporting:** resolve dynamic status account readiness ([39a5a0a](https://github.com/adcontextprotocol/adcp-client-python/commit/39a5a0a7895f35bc8d85cf0b6272b4252bd767f6))

## [10.0.0-beta.17](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.16...v10.0.0-beta.17) (2026-11-13)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.5. get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3-beta.6 and 3.2-rc.7; an adcp_version pin of 3.3-beta.5 or 3.3.0-beta.5 raises ConfigurationError, and a peer that advertises only 3.3-beta.5 for the 3.3 line negotiates down to 3.2. Re-pin to 3.3-beta.6 or omit the pin. Generated types withdrawn by adcp#8501 are gone (PriceAdjustments, PriceAdjustmentsMismatchDetails, PackageForecastInput, AudienceEvidenceTarget and the fields above), most generated models now keep unknown keys instead of refusing them, and a 1.1 or 1.2 report definition that breaks its schema conditionals now fails manifest inspection with INVALID_CONTRACT.

### Features

* **protocol:** adopt the signed AdCP 3.3.0-beta.6 bundle ([#1901](https://github.com/adcontextprotocol/adcp-client-python/issues/1901)) ([ce9b30c](https://github.com/adcontextprotocol/adcp-client-python/commit/ce9b30c8f471925219043e76a9553d9d9ce05625))

## [10.0.0-beta.16](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.15...v10.0.0-beta.16) (2026-11-13)


### ⚠ BREAKING CHANGES

* **webhooks:** Webhook challenge helpers now require seller_agent_url and event_types, and proof challenges require an RFC 9421 WebhookSender; pass legacy delivery authentication alongside that sender.

### Bug Fixes

* **codegen:** reuse SignalListing.Range in SignalListing subclasses by shape, and fail loudly on a miss ([#1891](https://github.com/adcontextprotocol/adcp-client-python/issues/1891)) ([c8434e2](https://github.com/adcontextprotocol/adcp-client-python/commit/c8434e2761d8d9684f2fcfcb39b739d29926eb47))
* **webhooks:** comply with challenge schema ([98d6b09](https://github.com/adcontextprotocol/adcp-client-python/commit/98d6b098fa33e40852acb7bc03afbd1088d07fb7))

## [10.0.0-beta.15](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.14...v10.0.0-beta.15) (2026-11-09)


### Features

* **client:** refuse start_requires_all_creatives_approved: true to a seller known not to declare it ([#1878](https://github.com/adcontextprotocol/adcp-client-python/issues/1878)) ([8a163c9](https://github.com/adcontextprotocol/adcp-client-python/commit/8a163c9bc772aaee4a728bb6e90d728726a81ef7)), closes [#1876](https://github.com/adcontextprotocol/adcp-client-python/issues/1876)
* **reporting-storage:** record issue-lifecycle transitions in a transactional outbox ([#1874](https://github.com/adcontextprotocol/adcp-client-python/issues/1874)) ([502a66f](https://github.com/adcontextprotocol/adcp-client-python/commit/502a66f103b17786606a817c1bea304ecf6f1e29))
* **reporting:** notify the adopter when a reporting issue opens, escalates or resolves ([#1875](https://github.com/adcontextprotocol/adcp-client-python/issues/1875)) ([74bbe6f](https://github.com/adcontextprotocol/adcp-client-python/commit/74bbe6facd8c4108e803babc23e979e7b2b5c3a9))


### Bug Fixes

* **server:** read the A2A profile's input member, and refuse parameters when the profile is activated ([#1888](https://github.com/adcontextprotocol/adcp-client-python/issues/1888)) ([b78f5a3](https://github.com/adcontextprotocol/adcp-client-python/commit/b78f5a30e0d015cf30bfbd6c78268afaec6cd315))

## [10.0.0-beta.14](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.13...v10.0.0-beta.14) (2026-11-08)


### ⚠ BREAKING CHANGES

* **server:** control_media_buy refuses packages[].start_requires_all_creatives_approved: true with UNSUPPORTED_FEATURE before the handler runs when the seller's capabilities do not declare media_buy.features.creative_start_policy: true. A seller that honors the gate declares the feature.

### Features

* **server:** refuse an undeclared creative start policy on control_media_buy ([#1872](https://github.com/adcontextprotocol/adcp-client-python/issues/1872)) ([7baf947](https://github.com/adcontextprotocol/adcp-client-python/commit/7baf947ee3f7a02ff7601c9f91c6589b052870ab)), closes [#1869](https://github.com/adcontextprotocol/adcp-client-python/issues/1869)
* **webhooks:** sign deliveries under web-bot-auth when a registration asks ([#1860](https://github.com/adcontextprotocol/adcp-client-python/issues/1860)) ([6ec940d](https://github.com/adcontextprotocol/adcp-client-python/commit/6ec940d08cae91c979d1180e2146c682ff488b76)), closes [#1859](https://github.com/adcontextprotocol/adcp-client-python/issues/1859)

## [10.0.0-beta.13](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.12...v10.0.0-beta.13) (2026-11-08)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.4. get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3-beta.5 and 3.2-rc.7; an adcp_version pin of 3.3-beta.4 or 3.3.0-beta.4 raises ConfigurationError, and a peer that advertises only 3.3-beta.4 for the 3.3 line negotiates down to 3.2. Re-pin to 3.3-beta.5 or omit the pin.

### Features

* **protocol:** adopt the signed AdCP 3.3.0-beta.5 bundle ([#1866](https://github.com/adcontextprotocol/adcp-client-python/issues/1866)) ([f45385d](https://github.com/adcontextprotocol/adcp-client-python/commit/f45385d841dc92a5aa2736d88e812379bf15221b))
* **reporting-storage:** make the contract-2 ledger upgrade rolling-deploy safe with expand and contract ([#1868](https://github.com/adcontextprotocol/adcp-client-python/issues/1868)) ([32fee89](https://github.com/adcontextprotocol/adcp-client-python/commit/32fee8983a3abfa221e6ad4c884d9355414ff6aa))


### Bug Fixes

* **reporting-storage:** refuse a ledger upgraded to storage contract 2 with the real remedy ([#1857](https://github.com/adcontextprotocol/adcp-client-python/issues/1857)) ([5eebb53](https://github.com/adcontextprotocol/adcp-client-python/commit/5eebb5386fd09ac23e9727587cc9413ef24fa0af))

## [10.0.0-beta.12](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.11...v10.0.0-beta.12) (2026-11-05)


### ⚠ BREAKING CHANGES

* **reporting:** a managed-delivery offering (one with method) whose reporting_profile.primary_keys omit account_id is refused with SUBSCRIPTIONS_REQUIRE_ACCOUNT_ID_KEY instead of logged. After a reduction that drops get_reporting_status, get_reporting_status answers SCOPE_INSUFFICIENT instead of ACCOUNT_NOT_FOUND. A TestControllerStore that implements reporting_subscription_probe must implement reset_state, and probe results reach the wire under simulated. The reference controller's set_account_timezone result replaces cutovers with timezone_cutovers.

### Features

* **reporting:** adopt AdCP 3.3.0-beta.4 coverage, grant and controller rules and the signed bundle ([#1851](https://github.com/adcontextprotocol/adcp-client-python/issues/1851)) ([a2fdc2b](https://github.com/adcontextprotocol/adcp-client-python/commit/a2fdc2b2c30edffec73567a09bc6a3a1dae86a75))


### Bug Fixes

* **reporting-storage:** check for reporting tables in the current schema only ([#1843](https://github.com/adcontextprotocol/adcp-client-python/issues/1843)) ([65d0c54](https://github.com/adcontextprotocol/adcp-client-python/commit/65d0c54e140aedfe6449d59f9a59a414b63268ac)), closes [#1838](https://github.com/adcontextprotocol/adcp-client-python/issues/1838)

## [10.0.0-beta.11](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.10...v10.0.0-beta.11) (2026-11-03)


### Bug Fixes

* **reporting:** isolate handler registrations for each installation ([#1849](https://github.com/adcontextprotocol/adcp-client-python/issues/1849)) ([5450616](https://github.com/adcontextprotocol/adcp-client-python/commit/5450616ad28f44a61984edc9c319788d4f00d0b8))

## [10.0.0-beta.10](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.9...v10.0.0-beta.10) (2026-11-03)


### Bug Fixes

* **accounts:** never serve framework-internal account metadata or auth_info ([#1826](https://github.com/adcontextprotocol/adcp-client-python/issues/1826)) ([2e79ea9](https://github.com/adcontextprotocol/adcp-client-python/commit/2e79ea9b633576965ba4bf7e9dd85ae1e015040b))
* **server:** preserve valid creatives in lenient legacy batches on next ([a541585](https://github.com/adcontextprotocol/adcp-client-python/commit/a541585495efb37752be6ce51978e37f14a8be55))

## [10.0.0-beta.9](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.8...v10.0.0-beta.9) (2026-11-03)


### Bug Fixes

* **accounts:** never serve destination_billing_entity on account reads ([#1823](https://github.com/adcontextprotocol/adcp-client-python/issues/1823)) ([50dc31e](https://github.com/adcontextprotocol/adcp-client-python/commit/50dc31e5d523ad0bd14198deba77d547628ae79f))
* **reporting:** bound each seller read in reconcile; scrub account_requests[] ([#1820](https://github.com/adcontextprotocol/adcp-client-python/issues/1820)) ([f203f26](https://github.com/adcontextprotocol/adcp-client-python/commit/f203f2609bc2d33b16d15f24e03c161cc7240ab5))

## [10.0.0-beta.8](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.7...v10.0.0-beta.8) (2026-11-02)


### Bug Fixes

* **identity:** one delegation-chain rule for demand-side grants ([#1817](https://github.com/adcontextprotocol/adcp-client-python/issues/1817)) ([d7ef70b](https://github.com/adcontextprotocol/adcp-client-python/commit/d7ef70b21f7c0ce61e5d70abc02211f29a10f3ac))

## [10.0.0-beta.7](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.6...v10.0.0-beta.7) (2026-11-02)


### Bug Fixes

* **reporting-storage:** upgrade 0.1.0b4/0.2.0b0 ledgers in place and pin the adcp storage contract ([#1763](https://github.com/adcontextprotocol/adcp-client-python/issues/1763)) ([#1787](https://github.com/adcontextprotocol/adcp-client-python/issues/1787)) ([9cce1ff](https://github.com/adcontextprotocol/adcp-client-python/commit/9cce1ff29cc69261824bfb5c422fe7de7ba9a39d))

## [10.0.0-beta.6](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.5...v10.0.0-beta.6) (2026-11-02)


### ⚠ BREAKING CHANGES

* **accounts:** a list_account_changes handler returning an adcp or seller_operator record without changed_paths now fails the call, and idempotency_key is stripped from every record not attributed to the caller via adcp.account_change_feed.attribute_account_change.
* ReconcileReport.accounts is a tuple of ReconcileAccount instead of account-id strings, and to_dict serves objects under accounts. Read report.account_ids for the ids.
* **media-buy:** WebhookSender.send_media_buy_delivery, send_prepared for a prepared media_buy_delivery, and the artifact helpers given registration= raise WebhookSigningProfileUnavailableError instead of sending when a registration without authentication would go out through a bearer or HMAC sender or names web-bot-auth. Use WebhookSender.from_jwk or from_pem for these registrations. WebhookReceiver no longer passes aggregated_totals through on media_buy_delivery results.
* **codegen:** the _1 alias members of generated enums (System.zip_1, Field17.ad_request_url_1, ...) are removed. Use the real member (System.zip); System("zip") and member.value are unchanged.
* a server asked for a task its caller's release does not define now fails with UNSUPPORTED_FEATURE instead of VERSION_UNSUPPORTED. validate_platform fails when a platform declares list_proposals or media_buy.collection_catalog without the method. Agent-level notification registrations of proposal.created, proposal.offered, collection_card.*, collection_catalog.bulk_change or creative.staged_update_changed require all_authorized_accounts true.
* **adagents:** resolve_properties_for_agent(mode="permissive") raises ValueError unless publisher_domain= (or allow_any_domain=True) is passed, and with publisher_domain its bare-entry fallback returns only domain properties under that domain. See MIGRATION_v9_to_v10.md.

### Features

* **accounts:** add accounts.change and use for account requests ([6207e4c](https://github.com/adcontextprotocol/adcp-client-python/commit/6207e4c75240fc634d7f910d729b4637d12fbf74))
* **accounts:** add accounts.change and use for account requests ([40504d9](https://github.com/adcontextprotocol/adcp-client-python/commit/40504d9deef521bad05af2f89d6e709ae5c2efc7))
* **accounts:** enforce change feed changed_paths and per-reader idempotency_key ([#1647](https://github.com/adcontextprotocol/adcp-client-python/issues/1647)) ([#1805](https://github.com/adcontextprotocol/adcp-client-python/issues/1805)) ([d9ba90c](https://github.com/adcontextprotocol/adcp-client-python/commit/d9ba90cb430ca8bc18f87d7a768dc71fdb5801b6))
* **accounts:** read a pending account change back with change_status ([539d829](https://github.com/adcontextprotocol/adcp-client-python/commit/539d829b2d01c10216b4e7fddd5262aa39f4a938))
* **adagents:** attribute properties to a publisher domain, gate permissive resolution, verify cross-domain claims ([#1711](https://github.com/adcontextprotocol/adcp-client-python/issues/1711)) ([f775e13](https://github.com/adcontextprotocol/adcp-client-python/commit/f775e1344c94def42c5d018ecc9f45185a7cf2be))
* **canonical-formats:** rewrite 3.3 playback pixel trackers to custom for 3.2 peers ([#1643](https://github.com/adcontextprotocol/adcp-client-python/issues/1643)) ([#1800](https://github.com/adcontextprotocol/adcp-client-python/issues/1800)) ([41c3988](https://github.com/adcontextprotocol/adcp-client-python/commit/41c39887dbbfbd255a1e099b13feb97df635505e))
* **capabilities:** self-report adcp.implementation.sdks ([#1646](https://github.com/adcontextprotocol/adcp-client-python/issues/1646)) ([#1812](https://github.com/adcontextprotocol/adcp-client-python/issues/1812)) ([f01d750](https://github.com/adcontextprotocol/adcp-client-python/commit/f01d750cb1a1832144d524c51a2be3efcf5e0b6f))
* **decisioning:** let a raised AdcpError reject a request with every error ([#1780](https://github.com/adcontextprotocol/adcp-client-python/issues/1780)) ([#1804](https://github.com/adcontextprotocol/adcp-client-python/issues/1804)) ([0439d67](https://github.com/adcontextprotocol/adcp-client-python/commit/0439d676584391cb310fe84463bdfca51e8575e9))
* **errors:** AdCP 3.3 mutation_outcome and unsupported-targeting-dimension details ([#1642](https://github.com/adcontextprotocol/adcp-client-python/issues/1642)) ([#1811](https://github.com/adcontextprotocol/adcp-client-python/issues/1811)) ([40a82f5](https://github.com/adcontextprotocol/adcp-client-python/commit/40a82f5b6cf73fb49a971b82e67fe0f5007f2cc2))
* **media-buy:** enforce AdCP 3.3 provisional-buy, revision-origin and webhook-signing rules ([#1807](https://github.com/adcontextprotocol/adcp-client-python/issues/1807)) ([c6aa913](https://github.com/adcontextprotocol/adcp-client-python/commit/c6aa91332979a3f798eecafcadf480817ad9d520)), closes [#1644](https://github.com/adcontextprotocol/adcp-client-python/issues/1644)
* per-account reconcile report and fleet reconcile for reporting subscriptions ([#1802](https://github.com/adcontextprotocol/adcp-client-python/issues/1802)) ([33a8bb0](https://github.com/adcontextprotocol/adcp-client-python/commit/33a8bb0e645eb9734e17b5e8d65f2ef2bd011c9f))
* **reporting:** add buyer reconcile and explain on client.reporting ([c830344](https://github.com/adcontextprotocol/adcp-client-python/commit/c830344ed5297551f9bf9ef0beeea756027f12ab))
* **reporting:** add buyer reconcile and explain on client.reporting ([dbf329f](https://github.com/adcontextprotocol/adcp-client-python/commit/dbf329f11a5d603ca795d075bfed3ce23bf9312e))
* **reporting:** add the buyer receipts policy to reconcile ([9072f35](https://github.com/adcontextprotocol/adcp-client-python/commit/9072f3511113695e26315d55da2d57bc7171cef1))
* **reporting:** add the buyer receipts policy to reconcile ([42b919e](https://github.com/adcontextprotocol/adcp-client-python/commit/42b919e4fab1983d1dfb8c8363b083948105fddd))
* **reporting:** add the reporting test kit, reference seller and pytest fixture ([0dac622](https://github.com/adcontextprotocol/adcp-client-python/commit/0dac622ff94ae020154af66ab03886c99cf3a8e9))
* **reporting:** add the reporting test kit, reference seller and pytest fixture ([1842153](https://github.com/adcontextprotocol/adcp-client-python/commit/184215360b7b1c1321289c79b4da22555cb9866d))
* **reporting:** derive buyer reporting events with poll, events and handle_webhook ([49ea7de](https://github.com/adcontextprotocol/adcp-client-python/commit/49ea7deab231f23533548b77ce8e8f4642fc07fe))
* **reporting:** derive buyer reporting events with poll, events and handle_webhook ([f0e8c9d](https://github.com/adcontextprotocol/adcp-client-python/commit/f0e8c9d1e072e7ca440c221717913daffabd9fc4))
* **reporting:** explain coverage with a shared CoverageTrace ([a025dbd](https://github.com/adcontextprotocol/adcp-client-python/commit/a025dbd77bf9d560ffc9997a14a10ef945bdead8))
* **reporting:** explain coverage with a shared CoverageTrace ([6657c75](https://github.com/adcontextprotocol/adcp-client-python/commit/6657c75a18c86420192b3ec0cc4aa97e7c697293))
* **reporting:** serve the reference seller standalone and pass the TypeScript storyboard ([76812b8](https://github.com/adcontextprotocol/adcp-client-python/commit/76812b8bdb836b8d061410bd9fe124fb82959865))
* **reporting:** serve the reference seller standalone and pass the TypeScript storyboard ([fa7fccf](https://github.com/adcontextprotocol/adcp-client-python/commit/fa7fccfb0020958f64f1cce18c897298fe44c068))
* schedule status checks from expected_confirmation_at ([#1809](https://github.com/adcontextprotocol/adcp-client-python/issues/1809)) ([45a3f89](https://github.com/adcontextprotocol/adcp-client-python/commit/45a3f899436179b56a68e5615ebe933a2b3baab0))
* serve request_account and account requests from the AccountStore ([#1808](https://github.com/adcontextprotocol/adcp-client-python/issues/1808)) ([e556c3b](https://github.com/adcontextprotocol/adcp-client-python/commit/e556c3b1ed07e1669996e79a6b481ccf3c05ef28))
* **types:** name macro declaration variants by their asset arm ([#1801](https://github.com/adcontextprotocol/adcp-client-python/issues/1801)) ([64bc9b7](https://github.com/adcontextprotocol/adcp-client-python/commit/64bc9b773d77aba5c31e0b911d45f58306518132)), closes [#1783](https://github.com/adcontextprotocol/adcp-client-python/issues/1783)
* wire the list_proposals and list_collections tasks ([#1803](https://github.com/adcontextprotocol/adcp-client-python/issues/1803)) ([0dc1b21](https://github.com/adcontextprotocol/adcp-client-python/commit/0dc1b21e23ee8136643cf37ffd0c2aafc9254b48))


### Bug Fixes

* **accounts:** keep the account status when use re-points a key ([80ce9f0](https://github.com/adcontextprotocol/adcp-client-python/commit/80ce9f02c4dbc9eeee3057af6233299787395dd8))
* **codegen:** name each generated enum value once ([#1799](https://github.com/adcontextprotocol/adcp-client-python/issues/1799)) ([0357253](https://github.com/adcontextprotocol/adcp-client-python/commit/03572535a5651f5ffda217bd289ec303492f6eb5))
* reporting re-grant chain, adjustment offers and rejected receipts match TS ([#1806](https://github.com/adcontextprotocol/adcp-client-python/issues/1806)) ([7d36906](https://github.com/adcontextprotocol/adcp-client-python/commit/7d369066bdf76a62b2706b11ba65bc02df47af4e))
* **reporting:** compare set-valued subscription arrays without order on readback ([99abea8](https://github.com/adcontextprotocol/adcp-client-python/commit/99abea8c95851e69c5a57a7ae9e2ba8186fd4303))
* **reporting:** compare set-valued subscription arrays without order on readback ([0697a2d](https://github.com/adcontextprotocol/adcp-client-python/commit/0697a2d6148b25e69046d6eb45328e1ac8fd3f4a))
* **reporting:** consume the events doorbell before each poll ([25a6e7b](https://github.com/adcontextprotocol/adcp-client-python/commit/25a6e7b0e201b8273831c3dc31944545bf35c389))
* **reporting:** explain periods before an open revocation as owed:withheld ([9eb96a0](https://github.com/adcontextprotocol/adcp-client-python/commit/9eb96a012f48454c3c825e83919bcf5047dd1fde))
* **reporting:** fold whether the period has ended into the trace digest ([f1c23ca](https://github.com/adcontextprotocol/adcp-client-python/commit/f1c23ca5e9237c34a12917c4296aed9ac6eb1c23))
* **reporting:** give each account rejoin a new account.covered event id ([db016f8](https://github.com/adcontextprotocol/adcp-client-python/commit/db016f898fbd49d9e33b2e8b3fc67335c6c726ad))
* **reporting:** isolate a failing receipt commit and state its at-least-once contract ([80cfb79](https://github.com/adcontextprotocol/adcp-client-python/commit/80cfb798439c0df3a6b13d53116bef2f9ae77882))
* **reporting:** keep subscriptions and losses across a partial events poll ([4c64141](https://github.com/adcontextprotocol/adcp-client-python/commit/4c641410944bfd1d02fe82bc0e40ab5d82c06894))
* **reporting:** keep the events loop running after an ack conflict ([cf71c7d](https://github.com/adcontextprotocol/adcp-client-python/commit/cf71c7dfad87e367ec36db0f83f7710ef1286389))
* **reporting:** key status checkpoints by resolved offering ([d490481](https://github.com/adcontextprotocol/adcp-client-python/commit/d49048161de72fe3499da1938ca406a304e278e1))
* **reporting:** key status checkpoints by resolved offering ([9494c95](https://github.com/adcontextprotocol/adcp-client-python/commit/9494c95b56bf93b21a28fbf2b95b97b0d1b4d728))
* **reporting:** list each flight period once in the not-owed audit ([9defc4c](https://github.com/adcontextprotocol/adcp-client-python/commit/9defc4c13f4a32d670d11174c5e2a92cdbf40634))
* **reporting:** make the managed seller pass the SDK's own capability validation ([922fb87](https://github.com/adcontextprotocol/adcp-client-python/commit/922fb8777f8f158f285fa5bd2703b581f25eddec))
* **reporting:** make the managed seller pass the SDK's own capability validation ([c6a2575](https://github.com/adcontextprotocol/adcp-client-python/commit/c6a2575075c07601b22e5c11a9547e7b68f7cc75))
* **reporting:** name reporting_revision_id on the not-found answer for an unknown revision ([#1796](https://github.com/adcontextprotocol/adcp-client-python/issues/1796)) ([8cc8818](https://github.com/adcontextprotocol/adcp-client-python/commit/8cc8818a9ecc48e4b364320df0c53daedfd59ece)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **reporting:** read each package offering snapshot from get_media_buys ([131b9ba](https://github.com/adcontextprotocol/adcp-client-python/commit/131b9ba9536755445f13c045500d54f8f5d1007a))
* **reporting:** read each package offering snapshot from get_media_buys ([f1479f5](https://github.com/adcontextprotocol/adcp-client-python/commit/f1479f5d79e7c5813c7dc207804ef3878b999e5c))
* **reporting:** receipt each materialization once and isolate verifier failures ([b1cc1c4](https://github.com/adcontextprotocol/adcp-client-python/commit/b1cc1c4ba6e2a96e85f937adf872f17118e772a0))
* **reporting:** record the bare inspector code for an unverifiable revision ([cc9b9e0](https://github.com/adcontextprotocol/adcp-client-python/commit/cc9b9e08a577ea52eb2da7e390344088c3c239bd))
* **reporting:** refuse coverage input only where a schedule reads it ([fc370c6](https://github.com/adcontextprotocol/adcp-client-python/commit/fc370c61a7e55f082ac67011fbb2d571828e110a))
* **reporting:** report a failed principal read as a reconcile issue ([d476b42](https://github.com/adcontextprotocol/adcp-client-python/commit/d476b42a721e1545c781ea57c9f1225100dd812c))
* **reporting:** report every owed period before an open revocation as withheld ([e112cc1](https://github.com/adcontextprotocol/adcp-client-python/commit/e112cc11c103fe2febbd71f13007aa3130da3a1c))
* **reporting:** serve gaps in the boundaries of the schedule they removed ([6a41458](https://github.com/adcontextprotocol/adcp-client-python/commit/6a4145829908ad7c235304fb232ad48537889b23))
* **reporting:** validate every kit buyer read except fixture buys ([d69132b](https://github.com/adcontextprotocol/adcp-client-python/commit/d69132b186984cdfffb6d34828424b9173dd9d76))
* **server:** return task and workflow handoffs uncached from IdempotencyStore.wrap ([#1794](https://github.com/adcontextprotocol/adcp-client-python/issues/1794)) ([91fe87e](https://github.com/adcontextprotocol/adcp-client-python/commit/91fe87e35195f7884c7ddb6448ab6242d948a6e4)), closes [#1781](https://github.com/adcontextprotocol/adcp-client-python/issues/1781)
* **types:** make the domain package roots lazy so a types package imports first in any order ([#1797](https://github.com/adcontextprotocol/adcp-client-python/issues/1797)) ([8331c88](https://github.com/adcontextprotocol/adcp-client-python/commit/8331c88d0a6db6befea155b676872d6503df8e5c)), closes [#1784](https://github.com/adcontextprotocol/adcp-client-python/issues/1784)

## [10.0.0-beta.5](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.4...v10.0.0-beta.5) (2026-10-31)


### Bug Fixes

* **compat:** decide the compact response status from the served release's schema ([#1761](https://github.com/adcontextprotocol/adcp-client-python/issues/1761)) ([ed357a7](https://github.com/adcontextprotocol/adcp-client-python/commit/ed357a7852a3a7a24ce310e1776b19a3bb60eb63))

## [10.0.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.3...v10.0.0-beta.4) (2026-10-31)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.2. get_supported_adcp_versions is 3.0, 3.1, 3.2, 3.3-beta.3 and 3.2-rc.7; an adcp_version pin of 3.3-beta.2 or 3.3.0-beta.2 raises ConfigurationError, and a peer that advertises only 3.3-beta.2 for the 3.3 line negotiates down to 3.2. Re-pin to 3.3-beta.3 or omit the pin. adcp.reporting.subscriptions drops project_offering, project_reporting_delivery, project_subscription_state, project_subscription_coverage and serves_settled_subscription_fields, and ReportingSubscriptionEngine.subscription_coverage no longer takes adcp_version. The generated PriorVersion, AccountsWithException and AccountsUnauthorizedItem are now ReportingSubscriptionPriorVersion, ReportingSubscriptionAccountExceptions and ReportingSubscriptionUnauthorizedAccount.
* **accounts:** AccountRegistry.ensure returns an AccountOutcome instead of an AccountRecord, billing= is optional and required only on the sync_accounts path, and a failed or rejected row is returned as AccountRejected instead of raised. AccountReady keeps account_id and status.

### Features

* **accounts:** ensure returns an AccountOutcome and routes to request_account ([406a58d](https://github.com/adcontextprotocol/adcp-client-python/commit/406a58dc062c996f370680192a086c6cb0588e61)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **client:** mark local refusals as undispatched and classify every error's recovery ([63d6ad0](https://github.com/adcontextprotocol/adcp-client-python/commit/63d6ad0722ca58282176651541964a6366161867))
* **protocol:** adopt the signed AdCP 3.3.0-beta.3 bundle ([cd92060](https://github.com/adcontextprotocol/adcp-client-python/commit/cd920600706d3dec6d66e37db9ca68afc8820d94))
* **reporting-storage:** deliver reporting subscriptions through the PostgreSQL production store ([333772f](https://github.com/adcontextprotocol/adcp-client-python/commit/333772fafca5fc14b6ee6be4d7937757ff3550d3))
* **reporting-storage:** one storage decision with versioned migrations ([c0753d6](https://github.com/adcontextprotocol/adcp-client-python/commit/c0753d6ef5a5794905892668b6b9745fc9f24dd2))
* **reporting-storage:** one storage decision with versioned migrations ([99fe10b](https://github.com/adcontextprotocol/adcp-client-python/commit/99fe10b2c4e7e434040ac53b1fc7fcf3fd8ce780)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** add the buyer write facade and guard raw sync_principal ([a161a2d](https://github.com/adcontextprotocol/adcp-client-python/commit/a161a2d0ade374eccdc66e92079423fef0030199))
* **reporting:** apply the AdCP 3.3.0-beta.3 seller rules for subscriptions ([fc81bd2](https://github.com/adcontextprotocol/adcp-client-python/commit/fc81bd28a98a0bc7f76ee49c65c9a8bb29bdaa72))
* **reporting:** apply the AdCP 3.3.0-beta.3 seller rules for subscriptions ([650d155](https://github.com/adcontextprotocol/adcp-client-python/commit/650d15584d8987e3441dd36eadfc843104f8d3f4))
* **reporting:** check reporting tasks against the current subscription grant ([d34633c](https://github.com/adcontextprotocol/adcp-client-python/commit/d34633c7945bd8119cf501238aa9f7ac0ce1d9f3))
* **reporting:** conform subscription coverage to the AdCP 3.3.0-beta.3 rules ([aefb17c](https://github.com/adcontextprotocol/adcp-client-python/commit/aefb17ca36d540904501835dafd3075e1b3b0084))
* **reporting:** conform subscription coverage to the AdCP 3.3.0-beta.3 rules ([97f555a](https://github.com/adcontextprotocol/adcp-client-python/commit/97f555ac2ff556f5e943e9c285062cd00bbb1544))
* **reporting:** deliver reporting subscriptions through production managed delivery ([6015c72](https://github.com/adcontextprotocol/adcp-client-python/commit/6015c72582809c589b3134e98fb0ac5e72ed4c7b))
* **reporting:** fail closed on a coverage period budget ([330ba77](https://github.com/adcontextprotocol/adcp-client-python/commit/330ba77f261b66ed3478c84ba9af249ebee9c5e2))
* **reporting:** fail closed on a coverage period budget ([b502e8e](https://github.com/adcontextprotocol/adcp-client-python/commit/b502e8e51a4325dd0cc78b1e451ebdca1069065b)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** hold reporting-subscription owed sets in the PostgreSQL ledger ([4808ee5](https://github.com/adcontextprotocol/adcp-client-python/commit/4808ee59f62d41c4988fefd792262838671a32dc))
* **reporting:** hold reporting-subscription owed sets in the reporting ledger ([e71bd79](https://github.com/adcontextprotocol/adcp-client-python/commit/e71bd79e31c8b5801057b7e3e9fdbf36dc3f67df))
* **reporting:** make the grant journal the one source of authorized_at ([7851c0d](https://github.com/adcontextprotocol/adcp-client-python/commit/7851c0d448f5080e7cc74ff3bcb692afb5b70cb2))
* **reporting:** make the grant journal the one source of authorized_at ([05ee4d4](https://github.com/adcontextprotocol/adcp-client-python/commit/05ee4d4bab97092284989d79d4fdefa2eaa49ab9)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** mirror the TypeScript SDK's advanced path, engine errors and readback name ([1b8f704](https://github.com/adcontextprotocol/adcp-client-python/commit/1b8f7040b8127584288b940e89d2b62a52f4f763))
* **reporting:** mirror the TypeScript SDK's advanced path, engine errors and readback name ([f5c119d](https://github.com/adcontextprotocol/adcp-client-python/commit/f5c119da9e67ecf85fe071bdef43e26cd4b63742)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** mirror the TypeScript SDK's beta.3 names and the wire regranted_at ([5925a3a](https://github.com/adcontextprotocol/adcp-client-python/commit/5925a3a6027182ce6d342fef8b1a422ebc7678f0))
* **reporting:** read deactivated subscriptions as inactive in coverage ([e840da8](https://github.com/adcontextprotocol/adcp-client-python/commit/e840da86b66f7db94b9afa9e6f5ef398f734cc47))
* **reporting:** route destinations per account as the TypeScript SDK does ([1a34cfa](https://github.com/adcontextprotocol/adcp-client-python/commit/1a34cfa20bdd6983ee3a4b6a6a517ad69f0c5e37))
* **reporting:** serve reporting subscriptions from one SubscriptionOptions block ([3288d05](https://github.com/adcontextprotocol/adcp-client-python/commit/3288d05d4abc9da30941f8110bcd2402c62a5e60))
* **reporting:** serve reporting subscriptions from ReliableReportingService ([f2559ca](https://github.com/adcontextprotocol/adcp-client-python/commit/f2559cadb50f1bb9a0617e051750315925d084b8))
* **reporting:** subscription rows carry account_id and delivery re-checks authority ([e5d1c9a](https://github.com/adcontextprotocol/adcp-client-python/commit/e5d1c9a6974078f8f31921dc7afe4cac4e61372f))
* **reporting:** use owed and list_subscription_principals, as the TypeScript SDK does ([0a4e101](https://github.com/adcontextprotocol/adcp-client-python/commit/0a4e10125c4e1bb09878bbc2dda9dbf9987d0a72))
* **reporting:** use owed and list_subscription_principals, as the TypeScript SDK does ([268789b](https://github.com/adcontextprotocol/adcp-client-python/commit/268789ba5d7e0ed73d6fd46286f929fbbdb5c692)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)


### Bug Fixes

* **accounts:** compare normalized pending actions in refresh ([7873bac](https://github.com/adcontextprotocol/adcp-client-python/commit/7873bac850877243ebe0aea6153c93c15394d4a2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **accounts:** read requests back by request_ids and dedupe across instances ([e779518](https://github.com/adcontextprotocol/adcp-client-python/commit/e779518ae362657b125eb60a8ec70a5fc1976411)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **canonical-formats:** forward projection and narrowing repairs to next ([#1759](https://github.com/adcontextprotocol/adcp-client-python/issues/1759)) ([d005f95](https://github.com/adcontextprotocol/adcp-client-python/commit/d005f959d7b08a5b2320717ba45b50e20e7caf7d))
* **codegen:** generate the composed envelope layout of adcp[#8547](https://github.com/adcontextprotocol/adcp-client-python/issues/8547) ([#1741](https://github.com/adcontextprotocol/adcp-client-python/issues/1741)) ([9a3bc5f](https://github.com/adcontextprotocol/adcp-client-python/commit/9a3bc5fe4382c71d0952f153de943a3c14c55644))
* **codegen:** keep the controller task_id bounds and the governance corpus valid ([3b01fab](https://github.com/adcontextprotocol/adcp-client-python/commit/3b01fab83d1bffc5e7c1b3bbfd961fdc74244773))
* **decisioning:** type the managed principal task parameters ([7fc664a](https://github.com/adcontextprotocol/adcp-client-python/commit/7fc664af01fbca75995c087397b1230aa64b9e4d)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **protocol:** serve the composed envelope on compact responses at 3.3.0-beta.3 ([a81b6e4](https://github.com/adcontextprotocol/adcp-client-python/commit/a81b6e42b4a1370894ca9e62459785453e569df2))
* **reporting-storage:** keep adcp free of imports of the storage distribution ([7dc6905](https://github.com/adcontextprotocol/adcp-client-python/commit/7dc6905e75b8d9c4cc346207dc16faaa43dcb115)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** count a rejected authorized_at once and refuse buys of the wrong shape ([258b435](https://github.com/adcontextprotocol/adcp-client-python/commit/258b435fa74274ce17c3e09966b3ae42e53736f2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** observe a served account page in one journal write ([5e23835](https://github.com/adcontextprotocol/adcp-client-python/commit/5e23835c3b29465f4faee65b97cf3c1d7304549d)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** observe a served authorization that lists no tasks ([14be044](https://github.com/adcontextprotocol/adcp-client-python/commit/14be0440fbc849e42268310657febe65ee9429f2)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** parse wire instants with 1-6 fractional digits on Python 3.10 ([8495b17](https://github.com/adcontextprotocol/adcp-client-python/commit/8495b1788803e990764942ee5d0ff7ece4d0d508)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** run write triggers off the request path and bound platform reads ([a4c9b6b](https://github.com/adcontextprotocol/adcp-client-python/commit/a4c9b6bad811405eb9f4e2e7f017303dcd6d781e)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** serve readback counts the 3.3.0-beta.3 state schema requires ([79e8960](https://github.com/adcontextprotocol/adcp-client-python/commit/79e89606873329977ba16c7df591bd94f7d2e7d7))
* **reporting:** warn on a managed offering whose rows omit account_id ([26f818a](https://github.com/adcontextprotocol/adcp-client-python/commit/26f818a402f717cb3e6d830f1c8d50168b5f6b33))
* **webhooks:** carry the task status on webhook results at 3.3.0-beta.3 ([2a965b6](https://github.com/adcontextprotocol/adcp-client-python/commit/2a965b6fcb0b0f97619853f3e45f8b0d9603193e))

## [10.0.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.2...v10.0.0-beta.3) (2026-10-30)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.1. get_supported_adcp_versions() is ('3.0', '3.1', '3.2', '3.3-beta.2', '3.2-rc.7'); an adcp_version pin of "3.3-beta.1" / "3.3.0-beta.1" raises ConfigurationError, and a peer that advertises only 3.3-beta.1 among the 3.3 line is negotiated like any other unserved prerelease (down to 3.2). Re-pin to 3.3-beta.2 or omit the pin. The definition-pin, purchase-rights and installment-selection types and TestControllerStore.definition_pin_probe are removed.
* **decisioning:** create_property_list / update_property_list fail with INVALID_REQUEST on mixed-case, trailing-dot or URL-shaped domain identifiers, and MCPPropertyListFetcher fails a resolution carrying one. get_products / list_products fail with INTERNAL_ERROR when a product advertises an undeclared measurement_window. get_adcp_capabilities truncates oversized publisher_domains / data_provider_domains. PrincipalService accepts "3.3" async versions by default.
* **compat:** a 3.3 request the 3.2 contract cannot express (a webhook without authentication, a minute-level daypart) now fails with ADCPVersionConversionError / UNSUPPORTED_FEATURE before sending. Earlier SDK 10 betas sent some of these to the peer invalid, for example when the request carried start_time "asap".

### Features

* **compat:** semantic 3.3 → 3.2 downgrade rules ([#1717](https://github.com/adcontextprotocol/adcp-client-python/issues/1717)) ([fab1adf](https://github.com/adcontextprotocol/adcp-client-python/commit/fab1adf1ca606dbe174820deb901d0a62333d849)), closes [#1667](https://github.com/adcontextprotocol/adcp-client-python/issues/1667)
* **decisioning:** AdCP 3.3 seller-side rules ([#1720](https://github.com/adcontextprotocol/adcp-client-python/issues/1720)) ([fbf13c9](https://github.com/adcontextprotocol/adcp-client-python/commit/fbf13c9d180e8e2a9ecd47daedba6c6b246a6bee))
* **examples:** serve the AdCP 3.3 property breakdowns from injected rows in the reference seller ([#1715](https://github.com/adcontextprotocol/adcp-client-python/issues/1715)) ([a998b82](https://github.com/adcontextprotocol/adcp-client-python/commit/a998b82242d262ad45ffded430a8386111cbceec)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **protocol:** adopt the signed AdCP 3.3.0-beta.2 bundle ([#1732](https://github.com/adcontextprotocol/adcp-client-python/issues/1732)) ([3e23bec](https://github.com/adcontextprotocol/adcp-client-python/commit/3e23becd8a2cb392ba9cd4df343f0a9a05456394))
* **reporting-storage:** add PostgreSQL stores for reporting subscriptions ([#1724](https://github.com/adcontextprotocol/adcp-client-python/issues/1724)) ([46a1e01](https://github.com/adcontextprotocol/adcp-client-python/commit/46a1e01a65e01d547a22a05a3858709c3309a011)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** accept reporting subscriptions on sync_principal and track what they owe ([#1698](https://github.com/adcontextprotocol/adcp-client-python/issues/1698)) ([04238b2](https://github.com/adcontextprotocol/adcp-client-python/commit/04238b2a5a18732bddecf03ac925eccb39db2538))
* **reporting:** add buyer client helpers and a tracker for reporting subscriptions ([#1699](https://github.com/adcontextprotocol/adcp-client-python/issues/1699)) ([8a7f482](https://github.com/adcontextprotocol/adcp-client-python/commit/8a7f48206a695e3c5dc3cc7ca46aea1df3c02609))
* **reporting:** apply the AdCP 3.3 reporting rules ([#1707](https://github.com/adcontextprotocol/adcp-client-python/issues/1707)) ([3e177e6](https://github.com/adcontextprotocol/adcp-client-python/commit/3e177e69fc0fcceafc40a8854f2b7099ad905ca0)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **reporting:** compute owed reporting-subscription periods and their capabilities ([#1696](https://github.com/adcontextprotocol/adcp-client-python/issues/1696)) ([58e825a](https://github.com/adcontextprotocol/adcp-client-python/commit/58e825a2c0f802b85edd1eba1a9e3aa7f2f160eb))
* **reporting:** persist reporting-subscription engine state through a CAS store ([#1722](https://github.com/adcontextprotocol/adcp-client-python/issues/1722)) ([10643c7](https://github.com/adcontextprotocol/adcp-client-python/commit/10643c7fb31f22ef24956c6841c23f6315da698a)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **server:** seller helper for wholesale feed versions ([#1706](https://github.com/adcontextprotocol/adcp-client-python/issues/1706)) ([b014066](https://github.com/adcontextprotocol/adcp-client-python/commit/b014066004782ef312966a90ce0871ac01f2cca2)), closes [#1676](https://github.com/adcontextprotocol/adcp-client-python/issues/1676)
* **signing:** accept any well-formed adcp_use purpose in keygen ([#1708](https://github.com/adcontextprotocol/adcp-client-python/issues/1708)) ([612f97a](https://github.com/adcontextprotocol/adcp-client-python/commit/612f97af9afd66512dc97289d4e8c7f299bcc4e7))


### Bug Fixes

* **codegen:** find generated classes by name, and derive emitted envelope bases from the bundle ([#1705](https://github.com/adcontextprotocol/adcp-client-python/issues/1705)) ([50fe9e8](https://github.com/adcontextprotocol/adcp-client-python/commit/50fe9e8fc73ebc21635e3636d49fd3cbf512a35e)), closes [#1680](https://github.com/adcontextprotocol/adcp-client-python/issues/1680)
* **examples:** stop zero-filling impressions and flat multi-standard viewability in the reference seller ([#1709](https://github.com/adcontextprotocol/adcp-client-python/issues/1709)) ([a63836f](https://github.com/adcontextprotocol/adcp-client-python/commit/a63836f21dbe138d5ce021f9fab7e0a8954dbe20)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)
* **media-buy-actions:** project change_term_id for AdCP 3.3 prereleases ([#1721](https://github.com/adcontextprotocol/adcp-client-python/issues/1721)) ([ac5d410](https://github.com/adcontextprotocol/adcp-client-python/commit/ac5d4100778534cfaf235846f275a05cd7d2283b)), closes [#1668](https://github.com/adcontextprotocol/adcp-client-python/issues/1668)
* **types:** defer the import-time model rebuilds that cost adcp.client 560 MiB RSS ([#1713](https://github.com/adcontextprotocol/adcp-client-python/issues/1713)) ([ab39d63](https://github.com/adcontextprotocol/adcp-client-python/commit/ab39d63e0333f94fb6879a8419e6680fdf4ccfb4))
* **webhooks:** drop aggregated_totals from media_buy_delivery webhook results ([#1716](https://github.com/adcontextprotocol/adcp-client-python/issues/1716)) ([875a4fe](https://github.com/adcontextprotocol/adcp-client-python/commit/875a4fed49cba9b92aa92d2007c6c69f3467cc94)), closes [#1669](https://github.com/adcontextprotocol/adcp-client-python/issues/1669)

## [10.0.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.1...v10.0.0-beta.2) (2026-10-29)


### ⚠ BREAKING CHANGES

* **protocol:** the SDK no longer advertises or accepts AdCP 3.3-beta.0. get_supported_adcp_versions() is ('3.0', '3.1', '3.2', '3.3-beta.1', '3.2-rc.7'); an adcp_version pin of "3.3-beta.0" / "3.3.0-beta.0" raises ConfigurationError, and a peer that advertises only 3.3-beta.0 among the 3.3 line is negotiated like any other unserved prerelease (down to 3.2). Re-pin to 3.3-beta.1 or omit the pin.

### Features

* **protocol:** adopt the signed AdCP 3.3.0-beta.1 bundle ([#1691](https://github.com/adcontextprotocol/adcp-client-python/issues/1691)) ([b603eac](https://github.com/adcontextprotocol/adcp-client-python/commit/b603eac1ee0133cafea7ca18d899a1d26f8635af))


### Bug Fixes

* **server:** compact a pinned seller's tools/list and size the client's member bound to the byte budget ([#1701](https://github.com/adcontextprotocol/adcp-client-python/issues/1701)) ([cb2ba54](https://github.com/adcontextprotocol/adcp-client-python/commit/cb2ba54d114e6139201048862948d56992f39059)), closes [#1692](https://github.com/adcontextprotocol/adcp-client-python/issues/1692)

## [10.0.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/v10.0.0-beta.0...v10.0.0-beta.1) (2026-10-29)


### ⚠ BREAKING CHANGES

* **server:** handlers on a pinned or ``supported_versions``-restricted server now receive that release instead of the packaged ``3.3-beta.0``, and ``resolve_requested_adcp_version(params)`` inside them returns it.
* **types:** AdCPBaseModel keeps unknown keys (extra='allow') instead of dropping them. A stray keyword argument on an open model goes to the wire; set ADCP_STRICT_VALIDATION=1 in tests to find them. Closed schema objects keep refusing unknown keys.
* **codegen:** model_dump() and model_dump_json() leave an unset schema-optional default off. A model built in Python no longer carries sandbox: false, timezone: "inventory_local", assignment_limit: 50 and the other schema defaults unless the caller set them; the attribute still reads the default. Pass exclude_unset=False for the SDK 9 output. Code that relied on a default reaching the peer must set it. model_dump_as_received() is deprecated. Generated root models dump with exclude_none=True.
* **types:** a received null on a null-admitting property is written back as null by model_dump(). Model(x=None), model.x = None and model_copy(update={"x": None}) leave x unset: it is omitted from the dump, from model_dump(exclude_unset=True), and from model_fields_set, so a root required-group rule no longer counts it as supplied. A None inside a dict passed to model_validate is a wire null. canonical_creative.Format refuses a JSON null on its optional properties, as its schema does.
* **types:** model_dump() and model_dump_json() write wire names for aliased fields. Code that read a dump by the Python name (dump["pass_"], dump["field_schema"]) must read the wire name (dump["pass"], dump["$schema"]); pass by_alias=False for the SDK 9 output.

### Features

* **codegen:** mark wire-required fields, and leave an unset schema default off the dump ([#1683](https://github.com/adcontextprotocol/adcp-client-python/issues/1683)) ([d0ea184](https://github.com/adcontextprotocol/adcp-client-python/commit/d0ea1840a51aee259ce0853f5176ca17252b0651))
* **types:** dump wire names by default ([#1679](https://github.com/adcontextprotocol/adcp-client-python/issues/1679)) ([9c9b1f8](https://github.com/adcontextprotocol/adcp-client-python/commit/9c9b1f80065d1e34107c1ff6d70da11e737372be))
* **types:** let the schema decide which unknown keys a model keeps ([#1687](https://github.com/adcontextprotocol/adcp-client-python/issues/1687)) ([69ccd70](https://github.com/adcontextprotocol/adcp-client-python/commit/69ccd702a0170cc99575012d15751e03d26dc6e4))
* **types:** re-emit a received null, and read a None keyword argument as unset ([#1681](https://github.com/adcontextprotocol/adcp-client-python/issues/1681)) ([c048a8c](https://github.com/adcontextprotocol/adcp-client-python/commit/c048a8c0a8e77b4562551ba35b8b6d2937c1db2a))


### Bug Fixes

* **server:** let a server's version pin set the release its handlers run on ([#1689](https://github.com/adcontextprotocol/adcp-client-python/issues/1689)) ([24d40e0](https://github.com/adcontextprotocol/adcp-client-python/commit/24d40e0127a0236694f3b261aed74a35fca2c05e))

## [10.0.0-beta.0](https://github.com/adcontextprotocol/adcp-client-python/compare/v9.0.0-beta.3...v10.0.0-beta.0) (2026-10-27)


### ⚠ BREAKING CHANGES

* **protocol:** the wire pin is AdCP 3.3.0-beta.0 (adcp_version "3.3-beta.0" by default; pin adcp_version="3.2" for a 3.2 contract). adcp.types.UniversalMacro is a RootModel union; the closed enum is UniversalMacro3. The identity preview modules are removed and adcp.types.experimental_identity binds the generated 3.3 types (RequestSigning.profiles is list[Profile], PrincipalChangedWebhook.reason is the generated enum). adcp.signing.identity_schema_bundle is removed. Legacy RFC 9421 SigningConfig / RequestSignatureVerification construction emits a DeprecationWarning. evaluator_id is gone from evaluator specs. See MIGRATION_v9_to_v10.md.
* **a2a:** With request signing configured, A2A requests that break the AdCP 3.3 operation-resolution hardening clauses (duplicate or case-variant keys, batches, malformed Parts, extra DataParts, mismatched task continuations) are refused with request_body_malformed or INVALID_REQUEST.
* **webhooks:** WebhookReceiver rejects bodies over 1 MiB (was 10 MiB) and JSON deeper than 64 or with more than 100,000 members with HTTP 413 before signature verification, and adds the rejection reasons body_too_complex, content_encoding_unsupported and body_framing_invalid. Client responses past the depth or member bounds raise ADCPResponseTooComplexError.
* **signing:** BrandJsonJwksResolver and the other brand.json fetchers raise ValueError for max_body_bytes above 2 MiB, the AdCP 3.3 cap verifiers must not read past.
* **canonical-formats:** PixelTrackerDowngrade.v1 is now V1UrlTracker or None. Check it before reading asset_id or url. See MIGRATION_v9_to_v10.md.
* **reporting:** the PostgreSQL reporting stores, the row storage providers, the change feed, the ownership-migration helpers and `ReliableReportingService.postgres` leave `adcp`; install `adcp-reporting-storage[pg]` (plus `gcs`/`s3`/`azure`) and import them from `adcp_reporting_storage`. The `adcp[reporting-gcs]`, `[reporting-s3]` and `[reporting-azure]` extras are removed. See docs/reporting-storage-package-migration.md.
* **codegen:** a JSON document carrying `null` for an optional property whose schema does not admit `null` is now refused by `model_validate_json` and `TypeAdapter.validate_json`, and the published JSON Schema of such a property has no null arm. A Python `None` is still accepted. JSON produced with `exclude_none=False` must be read back in Python mode (`model_validate(json.loads(...))`).
* **types:** SyncCreativesRequest.creatives is now list[CreativeAsset] | None. Handlers must guard it before iteration or use request.creatives or [] for assignment-only requests.
* **signing:** adcp.signing.b64url_decode accepts only RFC 7515 base64url (no padding, no standard-alphabet characters, no non-zero trailing bits) and raises ValueError for anything else. public_key_from_jwk reads a JWK through joserfc, so its ValueError text changes. private_key_from_jwk raises ValueError when a JWK's x (or y) isn't the public key of its d. adcp.signing.publisher_pins.jwk_thumbprint returns the RFC 7638 thumbprint as a base64url str instead of the digest bytes.
* **types:** adcp.types.generated_poc no longer imports. Use adcp.types.domains, or run adcp migrate v3-to-v4 --apply.
* **reporting:** row storage tables, provider inputs and locators are renamed to the AdCP names above, REPORTING_ROW_ENCODING_V1 is replaced by REPORTING_ROW_FORMAT_V1 and REPORTING_ROW_ALGORITHM_V1, and {period_date} renders the source timezone date as YYYY-MM-DD instead of the UTC date as yyyy/MM/dd, and a custom key template without {revision_key} is refused unless its binding is read_only. create_schema migrates existing databases; stop older writers first.

### ci

* **release:** cut 10.0.0-alpha.N pre-releases from next ([df3ee2c](https://github.com/adcontextprotocol/adcp-client-python/commit/df3ee2c1221169ba1cd9df425a8c5be250c53e9a))
* **release:** cut 10.0.0-beta.N pre-releases from next ([#1672](https://github.com/adcontextprotocol/adcp-client-python/issues/1672)) ([322e6f0](https://github.com/adcontextprotocol/adcp-client-python/commit/322e6f01731108e3f8fa7ff3c5216fbd9825c2ff))


### chore

* **release:** leave the beta channel for SDK 9.0.0 GA ([#1567](https://github.com/adcontextprotocol/adcp-client-python/issues/1567)) ([4e9c123](https://github.com/adcontextprotocol/adcp-client-python/commit/4e9c1231600335bb45acada61523050b77dccfc5))


### Features

* **client:** cap agent response size by default ([#1504](https://github.com/adcontextprotocol/adcp-client-python/issues/1504)) ([d5195a9](https://github.com/adcontextprotocol/adcp-client-python/commit/d5195a9525239124416741808addcbcf0f0a8a98))
* **compat:** negotiate and translate AdCP minor versions ([#1559](https://github.com/adcontextprotocol/adcp-client-python/issues/1559)) ([31d7217](https://github.com/adcontextprotocol/adcp-client-python/commit/31d7217e81533e6513cfe4ab28441abb0ed3db77))
* **decisioning:** export media-buy terminal statuses and the observed transition graph ([#1664](https://github.com/adcontextprotocol/adcp-client-python/issues/1664)) ([4b1554e](https://github.com/adcontextprotocol/adcp-client-python/commit/4b1554e14de0e72bf21af8a6a2b3f102a1227a5b)), closes [#1604](https://github.com/adcontextprotocol/adcp-client-python/issues/1604)
* **decisioning:** resolve account_id references in NaturalKeyAccounts for AdCP 3.3 ([#1653](https://github.com/adcontextprotocol/adcp-client-python/issues/1653)) ([dca87b9](https://github.com/adcontextprotocol/adcp-client-python/commit/dca87b95257a64ddf35197eb99fe733740b4b0b7)), closes [#1478](https://github.com/adcontextprotocol/adcp-client-python/issues/1478)
* **identity:** add experimental AdCP 3.3 agent identity ([#1502](https://github.com/adcontextprotocol/adcp-client-python/issues/1502)) ([3961d1c](https://github.com/adcontextprotocol/adcp-client-python/commit/3961d1cf7a235c4d45673370521b1aec9bc4c496))
* **identity:** verify JWS artifacts on the issuer's Web Bot Auth key directory ([#1543](https://github.com/adcontextprotocol/adcp-client-python/issues/1543)) ([233ebee](https://github.com/adcontextprotocol/adcp-client-python/commit/233ebeefd1bd44640a9fa983299c6a65410b2356))
* **media-buy:** persist and echo create context on get_media_buys ([#1600](https://github.com/adcontextprotocol/adcp-client-python/issues/1600)) ([4083dc5](https://github.com/adcontextprotocol/adcp-client-python/commit/4083dc52702ddd1d20aa840dd4265bf61dd75ddd)), closes [#1575](https://github.com/adcontextprotocol/adcp-client-python/issues/1575)
* **property-lists:** unify resolution and validate seller inventory ([#1532](https://github.com/adcontextprotocol/adcp-client-python/issues/1532)) ([734bf3a](https://github.com/adcontextprotocol/adcp-client-python/commit/734bf3acde31fb1ea7b96867710c08087384737d))
* **protocol:** adopt the signed AdCP 3.3.0-beta.0 bundle ([#1662](https://github.com/adcontextprotocol/adcp-client-python/issues/1662)) ([7472aae](https://github.com/adcontextprotocol/adcp-client-python/commit/7472aae088de21ea77b27c4d796d72cacde0751c))
* **reporting:** add current-revision host reads ([#1473](https://github.com/adcontextprotocol/adcp-client-python/issues/1473)) ([13ca2c5](https://github.com/adcontextprotocol/adcp-client-python/commit/13ca2c502818777bf1eef2f2cd5e8bfbac196dcf))
* **reporting:** add GCS, S3 and Azure Blob row providers ([#1468](https://github.com/adcontextprotocol/adcp-client-python/issues/1468)) ([fde127d](https://github.com/adcontextprotocol/adcp-client-python/commit/fde127db8992bc6f62303ebbfcbf8f0617be33f4))
* **reporting:** add the shared host change feed and registered consumers ([#1472](https://github.com/adcontextprotocol/adcp-client-python/issues/1472)) ([b7012e0](https://github.com/adcontextprotocol/adcp-client-python/commit/b7012e05591f3e7823314ab39d65cb1cc723324a))
* **reporting:** align row storage with AdCP stored names and the period date rule ([#1485](https://github.com/adcontextprotocol/adcp-client-python/issues/1485)) ([47084e8](https://github.com/adcontextprotocol/adcp-client-python/commit/47084e83a4a2cfd879db4127e26c3fb54fd73dd8))
* **reporting:** migrate legacy inline rows to verified chunks ([#1466](https://github.com/adcontextprotocol/adcp-client-python/issues/1466)) ([bf7e3a6](https://github.com/adcontextprotocol/adcp-client-python/commit/bf7e3a62b38975ed037bc8dbd440bfb2ebe440d4))
* **reporting:** retire expired periods with tombstones and holds ([#1474](https://github.com/adcontextprotocol/adcp-client-python/issues/1474)) ([c527b18](https://github.com/adcontextprotocol/adcp-client-python/commit/c527b1866bf544ca0926eb844b316136a2172a5c))
* **reporting:** schedule retention in the production worker ([#1476](https://github.com/adcontextprotocol/adcp-client-python/issues/1476)) ([5c23598](https://github.com/adcontextprotocol/adcp-client-python/commit/5c23598b420725987c3ed0f79c923ead19f1d6be))
* **reporting:** ship the Reliable Reporting storage as adcp-reporting-storage ([#1557](https://github.com/adcontextprotocol/adcp-client-python/issues/1557)) ([d59eee9](https://github.com/adcontextprotocol/adcp-client-python/commit/d59eee9da4d246557bfacf42119729e1d68e78a7))
* **reporting:** store revision rows as verified chunks in PostgreSQL ([#1464](https://github.com/adcontextprotocol/adcp-client-python/issues/1464)) ([54a133e](https://github.com/adcontextprotocol/adcp-client-python/commit/54a133ed8e1723e20f1d575b68af88e214afede3))
* **reporting:** sweep abandoned uploads and prune expired row sets ([#1469](https://github.com/adcontextprotocol/adcp-client-python/issues/1469)) ([e32daba](https://github.com/adcontextprotocol/adcp-client-python/commit/e32daba5c78b5c49ebeee25730b42acb0a1c72d6))
* **reporting:** sync empty-ledger replacement and owned-ledger rollback for 9.0 adopters ([#1554](https://github.com/adcontextprotocol/adcp-client-python/issues/1554)) ([38d046a](https://github.com/adcontextprotocol/adcp-client-python/commit/38d046a809bab9c684d8c0cac761f8d59a50072d))
* **reporting:** write row chunks to object storage with fenced uploads ([#1467](https://github.com/adcontextprotocol/adcp-client-python/issues/1467)) ([83f62c9](https://github.com/adcontextprotocol/adcp-client-python/commit/83f62c9bcef7cca65abae376fe796e6df13eb064))
* **server:** let PrincipalResolverError carry a stable error code ([#1633](https://github.com/adcontextprotocol/adcp-client-python/issues/1633)) ([cf96d57](https://github.com/adcontextprotocol/adcp-client-python/commit/cf96d573ba2240fb5b666dc0f891378f253dfbe4)), closes [#1623](https://github.com/adcontextprotocol/adcp-client-python/issues/1623)
* **signing:** accept brand.json up to 2 MiB for AdCP 3.3 ([#1654](https://github.com/adcontextprotocol/adcp-client-python/issues/1654)) ([ca8d422](https://github.com/adcontextprotocol/adcp-client-python/commit/ca8d42239dfe5b51d0004ca9771ab741c26f5d8c)), closes [#1635](https://github.com/adcontextprotocol/adcp-client-python/issues/1635)
* **signing:** pin the Public Suffix List snapshot used for eTLD+1 ([#1652](https://github.com/adcontextprotocol/adcp-client-python/issues/1652)) ([a6fd1fa](https://github.com/adcontextprotocol/adcp-client-python/commit/a6fd1fa4cad2e842287e8f7026199fa45ae28dfa)), closes [#1562](https://github.com/adcontextprotocol/adcp-client-python/issues/1562)
* **types:** keep wire bytes on parsed URLs, datetimes, UUIDs and emails so digests round-trip ([#1617](https://github.com/adcontextprotocol/adcp-client-python/issues/1617)) ([a7f5acd](https://github.com/adcontextprotocol/adcp-client-python/commit/a7f5acdbf58fcba5c2e590976c00dba4b84dbbf2)), closes [#1610](https://github.com/adcontextprotocol/adcp-client-python/issues/1610)
* **types:** remove the adcp.types.generated_poc alias in v10 ([#1536](https://github.com/adcontextprotocol/adcp-client-python/issues/1536)) ([893720b](https://github.com/adcontextprotocol/adcp-client-python/commit/893720b649bf5ff5b7ac45d5e5c2c724469fbd98))
* **webhooks:** add PgNotificationOutbox.enqueue_prepared_sync for synchronous business transactions ([#1665](https://github.com/adcontextprotocol/adcp-client-python/issues/1665)) ([e081fe4](https://github.com/adcontextprotocol/adcp-client-python/commit/e081fe431d83c733648921d34ead9420d0cbce4b)), closes [#1607](https://github.com/adcontextprotocol/adcp-client-python/issues/1607)
* **webhooks:** bound inbound bodies before verification and response JSON shape for AdCP 3.3 ([#1656](https://github.com/adcontextprotocol/adcp-client-python/issues/1656)) ([283f877](https://github.com/adcontextprotocol/adcp-client-python/commit/283f877de119cd75a5624237ea2ef67e0c1aa7c6)), closes [#1636](https://github.com/adcontextprotocol/adcp-client-python/issues/1636)


### Bug Fixes

* **a2a:** echo request context on unknown-skill and unexpected-error tasks ([#1597](https://github.com/adcontextprotocol/adcp-client-python/issues/1597)) ([7b44d8d](https://github.com/adcontextprotocol/adcp-client-python/commit/7b44d8d5d1627f98fede0ed5660ab3d804f230bd)), closes [#1573](https://github.com/adcontextprotocol/adcp-client-python/issues/1573)
* **a2a:** enforce the AdCP 3.3 operation-resolution hardening clauses ([#1659](https://github.com/adcontextprotocol/adcp-client-python/issues/1659)) ([b3e34c2](https://github.com/adcontextprotocol/adcp-client-python/commit/b3e34c2ff52770b53e0460c8ff4eb3982e71418b)), closes [#1637](https://github.com/adcontextprotocol/adcp-client-python/issues/1637)
* **a2a:** keep integers integral in echoed context across the protobuf Struct ([#1594](https://github.com/adcontextprotocol/adcp-client-python/issues/1594)) ([bf6d966](https://github.com/adcontextprotocol/adcp-client-python/commit/bf6d96641910ccdaa2e2b95bf7965a564c9e1d9b)), closes [#1572](https://github.com/adcontextprotocol/adcp-client-python/issues/1572)
* **adagents:** strip surrounding whitespace in normalize_url ([#1629](https://github.com/adcontextprotocol/adcp-client-python/issues/1629)) ([4e2ae8f](https://github.com/adcontextprotocol/adcp-client-python/commit/4e2ae8fc153a662ec67bbb24ef478621b37570db)), closes [#1624](https://github.com/adcontextprotocol/adcp-client-python/issues/1624)
* **canonical-formats:** compare every parameter a format reference declares ([#1518](https://github.com/adcontextprotocol/adcp-client-python/issues/1518)) ([d073712](https://github.com/adcontextprotocol/adcp-client-python/commit/d0737127b94b58355221c3ab9b1e7353e66ac2d6)), closes [#1517](https://github.com/adcontextprotocol/adcp-client-python/issues/1517)
* **canonical-formats:** drop playback trackers on the v1 downgrade instead of firing them as impressions ([#1655](https://github.com/adcontextprotocol/adcp-client-python/issues/1655)) ([2ffa538](https://github.com/adcontextprotocol/adcp-client-python/commit/2ffa5380b3bff2a8983447efd8c48dde50964a7a)), closes [#1643](https://github.com/adcontextprotocol/adcp-client-python/issues/1643)
* **canonical-formats:** read an omitted pixel_ratio as 1x on the supported side too ([#1553](https://github.com/adcontextprotocol/adcp-client-python/issues/1553)) ([b07adbc](https://github.com/adcontextprotocol/adcp-client-python/commit/b07adbc59c66cef8a7ada8189ab7739fc77c7733))
* **codegen:** refuse a JSON null on optional properties whose schema forbids one ([#1555](https://github.com/adcontextprotocol/adcp-client-python/issues/1555)) ([a40c2f0](https://github.com/adcontextprotocol/adcp-client-python/commit/a40c2f0a71f9110cedc844f125630d3055e209f4))
* **compat:** infer display_tag and every 3.2 asset type from the asset key ([#1628](https://github.com/adcontextprotocol/adcp-client-python/issues/1628)) ([88cf04a](https://github.com/adcontextprotocol/adcp-client-python/commit/88cf04a1cd684595b6ae58712cec42e01590c58f)), closes [#1624](https://github.com/adcontextprotocol/adcp-client-python/issues/1624)
* **compat:** log server-side conversion losses at DEBUG with one INFO summary ([#1609](https://github.com/adcontextprotocol/adcp-client-python/issues/1609)) ([f7e4f3a](https://github.com/adcontextprotocol/adcp-client-python/commit/f7e4f3a5f1c8acba40072df0af377927a0af74ec))
* **compat:** never downgrade into a payload the older schema refuses ([#1630](https://github.com/adcontextprotocol/adcp-client-python/issues/1630)) ([b5234e2](https://github.com/adcontextprotocol/adcp-client-python/commit/b5234e221b539abb7c6797aa278e9c2874ea38fa))
* **decisioning:** project ADCPTaskError from platform methods to its own wire error ([#1632](https://github.com/adcontextprotocol/adcp-client-python/issues/1632)) ([7b95b26](https://github.com/adcontextprotocol/adcp-client-python/commit/7b95b26f0d61b1b35edaae1d192f8f74adc40289)), closes [#1622](https://github.com/adcontextprotocol/adcp-client-python/issues/1622)
* **governance:** require crit markers with their claims, and run the signing tests CI skips ([#1539](https://github.com/adcontextprotocol/adcp-client-python/issues/1539)) ([15c85cf](https://github.com/adcontextprotocol/adcp-client-python/commit/15c85cf6e5de6b1b401c688d3e3e8470a47ba449))
* **identity:** a grantee that is not a registrable domain covers no claim ([#1542](https://github.com/adcontextprotocol/adcp-client-python/issues/1542)) ([6cb3c8a](https://github.com/adcontextprotocol/adcp-client-python/commit/6cb3c8a2be7823b3f399cd7351dfa62154439d2c))
* **identity:** align AdCP 3.3 agent identity with the final spec and the Go and TS SDKs ([#1514](https://github.com/adcontextprotocol/adcp-client-python/issues/1514)) ([2b08ced](https://github.com/adcontextprotocol/adcp-client-python/commit/2b08cedcf5b75e7a364363e1cfcea676bd241456))
* **identity:** implicit grant authority extends to the brand's house ([#1565](https://github.com/adcontextprotocol/adcp-client-python/issues/1565)) ([4b8b7e4](https://github.com/adcontextprotocol/adcp-client-python/commit/4b8b7e48ce9a695431c57317adbcbb77ee01d220))
* **identity:** never send a bound origin to the 3.2 profile, and treat a missing kid as invalid ([#1549](https://github.com/adcontextprotocol/adcp-client-python/issues/1549)) ([2db4741](https://github.com/adcontextprotocol/adcp-client-python/commit/2db47417806c8e66ebf9c59c4c279be15db586df))
* **protocol:** adopt signed AdCP 3.2.4 on SDK 9 beta ([#1479](https://github.com/adcontextprotocol/adcp-client-python/issues/1479)) ([0ad2a8f](https://github.com/adcontextprotocol/adcp-client-python/commit/0ad2a8fae218ae927b75ed6ac38ddb5107822350))
* **protocol:** adopt signed AdCP 3.2.7 on SDK 9 ([#1657](https://github.com/adcontextprotocol/adcp-client-python/issues/1657)) ([95ed163](https://github.com/adcontextprotocol/adcp-client-python/commit/95ed163d61c40a851997280c647ef8627ada17b0))
* **release:** tighten V9 reporting and CI readiness checks ([#1550](https://github.com/adcontextprotocol/adcp-client-python/issues/1550)) ([41c2be7](https://github.com/adcontextprotocol/adcp-client-python/commit/41c2be73e6851264f71edbab13fcd801d2a94454)), closes [#1383](https://github.com/adcontextprotocol/adcp-client-python/issues/1383) [#1493](https://github.com/adcontextprotocol/adcp-client-python/issues/1493)
* **reporting:** answer unreadable exact revision reads with SERVICE_UNAVAILABLE ([#1471](https://github.com/adcontextprotocol/adcp-client-python/issues/1471)) ([623b2c1](https://github.com/adcontextprotocol/adcp-client-python/commit/623b2c1603d2c59dc3d5429f7e44c469a3550fcb))
* **reporting:** classify pending status and owed history as transient, unresolved references as REFERENCE_NOT_FOUND ([#1631](https://github.com/adcontextprotocol/adcp-client-python/issues/1631)) ([a2ec81c](https://github.com/adcontextprotocol/adcp-client-python/commit/a2ec81c0679042c0a3cb0a0779d03df53311e174)), closes [#1618](https://github.com/adcontextprotocol/adcp-client-python/issues/1618)
* **reporting:** keep feed consumer checkpoints forward-only ([#1515](https://github.com/adcontextprotocol/adcp-client-python/issues/1515)) ([0de3f57](https://github.com/adcontextprotocol/adcp-client-python/commit/0de3f57c7e3a434c6d774e880663ca8c4908841c)), closes [#1509](https://github.com/adcontextprotocol/adcp-client-python/issues/1509)
* **reporting:** keep retention moving past stuck work and make it visible ([#1482](https://github.com/adcontextprotocol/adcp-client-python/issues/1482)) ([4623104](https://github.com/adcontextprotocol/adcp-client-python/commit/462310439d05b92cdfe510b9aac571a8a9f28f0c))
* **reporting:** name the cause of a reporting startup failure ([a202a3c](https://github.com/adcontextprotocol/adcp-client-python/commit/a202a3cbeb41ce6f89dcac8db943a0a0f9d72da3)), closes [#1561](https://github.com/adcontextprotocol/adcp-client-python/issues/1561)
* **reporting:** reject a change page that crossed a concurrent prune ([#1516](https://github.com/adcontextprotocol/adcp-client-python/issues/1516)) ([73d1261](https://github.com/adcontextprotocol/adcp-client-python/commit/73d12611effa9adeb8a588992428a60864e6a006)), closes [#1508](https://github.com/adcontextprotocol/adcp-client-python/issues/1508)
* **reporting:** truncate account feed pages at the first in-flight change and match JS backoff ([#1483](https://github.com/adcontextprotocol/adcp-client-python/issues/1483)) ([21f4216](https://github.com/adcontextprotocol/adcp-client-python/commit/21f4216addc5e39f30b076288889b57f8d1cb455))
* **server:** advertise compact output schemas so discovery is servable ([#1507](https://github.com/adcontextprotocol/adcp-client-python/issues/1507)) ([d908aaa](https://github.com/adcontextprotocol/adcp-client-python/commit/d908aaa98caa88e5b0cd992037eb5010dc009da1))
* **server:** collect stranded defs, memoize the escape hatch, soften a claim ([#1513](https://github.com/adcontextprotocol/adcp-client-python/issues/1513)) ([fc285b0](https://github.com/adcontextprotocol/adcp-client-python/commit/fc285b057406f0e715412d1d53bb86a281503fb2)), closes [#1507](https://github.com/adcontextprotocol/adcp-client-python/issues/1507)
* **server:** mirror a raised AdcpError into the payload errors array ([#1592](https://github.com/adcontextprotocol/adcp-client-python/issues/1592)) ([cd0319b](https://github.com/adcontextprotocol/adcp-client-python/commit/cd0319b57d27ab8bbb06ddb091537645dadf887b)), closes [#1558](https://github.com/adcontextprotocol/adcp-client-python/issues/1558)
* **signing:** match standard Web Bot Auth, and finish the library migration ([#1537](https://github.com/adcontextprotocol/adcp-client-python/issues/1537)) ([09db189](https://github.com/adcontextprotocol/adcp-client-python/commit/09db1893c7b45ca2ca07d6a8db90bb59f05ec089))
* **signing:** use only the directory keys with a valid signature ([#1544](https://github.com/adcontextprotocol/adcp-client-python/issues/1544)) ([56d5e73](https://github.com/adcontextprotocol/adcp-client-python/commit/56d5e7329ff8437933c9cc720520fb78d8427881))
* **signing:** work with http-sf 1.5.0 and http-message-signatures 2.2.0 ([#1568](https://github.com/adcontextprotocol/adcp-client-python/issues/1568)) ([cf97bd2](https://github.com/adcontextprotocol/adcp-client-python/commit/cf97bd26253fcae0c59573bcf33f6f9fb138ee5c))
* **sync:** inherit generated fields on the identity facades and skip the retired generated_poc alias test ([7d8b043](https://github.com/adcontextprotocol/adcp-client-python/commit/7d8b0439e3165ce5d0107a9ba97ae867751bf708))
* **targeting:** bridge package forecast request inputs ([#1598](https://github.com/adcontextprotocol/adcp-client-python/issues/1598)) ([7cd667f](https://github.com/adcontextprotocol/adcp-client-python/commit/7cd667f9e134d958aadffadef1420d0c91c941ef))
* **tasks:** echo the poll's own context on tasks/get ([#1599](https://github.com/adcontextprotocol/adcp-client-python/issues/1599)) ([f1f7593](https://github.com/adcontextprotocol/adcp-client-python/commit/f1f75930152510de374d98bd286f2462af2100bb)), closes [#1574](https://github.com/adcontextprotocol/adcp-client-python/issues/1574)
* **testing:** stop build_all_models hanging after a generated_poc alias import ([#1626](https://github.com/adcontextprotocol/adcp-client-python/issues/1626)) ([6f61234](https://github.com/adcontextprotocol/adcp-client-python/commit/6f61234cc2717e5e9cff2a824b28d3eb480af6f8)), closes [#1619](https://github.com/adcontextprotocol/adcp-client-python/issues/1619)
* **types:** allow assignment-only creative syncs ([81c2a8b](https://github.com/adcontextprotocol/adcp-client-python/commit/81c2a8b2b0fb221fff3d5d8ddcb96c673b9fbe68)), closes [#1545](https://github.com/adcontextprotocol/adcp-client-python/issues/1545)
* **types:** drop the empty-model arm codegen emits beside a constrained array ([#1658](https://github.com/adcontextprotocol/adcp-client-python/issues/1658)) ([adaf29b](https://github.com/adcontextprotocol/adcp-client-python/commit/adaf29bcb040860d8d4047741735002ea527016f)), closes [#1616](https://github.com/adcontextprotocol/adcp-client-python/issues/1616)
* **types:** generate the open asset unions, and derive the vocabulary they route by ([#1501](https://github.com/adcontextprotocol/adcp-client-python/issues/1501)) ([30a72ee](https://github.com/adcontextprotocol/adcp-client-python/commit/30a72ee2a409bccb53fe961816584bdea2518f70))
* **types:** inherit the generated constraints on the canonical creatives field ([#1548](https://github.com/adcontextprotocol/adcp-client-python/issues/1548)) ([69a0f6b](https://github.com/adcontextprotocol/adcp-client-python/commit/69a0f6b9525b400b17b25c1b18294a4650c56afb))
* **types:** inherit the generated creatives ceiling on PackageRequest ([#1579](https://github.com/adcontextprotocol/adcp-client-python/issues/1579)) ([6f13ce0](https://github.com/adcontextprotocol/adcp-client-python/commit/6f13ce07e69bc24de23ce63b97958875f6866cc7))
* **types:** inherit the generated field on every hand-written redeclaration ([#1625](https://github.com/adcontextprotocol/adcp-client-python/issues/1625)) ([6e0ed68](https://github.com/adcontextprotocol/adcp-client-python/commit/6e0ed688e16c3be94fb117fef5157b4cda08a136))
* **types:** leave unset optional fields off the wire from any parent ([#1591](https://github.com/adcontextprotocol/adcp-client-python/issues/1591)) ([1086cd9](https://github.com/adcontextprotocol/adcp-client-python/commit/1086cd90f70e760873b445f15db5cdcb0d8aeeed)), closes [#1587](https://github.com/adcontextprotocol/adcp-client-python/issues/1587)
* **types:** model macro_resolution_capabilities on Format ([#1505](https://github.com/adcontextprotocol/adcp-client-python/issues/1505)) ([eb66de8](https://github.com/adcontextprotocol/adcp-client-python/commit/eb66de84c7445abe0de185947d886290b08eb14f))
* **types:** preserve custom targeting validation errors ([#1484](https://github.com/adcontextprotocol/adcp-client-python/issues/1484)) ([275e520](https://github.com/adcontextprotocol/adcp-client-python/commit/275e520822eaa280f28965ade8e20085f78cfd57))
* **types:** refuse a JSON null on reporting_webhook.operation_id too ([#1570](https://github.com/adcontextprotocol/adcp-client-python/issues/1570)) ([9e238f3](https://github.com/adcontextprotocol/adcp-client-python/commit/9e238f34f75870d4d27b07156e26093a11b30151))
* **webhooks:** echo reporting_webhook.operation_id on scheduled delivery reports ([#1552](https://github.com/adcontextprotocol/adcp-client-python/issues/1552)) ([0bac033](https://github.com/adcontextprotocol/adcp-client-python/commit/0bac033511d5b73908f2720d670b84a2642d2dba)), closes [#1092](https://github.com/adcontextprotocol/adcp-client-python/issues/1092)
* **webhooks:** send PgWebhookDeliverySupervisor task webhooks and deliver the ones already stuck in the queue ([#1651](https://github.com/adcontextprotocol/adcp-client-python/issues/1651)) ([83a2fe3](https://github.com/adcontextprotocol/adcp-client-python/commit/83a2fe37e8517950c4aa465ad0d5b92a955bf16c))


### Performance Improvements

* **types:** reduce canonical creative serialization overhead ([#1521](https://github.com/adcontextprotocol/adcp-client-python/issues/1521)) ([bde770b](https://github.com/adcontextprotocol/adcp-client-python/commit/bde770b76ab9c07fd6e8bb11394dd868ddb09984))


### Reverts

* move experimental AdCP 3.3 identity from main to next ([#1534](https://github.com/adcontextprotocol/adcp-client-python/issues/1534)) ([1e6d4b9](https://github.com/adcontextprotocol/adcp-client-python/commit/1e6d4b99b5340a5862e2429425354a1b70c27e48))
