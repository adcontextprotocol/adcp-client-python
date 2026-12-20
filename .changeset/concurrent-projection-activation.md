---
"adcp-reporting-storage": patch
---

Recognize a PostgreSQL reporting baseline completed by a concurrent worker
during activation. An idle projection turn still defers activation if the
baseline remains incomplete.
