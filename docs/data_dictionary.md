# Data Dictionary — Crypto Market Data Platform

## Landing (envelope fields)

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol đã request tới Binance | Ingestion service (tham số request) | Không | `"BTCUSDT"` |
| `interval` | string | Interval đã request | Ingestion service | Không | `"1m"` |
| `fetched_at` | string (ISO 8601 UTC) | Thời điểm ingestion service nhận response | Ingestion service (system clock) | Không | `"2025-07-12T08:05:00.000Z"` |
| `source_endpoint` | string | URL endpoint đã gọi | Ingestion service (hardcode) | Không | `"https://api.binance.com/api/v3/klines"` |
| `request_params` | object | Toàn bộ params đã gửi tới API | Ingestion service | Không | `{"symbol":"BTCUSDT","interval":"1m","limit":5}` |
| `raw_response` | array of arrays | Response gốc 100% từ Binance, không sửa đổi | Binance API | Không | xem `source_contract.md` |

## Bronze (`bronze.klines`)

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol của nến | Landing envelope | Không | `BTCUSDT` |
| `interval` | string | Interval của nến | Landing envelope | Không | `1m` |
| `open_time` | long (epoch ms) | Thời điểm mở nến, chưa convert timestamp | `raw_response[i][0]` | Không | `1752307200000` |
| `open` | string | Giá mở cửa, giữ nguyên string | `raw_response[i][1]` | Không | `"65000.10000000"` |
| `high` | string | Giá cao nhất | `raw_response[i][2]` | Không | `"65010.50000000"` |
| `low` | string | Giá thấp nhất | `raw_response[i][3]` | Không | `"64995.00000000"` |
| `close` | string | Giá đóng cửa | `raw_response[i][4]` | Không | `"65005.20000000"` |
| `volume` | string | Khối lượng (base asset) | `raw_response[i][5]` | Không | `"12.34500000"` |
| `close_time` | long (epoch ms) | Thời điểm đóng nến | `raw_response[i][6]` | Không | `1752307259999` |
| `quote_asset_volume` | string | Khối lượng (quote asset) | `raw_response[i][7]` | Không | `"802345.67000000"` |
| `number_of_trades` | long | Số lệnh khớp trong nến | `raw_response[i][8]` | Không | `145` |
| `taker_buy_base_asset_volume` | string | Khối lượng taker-buy (base) | `raw_response[i][9]` | Không | `"6.20000000"` |
| `taker_buy_quote_asset_volume` | string | Khối lượng taker-buy (quote) | `raw_response[i][10]` | Không | `"402890.10000000"` |
| `_ingested_at` | timestamp | Thời điểm Auto Loader đọc file (audit) | Auto Loader (system clock) | Không | `2025-07-12T08:05:01.5Z` |
| `_source_file` | string | Đường dẫn file Landing gốc (lineage) | Auto Loader (`input_file_name()`) | Không | `landing/binance/klines/.../BTCUSDT_1m_....json` |
| `_ingestion_date` | date | Ngày ingest, dùng partition | Derive từ `_ingested_at` | Không | `2025-07-12` |

## Silver (`silver.klines`)

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol — PK part | Bronze `symbol` | Không | `BTCUSDT` |
| `open_time` | timestamp | Thời điểm mở nến — PK part | Convert từ Bronze `open_time` | Không | `2025-07-12T08:00:00Z` |
| `close_time` | timestamp | Thời điểm đóng nến | Convert từ Bronze `close_time` | Không | `2025-07-12T08:00:59.999Z` |
| `open` | decimal(18,8) | Giá mở cửa | Convert từ Bronze `open` (string) | Không | `65000.10000000` |
| `high` | decimal(18,8) | Giá cao nhất | Convert từ Bronze `high` | Không | `65010.50000000` |
| `low` | decimal(18,8) | Giá thấp nhất | Convert từ Bronze `low` | Không | `64995.00000000` |
| `close` | decimal(18,8) | Giá đóng cửa | Convert từ Bronze `close` | Không | `65005.20000000` |
| `volume` | decimal(24,8) | Khối lượng (base) | Convert từ Bronze `volume` | Không | `12.34500000` |
| `quote_asset_volume` | decimal(24,8) | Khối lượng (quote) | Convert từ Bronze | Không | `802345.67000000` |
| `number_of_trades` | int | Số lệnh khớp | Convert từ Bronze (long→int) | Không | `145` |
| `taker_buy_base_asset_volume` | decimal(24,8) | Taker-buy (base) | Convert từ Bronze | Không | `6.20000000` |
| `taker_buy_quote_asset_volume` | decimal(24,8) | Taker-buy (quote) | Convert từ Bronze | Không | `402890.10000000` |
| `_silver_processed_at` | timestamp | Thời điểm dòng được xử lý ở Silver (audit) | Silver job (system clock) | Không | `2025-07-12T08:05:10Z` |
| `_bronze_source_file` | string | Lineage — kế thừa `_source_file` từ Bronze | Bronze `_source_file` | Không | `landing/.../BTCUSDT_1m_....json` |
| `open_date` (generated) | date | Derive từ `open_time`, dùng partition | Generated column (Delta) | Không | `2025-07-12` |

