"""
Gold schema - 4 bang: ohlcv_1m (pass-through tu Silver, doi ten cot cho
BI-friendly), ohlcv_5m/ohlcv_1h (aggregate tu ohlcv_1m), features (derived
indicators). Xem docs/contracts/gold_contract.md cho business meaning.
"""
from pyspark.sql.types import (
    StructType, StructField, StringType, TimestampType, DecimalType,
    IntegerType, LongType, DoubleType
)

# ------------------------------------------------------------------
# gold.ohlcv_1m - pass-through tu Silver, doi ten cot cho BI-friendly
# ("open" -> "open_price" de tranh trung SQL keyword OPEN, tuong tu cac
# cot con lai) - xem gold_contract.md.
# ------------------------------------------------------------------
gold_ohlcv_1m_schema = StructType([
    StructField("symbol", StringType(), nullable=False),
    StructField("open_time", TimestampType(), nullable=False),
    StructField("close_time", TimestampType(), nullable=False),
    StructField("open_price", DecimalType(18, 8), nullable=False),
    StructField("high_price", DecimalType(18, 8), nullable=False),
    StructField("low_price", DecimalType(18, 8), nullable=False),
    StructField("close_price", DecimalType(18, 8), nullable=False),
    StructField("volume", DecimalType(24, 8), nullable=False),
    StructField("number_of_trades", IntegerType(), nullable=False),
    StructField("_gold_processed_at", TimestampType(), nullable=False),
])

# ------------------------------------------------------------------
# gold.ohlcv_5m / gold.ohlcv_1h - aggregate tu ohlcv_1m theo cua so
# thoi gian. Dung chung 1 schema (chi khac ten bang va do rong cua so
# khi aggregate o Phase 8), vi cau truc cot giong het nhau.
# ------------------------------------------------------------------
gold_ohlcv_aggregate_schema = StructType([
    StructField("symbol", StringType(), nullable=False),
    StructField("window_start", TimestampType(), nullable=False),
    StructField("window_end", TimestampType(), nullable=False),
    StructField("open_price", DecimalType(18, 8), nullable=False),
    StructField("high_price", DecimalType(18, 8), nullable=False),
    StructField("low_price", DecimalType(18, 8), nullable=False),
    StructField("close_price", DecimalType(18, 8), nullable=False),
    StructField("volume", DecimalType(24, 8), nullable=False),
    StructField("number_of_trades", LongType(), nullable=False),  # sum() co the vuot int range
    StructField("_gold_processed_at", TimestampType(), nullable=False),
])

gold_ohlcv_5m_schema = gold_ohlcv_aggregate_schema
gold_ohlcv_1h_schema = gold_ohlcv_aggregate_schema

# ------------------------------------------------------------------
# gold.features - derived indicators tren ohlcv_1m. Cac cot return/
# log_return/sma_10/sma_20/rolling_volatility co the NULL o dau moi
# symbol (chua du du lieu lich su cho window function) - day la hanh
# vi DUNG, khong phai loi (xem gold_contract.md).
# ------------------------------------------------------------------
gold_features_schema = StructType([
    StructField("symbol", StringType(), nullable=False),
    StructField("open_time", TimestampType(), nullable=False),
    StructField("close_price", DecimalType(18, 8), nullable=False),
    StructField("return_pct", DoubleType(), nullable=True),          # NULL cho dong dau tien
    StructField("log_return", DoubleType(), nullable=True),         # NULL cho dong dau tien
    StructField("sma_10", DoubleType(), nullable=True),             # NULL cho 9 dong dau
    StructField("sma_20", DoubleType(), nullable=True),             # NULL cho 19 dong dau
    StructField("rolling_volatility", DoubleType(), nullable=True), # NULL cho 19 dong dau
    StructField("_gold_processed_at", TimestampType(), nullable=False),
])