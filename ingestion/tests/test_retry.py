"""Unit test cho retry wrapper (`get_klines_with_retry`).

Mock `BinanceClient.get_klines` TRUC TIEP (khong mock lai
`requests.Session` - HTTP layer da duoc test rieng o
`test_binance_client.py`, o day chi test LOGIC RETRY). KHONG co test
nao goi internet that va KHONG can cho (sleep) lau - dung
min_wait/max_wait rat nho (0.01s/0.02s) de test chay nhanh.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from ingestion.binance_client.client import BinanceClient
from ingestion.binance_client.exceptions import (
    BinanceConnectionError,
    BinanceHTTPError,
    BinanceInvalidResponseError,
    BinanceTimeoutError,
)
from ingestion.binance_client.retry import get_klines_with_retry

SAMPLE_KLINES: list[list] = [
    [1752307200000, "65000.10000000", "65010.50000000", "64995.00000000",
     "65005.20000000", "12.34500000", 1752307259999, "802345.67000000",
     145, "6.20000000", "402890.10000000", "0"],
]

# Wait time cuc nho de test chay nhanh (khong lien quan gia tri that se
# dung trong .env production - do la trach nhiem cua config.py).
_FAST_RETRY_KWARGS = {
    "max_retries": 3,
    "min_wait_seconds": 0.01,
    "max_wait_seconds": 0.02,
}


def _make_mock_client() -> MagicMock:
    """Mock toan bo BinanceClient - `spec=BinanceClient` dam bao chi
    duoc goi method thuc su ton tai tren class that."""
    return MagicMock(spec=BinanceClient)


class TestRetrySucceedsEventually:
    """Cac loi RETRYABLE, thanh cong o lan thu tiep theo."""

    def test_timeout_then_success(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = [
            BinanceTimeoutError("simulated timeout"),
            SAMPLE_KLINES,
        ]

        result = get_klines_with_retry(
            client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
        )

        assert result == SAMPLE_KLINES
        assert client.get_klines.call_count == 2

    def test_connection_error_then_success(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = [
            BinanceConnectionError("simulated connection error"),
            SAMPLE_KLINES,
        ]

        result = get_klines_with_retry(
            client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
        )

        assert result == SAMPLE_KLINES
        assert client.get_klines.call_count == 2

    def test_http_500_then_success(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = [
            BinanceHTTPError(status_code=500, message="simulated server error"),
            SAMPLE_KLINES,
        ]

        result = get_klines_with_retry(
            client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
        )

        assert result == SAMPLE_KLINES
        assert client.get_klines.call_count == 2

    def test_http_429_then_success(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = [
            BinanceHTTPError(status_code=429, message="simulated rate limit"),
            SAMPLE_KLINES,
        ]

        result = get_klines_with_retry(
            client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
        )

        assert result == SAMPLE_KLINES
        assert client.get_klines.call_count == 2

    def test_http_503_then_success(self) -> None:
        """503 (Service Unavailable) la 1 ma 5xx khac 500 - xac nhan
        logic dung khoang [500, 599] chu khong hardcode rieng ma 500."""
        client = _make_mock_client()
        client.get_klines.side_effect = [
            BinanceHTTPError(status_code=503, message="simulated service unavailable"),
            SAMPLE_KLINES,
        ]

        result = get_klines_with_retry(
            client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
        )

        assert result == SAMPLE_KLINES
        assert client.get_klines.call_count == 2


class TestRetryDoesNotRetryNonRetryable:
    """Cac loi KHONG duoc phep retry - phai raise ngay lap tuc, chi goi
    `get_klines` DUNG 1 LAN."""

    def test_http_400_raises_immediately_no_retry(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceHTTPError(
            status_code=400, message="simulated bad request"
        )

        with pytest.raises(BinanceHTTPError) as exc_info:
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert exc_info.value.status_code == 400
        assert client.get_klines.call_count == 1

    def test_http_401_raises_immediately_no_retry(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceHTTPError(
            status_code=401, message="simulated unauthorized"
        )

        with pytest.raises(BinanceHTTPError):
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert client.get_klines.call_count == 1

    def test_http_403_raises_immediately_no_retry(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceHTTPError(
            status_code=403, message="simulated forbidden"
        )

        with pytest.raises(BinanceHTTPError):
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert client.get_klines.call_count == 1

    def test_http_404_raises_immediately_no_retry(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceHTTPError(
            status_code=404, message="simulated not found"
        )

        with pytest.raises(BinanceHTTPError):
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert client.get_klines.call_count == 1

    def test_invalid_response_error_raises_immediately_no_retry(self) -> None:
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceInvalidResponseError(
            "simulated invalid schema"
        )

        with pytest.raises(BinanceInvalidResponseError):
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert client.get_klines.call_count == 1


class TestRetryExhausted:
    """Het so lan retry ma van loi -> raise lai exception CUOI CUNG."""

    def test_exhausts_retries_and_raises_last_exception(self) -> None:
        client = _make_mock_client()
        # max_retries=3 -> toi da 1 (lan dau) + 3 (retry) = 4 lan goi.
        client.get_klines.side_effect = [
            BinanceTimeoutError("timeout attempt 1"),
            BinanceTimeoutError("timeout attempt 2"),
            BinanceTimeoutError("timeout attempt 3"),
            BinanceTimeoutError("timeout attempt 4 - final"),
        ]

        with pytest.raises(BinanceTimeoutError, match="attempt 4 - final"):
            get_klines_with_retry(
                client, symbol="BTCUSDT", interval="1m", limit=5, **_FAST_RETRY_KWARGS
            )

        assert client.get_klines.call_count == 4

    def test_max_retries_zero_means_single_attempt(self) -> None:
        """max_retries=0 nghia la khong retry chut nao - chi 1 lan goi
        duy nhat, that bai la raise ngay."""
        client = _make_mock_client()
        client.get_klines.side_effect = BinanceTimeoutError("simulated timeout")

        with pytest.raises(BinanceTimeoutError):
            get_klines_with_retry(
                client,
                symbol="BTCUSDT",
                interval="1m",
                limit=5,
                max_retries=0,
                min_wait_seconds=0.01,
                max_wait_seconds=0.02,
            )

        assert client.get_klines.call_count == 1


class TestRetryCallArguments:
    """Xac nhan retry wrapper truyen dung tham so cho get_klines, bao
    gom ca optional start_time/end_time."""

    def test_passes_symbol_interval_limit_correctly(self) -> None:
        client = _make_mock_client()
        client.get_klines.return_value = SAMPLE_KLINES

        get_klines_with_retry(
            client, symbol="ETHUSDT", interval="5m", limit=10, **_FAST_RETRY_KWARGS
        )

        client.get_klines.assert_called_once_with(
            symbol="ETHUSDT",
            interval="5m",
            limit=10,
            start_time=None,
            end_time=None,
        )

    def test_passes_optional_start_end_time(self) -> None:
        client = _make_mock_client()
        client.get_klines.return_value = SAMPLE_KLINES

        get_klines_with_retry(
            client,
            symbol="BTCUSDT",
            interval="1m",
            limit=5,
            start_time=1752307200000,
            end_time=1752307319999,
            **_FAST_RETRY_KWARGS,
        )

        client.get_klines.assert_called_once_with(
            symbol="BTCUSDT",
            interval="1m",
            limit=5,
            start_time=1752307200000,
            end_time=1752307319999,
        )