## Gold — `gold.ohlcv_1m`

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol | Silver `symbol` | Không | `BTCUSDT` |
| `open_time` | timestamp | Thời điểm mở nến | Silver `open_time` | Không | `2025-07-12T08:00:00Z` |
| `close_time` | timestamp | Thời điểm đóng nến | Silver `close_time` | Không | `2025-07-12T08:00:59.999Z` |
| `open_price` | decimal(18,8) | Giá mở cửa (đổi tên từ `open`) | Silver `open` | Không | `65000.10000000` |
| `high_price` | decimal(18,8) | Giá cao nhất | Silver `high` | Không | `65010.50000000` |
| `low_price` | decimal(18,8) | Giá thấp nhất | Silver `low` | Không | `64995.00000000` |
| `close_price` | decimal(18,8) | Giá đóng cửa | Silver `close` | Không | `65005.20000000` |
| `volume` | decimal(24,8) | Khối lượng | Silver `volume` | Không | `12.34500000` |
| `number_of_trades` | int | Số lệnh khớp | Silver `number_of_trades` | Không | `145` |
| `_gold_processed_at` | timestamp | Audit — thời điểm xử lý ở Gold | Gold job (system clock) | Không | `2025-07-12T08:05:20Z` |
| `open_date` (generated) | date | Partition column | Generated từ `open_time` | Không | `2025-07-12` |

## Gold — `gold.ohlcv_5m` / `gold.ohlcv_1h`

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol | `ohlcv_1m` | Không | `BTCUSDT` |
| `window_start` | timestamp | Thời điểm bắt đầu cửa sổ | Aggregation (min của các `open_time` trong cửa sổ) | Không | `2025-07-12T08:00:00Z` |
| `window_end` | timestamp | Thời điểm kết thúc cửa sổ | Aggregation (max của các `close_time` trong cửa sổ) | Không | `2025-07-12T08:04:59.999Z` |
| `open_price` | decimal(18,8) | Giá mở cửa — giá trị `open_price` của nến ĐẦU TIÊN trong cửa sổ | `ohlcv_1m.open_price` (FIRST) | Không | `65000.10000000` |
| `high_price` | decimal(18,8) | Giá cao nhất trong cả cửa sổ | `ohlcv_1m.high_price` (MAX) | Không | `65050.00000000` |
| `low_price` | decimal(18,8) | Giá thấp nhất trong cả cửa sổ | `ohlcv_1m.low_price` (MIN) | Không | `64995.00000000` |
| `close_price` | decimal(18,8) | Giá đóng cửa — giá trị `close_price` của nến CUỐI CÙNG trong cửa sổ | `ohlcv_1m.close_price` (LAST) | Không | `65045.60000000` |
| `volume` | decimal(24,8) | Tổng khối lượng trong cửa sổ | `ohlcv_1m.volume` (SUM) | Không | `59.31000000` |
| `number_of_trades` | bigint | Tổng số lệnh khớp trong cửa sổ | `ohlcv_1m.number_of_trades` (SUM) | Không | `715` |
| `_gold_processed_at` | timestamp | Audit | Gold job (system clock) | Không | `2025-07-12T08:05:30Z` |
| `window_date` (generated) | date | Partition column | Generated từ `window_start` | Không | `2025-07-12` |

## Gold — `gold.features`

| Name | Datatype | Description | Source | Nullable | Example |
|---|---|---|---|---|---|
| `symbol` | string | Symbol | `ohlcv_1m` | Không | `BTCUSDT` |
| `open_time` | timestamp | Thời điểm mở nến | `ohlcv_1m.open_time` | Không | `2025-07-12T08:01:00Z` |
| `close_price` | decimal(18,8) | Giá đóng cửa (dùng làm base tính feature) | `ohlcv_1m.close_price` | Không | `65015.75000000` |
| `return_pct` | double | % thay đổi so với nến trước: `(close - prev_close)/prev_close` | Window Function (LAG) | **Có** — NULL ở dòng đầu tiên mỗi symbol | `0.0001622947` |
| `log_return` | double | Log return: `ln(close/prev_close)` | Window Function (LAG) | **Có** — NULL ở dòng đầu tiên mỗi symbol | `0.0001622815` |
| `sma_10` | double | Trung bình động 10 kỳ của `close_price` | Window Function (10 dòng gần nhất) | **Có** — NULL cho 9 dòng đầu mỗi symbol | `65020.15000000` |
| `sma_20` | double | Trung bình động 20 kỳ | Window Function (20 dòng gần nhất) | **Có** — NULL cho 19 dòng đầu mỗi symbol | `65018.30000000` |
| `rolling_volatility` | double | Độ lệch chuẩn của `log_return` trong 20 kỳ | Window Function (STDDEV, 20 dòng gần nhất) | **Có** — NULL cho 19 dòng đầu mỗi symbol | `0.00021500` |
| `_gold_processed_at` | timestamp | Audit | Gold job (system clock) | Không | `2025-07-12T08:05:40Z` |
| `open_date` (generated) | date | Partition column | Generated từ `open_time` | Không | `2025-07-12` |
