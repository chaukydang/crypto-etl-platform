# Bronze Contract

## Bronze Schema

Bronze là bước transform **tối thiểu** từ Landing: parse mảng vị trí
(positional array) của Binance thành field có tên. Đây KHÔNG phải "làm
sạch" dữ liệu — chỉ đặt tên, giá/volume vẫn giữ nguyên dạng `string`.

| Column | Type | Nullable | Nguồn |
|---|---|---|---|
| `symbol` | string | Không | envelope Landing |
| `interval` | string | Không | envelope Landing |
| `open_time` | long (epoch ms) | Không | `raw_response[i][0]` |
| `open` | string | Không | `raw_response[i][1]` |
| `high` | string | Không | `raw_response[i][2]` |
| `low` | string | Không | `raw_response[i][3]` |
| `close` | string | Không | `raw_response[i][4]` |
| `volume` | string | Không | `raw_response[i][5]` |
| `close_time` | long (epoch ms) | Không | `raw_response[i][6]` |
| `quote_asset_volume` | string | Không | `raw_response[i][7]` |
| `number_of_trades` | long | Không | `raw_response[i][8]` |
| `taker_buy_base_asset_volume` | string | Không | `raw_response[i][9]` |
| `taker_buy_quote_asset_volume` | string | Không | `raw_response[i][10]` |

Field `ignore` (index 11 trong response gốc) **bị loại bỏ** ở bước map
sang Bronze — đã ghi rõ trong `source_contract.md`, không mang giá trị
nghiệp vụ, giữ lại chỉ tốn dung lượng vô ích.

## Audit Columns

| Column | Type | Mô tả |
|---|---|---|
| `_ingested_at` | timestamp | Auto Loader ghi lại thời điểm đọc file — dùng để trace "hệ thống thấy dữ liệu này lúc nào" |
| `_source_file` | string | `input_file_name()` — đường dẫn file Landing gốc, bắt buộc cho lineage |
| `_ingestion_date` | date | Derive từ `_ingested_at`, dùng làm **partition column** |

## Partition

Partition theo `_ingestion_date` (system/ingestion time), KHÔNG theo
`open_time` (event time). Lý do: Bronze là append-only log theo dòng
chảy ingestion — Auto Loader ghi theo thứ tự file xuất hiện, partition
theo thời điểm ingest giúp checkpoint/compaction hoạt động tự nhiên theo
đúng cách Auto Loader stream dữ liệu vào, tránh việc 1 batch ingest ghi
rải rác vào nhiều partition event-time khác nhau (nếu polling bị trễ,
1 lần ingest có thể gồm data của nhiều phút khác nhau).

## Lineage

```
Landing file (_source_file) → Bronze row (_source_file column giữ nguyên path)
```
Mỗi dòng Bronze giữ tham chiếu chính xác tới file Landing đã sinh ra nó.
Nếu cần truy vết ngược 1 dòng Bronze bất thường, luôn trace được về đúng
file JSON gốc trong MinIO/Databricks Volumes.

## Validation

**Không có validation nghiệp vụ nào ở Bronze** — đây là chủ ý thiết kế,
không phải thiếu sót. Bronze phải phản ánh trung thực những gì hệ thống
nhận được, kể cả dữ liệu "xấu" (nếu có). Validation nghiệp vụ (high >=
low, không null, v.v.) được thực hiện ở Silver — xem `silver_contract.md`.
Bronze chỉ có ràng buộc kỹ thuật tối thiểu: các cột audit không được null
(nếu null nghĩa là chính pipeline ingestion có lỗi, không phải dữ liệu
nguồn có vấn đề).

## Assumptions

1. Auto Loader chạy ở chế độ **directory listing** (không phải file
   notification), phù hợp giới hạn của Databricks Free Edition (xem ghi
   chú Behind the Scenes ở Phase 0).
2. Một file Landing luôn tương ứng với đúng 1 lần gọi API — Bronze không
   giả định file Landing có thể chứa nhiều lần gọi API gộp lại.
3. Schema evolution: nếu Binance thêm field mới vào response trong tương
   lai, Auto Loader ở chế độ `addNewColumns` sẽ tự thêm cột mới vào Bronze
   mà không làm pipeline fail — nhưng field mới đó sẽ **không** tự động
   xuất hiện ở Silver/Gold cho tới khi contract này được cập nhật tường
   minh (tránh field "âm thầm" xuất hiện ở downstream mà không ai biết ý
   nghĩa nghiệp vụ của nó).