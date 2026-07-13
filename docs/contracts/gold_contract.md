# Gold Contract

Gold là layer phục vụ trực tiếp báo cáo/dashboard/feature cho downstream —
tối ưu cho tốc độ đọc, đặt tên cột thân thiện cho người dùng nghiệp vụ
(không phải tên kỹ thuật như Silver).

## gold.ohlcv_1m

**Business meaning:** Nến 1 phút, pass-through từ Silver nhưng đổi tên cột
cho BI-friendly (`open` → `open_price` để tránh trùng SQL keyword `OPEN`,
tương tự `high_price`, `low_price`, `close_price`). Đây là granularity
thấp nhất mà dashboard/consumer có thể truy vấn trực tiếp.

**Downstream consumer:** Power BI (biểu đồ chi tiết theo phút), tương lai
là input cho `gold.features` và cho trading bot (ngoài scope hiện tại).

## gold.ohlcv_5m

**Business meaning:** Aggregate từ `ohlcv_1m` theo cửa sổ 5 phút — phù hợp
cho biểu đồ trung hạn trong ngày, giảm số điểm dữ liệu cần vẽ so với 1m.

**Downstream consumer:** Power BI (dashboard theo dõi biến động trong
ngày ở mức trung bình, không cần chi tiết từng phút).

## gold.ohlcv_1h

**Business meaning:** Aggregate từ `ohlcv_1m` theo cửa sổ 1 giờ — phù hợp
cho biểu đồ xu hướng dài hạn (nhiều ngày/tuần) mà không bị quá tải điểm
dữ liệu.

**Downstream consumer:** Power BI (dashboard xu hướng dài hạn), báo cáo
tổng hợp cuối ngày/tuần.

## gold.features

**Business meaning:** Bộ chỉ số phái sinh (derived indicators) tính trên
`ohlcv_1m`, phục vụ phân tích định lượng:
- `return_pct`: % thay đổi giá so với nến trước — đo biến động ngắn hạn.
- `log_return`: log return — chuẩn hoá cho phân tích thống kê (cộng dồn
  được qua thời gian, khác với return_pct thông thường).
- `sma_10`, `sma_20`: đường trung bình động 10/20 kỳ — chỉ báo xu hướng
  kinh điển trong phân tích kỹ thuật.
- `rolling_volatility`: độ lệch chuẩn của `log_return` trong cửa sổ 20 kỳ
  — đo mức độ biến động (risk proxy).

**Lưu ý quan trọng:** `return_pct`, `log_return` sẽ là `NULL` cho dòng đầu
tiên của mỗi symbol (không có nến trước để so sánh). `sma_10` là `NULL`
cho 9 dòng đầu, `sma_20`/`rolling_volatility` là `NULL` cho 19 dòng đầu
(chưa đủ dữ liệu lịch sử cho window function) — đây là hành vi ĐÚNG,
không phải lỗi, downstream consumer phải biết xử lý NULL này.

**Downstream consumer:** Trong scope hiện tại — Power BI (hiển thị chỉ
báo kỹ thuật cơ bản). Tương lai (ngoài scope Data Engineering hiện tại):
trading bot, model ML — đây là lý do bảng này tách riêng khỏi OHLCV
thuần, để có thể mở rộng thêm feature mới mà không ảnh hưởng bảng giá gốc.