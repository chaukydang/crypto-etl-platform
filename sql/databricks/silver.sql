-- Silver layer DDL - Unity Catalog managed Delta table.
-- Chay tren Databricks (Phase 7 se dung file nay khi implement MERGE INTO).
-- Xem docs/contracts/silver_contract.md cho day du ly do thiet ke.

CREATE TABLE IF NOT EXISTS silver.klines (
    symbol                          STRING          NOT NULL,  -- PK part
    open_time                       TIMESTAMP       NOT NULL,  -- PK part
    close_time                      TIMESTAMP       NOT NULL,
    open                            DECIMAL(18,8)   NOT NULL,
    high                            DECIMAL(18,8)   NOT NULL,
    low                             DECIMAL(18,8)   NOT NULL,
    close                           DECIMAL(18,8)   NOT NULL,
    volume                          DECIMAL(24,8)   NOT NULL,
    quote_asset_volume              DECIMAL(24,8)   NOT NULL,
    number_of_trades                INT             NOT NULL,
    taker_buy_base_asset_volume     DECIMAL(24,8)   NOT NULL,
    taker_buy_quote_asset_volume    DECIMAL(24,8)   NOT NULL,
    -- Audit columns
    _silver_processed_at            TIMESTAMP       NOT NULL,
    _bronze_source_file             STRING          NOT NULL,
    -- Generated column: dan xuat tu open_time (event time), dung de
    -- partition - KHONG phai field nghiep vu, khong xuat hien trong
    -- silver_schema.py vi Auto Loader/MERGE INTO khong can ghi truc tiep
    -- cot nay, Delta tu tinh toan.
    open_date                       DATE GENERATED ALWAYS AS (CAST(open_time AS DATE))
)
USING DELTA
PARTITIONED BY (symbol, open_date)
COMMENT 'Silver - da validate, dedup, typed dung decimal. MERGE key: '
        '(symbol, open_time). Partition theo (symbol, open_date) - event '
        'time, khac voi Bronze partition theo ingestion time. Xem '
        'docs/contracts/silver_contract.md.';

-- Constraint bo sung (Delta CHECK constraint) - phan anh dung Validation
-- Rules trong silver_contract.md ngay o tang DDL, khong chi phu thuoc logic
-- ung dung o Phase 7. Neu MERGE INTO co bug bo sot 1 dong khong hop le,
-- constraint nay se chan ngay o muc database, khong de dong sai lot vao
-- bang.
ALTER TABLE silver.klines ADD CONSTRAINT chk_high_is_highest
    CHECK (high >= low AND high >= open AND high >= close);

ALTER TABLE silver.klines ADD CONSTRAINT chk_low_is_lowest
    CHECK (low <= open AND low <= close);

ALTER TABLE silver.klines ADD CONSTRAINT chk_volume_non_negative
    CHECK (volume >= 0);

ALTER TABLE silver.klines ADD CONSTRAINT chk_open_before_close_time
    CHECK (open_time < close_time);