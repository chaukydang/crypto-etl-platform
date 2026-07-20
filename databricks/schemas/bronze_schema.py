"""
Bronze schema cho Binance Klines.

QUYET DINH THIET KE (thong nhat truoc khi code - xem PROJECT_CONTEXT.md):
- Gia/volume GIU NGUYEN string (open/high/low/close/volume/
  quote_asset_volume/taker_buy_base_volume/taker_buy_quote_volume) -
  KHONG cast decimal o Bronze. Cast sang decimal se lam o Silver, noi
  co validation va xu ly loi parse ro rang.
- Field `ignore` (index 11 trong response goc Binance) DUOC GIU LAI de
  bao toan day du payload nguon - khong loai bo nhu ban thiet ke cu.
- open_time/close_time: giu CA epoch milliseconds (open_time_ms/
  close_time_ms, kieu long) LAN timestamp da convert (open_time/
  close_time) - khong thay the nhau, ca 2 cung ton tai.
- System metadata dung naming co gach duoi: _source_file, _ingested_at
  (giu dung convention da chot tu Phase 2, khong doi ten).

Tong: 7 cot metadata + 14 cot market + 2 cot system metadata = 23 cot.
"""
from pyspark.sql.types import (
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

bronze_klines_schema = StructType([
    # ---------- Metadata (7 cot) ----------
    StructField("symbol", StringType(), nullable=False),
    StructField("interval", StringType(), nullable=False),
    StructField("fetched_at", TimestampType(), nullable=False),
    StructField("source_endpoint", StringType(), nullable=False),
    StructField("request_symbol", StringType(), nullable=False),
    StructField("request_interval", StringType(), nullable=False),
    StructField("request_limit", IntegerType(), nullable=False),

    # ---------- Market columns (14 cot) ----------
    # Vi tri trong mang candle goc cua Binance duoc ghi ro trong comment
    # cua tung field - xem docs/contracts/source_contract.md muc Field
    # Mapping de doi chieu.
    StructField("open_time_ms", LongType(), nullable=False),        # candle[0], epoch ms nguyen ban
    StructField("open_time", TimestampType(), nullable=False),       # derive tu open_time_ms
    StructField("open", StringType(), nullable=False),                # candle[1] - GIU STRING
    StructField("high", StringType(), nullable=False),                 # candle[2] - GIU STRING
    StructField("low", StringType(), nullable=False),                   # candle[3] - GIU STRING
    StructField("close", StringType(), nullable=False),                  # candle[4] - GIU STRING
    StructField("volume", StringType(), nullable=False),                  # candle[5] - GIU STRING
    StructField("close_time_ms", LongType(), nullable=False),              # candle[6], epoch ms nguyen ban
    StructField("close_time", TimestampType(), nullable=False),             # derive tu close_time_ms
    StructField("quote_asset_volume", StringType(), nullable=False),          # candle[7] - GIU STRING
    StructField("number_of_trades", LongType(), nullable=False),               # candle[8]
    StructField("taker_buy_base_volume", StringType(), nullable=False),         # candle[9] - GIU STRING
    StructField("taker_buy_quote_volume", StringType(), nullable=False),         # candle[10] - GIU STRING
    StructField("ignore", StringType(), nullable=False),                         # candle[11] - GIU LAI, khong loai bo

    # ---------- System metadata (2 cot) ----------
    StructField("_source_file", StringType(), nullable=False),  # chuan hoa s3a:// (xem normalize_s3a_uri)
    StructField("_ingested_at", TimestampType(), nullable=False),
])