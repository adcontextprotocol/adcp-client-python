# Changelog

## Unreleased

* **reporting-storage:** Prune expired status walks and saved pages in separately committed, skip-locked batches with bounded lock, statement and pass timeouts. Reject pruning inside caller transactions without changing their SQL settings, and report row or time limits reached. Buyer requests do not delete expired walks.
* **reporting-storage:** Release status snapshot and walk connections before account decoding and serialization; fail busy status checkouts promptly with a retryable error.
* **reporting-storage:** Decode status JSON and prepare baseline projections off the event loop, preserve checkpoint-only placeholders, and retain bounded projection capacity until timed-out fallback work finishes.
* **reporting-storage:** Defer lifecycle settlement after producer ledger commits and keep captured status preparation off the event loop.
* **reporting-storage:** Limit each status readiness pool checkout to one second or the pool’s shorter timeout. When the pool is busy, capability discovery omits the optional status notification claim.
* **reporting-storage:** Decode account status snapshots off the event loop during obligation commits, keeping status settlement in the same transaction.
* **reporting-storage:** Record bounded acquisition subphase timings and execution locations in the producer timing event.
* **reporting-storage:** Isolate status projection CPU in a reusable, bounded worker process so async service endpoints remain responsive during large fanouts and recover from wedged projections.
* **reporting-storage:** Defer PostgreSQL deadline sweeps after bounded retries on a busy account. Report deferrals and the age of the oldest due checkpoint, including leased work.
* **reporting-storage:** Batch PostgreSQL checkpoint updates so projection and deadline sweeps spend less time holding the account lock while producers and consumer status writers wait.

## [0.2.0-beta.36](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.35...adcp-reporting-storage-v0.2.0-beta.36) (2027-01-02)


### Bug Fixes

