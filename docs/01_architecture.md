# System Architecture

```

```
                    Binance REST API
                           │
                           ▼
                  Python Poller
                           │
                           ▼
                 MinIO Object Storage
                           │
                           ▼
                  Databricks Compute
                           │
          Bronze → Silver → Gold
                           │
                           ▼
                    PostgreSQL
                           │
                           ▼
                  Power BI Dashboard
```

---

## Component Description

### Binance

Source system.

Provides OHLCV market data.

---

### Python Poller

Responsible for

- REST API calls
- Retry
- Logging
- Save raw JSON

---

### MinIO

Landing Zone.

Stores immutable raw JSON.

Acts as an S3-compatible Object Storage.

---

### Databricks

Processing Engine.

Responsibilities

- Auto Loader
- Delta Lake
- Data Transformation
- Feature Engineering

---

### PostgreSQL

Serving Layer.

Provides structured data for downstream applications.

---

### Power BI

Visualization Layer.

Displays market statistics and KPIs.