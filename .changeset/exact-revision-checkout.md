---
"adcp-reporting-storage": patch
---

Keep a connection available for exact revision reads and continuation pages
when full reporting snapshots, walk saves and standalone latest-period closes
share a PostgreSQL pool with multiple connections. Each operation shares its
existing checkout budget between waiting for capacity and acquiring a connection.

Reduce event-loop stalls during reporting status projection by sending the
worker an encoded boundary and returning only the changes needed for commit.
