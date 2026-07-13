-- Bronze layer DDL - Unity Catalog managed Delta table.
-- Chay tren Databricks (Phase 6 se dung file nay khi implement Auto Loader).
-- Xem docs/contracts/bronze_contract.md cho day du ly do thiet ke.

CREATE TABLE IF NOT EXISTS bronze.klines (
    symbol                          STRING      NOT NULL,
    interval                        STRING      NOT NULL,
    open_time                       BIGINT      NOT NULL,  -- epoch ms, GIU RAW, chua convert timestamp
    open                            STRING      NOT NULL,  -- GIU STRING - xem source_contract.md
    high                            STRING      NOT NULL,
    low                             STRING      NOT NULL,
    close                           STRING      NOT NULL,
    volume                          STRING      NOT NULL,
    close_time                      BIGINT      NOT NULL,
    quote_asset_volume              STRING      NOT NULL,
    number_of_trades                BIGINT      NOT NULL,
    taker_buy_base_asset_volume     STRING      NOT NULL,
    taker_buy_quote_asset_volume    STRING      NOT NULL,
    -- Audit columns (them boi Auto Loader, khong tu Binance)
    _ingested_at                    TIMESTAMP   NOT NULL,
    _source_file                    STRING      NOT NULL,
    _ingestion_date                 DATE        NOT NULL
)
USING DELTA
PARTITIONED BY (_ingestion_date)
COMMENT 'Bronze - raw Binance Klines, parse tu positional array sang field '
        'co ten, KHONG lam sach/validate nghiep vu. Partition theo ngay '
        'ingest (system time), khong phai ngay cua nen (event time) - xem '
        'docs/contracts/bronze_contract.md muc Partition.';