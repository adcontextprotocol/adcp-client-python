# Changelog

## Unreleased

* **reporting-storage:** Defer PostgreSQL deadline sweeps after bounded retries on a busy account. Report deferrals and the age of the oldest due checkpoint, including leased work.
* **reporting-storage:** Batch PostgreSQL checkpoint reads and updates to reduce account lock waits during reporting status projection and deadline sweeps.

## [0.1.0-beta.6](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.5...adcp-reporting-storage-v0.1.0-beta.6) (2026-12-16)


### Bug Fixes

* **reporting-storage:** batch status checkpoint updates under the account lock ([#2099](https://github.com/adcontextprotocol/adcp-client-python/issues/2099)) ([97b1a41](https://github.com/adcontextprotocol/adcp-client-python/commit/97b1a41724cecbcea993af7e3e2886dfae0ea433))
* **reporting-storage:** defer deadline sweeps on busy account locks ([#2104](https://github.com/adcontextprotocol/adcp-client-python/issues/2104)) ([4b60576](https://github.com/adcontextprotocol/adcp-client-python/commit/4b605766bac9c6a00222d5d32275d13543a90f7f))
* **reporting:** keep snapshot finality source-owned ([e58a00f](https://github.com/adcontextprotocol/adcp-client-python/commit/e58a00ffbf26593bfe01bee8e012a7811b2d80d8))
* **reporting:** keep snapshot finality source-owned ([1f85f4a](https://github.com/adcontextprotocol/adcp-client-python/commit/1f85f4a887f8f76a916ca7897d47616c010b3787))
* **reporting:** stop superseded obligations at cutover ([#2081](https://github.com/adcontextprotocol/adcp-client-python/issues/2081)) ([1edae3f](https://github.com/adcontextprotocol/adcp-client-python/commit/1edae3fb5af878b78b7250cbb9127af2df60c6cf))
* **reporting:** suppress unchanged revisions and require stable close evidence ([881607b](https://github.com/adcontextprotocol/adcp-client-python/commit/881607bc43275d08b7d420482c1ea335306a66f7))
* **reporting:** suppress unchanged revisions and require stable close evidence ([885af86](https://github.com/adcontextprotocol/adcp-client-python/commit/885af86b3881ef62cfbd1bd544dbf5c35351d549))

## [0.1.0-beta.5](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.4...adcp-reporting-storage-v0.1.0-beta.5) (2026-11-08)


### Features

* **reporting-storage:** accept 255 character row binding IDs and credential refs ([#1828](https://github.com/adcontextprotocol/adcp-client-python/issues/1828)) ([6bb34df](https://github.com/adcontextprotocol/adcp-client-python/commit/6bb34df00821e11f03aed2a018a0c5a6ccab3cdf))
* **reporting-storage:** collect orphaned row objects by listing with a clone fence ([#1835](https://github.com/adcontextprotocol/adcp-client-python/issues/1835)) ([e004f1b](https://github.com/adcontextprotocol/adcp-client-python/commit/e004f1bc55eff3bc32065a9c785f451af3813f79))
* **reporting-storage:** order the account change feed by xid and seq ([#1827](https://github.com/adcontextprotocol/adcp-client-python/issues/1827)) ([4449bc9](https://github.com/adcontextprotocol/adcp-client-python/commit/4449bc94cdd47900f39e15f5e99a35a9699d0c30))


### Bug Fixes

* **reporting-storage:** let 0.1.x run on an expanded ledger until it is contracted ([#1867](https://github.com/adcontextprotocol/adcp-client-python/issues/1867)) ([915a836](https://github.com/adcontextprotocol/adcp-client-python/commit/915a8369de443aa8d0a0965753a240d843995f18)), closes [#1856](https://github.com/adcontextprotocol/adcp-client-python/issues/1856)
* **reporting-storage:** refuse a ledger upgraded to storage contract 2 with the real remedy ([#1857](https://github.com/adcontextprotocol/adcp-client-python/issues/1857)) ([5eebb53](https://github.com/adcontextprotocol/adcp-client-python/commit/5eebb5386fd09ac23e9727587cc9413ef24fa0af))


### Performance Improvements

* **reporting-storage:** drop the per-object advisory lock where nothing pairs on it ([#1836](https://github.com/adcontextprotocol/adcp-client-python/issues/1836)) ([536b8f8](https://github.com/adcontextprotocol/adcp-client-python/commit/536b8f870f518e7ceab3c7a1d64aa0b229b75e8e))

## [0.1.0-beta.4](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.3...adcp-reporting-storage-v0.1.0-beta.4) (2026-10-25)


### docs

* **reporting-storage:** note that 0.1.0b2 and 0.1.0b3 were not published ([#1602](https://github.com/adcontextprotocol/adcp-client-python/issues/1602)) ([0479d7d](https://github.com/adcontextprotocol/adcp-client-python/commit/0479d7d4060302ac06d32ce0f264f3d70b9a4d6f))

## [0.1.0-beta.3](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.2...adcp-reporting-storage-v0.1.0-beta.3) (2026-10-25)


### Bug Fixes

* **reporting-storage:** surface ownership migration errors from startup ([51365c9](https://github.com/adcontextprotocol/adcp-client-python/commit/51365c9715c3b74c11b3353991525af93d04f392))

## [0.1.0-beta.2](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.1...adcp-reporting-storage-v0.1.0-beta.2) (2026-10-24)


### Features

* **reporting-storage:** let the Postgres service factory build a subclass ([dad5e8d](https://github.com/adcontextprotocol/adcp-client-python/commit/dad5e8d9668e0ebd3ced406780e659b42ee22001)), closes [#1588](https://github.com/adcontextprotocol/adcp-client-python/issues/1588)

## [0.1.0-beta.1](https://github.com/adcontextprotocol/adcp-client-python/compare/adcp-reporting-storage-v0.1.0-beta.0...adcp-reporting-storage-v0.1.0-beta.1) (2026-10-24)


### ⚠ BREAKING CHANGES

* **reporting:** the PostgreSQL reporting stores, the row storage providers, the change feed, the ownership-migration helpers and `ReliableReportingService.postgres` leave `adcp`; install `adcp-reporting-storage[pg]` (plus `gcs`/`s3`/`azure`) and import them from `adcp_reporting_storage`. The `adcp[reporting-gcs]`, `[reporting-s3]` and `[reporting-azure]` extras are removed. See docs/reporting-storage-package-migration.md.

### Features

* **reporting:** ship the Reliable Reporting storage as adcp-reporting-storage ([#1557](https://github.com/adcontextprotocol/adcp-client-python/issues/1557)) ([d59eee9](https://github.com/adcontextprotocol/adcp-client-python/commit/d59eee9da4d246557bfacf42119729e1d68e78a7))


### Bug Fixes

* **reporting-storage:** require the adcp release that contains the split ([#1577](https://github.com/adcontextprotocol/adcp-client-python/issues/1577)) ([a2315b7](https://github.com/adcontextprotocol/adcp-client-python/commit/a2315b79d31bf257b42fb09d9140abc66fce604b))

## Changelog

## Unreleased

### Features

* **reporting-storage:** first release. The PostgreSQL ledger, reconciliation,
  materializer, receipt, feed, projection, production, outbox, status, inline
  storage and buyer submission stores, the chunked row storage with its
  filesystem, Google Cloud Storage, Amazon S3 and Azure Blob providers, the
  host change feed, period retirement, row migration and the caller-ownership
  migration helpers, moved here from `adcp.reporting` (adcp-client-python#1510).
