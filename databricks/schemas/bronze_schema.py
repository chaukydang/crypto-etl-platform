"""
Bronze schema cho Binance Klines - dung cho Auto Loader (Phase 6).
Gia/volume GIU NGUYEN string vi Binance tra ve string de tranh mat do
chinh xac - chi convert sang decimal o Silver (xem silver_schema.py).
"""
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType, TimestampType, DateType
)

bronze_klines_schema = StructType([
    StructField("symbol", StringType(), nullable=False),
    StructField("interval", StringType(), nullable=False),
    StructField("open_time", LongType(), nullable=False),          # epoch ms, raw
    StructField("open", StringType(), nullable=False),              # string, KHONG parse o Bronze
    StructField("high", StringType(), nullable=False),
    StructField("low", StringType(), nullable=False),
    StructField("close", StringType(), nullable=False),
    StructField("volume", StringType(), nullable=False),
    StructField("close_time", LongType(), nullable=False),
    StructField("quote_asset_volume", StringType(), nullable=False),
    StructField("number_of_trades", LongType(), nullable=False),
    StructField("taker_buy_base_asset_volume", StringType(), nullable=False),
    StructField("taker_buy_quote_asset_volume", StringType(), nullable=False),
    # --- Audit columns (them boi Auto Loader, khong tu Binance) ---
    StructField("_ingested_at", TimestampType(), nullable=False),
    StructField("_source_file", StringType(), nullable=False),
    StructField("_ingestion_date", DateType(), nullable=False),     # partition column
])