"""
Bronze Layer - Load Binance Klines tu Landing (MinIO) vao Delta table
`bronze.klines`.

Kien truc (xem PROJECT_CONTEXT.md / docs/contracts/bronze_contract.md):

    Landing (MinIO, JSON envelope)
        |  Spark batch doc qua S3A, input_paths CU THE (khong quet ca bucket)
        v
    explode(raw_response) -> 1 dong = 1 candle
        |  map 12 field theo VI TRI, giu string cho gia/volume, giu ca
        |  epoch_ms lan timestamp, giu field "ignore"
        v
    them system metadata (_source_file chuan hoa s3a://, _ingested_at)
        |  LEFT ANTI JOIN voi _source_file da co trong bang Bronze
        |  (neu bang da ton tai) - loai bo file DA XU LY, tranh duplicate
        |  khi rerun
        v
    Delta, mode="append"
        v
    bronze.klines

Bronze KHONG dedup candle, KHONG validate nghiep vu (high>=low...),
KHONG tinh return/SMA/feature, KHONG aggregate - tat ca thuoc Silver/
Gold (xem docs/contracts/silver_contract.md, gold_contract.md).

IDEMPOTENCY KHI RERUN (xem filter_unprocessed_rows() de biet chi tiet
va gioi han): co che nay dam bao AN TOAN cho cac lan RERUN TUAN TU voi
cung input_paths - KHONG xu ly truong hop nhieu job chay DONG THOI.
"""
from __future__ import annotations

import os
import re
import sys
from typing import List, Union

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    ArrayType,
    LongType,
    StringType,
    StructField,
    StructType,
)

BRONZE_TABLE_NAME = "bronze.klines"

# Schema cua file Landing (envelope) DUNG DE DOC JSON DAU VAO - khac voi
# `bronze_klines_schema` (databricks/schemas/bronze_schema.py), la schema
# cua BANG OUTPUT. Khai bao inline o day vi day la chi tiet trien khai
# noi bo cua job nay, khong phai contract dung chung nhieu noi (khong
# tao them file/module rieng - giu don gian dung yeu cau).
_LANDING_ENVELOPE_SCHEMA = StructType([
    StructField("symbol", StringType()),
    StructField("interval", StringType()),
    StructField("fetched_at", StringType()),
    StructField("source_endpoint", StringType()),
    StructField(
        "request_params",
        StructType([
            StructField("symbol", StringType()),
            StructField("interval", StringType()),
            StructField("limit", LongType()),
        ]),
    ),
    # Moi candle la 1 mang 12 phan tu. Khai bao ArrayType(StringType())
    # cho tung candle - Spark JSON reader tu dong stringify cac phan tu
    # la so JSON (open_time, number_of_trades...) khi schema muc tieu la
    # StringType, dung dung tinh than "giu nguyen, chua parse" cua Bronze.
    StructField("raw_response", ArrayType(ArrayType(StringType()))),
])

# Thu tu cot cuoi cung, PHAI khop voi bronze_klines_schema trong
# databricks/schemas/bronze_schema.py (23 cot: 7 metadata + 14 market +
# 2 system).
_BRONZE_COLUMN_ORDER = [
    "symbol", "interval", "fetched_at", "source_endpoint",
    "request_symbol", "request_interval", "request_limit",
    "open_time_ms", "open_time", "open", "high", "low", "close", "volume",
    "close_time_ms", "close_time", "quote_asset_volume", "number_of_trades",
    "taker_buy_base_volume", "taker_buy_quote_volume", "ignore",
    "_source_file", "_ingested_at",
]


def normalize_s3a_uri(path: str) -> str:
    """Chuan hoa 1 URI ve dang s3a:// chinh tac.

    Can thiet vi `_source_file` co the duoc so sanh giua 2 nguon khac
    nhau qua cac lan chay: (1) gia tri `input_file_name()` Spark tra ve
    luc DOC file o lan chay hien tai, va (2) gia tri `_source_file` DA
    LUU trong bang Bronze tu (cac) lan chay truoc. Neu 2 nguon nay khac
    dinh dang (vi du "s3://" vs "s3a://", hoac co dau "/" lap), phep so
    sanh trong LEFT ANTI JOIN se SAI - file da xu ly co the bi coi la
    "chua xu ly" va bi ghi trung khi rerun.

    Quy tac:
    - scheme "s3://" hoac "s3n://" -> doi thanh "s3a://".
    - khong co scheme nao -> gan mac dinh "s3a://".
    - collapse cac dau "/" lien tiep trong PHAN PATH (khong dung vao 2
      dau "//" ngay sau scheme).

    Args:
        path: URI dau vao, vi du "s3://landing//binance/klines/x.json"
            hoac "landing/binance/klines/x.json".

    Returns:
        URI chinh tac dang "s3a://landing/binance/klines/x.json".
    """
    if "://" in path:
        scheme, rest = path.split("://", 1)
        if scheme in ("s3", "s3n"):
            scheme = "s3a"
    else:
        scheme, rest = "s3a", path
    rest = re.sub(r"/{2,}", "/", rest).lstrip("/")
    return f"{scheme}://{rest}"


