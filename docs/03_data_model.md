# Data Model

## Landing

Raw JSON files

```
landing/

    BTCUSDT/

        2026/

            07/

                10/

                    btc_20260710_180001.json
```

---

## Bronze

| Column              | Type      |
|---------------------|-----------|
| raw_json            | STRING    |
| ingestion_timestamp | TIMESTAMP |
| source_file         | STRING    |

---

## Silver

| Column    | Type      |
|---------  |--------   |
| symbol    | STRING    |
| open_time | TIMESTAMP |
| open      | DOUBLE    |
| high      | DOUBLE    |
| low       | DOUBLE    |
| close     | DOUBLE    | 
| volume    | DOUBLE    |

Primary Key

(symbol, open_time)

---

## Gold

### market_1m

OHLCV

---

### market_5m

Aggregated OHLCV

---

### market_features

- SMA 10
- SMA 20
- Return
- Rolling Volatility