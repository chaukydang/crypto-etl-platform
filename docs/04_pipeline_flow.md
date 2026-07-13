# Pipeline Flow

```

```
REST API

↓

Python Poller

↓

Landing (MinIO)

↓

Auto Loader

↓

Bronze

↓

Silver

↓

Gold

↓

PostgreSQL

↓

Power BI
```

---

## Pipeline Schedule

Python Poller

Every 1 minute

↓

Airflow DAG

Every 5 minutes

↓

Bronze

↓

Silver

↓

Gold

---

## Data Freshness

Target

≤ 5 minutes

---

## Future Improvements

- Kafka

- WebSocket

- Streaming

- ML Pipeline

- Feature Store