_normalize_s3a_uri_udf = F.udf(normalize_s3a_uri, StringType())


def configure_s3a_for_minio(
    spark: SparkSession, endpoint: str, access_key: str, secret_key: str
) -> None:
    """Cau hinh Spark de doc qua S3A tro toi MinIO (khong phai AWS S3
    that). Chi can goi ham nay neu Spark session CHUA duoc cau hinh san
    o muc cluster (tren Databricks that, cau hinh nay thuong da co san
    qua cluster policy/instance profile - ham nay chu yeu phuc vu chay
    Spark local de test/dev, hoac cluster chua cau hinh san).
    """
    hadoop_conf = spark._jsc.hadoopConfiguration()
    hadoop_conf.set("fs.s3a.endpoint", endpoint)
    hadoop_conf.set("fs.s3a.access.key", access_key)
    hadoop_conf.set("fs.s3a.secret.key", secret_key)
    hadoop_conf.set("fs.s3a.path.style.access", "true")
    hadoop_conf.set("fs.s3a.connection.ssl.enabled", "false")
    hadoop_conf.set("fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")


def read_landing_envelopes(
    spark: SparkSession, input_paths: Union[str, List[str]]
) -> DataFrame:
    """Doc cac file Landing (envelope JSON) tu `input_paths` CU THE.

    Args:
        spark: SparkSession dang active.
        input_paths: 1 URI hoac list URI (file cu the hoac thu muc) -
            BAT BUOC, KHONG co gia tri mac dinh "quet toan bo bucket" -
            tranh xu ly lai toan bo lich su moi lan chay (yeu cau #5).

    Returns:
        DataFrame theo `_LANDING_ENVELOPE_SCHEMA`, co them cot
        `_source_file_raw` (gia tri `input_file_name()` CHUA chuan hoa).

    Raises:
        ValueError: `input_paths` rong.
    """
    paths = [input_paths] if isinstance(input_paths, str) else list(input_paths)
    if not paths:
        raise ValueError(
            "input_paths khong duoc rong - job nay yeu cau chi dinh ro "
            "file/thu muc can xu ly, khong tu dong quet toan bo bucket."
        )

    return (
        spark.read
        # recursiveFileLookup: Landing luu theo cau truc long nhau
        # (symbol=/interval=/year=/month=/day=/*.json) - can quet sau
        # thay vi chi liet ke file ngay tai input_paths.
        .option("recursiveFileLookup", "true")
        .schema(_LANDING_ENVELOPE_SCHEMA)
        .json(paths)
        .withColumn("_source_file_raw", F.input_file_name())
    )


def explode_candles(envelopes_df: DataFrame) -> DataFrame:
    """Explode `raw_response` - 1 dong envelope -> nhieu dong candle.

    Day la bien doi CAU TRUC DU LIEU (1-nhieu), KHONG phai business
    logic - moi candle van la 1 mang 12 phan tu string, chua duoc dat
    ten hay parse gi o buoc nay.
    """
    return envelopes_df.select(
        "symbol",
        "interval",
        "fetched_at",
        "source_endpoint",
        "request_params",
        "_source_file_raw",
        F.explode("raw_response").alias("candle"),
    )


