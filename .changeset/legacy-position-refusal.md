---
"adcp": patch
---

Answer a legacy reporting cursor or `changes_after` checkpoint with
`INVALID_CHECKPOINT`, correctable, on every reporting mount. A decisioning
platform returned a generic `INTERNAL_ERROR`, and the receipt handler's
`revision` view returned `REPORTING_FEED_STORAGE_UNAVAILABLE`. The refusal now
names the rejected field, and its `ADCPTaskError.errors` entry is an `Error`
model. A refusal raised with mapping entries keeps its code and stated recovery
on a decisioning platform. The materializer reports a legacy source row cursor
as `SOURCE_INVALID`.

A receipt handler mounted on its own now sends the same recovery hint as the
installed and production mounts: `transient` for a temporary storage failure,
`correctable` for a rejected request or cursor, `terminal` for the rest. Without
a hint, buyers read every refusal as `terminal` and stopped retrying. A core
installation answers a `ReportingReceiptError` from its receipt handler with
that code and hint instead of a generic tool failure, and a decisioning platform
now serves `sync_reporting_receipts`, which failed on every request.

A failure in the seller's account resolver is no longer `UNAUTHORIZED` on the
production mount. A storage or connection error, or any other error that is not a
refusal, answers with the task's temporary storage code, `transient`, and none of
the resolver's text. A refusal stays `UNAUTHORIZED`, `terminal`, there and on a
receipt handler mounted on its own: `ReportingReceiptError("UNAUTHORIZED")`, an
`AdcpError` that is not `transient`, `LookupError`, `ValueError`, `TypeError`,
and a `PermissionError` without an `errno`. Raise
`ReportingReceiptError("UNAUTHORIZED")` for an unknown or denied account.