* **reporting-storage:** batch baseline checkpoint updates under the account lock ([#2182](https://github.com/adcontextprotocol/adcp-client-python/issues/2182)) ([ab6516e](https://github.com/adcontextprotocol/adcp-client-python/commit/ab6516edc1c9f313fb761cc8801acc4aa5b0f1c0))
* **reporting:** amortize consumer status projection across bounded chunks ([c967880](https://github.com/adcontextprotocol/adcp-client-python/commit/c967880f256a59f4a468387f3d1ab1d79f7a0d2a))
* **reporting:** bound large status batches with planned writes ([fcaf50e](https://github.com/adcontextprotocol/adcp-client-python/commit/fcaf50e12e2b97bd31162e0fc5725eec881ec885))
* **reporting:** persist status walks in compressed pages ([#2173](https://github.com/adcontextprotocol/adcp-client-python/issues/2173)) ([f4d9759](https://github.com/adcontextprotocol/adcp-client-python/commit/f4d97598d436ec844f90d867858968b67f8c3157))
* **reporting:** plan consumer status projection off lock ([a2fe01f](https://github.com/adcontextprotocol/adcp-client-python/commit/a2fe01f391c58b96da1f5ca9d55c7d4c9d8cc5f7))
* **reporting:** plan consumer status projection off lock ([09ff15e](https://github.com/adcontextprotocol/adcp-client-python/commit/09ff15ef8531e9ac6a9a4a9aeb2bd36cb9d88b35))
* **reporting:** require psycopg 3.3.7 so a cancelled status batch stays retryable ([#2183](https://github.com/adcontextprotocol/adcp-client-python/issues/2183)) ([0009f19](https://github.com/adcontextprotocol/adcp-client-python/commit/0009f190a36cd12927c8575e896d1d305d669155))
* **reporting:** reserve status read capacity during consumer ingests ([#2172](https://github.com/adcontextprotocol/adcp-client-python/issues/2172)) ([b0cead5](https://github.com/adcontextprotocol/adcp-client-python/commit/b0cead51979217f9632d55975b99a8447aab5963))
* **reporting:** reuse the verified account lock for planned statuses ([a14dd74](https://github.com/adcontextprotocol/adcp-client-python/commit/a14dd747a32f358863bd9c0cb13e32837819484d))
* **reporting:** scope projection identities to caller ([6f8e84a](https://github.com/adcontextprotocol/adcp-client-python/commit/6f8e84a5153eba9a94fcead2d020d17cf981b3ae))
* **reporting:** surface snapshot-held change feeds ([#2176](https://github.com/adcontextprotocol/adcp-client-python/issues/2176)) ([6657bab](https://github.com/adcontextprotocol/adcp-client-python/commit/6657babe4a8354a8d88c7efbce1a43c0f8081d69))


### Performance Improvements

* **reporting:** reduce cold snapshot JSON conversion ([#2174](https://github.com/adcontextprotocol/adcp-client-python/issues/2174)) ([2df8502](https://github.com/adcontextprotocol/adcp-client-python/commit/2df850293e2639186dbe20a540627c7f8be6f111))
* **reporting:** reduce cold status first-page latency ([#2177](https://github.com/adcontextprotocol/adcp-client-python/issues/2177)) ([bb8c535](https://github.com/adcontextprotocol/adcp-client-python/commit/bb8c535d9a1990994363236e89f0f8bf2a5b37a8))

## [0.2.0-beta.35](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.34...adcp-reporting-storage-v0.2.0-beta.35) (2026-12-21)


### Bug Fixes

* **reporting-storage:** isolate scope expansion and checkpoint decoding in the projection process ([#2163](https://github.com/adcontextprotocol/adcp-client-python/issues/2163)) ([e6f877c](https://github.com/adcontextprotocol/adcp-client-python/commit/e6f877c8594b2e901daba1f8d301938b839f2951))

## [0.2.0-beta.34](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.33...adcp-reporting-storage-v0.2.0-beta.34) (2026-12-21)


### Bug Fixes

* **reporting-storage:** reuse projected scopes when loading status checkpoints ([#2161](https://github.com/adcontextprotocol/adcp-client-python/issues/2161)) ([a6c932a](https://github.com/adcontextprotocol/adcp-client-python/commit/a6c932a7ac72f468388d18c3e5c6c1da03fb023d))

## [0.2.0-beta.33](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.32...adcp-reporting-storage-v0.2.0-beta.33) (2026-12-20)


### Bug Fixes

* **reporting-storage:** require adcp 10.6.0 for storage contract 6 ([#2158](https://github.com/adcontextprotocol/adcp-client-python/issues/2158)) ([e861d23](https://github.com/adcontextprotocol/adcp-client-python/commit/e861d23436349ff6bfb6d7e3a5d62dc55974568b))

## [0.2.0-beta.32](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.31...adcp-reporting-storage-v0.2.0-beta.32) (2026-12-20)


### Features

* **reporting:** settle not-owed coverage in Python producer ([#2095](https://github.com/adcontextprotocol/adcp-client-python/issues/2095)) ([20f4760](https://github.com/adcontextprotocol/adcp-client-python/commit/20f47609145efcbcfe471ba2824e9b8d1b7c8ec2))


### Bug Fixes

* **reporting-storage:** accept baselines completed by a concurrent worker ([#2157](https://github.com/adcontextprotocol/adcp-client-python/issues/2157)) ([f512342](https://github.com/adcontextprotocol/adcp-client-python/commit/f51234219cb46d7742b85bdfd6e29446a8c1b5b1))
* **reporting-storage:** keep pool capacity available for exact revision reads ([#2156](https://github.com/adcontextprotocol/adcp-client-python/issues/2156)) ([9fd9229](https://github.com/adcontextprotocol/adcp-client-python/commit/9fd922921f7c47940fdfea756ed110859b885e95))
* **reporting:** bound producer lock waits for latest-period closes ([#2151](https://github.com/adcontextprotocol/adcp-client-python/issues/2151)) ([368322a](https://github.com/adcontextprotocol/adcp-client-python/commit/368322a031bc08168eec9ef23fdba17502d26d2f))

## [0.2.0-beta.31](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.30...adcp-reporting-storage-v0.2.0-beta.31) (2026-12-19)


### Features

* **reporting:** log status-page render phase timings ([#2145](https://github.com/adcontextprotocol/adcp-client-python/issues/2145)) ([ba5561a](https://github.com/adcontextprotocol/adcp-client-python/commit/ba5561a1c2b7b8c0ab941b11413f8e2ac87b8071))


### Performance Improvements

* **reporting:** project only changed and due outbox scopes ([#2149](https://github.com/adcontextprotocol/adcp-client-python/issues/2149)) ([40cf375](https://github.com/adcontextprotocol/adcp-client-python/commit/40cf375d4bed4d5e9312116043d9232cd5e9b64b))

## [0.2.0-beta.30](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.29...adcp-reporting-storage-v0.2.0-beta.30) (2026-12-19)


### Bug Fixes

* **reporting:** render only the requested status walk page ([#2140](https://github.com/adcontextprotocol/adcp-client-python/issues/2140)) ([6411c23](https://github.com/adcontextprotocol/adcp-client-python/commit/6411c23013f905783293ce1264381642d526d10a))

## [0.2.0-beta.29](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.28...adcp-reporting-storage-v0.2.0-beta.29) (2026-12-18)


### Bug Fixes

* **reporting-storage:** bound status snapshot transfer ([#2139](https://github.com/adcontextprotocol/adcp-client-python/issues/2139)) ([27ab420](https://github.com/adcontextprotocol/adcp-client-python/commit/27ab420ebafc8f5ef588994b20ef4fa29074e21b))
* **reporting-storage:** plan issue escalations off the event loop ([#2134](https://github.com/adcontextprotocol/adcp-client-python/issues/2134)) ([44a4b6c](https://github.com/adcontextprotocol/adcp-client-python/commit/44a4b6c676edf819d8e821fd1d095fb9e40ed0d7))
* **reporting-storage:** release status connections before projection ([#2132](https://github.com/adcontextprotocol/adcp-client-python/issues/2132)) ([37b222f](https://github.com/adcontextprotocol/adcp-client-python/commit/37b222fc3f2ff8a0b9d0484466f4b9c24e417246))

## [0.2.0-beta.28](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.27...adcp-reporting-storage-v0.2.0-beta.28) (2026-12-18)


### Bug Fixes

* **reporting:** close subday obligations before starting publication ([#2126](https://github.com/adcontextprotocol/adcp-client-python/issues/2126)) ([e4e6d8d](https://github.com/adcontextprotocol/adcp-client-python/commit/e4e6d8d9c688a8ad0e30ab5afaa468a9521cd374))
* **reporting:** keep status projection responsive ([#2125](https://github.com/adcontextprotocol/adcp-client-python/issues/2125)) ([87722c8](https://github.com/adcontextprotocol/adcp-client-python/commit/87722c8791f7200e0966d35927ff9a978cef3eac))

## [0.2.0-beta.27](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.26...adcp-reporting-storage-v0.2.0-beta.27) (2026-12-17)


### Bug Fixes

* **reporting:** keep daily production responsive ([#2122](https://github.com/adcontextprotocol/adcp-client-python/issues/2122)) ([7bef559](https://github.com/adcontextprotocol/adcp-client-python/commit/7bef559b3220126eb3d163dfd18831b5423bb96c))

## [0.2.0-beta.26](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.25...adcp-reporting-storage-v0.2.0-beta.26) (2026-12-17)


### Bug Fixes

* **reporting-storage:** bound pool checkout for status capability probes ([#2118](https://github.com/adcontextprotocol/adcp-client-python/issues/2118)) ([a76b33a](https://github.com/adcontextprotocol/adcp-client-python/commit/a76b33a51f86760faecfe311f8d22df5a3189401))
* **reporting-storage:** decode status snapshots off the event loop ([#2114](https://github.com/adcontextprotocol/adcp-client-python/issues/2114)) ([a95b015](https://github.com/adcontextprotocol/adcp-client-python/commit/a95b01513d35ffd2dda6f9ee8c120308327f1a5d))
* **reporting-storage:** defer contended status baselines and projections ([#2111](https://github.com/adcontextprotocol/adcp-client-python/issues/2111)) ([2719cd4](https://github.com/adcontextprotocol/adcp-client-python/commit/2719cd4187ea2540fdf3113c42abb796c00eeb8d))
* **reporting-storage:** isolate status projection CPU ([#2110](https://github.com/adcontextprotocol/adcp-client-python/issues/2110)) ([e30ae9e](https://github.com/adcontextprotocol/adcp-client-python/commit/e30ae9e3a80c5df343fac7bf0522af0e4fdd23e6))


### Performance Improvements

* **reporting:** time producer acquisition subphases ([#2107](https://github.com/adcontextprotocol/adcp-client-python/issues/2107)) ([c7cd6e8](https://github.com/adcontextprotocol/adcp-client-python/commit/c7cd6e8702e77ef6cad9608f2358bec499b6b0a1))

## [0.2.0-beta.25](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.24...adcp-reporting-storage-v0.2.0-beta.25) (2026-12-16)


### Bug Fixes

* **reporting-storage:** batch status checkpoint updates under the account lock ([#2098](https://github.com/adcontextprotocol/adcp-client-python/issues/2098)) ([f1e387e](https://github.com/adcontextprotocol/adcp-client-python/commit/f1e387efb882feb87298da37cf91808e64d3c4bd))
* **reporting-storage:** defer busy account sweeps across prepared commits ([#2105](https://github.com/adcontextprotocol/adcp-client-python/issues/2105)) ([d3bb931](https://github.com/adcontextprotocol/adcp-client-python/commit/d3bb9315b34649870083ad06dde4fc8aa41bbc66))

## [0.2.0-beta.24](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.23...adcp-reporting-storage-v0.2.0-beta.24) (2026-12-14)


### Bug Fixes

* **storage:** keep reporting status walks stable across ledger commits ([#2093](https://github.com/adcontextprotocol/adcp-client-python/issues/2093)) ([52b8685](https://github.com/adcontextprotocol/adcp-client-python/commit/52b868521304a71c868ad6aba05a134edb8349cf))

## [0.2.0-beta.23](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.22...adcp-reporting-storage-v0.2.0-beta.23) (2026-12-14)


### Bug Fixes

* **storage:** require SDK with cutover schedule helper ([#2089](https://github.com/adcontextprotocol/adcp-client-python/issues/2089)) ([92387cb](https://github.com/adcontextprotocol/adcp-client-python/commit/92387cbb3c67698c257d1a179899d8c6102f7ab1))

## [0.2.0-beta.22](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.21...adcp-reporting-storage-v0.2.0-beta.22) (2026-12-14)


### Bug Fixes

* **reporting:** stop superseded obligations at cutover on next ([#2082](https://github.com/adcontextprotocol/adcp-client-python/issues/2082)) ([09d7626](https://github.com/adcontextprotocol/adcp-client-python/commit/09d7626f47785d487a782039a577e8c109983a98))

## [0.2.0-beta.21](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.20...adcp-reporting-storage-v0.2.0-beta.21) (2026-12-13)


### Features

* **reporting:** publish latest closed subday periods ([#2073](https://github.com/adcontextprotocol/adcp-client-python/issues/2073)) ([39e4a88](https://github.com/adcontextprotocol/adcp-client-python/commit/39e4a882c83249157e9bd5c2a2c53bb1b66593f7))

## [0.2.0-beta.20](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.19...adcp-reporting-storage-v0.2.0-beta.20) (2026-12-12)


### Performance Improvements

* **reporting-storage:** persist status walks in one statement ([#2075](https://github.com/adcontextprotocol/adcp-client-python/issues/2075)) ([649e0c5](https://github.com/adcontextprotocol/adcp-client-python/commit/649e0c5b0679c51562795f55d897fcaa6bec4772))

## [0.2.0-beta.19](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.18...adcp-reporting-storage-v0.2.0-beta.19) (2026-12-11)


### Bug Fixes

* **reporting-storage:** scope ledger page candidates in SQL ([#2070](https://github.com/adcontextprotocol/adcp-client-python/issues/2070)) ([a57e519](https://github.com/adcontextprotocol/adcp-client-python/commit/a57e519babe81d223e3649eb3d731285db962435))

## [0.2.0-beta.18](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.17...adcp-reporting-storage-v0.2.0-beta.18) (2026-12-10)


### Bug Fixes

* **reporting-storage:** shorten consumer status lock hold ([#2065](https://github.com/adcontextprotocol/adcp-client-python/issues/2065)) ([2fb5f4e](https://github.com/adcontextprotocol/adcp-client-python/commit/2fb5f4e8321cf5b523b1447f1a134f064ac87ca5))

## [0.2.0-beta.17](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.16...adcp-reporting-storage-v0.2.0-beta.17) (2026-12-10)


### Bug Fixes

* **reporting-storage:** project account status outside account lock ([#2063](https://github.com/adcontextprotocol/adcp-client-python/issues/2063)) ([3047be2](https://github.com/adcontextprotocol/adcp-client-python/commit/3047be2a55c3e3b81019e97d3e04233268c75268))

## [0.2.0-beta.16](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.15...adcp-reporting-storage-v0.2.0-beta.16) (2026-12-09)


### Bug Fixes

* **reporting-storage:** bound provisional producer lock waits ([#2060](https://github.com/adcontextprotocol/adcp-client-python/issues/2060)) ([15276c6](https://github.com/adcontextprotocol/adcp-client-python/commit/15276c6b2fb301c91150c0b8da20bb4a55df0948))
* **reporting:** commit a status unit that outlives its sweeper lease ([#2052](https://github.com/adcontextprotocol/adcp-client-python/issues/2052)) ([0fa72ce](https://github.com/adcontextprotocol/adcp-client-python/commit/0fa72ce7b6ac6126cd4ba83b609f77dc1b0951a0)), closes [#2051](https://github.com/adcontextprotocol/adcp-client-python/issues/2051)

## [0.2.0-beta.15](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.14...adcp-reporting-storage-v0.2.0-beta.15) (2026-12-09)


### Bug Fixes

* **reporting:** point-read exact revision metadata ([#2055](https://github.com/adcontextprotocol/adcp-client-python/issues/2055)) ([8984c02](https://github.com/adcontextprotocol/adcp-client-python/commit/8984c022864a32843cf5a1f4d2350c691848b2c5))

## [0.2.0-beta.14](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.13...adcp-reporting-storage-v0.2.0-beta.14) (2026-12-08)


### Bug Fixes

* **reporting:** skip existing table locks for status walk migration ([#2048](https://github.com/adcontextprotocol/adcp-client-python/issues/2048)) ([7aa6874](https://github.com/adcontextprotocol/adcp-client-python/commit/7aa68748a77ba75f003d9c37f969d98ff86ab11d))

## [0.2.0-beta.13](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.12...adcp-reporting-storage-v0.2.0-beta.13) (2026-12-08)


### Bug Fixes

* **reporting-storage:** bound status notification catch-up ([#2046](https://github.com/adcontextprotocol/adcp-client-python/issues/2046)) ([24e4398](https://github.com/adcontextprotocol/adcp-client-python/commit/24e43985fc53fbb5f09b62475d4738f9da28bc03))
* **reporting-storage:** require SDK 10.3.1 for contract 5 ([#2043](https://github.com/adcontextprotocol/adcp-client-python/issues/2043)) ([bb70855](https://github.com/adcontextprotocol/adcp-client-python/commit/bb7085504864f2a8cfa9d16492c992c60e607a8b))
* **reporting:** correct contract 5 release guidance ([#2042](https://github.com/adcontextprotocol/adcp-client-python/issues/2042)) ([acb46d3](https://github.com/adcontextprotocol/adcp-client-python/commit/acb46d3452dd979bea36baacbb8b8368dba88f38))
* **reporting:** materialize paged status walks ([#2032](https://github.com/adcontextprotocol/adcp-client-python/issues/2032)) ([68940f6](https://github.com/adcontextprotocol/adcp-client-python/commit/68940f6f48010e2469491fa01bde5ff62fc55154))
* **reporting:** prevent account status work from starving publication ([#2039](https://github.com/adcontextprotocol/adcp-client-python/issues/2039)) ([8f628cc](https://github.com/adcontextprotocol/adcp-client-python/commit/8f628cc85f9bc44f5333a284894497df597c0c1a))
* **reporting:** suppress empty first snapshot status notifications ([#2040](https://github.com/adcontextprotocol/adcp-client-python/issues/2040)) ([b91f772](https://github.com/adcontextprotocol/adcp-client-python/commit/b91f77237ea2a7647356b2c83fa9eea3431820b6))

## [0.2.0-beta.12](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.11...adcp-reporting-storage-v0.2.0-beta.12) (2026-12-06)


### Bug Fixes

* **reporting:** correct sub-day grids and snapshot notifications ([#2029](https://github.com/adcontextprotocol/adcp-client-python/issues/2029)) ([5de3260](https://github.com/adcontextprotocol/adcp-client-python/commit/5de32606bcbe4f69cf0183b9a9c0d3fe638d165e))

## [0.2.0-beta.11](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.10...adcp-reporting-storage-v0.2.0-beta.11) (2026-12-06)


### Bug Fixes

* **reporting-storage:** raise the adcp floor to 10.2.0 for storage contract 4 ([#2027](https://github.com/adcontextprotocol/adcp-client-python/issues/2027)) ([628a3d2](https://github.com/adcontextprotocol/adcp-client-python/commit/628a3d28165a1f3cfc809a35de490e8d06796ee6))

## [0.2.0-beta.10](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.9...adcp-reporting-storage-v0.2.0-beta.10) (2026-12-06)


### Features

* **reporting:** support sub-daily reliable reporting ([#2021](https://github.com/adcontextprotocol/adcp-client-python/issues/2021)) ([bd4e331](https://github.com/adcontextprotocol/adcp-client-python/commit/bd4e331218d43e0a8d608642747a063374aaed5b))

## [0.2.0-beta.9](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.8...adcp-reporting-storage-v0.2.0-beta.9) (2026-11-30)


### Bug Fixes

* **reporting:** boot beside running workers without deadlocks, and optionally set aside an unrecoverable generation ([#1993](https://github.com/adcontextprotocol/adcp-client-python/issues/1993)) ([120c985](https://github.com/adcontextprotocol/adcp-client-python/commit/120c985354d64c6c2d9a2c5a5724804ed46e70c6))

## [0.2.0-beta.8](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.7...adcp-reporting-storage-v0.2.0-beta.8) (2026-11-30)


### Bug Fixes

* **reporting-storage:** read status and capability readiness without the account writer lock ([#1987](https://github.com/adcontextprotocol/adcp-client-python/issues/1987)) ([5cecaa6](https://github.com/adcontextprotocol/adcp-client-python/commit/5cecaa61b043430d84f1df73757a3806990d12dd))

## [0.2.0-beta.7](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.6...adcp-reporting-storage-v0.2.0-beta.7) (2026-11-28)


### Features

* **reporting:** resolve live offerings per serving agent ([#1982](https://github.com/adcontextprotocol/adcp-client-python/issues/1982)) ([bdaa362](https://github.com/adcontextprotocol/adcp-client-python/commit/bdaa362b186ee9066d926bdf770e8ef3ae5a5c9d))

## [0.2.0-beta.6](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.5...adcp-reporting-storage-v0.2.0-beta.6) (2026-11-27)


### Features

* **reporting:** port policy-bound official finality to 10.x ([#1960](https://github.com/adcontextprotocol/adcp-client-python/issues/1960)) ([e70d0c1](https://github.com/adcontextprotocol/adcp-client-python/commit/e70d0c1d94e89643233bffab20eaa8bde73d19bc))

## [0.2.0-beta.5](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.4...adcp-reporting-storage-v0.2.0-beta.5) (2026-11-24)


### Features

* **reporting:** notify the adopter when a reporting issue opens, escalates or resolves ([#1875](https://github.com/adcontextprotocol/adcp-client-python/issues/1875)) ([74bbe6f](https://github.com/adcontextprotocol/adcp-client-python/commit/74bbe6facd8c4108e803babc23e979e7b2b5c3a9))
* **reporting:** support reporting scope all_media_buys for sellers ([#1945](https://github.com/adcontextprotocol/adcp-client-python/issues/1945)) ([f386ba7](https://github.com/adcontextprotocol/adcp-client-python/commit/f386ba7fdf35ad7d321e4957059a66ed1f20caf8))


### Bug Fixes

* **release:** let a storage contract bump pass the companion gate ([#1948](https://github.com/adcontextprotocol/adcp-client-python/issues/1948)) ([58116d6](https://github.com/adcontextprotocol/adcp-client-python/commit/58116d6e5fcf2f6687e40c02a8bf8981d7bc98a1)), closes [#1947](https://github.com/adcontextprotocol/adcp-client-python/issues/1947)

## [0.2.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.3...adcp-reporting-storage-v0.2.0-beta.4) (2026-11-08)


### Features

* **reporting-storage:** record issue-lifecycle transitions in a transactional outbox ([#1874](https://github.com/adcontextprotocol/adcp-client-python/issues/1874)) ([502a66f](https://github.com/adcontextprotocol/adcp-client-python/commit/502a66f103b17786606a817c1bea304ecf6f1e29))

## [0.2.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.2...adcp-reporting-storage-v0.2.0-beta.3) (2026-11-08)


### Features

* **reporting-storage:** make the contract-2 ledger upgrade rolling-deploy safe with expand and contract ([#1868](https://github.com/adcontextprotocol/adcp-client-python/issues/1868)) ([32fee89](https://github.com/adcontextprotocol/adcp-client-python/commit/32fee8983a3abfa221e6ad4c884d9355414ff6aa))


### Bug Fixes

* **reporting-storage:** refuse a ledger upgraded to storage contract 2 with the real remedy ([#1857](https://github.com/adcontextprotocol/adcp-client-python/issues/1857)) ([5eebb53](https://github.com/adcontextprotocol/adcp-client-python/commit/5eebb5386fd09ac23e9727587cc9413ef24fa0af))

## [0.2.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.1...adcp-reporting-storage-v0.2.0-beta.2) (2026-11-05)


### Bug Fixes

* **reporting-storage:** check for reporting tables in the current schema only ([#1843](https://github.com/adcontextprotocol/adcp-client-python/issues/1843)) ([65d0c54](https://github.com/adcontextprotocol/adcp-client-python/commit/65d0c54e140aedfe6449d59f9a59a414b63268ac)), closes [#1838](https://github.com/adcontextprotocol/adcp-client-python/issues/1838)

## [0.2.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.2.0-beta.0...adcp-reporting-storage-v0.2.0-beta.1) (2026-11-02)


### Features

* **reporting-storage:** add PostgreSQL stores for reporting subscriptions ([#1724](https://github.com/adcontextprotocol/adcp-client-python/issues/1724)) ([46a1e01](https://github.com/adcontextprotocol/adcp-client-python/commit/46a1e01a65e01d547a22a05a3858709c3309a011)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting-storage:** deliver reporting subscriptions through the PostgreSQL production store ([333772f](https://github.com/adcontextprotocol/adcp-client-python/commit/333772fafca5fc14b6ee6be4d7937757ff3550d3))
* **reporting-storage:** deliver reporting subscriptions through the PostgreSQL production store ([2beb3b2](https://github.com/adcontextprotocol/adcp-client-python/commit/2beb3b24b4947d57598e1a4b37a4db72053fd6b5)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting-storage:** one storage decision with versioned migrations ([c0753d6](https://github.com/adcontextprotocol/adcp-client-python/commit/c0753d6ef5a5794905892668b6b9745fc9f24dd2))
* **reporting-storage:** one storage decision with versioned migrations ([99fe10b](https://github.com/adcontextprotocol/adcp-client-python/commit/99fe10b2c4e7e434040ac53b1fc7fcf3fd8ce780)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** check reporting tasks against the current subscription grant ([d34633c](https://github.com/adcontextprotocol/adcp-client-python/commit/d34633c7945bd8119cf501238aa9f7ac0ce1d9f3))
* **reporting:** deliver reporting subscriptions through production managed delivery ([6015c72](https://github.com/adcontextprotocol/adcp-client-python/commit/6015c72582809c589b3134e98fb0ac5e72ed4c7b))
* **reporting:** hold reporting-subscription owed sets in the PostgreSQL ledger ([4808ee5](https://github.com/adcontextprotocol/adcp-client-python/commit/4808ee59f62d41c4988fefd792262838671a32dc))
* **reporting:** hold reporting-subscription owed sets in the PostgreSQL ledger ([7c080b1](https://github.com/adcontextprotocol/adcp-client-python/commit/7c080b14de722111dca989ba8846a2b33cb4d2dc))
* **reporting:** hold reporting-subscription owed sets in the reporting ledger ([e71bd79](https://github.com/adcontextprotocol/adcp-client-python/commit/e71bd79e31c8b5801057b7e3e9fdbf36dc3f67df))
* **reporting:** hold reporting-subscription owed sets in the reporting ledger ([211c0db](https://github.com/adcontextprotocol/adcp-client-python/commit/211c0db057e90dbf47b142165a930e95b84c64b3))
* **reporting:** mirror the TypeScript SDK's advanced path, engine errors and readback name ([1b8f704](https://github.com/adcontextprotocol/adcp-client-python/commit/1b8f7040b8127584288b940e89d2b62a52f4f763))
* **reporting:** mirror the TypeScript SDK's advanced path, engine errors and readback name ([f5c119d](https://github.com/adcontextprotocol/adcp-client-python/commit/f5c119da9e67ecf85fe071bdef43e26cd4b63742)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting:** read deactivated subscriptions as inactive in coverage ([e840da8](https://github.com/adcontextprotocol/adcp-client-python/commit/e840da86b66f7db94b9afa9e6f5ef398f734cc47))
* **reporting:** serve reporting subscriptions from ReliableReportingService ([f2559ca](https://github.com/adcontextprotocol/adcp-client-python/commit/f2559cadb50f1bb9a0617e051750315925d084b8))
* **reporting:** subscription rows carry account_id and delivery re-checks authority ([e5d1c9a](https://github.com/adcontextprotocol/adcp-client-python/commit/e5d1c9a6974078f8f31921dc7afe4cac4e61372f))


### Bug Fixes

* **reporting-storage:** keep adcp free of imports of the storage distribution ([7dc6905](https://github.com/adcontextprotocol/adcp-client-python/commit/7dc6905e75b8d9c4cc346207dc16faaa43dcb115)), closes [#1695](https://github.com/adcontextprotocol/adcp-client-python/issues/1695)
* **reporting-storage:** upgrade 0.1.0b4/0.2.0b0 ledgers in place and pin the adcp storage contract ([#1763](https://github.com/adcontextprotocol/adcp-client-python/issues/1763)) ([#1787](https://github.com/adcontextprotocol/adcp-client-python/issues/1787)) ([9cce1ff](https://github.com/adcontextprotocol/adcp-client-python/commit/9cce1ff29cc69261824bfb5c422fe7de7ba9a39d))
* **reporting:** admit path_template in the closed reconciliation payload ([801061f](https://github.com/adcontextprotocol/adcp-client-python/commit/801061f6a69cd626a6019b23b83493fabdd63861))
* **reporting:** key status checkpoints by resolved offering ([d490481](https://github.com/adcontextprotocol/adcp-client-python/commit/d49048161de72fe3499da1938ca406a304e278e1))
* **reporting:** key status checkpoints by resolved offering ([9494c95](https://github.com/adcontextprotocol/adcp-client-python/commit/9494c95b56bf93b21a28fbf2b95b97b0d1b4d728))
* **reporting:** repin the reconciliation guard and the public API snapshot ([33a7934](https://github.com/adcontextprotocol/adcp-client-python/commit/33a79343ad98113c919427aa2816f00b8f3b1883))

## [0.2.0-beta.0](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.4...adcp-reporting-storage-v0.2.0-beta.0) (2026-10-27)


### chore

* **reporting-storage:** cut 0.2.0-beta.N pre-releases from next ([dc0928b](https://github.com/adcontextprotocol/adcp-client-python/commit/dc0928bfeb8bf105f7cacbf46b71436964877f00))

## Changelog (next)

The SDK 10 line of `adcp-reporting-storage`, released from `next` as
`0.2.0-beta.N` pre-releases beside `adcp` `10.0.0-beta.N`. The SDK 9 line's
changelog is `CHANGELOG.md`, released from `main`. Release Please appends the
entries below.
