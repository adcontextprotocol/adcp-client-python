---
"adcp": patch
---

Restart a reporting status walk, within `max_snapshot_restarts`, when the seller
refuses a cursor from that walk with `CURSOR_SNAPSHOT_MISMATCH`, as happens when
two server versions serve one walk. A mismatch that outlasts the limit raises
`SNAPSHOT_CHANGED`. `reconcile_reporting` raises `RECEIPT_READBACK_FAILED` when
receipts were recorded but reading the ledger back failed, so callers retry the
read rather than the submit.
