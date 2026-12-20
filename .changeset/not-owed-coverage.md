---
"adcp": patch
"adcp-reporting-storage": patch
---

Settle out-of-flight reporting constituents as not owed, and retain each revision's
coverage classification in the reporting ledger. The frozen obligation coverage
remains unchanged. The `next` release line uses Release Please; the conventional
PR title controls the published version.

The shared reporting storage contract advances to 6. Before publishing storage,
set its minimum adcp dependency to the first SDK release of contract 6 in the
release PR. Verify both companion version diagnostics against the release tags.
