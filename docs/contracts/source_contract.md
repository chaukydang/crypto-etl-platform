# Source Contract — Binance Klines REST API

## Binance Endpoint

```
GET https://api.binance.com/api/v3/klines
```

Public endpoint, không yêu cầu API key cho market data (không phải trading
endpoint). Rate limit theo weight, tính trên IP — xem phần Constraints.

## Request Parameters

| Param | Type | Required | Ghi chú |
|---|---|---|---|
| `symbol` | string | Có | Ví dụ `BTCUSDT`. Phân biệt hoa/thường theo quy ước Binance (uppercase). |
| `interval` | string | Có | Giá trị dự án dùng: `1m`. Binance hỗ trợ thêm `3m, 5m, 15m, 1h, ...` nhưng chúng ta chỉ ingest `1m` và tự aggregate lên `5m`/`1h` ở Gold (xem ADR-0001 — freshness "vài phút" không cần Binance tự trả interval lớn hơn). |
| `startTime` | long (epoch ms) | Không | Dùng cho backfill/replay, không dùng cho polling thường xuyên. |
| `endTime` | long (epoch ms) | Không | Tương tự. |
| `limit` | int | Không | Mặc định 500, tối đa 1000. Ingestion (Phase 3) sẽ dùng giá trị nhỏ (ví dụ 5-10) vì mục tiêu là lấy nến gần nhất, không phải historical load. |

## Response Contract

Response là **mảng của mảng** (JSON array of arrays), KHÔNG có tên field —
đây là đặc điểm quan trọng nhất ảnh hưởng toàn bộ thiết kế Landing/Bronze.

```json
[
  [
    1499040000000,      
    "0.01634790",       
    "0.80000000",       
    "0.01575800",       
    "0.01577100",       
    "148976.11427815",  
    1499644799999,      
    "2434.19055334",    
    308,                
    "1756.87402397",    
    "28.46694368",      
    "0"                 
  ]
]
```

## Field Mapping (vị trí mảng → tên field dự án dùng)

| Index | Tên field dự án | Kiểu gốc trong JSON | Ý nghĩa |
|---|---|---|---|
| 0 | `open_time` | number (epoch ms) | Thời điểm mở nến |
| 1 | `open` | string | Giá mở cửa |
| 2 | `high` | string | Giá cao nhất |
| 3 | `low` | string | Giá thấp nhất |
| 4 | `close` | string | Giá đóng cửa |
| 5 | `volume` | string | Khối lượng giao dịch (base asset) |
| 6 | `close_time` | number (epoch ms) | Thời điểm đóng nến |
| 7 | `quote_asset_volume` | string | Khối lượng giao dịch (quote asset) |
| 8 | `number_of_trades` | number | Số lệnh khớp trong nến |
| 9 | `taker_buy_base_asset_volume` | string | Khối lượng taker-buy (base asset) |
| 10 | `taker_buy_quote_asset_volume` | string | Khối lượng taker-buy (quote asset) |
| 11 | `ignore` | string | Field dự phòng của Binance, không dùng — dự án **loại bỏ** field này ở bước map sang Landing (không giữ tới Bronze) |

## Assumptions

1. Symbol ban đầu: chỉ `BTCUSDT`. Field mapping và schema được thiết kế để mở rộng thêm symbol khác mà không đổi cấu trúc (chỉ đổi giá trị `symbol` trong request), nhưng **partition strategy hiện tại (partition theo symbol) chưa tối ưu cho nhiều symbol** — xem ghi chú Known Limitation trong `docs/architecture/`.
2. Nến `1m` được coi là đơn vị hạt nhân (atomic unit) của toàn bộ pipeline — mọi khung thời gian lớn hơn (`5m`, `1h`) đều aggregate từ đây, không gọi Binance API riêng cho từng interval.
3. Response luôn trả về theo thứ tự thời gian tăng dần (giả định dựa trên hành vi API công khai của Binance, không có tài liệu chính thức cam kết thứ tự — ingestion (Phase 3) không nên phụ thuộc vào thứ tự này, luôn sort lại theo `open_time` trước khi ghi Landing).
4. Nến gần nhất trả về bởi Binance **có thể chưa "đóng" hẳn** (real-time trong quá trình hình thành) — giá trị `close`/`high`/`low` của nến cuối cùng trong response có thể thay đổi ở lần gọi API tiếp theo. Đây là lý do cần dedup rule "bản ghi mới nhất thắng" ở Silver (xem `silver_contract.md`).

## Constraints

- **Rate limit theo weight**, tính trên IP, không phải theo API key (public endpoint) — Binance có thể trả HTTP 429 (rate limit) hoặc 418 (IP bị ban tạm thời) nếu vượt giới hạn. Ingestion (Phase 3) phải có retry + exponential backoff, xử lý riêng 2 mã lỗi này.
- Không có SLA chính thức về uptime từ Binance cho public API — pipeline phải tự chịu trách nhiệm retry khi API tạm thời không phản hồi, không được coi API là luôn sẵn sàng.
- String number trong response **phải giữ nguyên dạng string** cho tới khi convert sang `decimal` ở Silver — không parse thành `float`/`double` ở bất kỳ bước trung gian nào (Landing, Bronze) để tránh mất độ chính xác trước khi có kiểm soát kiểu dữ liệu tường minh.