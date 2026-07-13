"""
Silver schema - da validate, dedup, dung decimal (KHONG dung double) cho
gia/volume de tranh sai so floating point tich luy qua hang trieu dong
du lieu tai chinh. PK/MERGE key: (symbol, open_time).
"""
from pyspark.sql.types import (
    StructType, StructField, StringType, TimestampType, DecimalType, IntegerType
)

silver_klines_schema = StructType([
    StructField("symbol", StringType(), nullable=False),            # PK part
    StructField("open_time", TimestampType(), nullable=False),       # PK part
    StructField("close_time", TimestampType(), nullable=False),
    StructField("open", DecimalType(18, 8), nullable=False),
    StructField("high", DecimalType(18, 8), nullable=False),
    StructField("low", DecimalType(18, 8), nullable=False),
    StructField("close", DecimalType(18, 8), nullable=False),
    StructField("volume", DecimalType(24, 8), nullable=False),
    StructField("quote_asset_volume", DecimalType(24, 8), nullable=False),
    StructField("number_of_trades", IntegerType(), nullable=False),
    StructField("taker_buy_base_asset_volume", DecimalType(24, 8), nullable=False),
    StructField("taker_buy_quote_asset_volume", DecimalType(24, 8), nullable=False),
    # --- Audit columns ---
    StructField("_silver_processed_at", TimestampType(), nullable=False),
    StructField("_bronze_source_file", StringType(), nullable=False),  # lineage
])

# Validation rules (ap dung truoc MERGE INTO o Phase 7) - viet duoi dang
# bieu thuc SQL string de dung truc tiep trong .filter()/expr() sau nay.
SILVER_VALIDATION_RULES = {
    "high_gte_low": "high >= low",
    "high_gte_open": "high >= open",
    "high_gte_close": "high >= close",
    "low_lte_open": "low <= open",
    "low_lte_close": "low <= close",
    "volume_non_negative": "volume >= 0",
    "trades_non_negative": "number_of_trades >= 0",
    "open_before_close_time": "open_time < close_time",
    "not_null_core_fields": "symbol IS NOT NULL AND open_time IS NOT NULL "
                             "AND open IS NOT NULL AND high IS NOT NULL "
                             "AND low IS NOT NULL AND close IS NOT NULL",
}

# Dedup: giu ban ghi moi nhat theo _ingested_at khi trung (symbol, open_time)
SILVER_DEDUP_WINDOW_PARTITION_BY = ["symbol", "open_time"]
SILVER_DEDUP_ORDER_BY_DESC = "_ingested_at"