---
"adcp": patch
---

Answer a legacy reporting cursor or `changes_after` checkpoint with
`INVALID_CHECKPOINT`, correctable, on every reporting mount. A decisioning
platform returned a generic `INTERNAL_ERROR`, and the receipt handler's
`revision` view returned `REPORTING_FEED_STORAGE_UNAVAILABLE`. The refusal now
names the rejected field, and its `ADCPTaskError.errors` entry is an `Error`
model. A refusal raised with mapping entries keeps its code and stated recovery
on a decisioning platform.