def map_candle_columns(exploded_df: DataFrame) -> DataFrame:
    """Anh xa 12 phan tu theo VI TRI trong `candle` sang cot co ten.

    Gia/volume GIU STRING (khong cast decimal - se lam o Silver, noi co
    validation va xu ly loi parse ro rang). `open_time`/`close_time`
    duoc giu CA epoch milliseconds (`_ms`) LAN timestamp da convert -
    khong thay the nhau, ca 2 cung ton tai. Field `ignore` (index 11)
    duoc GIU LAI de bao toan day du payload nguon.
    """
    candle = F.col("candle")
    open_time_ms = candle[0].cast("long")
    close_time_ms = candle[6].cast("long")
    return exploded_df.select(
        "symbol",
        "interval",
        "fetched_at",
        "source_endpoint",
        F.col("request_params.symbol").alias("request_symbol"),
        F.col("request_params.interval").alias("request_interval"),
        F.col("request_params.limit").cast("integer").alias("request_limit"),
        "_source_file_raw",
        # --- 12 field theo dung vi tri Binance Klines response ---
        open_time_ms.alias("open_time_ms"),                                 # candle[0]
        (open_time_ms / 1000).cast("timestamp").alias("open_time"),         # derive tu candle[0]
        candle[1].alias("open"),                                            # candle[1] - STRING
        candle[2].alias("high"),                                            # candle[2] - STRING
        candle[3].alias("low"),                                             # candle[3] - STRING
        candle[4].alias("close"),                                           # candle[4] - STRING
        candle[5].alias("volume"),                                         # candle[5] - STRING
        close_time_ms.alias("close_time_ms"),                              # candle[6]
        (close_time_ms / 1000).cast("timestamp").alias("close_time"),      # derive tu candle[6]
        candle[7].alias("quote_asset_volume"),                             # candle[7] - STRING
        candle[8].cast("long").alias("number_of_trades"),                 # candle[8]
        candle[9].alias("taker_buy_base_volume"),                        # candle[9] - STRING
        candle[10].alias("taker_buy_quote_volume"),                     # candle[10] - STRING
        candle[11].alias("ignore"),                                     # candle[11] - GIU LAI
    )


def finalize_metadata(mapped_df: DataFrame) -> DataFrame:
    """Parse `fetched_at` (string ISO8601 tu envelope) sang timestamp,
    chuan hoa `_source_file` ve dang s3a:// chinh tac, va them
    `_ingested_at` (system metadata, thoi diem job nay chay).
    """
    return (
        mapped_df.withColumn(
            "fetched_at",
            F.to_timestamp("fetched_at", "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'"),
        )
        .withColumn("_source_file", _normalize_s3a_uri_udf(F.col("_source_file_raw")))
        .drop("_source_file_raw")
        .withColumn("_ingested_at", F.current_timestamp())
    )


def build_bronze_dataframe(
    spark: SparkSession, input_paths: Union[str, List[str]]
) -> DataFrame:
    """Pipeline day du: doc Landing -> explode -> map -> finalize.

    Tra ve DataFrame DUNG THU TU COT theo `bronze_klines_schema`
    (databricks/schemas/bronze_schema.py) - CHUA loc file da xu ly
    (xem `filter_unprocessed_rows`).
    """
    envelopes_df = read_landing_envelopes(spark, input_paths)
    exploded_df = explode_candles(envelopes_df)
    mapped_df = map_candle_columns(exploded_df)
    final_df = finalize_metadata(mapped_df)
    return final_df.select(*_BRONZE_COLUMN_ORDER)


def filter_unprocessed_rows(
    bronze_df: DataFrame,
    spark: SparkSession,
    table_name: str = BRONZE_TABLE_NAME,
) -> DataFrame:
    """Loai bo cac dong ung voi file DA CO trong bang Bronze (theo cot
    `_source_file`), dung LEFT ANTI JOIN tren Spark DataFrame - KHONG
    collect toan bo danh sach file da xu ly ve Python driver.

    Neu bang Bronze CHUA ton tai (lan chay dau tien), tra ve nguyen
    `bronze_df` (khong co gi de loai bo).

    LUU Y VE PHAM VI IDEMPOTENCY: co che nay dam bao AN TOAN cho cac
    lan RERUN TUAN TU (chay lai job voi cung input_paths sau khi lan
    truoc da thanh cong hoac that bai giua chung) - KHONG xu ly truong
    hop NHIEU JOB CHAY DONG THOI tren cung input_paths. Trong truong
    hop concurrent, ca 2 job co the doc thay "chua co file nao duoc xu
    ly" cung mot luc va van co the ghi trung. Xu ly concurrency (vi du
    qua Delta optimistic concurrency control, hoac lock o tang
    orchestration - Airflow) nam ngoai scope cua PR nay.

    Args:
        bronze_df: DataFrame da qua `build_bronze_dataframe`.
        spark: SparkSession dang active.
        table_name: ten bang Bronze (catalog.schema.table hoac
            schema.table) dung de kiem tra da ton tai va doc
            `_source_file` da xu ly.

    Returns:
        DataFrame chi con cac dong ung voi file CHUA duoc xu ly.
    """
    if not spark.catalog.tableExists(table_name):
        return bronze_df

    processed_files_df = spark.table(table_name).select("_source_file").distinct()
    return bronze_df.join(processed_files_df, on="_source_file", how="left_anti")


