# Landing Contract

## Landing JSON Structure

Mỗi file Landing là **1 lần gọi API** (1 request/response cycle), bọc thêm
metadata để giữ khả năng truy vết nguồn gốc mà không sửa đổi dữ liệu gốc
của Binance:

```json
{
  "symbol": "BTCUSDT",
  "interval": "1m",
  "fetched_at": "2026-07-12T08:05:00.123Z",
  "source_endpoint": "https://api.binance.com/api/v3/klines",
  "request_params": {
    "symbol": "BTCUSDT",
    "interval": "1m",
    "limit": 5
  },
  "raw_response": [
    [1499040000000, "0.01634790", "0.80000000", "0.01575800", "0.01577100",
     "148976.11427815", 1499644799999, "2434.19055334", 308,
     "1756.87402397", "28.46694368", "0"]
  ]
}
```

| Field envelope | Type | Bắt buộc | Mô tả |
|---|---|---|---|
| `symbol` | string | Có | Symbol đã request |
| `interval` | string | Có | Interval đã request (luôn `"1m"` trong scope hiện tại) |
| `fetched_at` | string (ISO 8601, UTC) | Có | Thời điểm ingestion service nhận response — audit field quan trọng nhất, dùng cho dedup ở Silver |
| `source_endpoint` | string | Có | Ghi cứng để lineage rõ ràng ngay từ Landing, không cần suy luận |
| `request_params` | object | Có | Toàn bộ params đã gửi — hữu ích khi debug (ví dụ nghi ngờ `limit` sai) |
| `raw_response` | array of arrays | Có | Y NGUYÊN response gốc từ Binance, **không sửa đổi bất kỳ giá trị nào**, kể cả field `ignore` (index 11) — Landing là bản sao trung thực 100%, việc loại bỏ field `ignore` chỉ xảy ra ở bước Bronze |

## Naming Convention

Format tên file:
```
{symbol}_{interval}_{fetched_at_compact}.json
```
Ví dụ: `BTCUSDT_1m_20260712T080500Z.json`

- `fetched_at_compact`: định dạng `YYYYMMDDTHHMMSSZ`, lấy tới giây — đảm bảo không ghi đè khi có nhiều lần polling trong cùng phút (tần suất polling ở mức vài phút/lần theo ADR-0001, nhưng đặt độ chính xác tới giây để an toàn cho cả trường hợp retry ngay lập tức sau lỗi).

## Folder Convention

```
landing/binance/klines/symbol={symbol}/interval={interval}/year={yyyy}/month={mm}/day={dd}/
```
Ví dụ đầy đủ:
```
landing/binance/klines/symbol=BTCUSDT/interval=1m/year=2026/month=07/day=12/BTCUSDT_1m_20260712T080500Z.json
```

Lý do dùng Hive-style partition (`key=value`) thay vì folder thường
(`2026/07/12`): cho phép Spark tự nhận diện partition column khi đọc thư
mục này trực tiếp (dù ở Bronze dữ liệu đi qua Auto Loader từ một nguồn
khác — xem ADR-0002 — nhưng nếu cần đọc lại Landing để replay/debug bằng
Spark, convention này vẫn tận dụng được partition pruning).

## Metadata

Metadata **không lưu ở file riêng** — nằm ngay trong envelope của mỗi file
JSON (`fetched_at`, `source_endpoint`, `request_params`) để đảm bảo mỗi
file Landing tự chứa đủ thông tin truy vết (self-describing), không phụ
thuộc một file metadata trung tâm có thể bị lệch/mất đồng bộ.

## Example JSON (đầy đủ, dùng chung dữ liệu với `tests/sample_data/landing_sample.json`)

```json
{
  "symbol": "BTCUSDT",
  "interval": "1m",
  "fetched_at": "2026-07-12T08:05:00.000Z",
  "source_endpoint": "https://api.binance.com/api/v3/klines",
  "request_params": {
    "symbol": "BTCUSDT",
    "interval": "1m",
    "limit": 5
  },
  "raw_response": [
    [1752307200000, "65000.10000000", "65010.50000000", "64995.00000000", "65005.20000000", "12.34500000", 1752307259999, "802345.67000000", 145, "6.20000000", "402890.10000000", "0"],
    [1752307260000, "65005.20000000", "65020.00000000", "65000.00000000", "65015.75000000", "10.10200000", 1752307319999, "656789.23000000", 132, "5.05000000", "328500.00000000", "0"],
    [1752307320000, "65015.75000000", "65030.00000000", "65010.10000000", "65025.40000000", "15.75300000", 1752307379999, "1024567.89000000", 178, "8.12000000", "528000.00000000", "0"],
    [1752307380000, "65025.40000000", "65040.20000000", "65020.00000000", "65038.90000000", "9.87600000", 1752307439999, "642345.11000000", 121, "4.90000000", "318900.00000000", "0"],
    [1752307440000, "65038.90000000", "65050.00000000", "65030.50000000", "65045.60000000", "11.23400000", 1752307499999, "731245.55000000", 139, "5.60000000", "364200.00000000", "0"]
  ]
}
```