---
"adcp": patch
"adcp-reporting-storage": patch
---

Settle out-of-flight reporting constituents as not owed, and retain each revision's
coverage classification in the reporting ledger. The frozen obligation coverage
remains unchanged. The `next` release line uses Release Please; the conventional
PR title controls the published version.

The shared reporting storage contract advances to 6. Raise the storage
package's `adcp` floor to 10.4.3 in the release PR before publishing storage:
the source tree still declares adcp 10.4.2 until Release Please versions it.