def write_bronze(df: DataFrame, table_name: str = BRONZE_TABLE_NAME) -> int:
    """Ghi Delta, mode="append". Tra ve so dong da ghi (0 neu khong co
    gi moi - khong ghi gi ca trong truong hop nay).

    Dung `df.cache()` + 1 lan `.count()` de vua kiem tra rong vua tai
    su dung ket qua cho buoc ghi ben duoi, tranh tinh toan lai toan bo
    pipeline 2 lan (1 lan kiem tra rong, 1 lan ghi that).
    """
    df.cache()
    row_count = df.count()
    if row_count == 0:
        df.unpersist()
        return 0

    df.write.format("delta").mode("append").saveAsTable(table_name)
    df.unpersist()
    return row_count


def main(input_paths: Union[str, List[str]], table_name: str = BRONZE_TABLE_NAME) -> None:
    """Entry point cua job Bronze.

    Neu bien moi truong MINIO_ENDPOINT/MINIO_ACCESS_KEY/MINIO_SECRET_KEY
    co san (dung chung ten bien voi ingestion/src/ingestion/config.py -
    khong tao ten bien moi), tu dong cau hinh S3A truoc khi doc.
    """
    spark = SparkSession.builder.getOrCreate()

    # Ep session timezone ve UTC cho ngu nghia SQL phia JVM (vi du
    # to_timestamp() trong finalize_metadata() parse string thanh
    # timestamp) - dam bao Bronze table LUU dung UTC instant, bat ke
    # JVM/cluster dang chay o timezone nao.
    #
    # GIOI HAN CAN BIET (khong phai bug cua code nay - la gioi han cua
    # chinh PySpark): khi collect() Row ve Python driver de debug/kiem
    # tra thu cong, gia tri datetime.datetime tra ve la NAIVE va bieu
    # dien theo GIO DIA PHUONG CUA TIEN TRINH PYTHON dang chay, KHONG
    # phai UTC - vi PySpark dung
    # `datetime.datetime.fromtimestamp(ts // 1000000)` (khong truyen tz)
    # trong `TimestampType.fromInternal()`, hoan toan doc lap voi
    # "spark.sql.session.timeZone". Gia tri LUU trong Delta table van
    # DUNG (UTC instant chinh xac) - chi phan HIEN THI khi collect() ve
    # Python la theo gio local. Muon lay dung UTC instant tu 1 gia tri
    # da collect(), dung `naive_dt.timestamp()` (epoch giay) thay vi doc
    # truc tiep cac truong nam/thang/ngay/gio cua no.
    spark.conf.set("spark.sql.session.timeZone", "UTC")

    minio_endpoint = os.environ.get("MINIO_ENDPOINT")
    minio_access_key = os.environ.get("MINIO_ACCESS_KEY")
    minio_secret_key = os.environ.get("MINIO_SECRET_KEY")
    if minio_endpoint and minio_access_key and minio_secret_key:
        configure_s3a_for_minio(spark, minio_endpoint, minio_access_key, minio_secret_key)

    bronze_df = build_bronze_dataframe(spark, input_paths)
    new_rows_df = filter_unprocessed_rows(bronze_df, spark, table_name)
    written = write_bronze(new_rows_df, table_name)
    print(f"[bronze] Da ghi {written} dong moi vao {table_name} tu input_paths={input_paths}")


if __name__ == "__main__":
    # Tren Databricks, input_paths thuong duoc truyen qua job parameter
    # (dbutils.widgets). O day dung sys.argv de co the chay tu command
    # line/CI ma khong can moi truong Databricks day du (dbutils khong
    # duoc import o file nay vi ly do nay).
    if len(sys.argv) < 2:
        raise SystemExit(
            "Su dung: python 01_load_klines_bronze.py <input_path1> [input_path2 ...]"
        )
    main(sys.argv[1:])