"""Unit test cho LandingWriter (da sua lai dung docs/contracts/landing_contract.md).

QUAN TRONG: toan bo test o day MOCK filesystem hoan toan (`pathlib.Path.
mkdir`, `builtins.open`, `pathlib.Path.stat`) - KHONG co test nao ghi
file that len disk.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import pytest

from ingestion.landing.exceptions import LandingWriteError
from ingestion.landing.writer import LandingWriter, LandingWriteResult

SAMPLE_RAW_RESPONSE: list[list] = [
    [1752307200000, "65000.10000000", "65010.50000000", "64995.00000000",
     "65005.20000000", "12.34500000", 1752307259999, "802345.67000000",
     145, "6.20000000", "402890.10000000", "0"],
    [1752307260000, "65005.20000000", "65020.00000000", "65000.00000000",
     "65015.75000000", "10.10200000", 1752307319999, "656789.23000000",
     132, "5.05000000", "328500.00000000", "0"],
]

SAMPLE_REQUEST_PARAMS = {"symbol": "BTCUSDT", "interval": "1m", "limit": 5}
SAMPLE_SOURCE_ENDPOINT = "https://api.binance.com/api/v3/klines"

# Timestamp co dinh de test path/filename deterministic.
FIXED_FETCHED_AT = datetime(2026, 7, 14, 12, 34, 56, 789000, tzinfo=timezone.utc)


def _write_with_mocks(writer: LandingWriter, **overrides):
    """Helper: goi writer.write() voi mock filesystem, tra ve
    (LandingWriteResult, written_json_string, mock_mkdir)."""
    defaults = dict(
        symbol="BTCUSDT",
        interval="1m",
        fetched_at=FIXED_FETCHED_AT,
        source_endpoint=SAMPLE_SOURCE_ENDPOINT,
        request_params=SAMPLE_REQUEST_PARAMS,
        raw_response=SAMPLE_RAW_RESPONSE,
    )
    defaults.update(overrides)

    with patch("pathlib.Path.mkdir") as mock_mkdir, \
         patch("builtins.open", mock_open()) as mock_file, \
         patch("pathlib.Path.stat") as mock_stat:
        mock_stat.return_value = MagicMock(st_size=999)
        result = writer.write(**defaults)

    handle = mock_file.return_value
    written = "".join(call.args[0] for call in handle.write.call_args_list)
    return result, written, mock_mkdir


class TestLandingWriterDirectoryStructure:
    """Requirement: Hive-style folder dung 100% contract:
    root/binance/klines/symbol=/interval=/year=/month=/day=/"""

    def test_creates_directory_with_full_hive_style_path(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        result, _, mock_mkdir = _write_with_mocks(writer)

        mock_mkdir.assert_called_once_with(parents=True, exist_ok=True)
        expected_dir = Path(
            "/fake/landing/binance/klines/symbol=BTCUSDT/interval=1m/"
            "year=2026/month=07/day=14"
        )
        assert result.output_path.parent == expected_dir

    def test_directory_creation_is_idempotent_exist_ok(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, _, mock_mkdir = _write_with_mocks(writer)

        _, kwargs = mock_mkdir.call_args
        assert kwargs.get("exist_ok") is True


class TestLandingWriterFilename:
    """Requirement: filename co symbol + interval + UTC milliseconds."""

    def test_filename_has_symbol_interval_and_millis(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        result, _, _ = _write_with_mocks(writer)

        assert result.output_path.name == "BTCUSDT_1m_20260714T123456789Z.json"

    def test_filename_uses_correct_symbol_and_interval(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        result, _, _ = _write_with_mocks(writer, symbol="ETHUSDT", interval="5m")

        assert result.output_path.name.startswith("ETHUSDT_5m_")


class TestLandingWriterEnvelope:
    """Requirement: file content la envelope dung schema contract,
    raw_response KHONG bi thay doi, source_endpoint/request_params dung."""

    def test_envelope_has_all_required_fields(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer)

        envelope = json.loads(written)
        assert set(envelope.keys()) == {
            "symbol", "interval", "fetched_at", "source_endpoint",
            "request_params", "raw_response",
        }

    def test_envelope_symbol_and_interval_correct(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer, symbol="ETHUSDT", interval="5m")

        envelope = json.loads(written)
        assert envelope["symbol"] == "ETHUSDT"
        assert envelope["interval"] == "5m"

    def test_envelope_fetched_at_is_iso8601_with_millis(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer)

        envelope = json.loads(written)
        assert envelope["fetched_at"] == "2026-07-14T12:34:56.789Z"

    def test_envelope_source_endpoint_correct(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer)

        envelope = json.loads(written)
        assert envelope["source_endpoint"] == SAMPLE_SOURCE_ENDPOINT

    def test_envelope_request_params_correct(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer)

        envelope = json.loads(written)
        assert envelope["request_params"] == SAMPLE_REQUEST_PARAMS

    def test_raw_response_unchanged_no_float_conversion(self) -> None:
        """raw_response phai giu nguyen 100% - gia/volume VAN LA STRING,
        khong bi parse thanh float/int."""
        writer = LandingWriter(root_directory="/fake/landing")
        _, written, _ = _write_with_mocks(writer)

        envelope = json.loads(written)
        assert envelope["raw_response"] == SAMPLE_RAW_RESPONSE
        # Xac nhan cu the: gia van la string, khong bi convert thanh so
        assert isinstance(envelope["raw_response"][0][1], str)
        assert envelope["raw_response"][0][1] == "65000.10000000"


class TestLandingWriterOverwriteProtection:
    """Requirement: khong overwrite file cu."""

    def test_overwrite_protection_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with patch("pathlib.Path.mkdir"), \
             patch("builtins.open", side_effect=FileExistsError()):
            with pytest.raises(LandingWriteError, match="da ton tai"):
                writer.write(
                    symbol="BTCUSDT",
                    interval="1m",
                    fetched_at=FIXED_FETCHED_AT,
                    source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                    request_params=SAMPLE_REQUEST_PARAMS,
                    raw_response=SAMPLE_RAW_RESPONSE,
                )

    def test_overwrite_protection_uses_exclusive_create_mode(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with patch("pathlib.Path.mkdir"), \
             patch("builtins.open", mock_open()) as mock_file, \
             patch("pathlib.Path.stat") as mock_stat:
            mock_stat.return_value = MagicMock(st_size=10)
            writer.write(
                symbol="BTCUSDT",
                interval="1m",
                fetched_at=FIXED_FETCHED_AT,
                source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                request_params=SAMPLE_REQUEST_PARAMS,
                raw_response=SAMPLE_RAW_RESPONSE,
            )

        args, _ = mock_file.call_args
        assert args[1] == "x"

    def test_same_symbol_interval_fetched_at_produces_same_path(self) -> None:
        """Idempotency: cung (symbol, interval, fetched_at) phai luon
        tao ra CUNG 1 path."""
        writer1 = LandingWriter(root_directory="/fake/landing")
        writer2 = LandingWriter(root_directory="/fake/landing")

        result1, _, _ = _write_with_mocks(writer1)
        result2, _, _ = _write_with_mocks(writer2)

        assert result1.output_path == result2.output_path


class TestLandingWriterInvalidInput:
    """Requirement: loi filesystem va input khong hop le phai raise
    LandingWriteError, khong phai exception tho."""

    def test_mkdir_failure_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with patch("pathlib.Path.mkdir", side_effect=OSError("permission denied")):
            with pytest.raises(LandingWriteError, match="Khong tao duoc thu muc"):
                writer.write(
                    symbol="BTCUSDT",
                    interval="1m",
                    fetched_at=FIXED_FETCHED_AT,
                    source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                    request_params=SAMPLE_REQUEST_PARAMS,
                    raw_response=SAMPLE_RAW_RESPONSE,
                )

    def test_write_io_error_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with patch("pathlib.Path.mkdir"), \
             patch("builtins.open", side_effect=OSError("disk full")):
            with pytest.raises(LandingWriteError, match="Khong ghi duoc file"):
                writer.write(
                    symbol="BTCUSDT",
                    interval="1m",
                    fetched_at=FIXED_FETCHED_AT,
                    source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                    request_params=SAMPLE_REQUEST_PARAMS,
                    raw_response=SAMPLE_RAW_RESPONSE,
                )

    def test_empty_symbol_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with pytest.raises(LandingWriteError, match="symbol khong duoc rong"):
            writer.write(
                symbol="",
                interval="1m",
                fetched_at=FIXED_FETCHED_AT,
                source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                request_params=SAMPLE_REQUEST_PARAMS,
                raw_response=SAMPLE_RAW_RESPONSE,
            )

    def test_empty_interval_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")

        with pytest.raises(LandingWriteError, match="interval khong duoc rong"):
            writer.write(
                symbol="BTCUSDT",
                interval="",
                fetched_at=FIXED_FETCHED_AT,
                source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                request_params=SAMPLE_REQUEST_PARAMS,
                raw_response=SAMPLE_RAW_RESPONSE,
            )

    def test_naive_fetched_at_raises_landing_write_error(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        naive_ts = datetime(2026, 7, 14, 12, 34, 56)  # KHONG co tzinfo

        with pytest.raises(LandingWriteError, match="timezone-aware"):
            writer.write(
                symbol="BTCUSDT",
                interval="1m",
                fetched_at=naive_ts,
                source_endpoint=SAMPLE_SOURCE_ENDPOINT,
                request_params=SAMPLE_REQUEST_PARAMS,
                raw_response=SAMPLE_RAW_RESPONSE,
            )


class TestLandingWriterEmptyRawResponse:
    """Requirement: empty raw_response van hop le (khong phai error case)."""

    def test_empty_raw_response_is_valid(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        result, written, _ = _write_with_mocks(writer, raw_response=[])

        envelope = json.loads(written)
        assert envelope["raw_response"] == []
        assert result.record_count == 0


class TestLandingWriterSuccessfulWrite:
    """Requirement: successful write - tra ve dung LandingWriteResult."""

    def test_successful_write_returns_correct_result(self) -> None:
        writer = LandingWriter(root_directory="/fake/landing")
        result, _, _ = _write_with_mocks(writer)

        assert isinstance(result, LandingWriteResult)
        assert result.record_count == 2
        assert result.file_size_bytes == 999
        assert result.output_path.name == "BTCUSDT_1m_20260714T123456789Z.json"