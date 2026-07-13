-- Gold layer DDL - Unity Catalog managed Delta tables.
-- Chay tren Databricks (Phase 8 se dung file nay). Xem docs/contracts/
-- gold_contract.md cho business meaning tung bang.
--
-- Luu y: file nay THAY THE ban DDL Gold viet o Phase 2 design (truoc khi
-- co Silver contract chinh thuc) - ban cu chi partition theo "symbol",
-- ban nay sua lai partition theo (symbol, ngay) dung nhu Partition
-- Strategy da thong nhat: Silver/Gold partition theo event time.

-- ============================================================
-- gold.ohlcv_1m : pass-through tu Silver, doi ten cot BI-friendly
-- ============================================================
CREATE TABLE IF NOT EXISTS gold.ohlcv_1m (
    symbol              STRING          NOT NULL,
    open_time           TIMESTAMP       NOT NULL,
    close_time          TIMESTAMP       NOT NULL,
    open_price          DECIMAL(18,8)   NOT NULL,
    high_price          DECIMAL(18,8)   NOT NULL,
    low_price           DECIMAL(18,8)   NOT NULL,
    close_price         DECIMAL(18,8)   NOT NULL,
    volume              DECIMAL(24,8)   NOT NULL,
    number_of_trades    INT             NOT NULL,
    _gold_processed_at  TIMESTAMP       NOT NULL,
    open_date           DATE GENERATED ALWAYS AS (CAST(open_time AS DATE))
)
USING DELTA
PARTITIONED BY (symbol, open_date)
COMMENT 'OHLCV granularity 1 phut - pass-through tu Silver, toi uu cho doc BI. '
        'Partition theo (symbol, open_date) - event time.';

-- ============================================================
-- gold.ohlcv_5m : aggregate tu ohlcv_1m theo cua so 5 phut
-- ============================================================
CREATE TABLE IF NOT EXISTS gold.ohlcv_5m (
    symbol              STRING          NOT NULL,
    window_start         TIMESTAMP       NOT NULL,
    window_end           TIMESTAMP       NOT NULL,
    open_price          DECIMAL(18,8)   NOT NULL,
    high_price          DECIMAL(18,8)   NOT NULL,
    low_price           DECIMAL(18,8)   NOT NULL,
    close_price         DECIMAL(18,8)   NOT NULL,
    volume              DECIMAL(24,8)   NOT NULL,
    number_of_trades    BIGINT          NOT NULL,
    _gold_processed_at  TIMESTAMP       NOT NULL,
    window_date          DATE GENERATED ALWAYS AS (CAST(window_start AS DATE))
)
USING DELTA
PARTITIONED BY (symbol, window_date)
COMMENT 'OHLCV aggregate 5 phut, tu ohlcv_1m. Partition theo (symbol, window_date).';

-- ============================================================
-- gold.ohlcv_1h : aggregate tu ohlcv_1m theo cua so 1 gio
-- ============================================================
CREATE TABLE IF NOT EXISTS gold.ohlcv_1h (
    symbol              STRING          NOT NULL,
    window_start         TIMESTAMP       NOT NULL,
    window_end           TIMESTAMP       NOT NULL,
    open_price          DECIMAL(18,8)   NOT NULL,
    high_price          DECIMAL(18,8)   NOT NULL,
    low_price           DECIMAL(18,8)   NOT NULL,
    close_price         DECIMAL(18,8)   NOT NULL,
    volume              DECIMAL(24,8)   NOT NULL,
    number_of_trades    BIGINT          NOT NULL,
    _gold_processed_at  TIMESTAMP       NOT NULL,
    window_date          DATE GENERATED ALWAYS AS (CAST(window_start AS DATE))
)
USING DELTA
PARTITIONED BY (symbol, window_date)
COMMENT 'OHLCV aggregate 1 gio, tu ohlcv_1m. Partition theo (symbol, window_date).';

-- ============================================================
-- gold.features : feature engineering tren ohlcv_1m
-- ============================================================
CREATE TABLE IF NOT EXISTS gold.features (
    symbol              STRING          NOT NULL,
    open_time           TIMESTAMP       NOT NULL,
    close_price         DECIMAL(18,8)   NOT NULL,
    return_pct          DOUBLE,   -- NULL cho dong dau tien moi symbol
    log_return          DOUBLE,   -- NULL cho dong dau tien moi symbol
    sma_10              DOUBLE,   -- NULL cho 9 dong dau
    sma_20              DOUBLE,   -- NULL cho 19 dong dau
    rolling_volatility  DOUBLE,   -- NULL cho 19 dong dau
    _gold_processed_at  TIMESTAMP       NOT NULL,
    open_date           DATE GENERATED ALWAYS AS (CAST(open_time AS DATE))
)
USING DELTA
PARTITIONED BY (symbol, open_date)
COMMENT 'Feature engineering (return, SMA, volatility) tren OHLCV 1 phut. '
        'return/log_return/sma/volatility co the NULL o dau moi symbol vi '
        'chua du du lieu lich su cho window function - day la hanh vi dung, '
        'khong phai loi. Partition theo (symbol, open_date).';