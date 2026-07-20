"""Unit test cho Bronze layer (databricks/notebooks/bronze/01_load_klines_bronze.py).

Dung Spark LOCAL THAT (khong the "mock" logic PySpark - day la cach
test chuan cho code Spark) nhung KHONG ket noi MinIO/S3 that (doc file
JSON tu local disk qua "file://") va KHONG dung Delta that (mo phong
"bang Bronze da ton tai" bang temp view, du de test logic anti-join).

File notebook bat dau bang so ("01_...") nen khong the `import` truc
tiep - load bang importlib.util theo duong dan file.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "databricks"
    / "notebooks"
    / "bronze"
    / "01_load_klines_bronze.py"
)
_spec = importlib.util.spec_from_file_location("bronze_notebook", _MODULE_PATH)
bronze_notebook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bronze_notebook)


# Du lieu Landing THAT (dung nguyen mau ban da xac nhan) - 1 candle.
VERIFIED_LANDING_ENVELOPE = {
    "symbol": "BTCUSDT",
    "interval": "1m",
    "fetched_at": "2026-07-19T13:42:01.510Z",
    "source_endpoint": "https://api.binance.com/api/v3/klines",
    "request_params": {"symbol": "BTCUSDT", "interval": "1m", "limit": 5},
    "raw_response": [
        [
            1784468280000,
            "64425.01000000",
            "64425.01000000",
            "64412.00000000",
            "64412.00000000",
            "5.94652000",
            1784468339999,
            "383069.99571340",
            561,
            "5.20543000",
            "335330.85593310",
            "0",
        ]
    ],
}


@pytest.fixture(scope="module")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("test_bronze_mapping")
        .config("spark.sql.shuffle.partitions", "1")
        # Can cho to_timestamp() trong finalize_metadata() parse dung
        # UTC instant tu string envelope (KHONG anh huong wall-clock khi
        # collect() ve Python - xem giai thich trong
        # databricks/notebooks/bronze/01_load_klines_bronze.py va cac
        # test ben duoi dung .timestamp() thay vi so sanh wall-clock).
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture()
def landing_file(tmp_path: Path) -> str:
    """Ghi 1 file Landing THAT xuong local disk, tra ve URI 'file://'
    tuong duong voi 1 file trong MinIO (chi khac scheme, logic doc/xu
    ly giong het s3a://)."""
    file_path = tmp_path / "BTCUSDT_1m_20260719T134201510Z.json"
    file_path.write_text(json.dumps(VERIFIED_LANDING_ENVELOPE), encoding="utf-8")
    return f"file://{file_path}"


class TestNormalizeS3aUri:
    """Yeu cau #4: chuan hoa URI truoc khi so sanh."""

    def test_s3_scheme_converted_to_s3a(self) -> None:
        assert (
            bronze_notebook.normalize_s3a_uri("s3://landing/x.json")
            == "s3a://landing/x.json"
        )

    def test_s3n_scheme_converted_to_s3a(self) -> None:
        assert (
            bronze_notebook.normalize_s3a_uri("s3n://landing/x.json")
            == "s3a://landing/x.json"
        )

    def test_missing_scheme_gets_s3a_prefix(self) -> None:
        assert bronze_notebook.normalize_s3a_uri("landing/x.json") == "s3a://landing/x.json"

    def test_duplicate_slashes_collapsed(self) -> None:
        assert (
            bronze_notebook.normalize_s3a_uri("s3a://landing//binance//klines/x.json")
            == "s3a://landing/binance/klines/x.json"
        )

    def test_already_canonical_unchanged(self) -> None:
        assert (
            bronze_notebook.normalize_s3a_uri("s3a://landing/binance/klines/x.json")
            == "s3a://landing/binance/klines/x.json"
        )


class TestBuildBronzeDataFrame:
    """Yeu cau chinh: explode + map 12 field + giu string + giu ca
    epoch_ms lan timestamp + giu field ignore."""

    def test_explodes_one_candle_per_row(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        assert df.count() == 1

    def test_output_columns_match_23_column_schema(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        assert df.columns == bronze_notebook._BRONZE_COLUMN_ORDER
        assert len(df.columns) == 23

    def test_price_and_volume_fields_remain_string(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        dtypes = dict(df.dtypes)
        for col in [
            "open", "high", "low", "close", "volume",
            "quote_asset_volume", "taker_buy_base_volume", "taker_buy_quote_volume",
        ]:
            assert dtypes[col] == "string", f"{col} phai la string, dang la {dtypes[col]}"

    def test_ignore_field_is_preserved(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        assert row["ignore"] == "0"

    def test_open_time_has_both_ms_and_timestamp(self, spark, landing_file: str) -> None:
        """QUAN TRONG ve semantics: `row["open_time"]` la datetime.datetime
        NAIVE, bieu dien theo GIO DIA PHUONG CUA TIEN TRINH PYTHON dang
        chay test - KHONG phai UTC wall-clock, bat ke
        "spark.sql.session.timeZone" la gi (day la hanh vi cua chinh
        `pyspark.sql.types.TimestampType.fromInternal()`, dung
        `datetime.fromtimestamp()` KHONG truyen tz).

        Vi vay KHONG duoc so sanh truc tiep cac truong gio/phut cua no
        (se sai tren may khac UTC). Cach dung: goi `.timestamp()` tren
        gia tri naive nay - Python coi no la gio local va tinh dung
        epoch UTC tuong ung, chinh la phep nghich dao cua
        `fromtimestamp()` ma PySpark da dung de tao ra gia tri - cho ket
        qua DUNG bat ke may chay o timezone nao (da verify thuc te voi
        UTC+7, UTC-8, UTC).
        """
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        assert row["open_time_ms"] == 1784468280000
        expected_epoch_seconds = 1784468280000 / 1000
        actual_epoch_seconds = row["open_time"].timestamp()
        assert actual_epoch_seconds == pytest.approx(expected_epoch_seconds, abs=1e-3)

    def test_close_time_has_both_ms_and_timestamp(self, spark, landing_file: str) -> None:
        """Xem docstring cua test_open_time_has_both_ms_and_timestamp -
        cung ly do, cung cach so sanh instant qua .timestamp()."""
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        assert row["close_time_ms"] == 1784468339999
        expected_epoch_seconds = 1784468339999 / 1000
        actual_epoch_seconds = row["close_time"].timestamp()
        assert actual_epoch_seconds == pytest.approx(expected_epoch_seconds, abs=1e-3)

    def test_market_values_match_verified_sample_exactly(
        self, spark, landing_file: str
    ) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        assert row["open"] == "64425.01000000"
        assert row["high"] == "64425.01000000"
        assert row["low"] == "64412.00000000"
        assert row["close"] == "64412.00000000"
        assert row["volume"] == "5.94652000"
        assert row["quote_asset_volume"] == "383069.99571340"
        assert row["number_of_trades"] == 561
        assert row["taker_buy_base_volume"] == "5.20543000"
        assert row["taker_buy_quote_volume"] == "335330.85593310"

    def test_metadata_flattened_correctly(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        assert row["symbol"] == "BTCUSDT"
        assert row["interval"] == "1m"
        assert row["source_endpoint"] == "https://api.binance.com/api/v3/klines"
        assert row["request_symbol"] == "BTCUSDT"
        assert row["request_interval"] == "1m"
        assert row["request_limit"] == 5

    def test_fetched_at_parsed_to_timestamp(self, spark, landing_file: str) -> None:
        """Cung ly do voi test open_time/close_time o tren:
        `row["fetched_at"]` cung la naive local datetime khi collect(),
        nen so sanh qua instant (.timestamp()) thay vi wall-clock. Gia
        tri UTC instant mong doi duoc tinh tu chinh string ISO 8601 that
        trong envelope ("2026-07-19T13:42:01.510Z")."""
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        expected_epoch_seconds = datetime(
            2026, 7, 19, 13, 42, 1, 510000, tzinfo=timezone.utc
        ).timestamp()
        actual_epoch_seconds = row["fetched_at"].timestamp()
        assert actual_epoch_seconds == pytest.approx(expected_epoch_seconds, abs=1e-3)

    def test_source_file_is_normalized(self, spark, landing_file: str) -> None:
        df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        row = df.collect()[0]
        # file:// khong phai s3/s3n nen scheme giu nguyen "file", chi
        # kiem tra khong con dau "/" lap va co dung 1 dau "://"
        assert "://" in row["_source_file"]
        assert "//" not in row["_source_file"].split("://", 1)[1]

    def test_empty_input_paths_raises_value_error(self, spark) -> None:
        with pytest.raises(ValueError, match="khong duoc rong"):
            bronze_notebook.build_bronze_dataframe(spark, [])


class TestFilterUnprocessedRows:
    """Yeu cau #5/#3: khong duplicate khi rerun, dung LEFT ANTI JOIN
    (khong collect toan bo _source_file ve Python)."""

    def test_returns_unchanged_when_table_does_not_exist(
        self, spark, landing_file: str
    ) -> None:
        bronze_df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        result = bronze_notebook.filter_unprocessed_rows(
            bronze_df, spark, table_name="bronze_table_khong_ton_tai_xyz"
        )
        assert result.count() == bronze_df.count()

    def test_filters_out_already_processed_source_file(
        self, spark, landing_file: str
    ) -> None:
        bronze_df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        source_file_value = bronze_df.collect()[0]["_source_file"]

        # Mo phong "bang Bronze da ton tai" bang temp view - KHONG can
        # Delta that, vi spark.catalog.tableExists() va spark.table()
        # deu hoat dong dung voi temp view.
        bronze_df.select("_source_file").createOrReplaceTempView("existing_bronze_table")

        result = bronze_notebook.filter_unprocessed_rows(
            bronze_df, spark, table_name="existing_bronze_table"
        )
        assert result.count() == 0

        spark.catalog.dropTempView("existing_bronze_table")

    def test_keeps_rows_from_different_source_file(
        self, spark, tmp_path: Path
    ) -> None:
        # File A da "xu ly roi" (gia lap qua temp view), file B la moi.
        file_a = tmp_path / "BTCUSDT_1m_A.json"
        file_a.write_text(json.dumps(VERIFIED_LANDING_ENVELOPE), encoding="utf-8")
        envelope_b = dict(VERIFIED_LANDING_ENVELOPE)
        envelope_b["fetched_at"] = "2026-07-19T14:00:00.000Z"
        file_b = tmp_path / "BTCUSDT_1m_B.json"
        file_b.write_text(json.dumps(envelope_b), encoding="utf-8")

        df_a = bronze_notebook.build_bronze_dataframe(spark, f"file://{file_a}")
        df_a.select("_source_file").createOrReplaceTempView("existing_bronze_table_2")

        df_both = bronze_notebook.build_bronze_dataframe(
            spark, [f"file://{file_a}", f"file://{file_b}"]
        )
        result = bronze_notebook.filter_unprocessed_rows(
            df_both, spark, table_name="existing_bronze_table_2"
        )

        # Chi con dong tu file B (file A da bi loc vi "da xu ly")
        assert result.count() == 1
        remaining_source_file = result.collect()[0]["_source_file"]
        assert "BTCUSDT_1m_B.json" in remaining_source_file

        spark.catalog.dropTempView("existing_bronze_table_2")


class TestWriteBronze:
    """Yeu cau: khong ghi gi neu khong co dong moi (empty DataFrame)."""

    def test_write_bronze_returns_zero_for_empty_dataframe(
        self, spark, landing_file: str
    ) -> None:
        bronze_df = bronze_notebook.build_bronze_dataframe(spark, landing_file)
        empty_df = bronze_df.filter("1 = 0")  # DataFrame rong, giu nguyen schema
        # Khong goi thuc su .write vi khong co Delta/catalog that trong
        # moi truong test - chi kiem tra nhanh short-circuit tra ve 0
        # TRUOC KHI cham vao .write (rong thi return som).
        written = bronze_notebook.write_bronze(empty_df, table_name="khong_quan_trong")
        assert written == 0