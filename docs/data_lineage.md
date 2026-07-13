# Data Lineage — Crypto Market Data Platform

## Sơ đồ tổng quan

```mermaid
flowchart TD
    A[Binance REST API<br/>klines endpoint] -->|REST polling ~vài phút/lần| B[Landing<br/>MinIO / Databricks Volumes<br/>raw JSON, immutable]
    B -->|Auto Loader<br/>parse positional array -> named fields| C[Bronze<br/>bronze.klines<br/>Delta, append-only]
    C -->|Validate + Dedup + MERGE INTO<br/>ROW_NUMBER by _ingested_at| D[Silver<br/>silver.klines<br/>Delta, canonical source of truth]
    D -->|Rename cols cho BI| E1[Gold<br/>gold.ohlcv_1m]
    D -->|Aggregate 5 phut| E2[Gold<br/>gold.ohlcv_5m]
    D -->|Aggregate 1 gio| E3[Gold<br/>gold.ohlcv_1h]
    D -->|Window function<br/>return/SMA/volatility| E4[Gold<br/>gold.features]
    E1 --> F[Serving<br/>PostgreSQL]
    E2 --> F
    E3 --> F
    E4 --> F
    F --> G[Power BI<br/>Dashboard]

    B -.->|Validation fail| X[Bucket error<br/>MinIO - quarantine]
    C -.-> X

    classDef landing fill:#e8e8e8,stroke:#666
    classDef bronze fill:#cd9575,stroke:#8b5a2b,color:#fff
    classDef silver fill:#c0c0c0,stroke:#666
    classDef gold fill:#ffd700,stroke:#b8860b
    classDef serving fill:#87ceeb,stroke:#4682b4
    classDef error fill:#ff6b6b,stroke:#c0392b,color:#fff

    class B landing
    class C bronze
    class D silver
    class E1,E2,E3,E4 gold
    class F,G serving
    class X error
```

## Chi tiết từng bước

### Landing → Bronze

| | |
|---|---|
| **Transform** | Parse mảng vị trí (positional array) từ `raw_response` thành field có tên. Loại bỏ field `ignore` (index 11, không mang giá trị nghiệp vụ). Giá/volume **giữ nguyên string**. |
| **Validation** | Không có validation nghiệp vụ — chỉ ràng buộc kỹ thuật (audit columns không null). |
| **Lineage** | Mỗi dòng Bronze giữ `_source_file` trỏ đúng file Landing gốc. |
| **Owner** | Data Engineering (ingestion + Auto Loader job) |
| **Công nghệ** | Databricks Auto Loader (`cloudFiles`), chế độ directory listing |

### Bronze → Silver

| | |
|---|---|
| **Transform** | Convert `open_time`/`close_time` (epoch ms) → `timestamp`. Convert giá/volume (string) → `decimal(18,8)`/`decimal(24,8)`. |
| **Validation** | 6 rule nghiệp vụ (xem `docs/contracts/silver_contract.md`) — high/low hợp lệ, volume không âm, thời gian hợp lệ, không null field lõi. |
| **Deduplication** | `ROW_NUMBER() OVER (PARTITION BY symbol, open_time ORDER BY _ingested_at DESC) = 1` |
| **Lineage** | `_bronze_source_file` kế thừa từ `_source_file` của Bronze. |
| **Owner** | Data Engineering (Silver transformation job, MERGE INTO) |
| **Rejected records** | Ghi vào bucket `error` (MinIO), kèm lý do fail rule nào. |

### Silver → Gold

| | |
|---|---|
| **Transform** | `ohlcv_1m`: đổi tên cột (`open`→`open_price`,...). `ohlcv_5m`/`ohlcv_1h`: aggregate theo cửa sổ thời gian (first/last/max/min/sum). `features`: Window Function tính return/SMA/volatility. |
| **Validation** | Không validate lại (Silver đã là nguồn sự thật đã validate) — chỉ có business logic aggregation. |
| **Lineage** | Không cần audit column trace ngược từng dòng Silver (vì Gold là aggregate 1-nhiều hoặc toàn bộ Silver) — truy vết bằng cách join lại `symbol` + khoảng thời gian nếu cần debug. |
| **Owner** | Data Engineering (Gold transformation job), phối hợp với Analytics khi thêm feature mới. |

### Gold → Serving → Dashboard

| | |
|---|---|
| **Transform** | Export Delta table → PostgreSQL (JDBC write, batch job qua Airflow). |
| **Validation** | Kiểm tra row count khớp giữa Gold và Postgres sau mỗi lần export (implement ở Phase 9/10). |
| **Lineage** | Bảng Postgres đặt tên trùng với Gold table để dễ trace ngược (`ohlcv_1m`, `ohlcv_5m`, `ohlcv_1h`, `features`). |
| **Owner** | Data Engineering (export job) → BI/Analytics (dashboard Power BI). |