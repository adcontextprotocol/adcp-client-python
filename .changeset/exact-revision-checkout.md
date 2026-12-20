---
"adcp-reporting-storage": patch
---

Keep a connection available for exact revision reads and continuation pages
when full reporting snapshots and walk saves compete for a PostgreSQL pool
with multiple connections. Bulk requests share their existing checkout budget
between waiting for capacity and acquiring a connection.
