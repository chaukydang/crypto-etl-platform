# Architecture Decision Records

---

# ADR-001

Decision

Use Binance REST API instead of WebSocket.

Reason

The current goal is learning ETL/ELT rather than real-time streaming.

Trade-off

Pros

- Simple
- Easy to debug
- Easier rate-limit management

Cons

- Higher latency

Future

Replace REST with WebSocket + Kafka.

---

# ADR-002

Decision

Use MinIO instead of Databricks Volumes.

Reason

Closer to production architecture.

Allows easy migration to AWS S3.

---

# ADR-003

Decision

Use Apache Airflow for orchestration.

Reason

Industry standard.

Can orchestrate services outside Databricks.

---

# ADR-004

Decision

Use Delta Lake.

Reason

Support

- ACID
- MERGE
- Time Travel
- Schema Evolution

Better fit for Databricks ecosystem.

---

# ADR-005

Decision

Adopt Medallion Architecture.

Reason

Separate

Raw

↓

Clean

↓

Business-ready

Improve maintainability.