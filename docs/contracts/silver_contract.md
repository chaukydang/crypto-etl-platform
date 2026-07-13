# Silver Contract

## Schema

| Column | Type | Nullable | Ghi chú |
|---|---|---|---|
| `symbol` | string | Không | PK part |
| `open_time` | timestamp | Không | PK part, convert từ Bronze `open_time` (epoch ms) |
| `close_time` | timestamp | Không | convert từ Bronze `close_time` |
| `open` | decimal(18,8) | Không | convert từ Bronze `open` (string) |
| `high` | decimal(18,8) | Không | |
| `low` | decimal(18,8) | Không | |
| `close` | decimal(18,8) | Không | |
| `volume` | decimal(24,8) | Không | |
| `quote_asset_volume` | decimal(24,8) | Không | |
| `number_of_trades` | int | Không | convert từ Bronze `number_of_trades` (long) |
| `taker_buy_base_asset_volume` | decimal(24,8) | Không | |
| `taker_buy_quote_asset_volume` | decimal(24,8) | Không | |
| `_silver_processed_at` | timestamp | Không | Audit — thời điểm dòng này được xử lý ở Silver |
| `_bronze_source_file` | string | Không | Audit/lineage — kế thừa `_source_file` từ Bronze |

## Decimal Precision

- Giá (`open`, `high`, `low`, `close`): `decimal(18,8)` — đủ cho giá trị
  lên tới 9,999,999,999.99999999, dư sức cho bất kỳ mức giá crypto nào,
  giữ đúng 8 chữ số thập phân như Binance trả về.
- Volume (`volume`, `quote_asset_volume`, `taker_buy_*_volume`):
  `decimal(24,8)` — phạm vi lớn hơn giá vì volume tích luỹ có thể là số
  rất lớn (đặc biệt `quote_asset_volume` tính bằng USDT).
- **Không dùng `double`/`float`**: floating-point nhị phân không biểu diễn
  chính xác số thập phân dạng thường gặp trong tài chính (ví dụ
  `0.1 + 0.2 != 0.3` trong IEEE 754) — sai số nhỏ nhưng tích luỹ qua hàng
  triệu dòng khi aggregate ở Gold có thể tạo lệch số liệu đáng kể so với
  Binance thật.

## Deduplication

**Vấn đề:** REST polling có thể lấy trùng 1 nến ở 2 lần gọi liên tiếp
(overlap), và nến gần nhất trong response **có thể chưa đóng hẳn** (xem
Assumption #4 trong `source_contract.md`) — giá trị `close`/`high`/`low`
của cùng 1 `(symbol, open_time)` có thể khác nhau giữa 2 lần ingest.

**Rule:** giữ bản ghi có `_ingested_at` (kế thừa từ Bronze) **mới nhất**:

```sql
SELECT * FROM (
  SELECT *,
         ROW_NUMBER() OVER (
           PARTITION BY symbol, open_time
           ORDER BY _ingested_at DESC
         ) AS rn
  FROM bronze_deduped_candidates
) WHERE rn = 1
```

## MERGE Key

`(symbol, open_time)` — composite key tự nhiên đại diện duy nhất cho 1
nến. Không dùng surrogate key nhân tạo vì key tự nhiên này đã đủ duy nhất
và có ý nghĩa nghiệp vụ rõ ràng.

```sql
MERGE INTO silver.klines AS target
USING staged_and_deduped_batch AS source
ON  target.symbol = source.symbol
AND target.open_time = source.open_time
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
```

## Validation Rules

Áp dụng cho từng dòng **trước** khi đưa vào MERGE INTO:

| Rule | Biểu thức |
|---|---|
| High là giá cao nhất | `high >= low AND high >= open AND high >= close` |
| Low là giá thấp nhất | `low <= open AND low <= close` |
| Volume không âm | `volume >= 0` |
| Số lệnh không âm | `number_of_trades >= 0` |
| Thời gian hợp lệ | `open_time < close_time` |
| Không null field lõi | `symbol, open_time, open, high, low, close IS NOT NULL` |

## Rejected Record Handling

Bản ghi **fail bất kỳ rule nào ở trên** → **KHÔNG** được đưa vào MERGE,
và **KHÔNG** bị âm thầm drop. Thay vào đó:

1. Ghi vào bucket `error` trên MinIO (đã tạo sẵn từ Phase 1) dưới dạng
   JSON, kèm theo:
   - Toàn bộ dòng dữ liệu gốc (từ Bronze)
   - Danh sách rule nào đã fail
   - Timestamp lúc validation chạy
2. Alert/log số lượng bản ghi bị reject mỗi lần chạy (implement chi tiết
   ở Phase 7 khi viết code Silver thật) — số lượng reject bất thường cao
   là tín hiệu sớm cho thấy Binance đã đổi format hoặc pipeline có bug,
   cần biết ngay chứ không phải phát hiện qua báo cáo Gold sai lệch.