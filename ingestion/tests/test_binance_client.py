"""Unit test cho BinanceClient.

QUAN TRONG: toan bo test o day MOCK `requests.Session` hoan toan - KHONG
co test nao goi internet that (khong duoc phep goi Binance API that
trong unit test, vi se lam test cham, flaky, va phu thuoc mang). Neu sau
nay can integration test goi API that, se tach thanh 1 file/marker rieng
(vi du `@pytest.mark.integration`), khong lam o PR nay.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import requests

from ingestion.binance_client.client import BinanceClient
from ingestion.binance_client.exceptions import (
    BinanceConnectionError,
    BinanceHTTPError,
    BinanceInvalidResponseError,
    BinanceTimeoutError,
)

# Du lieu mau lay tu tests/sample_data/landing_sample.json (repo root)
# de nhat quan voi contract da thiet ke o Phase 2 - khong tu bia so lieu
# moi khong lien quan gi den phan con lai cua du an.
SAMPLE_KLINES: list[list] = [
    [1752307200000, "65000.10000000", "65010.50000000", "64995.00000000",
     "65005.20000000", "12.34500000", 1752307259999, "802345.67000000",
     145, "6.20000000", "402890.10000000", "0"],
    [1752307260000, "65005.20000000", "65020.00000000", "65000.00000000",
     "65015.75000000", "10.10200000", 1752307319999, "656789.23000000",
     132, "5.05000000", "328500.00000000", "0"],
]


def _make_mock_session(
    status_code: int = 200,
    json_data: object = None,
    json_side_effect: BaseException | None = None,
    text: str = "",
) -> MagicMock:
    """Tao mock `requests.Session` voi mock response cau hinh san.

    Dung `spec=requests.Session` de mock chi cho phep goi cac method
    thuc su ton tai tren `requests.Session` (neu code goi nham 1 method
    khong ton tai, test se fail ngay thay vi mock am tham tra ve
    MagicMock khac).
    """
    mock_response = MagicMock()
    mock_response.status_code = status_code
    mock_response.text = text
    if json_side_effect is not None:
        mock_response.json.side_effect = json_side_effect
    else:
        mock_response.json.return_value = json_data

    mock_session = MagicMock(spec=requests.Session)
    mock_session.get.return_value = mock_response
    return mock_session


class TestGetKlinesSuccess:
    """Cac truong hop thanh cong - response hop le tu Binance."""

    def test_success_returns_raw_json_unchanged(self) -> None:
        session = _make_mock_session(status_code=200, json_data=SAMPLE_KLINES)
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        result = client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        assert result == SAMPLE_KLINES
        # Dam bao KHONG convert/parse - gia van la string y nguyen tu Binance
        assert result[0][1] == "65000.10000000"
        assert isinstance(result[0][1], str)

    def test_uses_session_get_not_module_level_requests_get(self) -> None:
        """Xac nhan client goi qua self._session.get(), khong goi
        requests.get() truc tiep (khong the mock/test duoc neu goi truc
        tiep module-level function)."""
        session = _make_mock_session(json_data=SAMPLE_KLINES)
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        session.get.assert_called_once()

    def test_request_params_mapped_correctly(self) -> None:
        session = _make_mock_session(json_data=SAMPLE_KLINES)
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        call_kwargs = session.get.call_args.kwargs
        assert call_kwargs["params"]["symbol"] == "BTCUSDT"
        assert call_kwargs["params"]["interval"] == "1m"
        assert call_kwargs["params"]["limit"] == 2
        assert call_kwargs["timeout"] == 10

    def test_optional_start_end_time_mapped_to_camel_case(self) -> None:
        """start_time/end_time (snake_case, tham so Python) phai duoc map
        sang startTime/endTime (camelCase, dung quy uoc cua Binance API -
        xem docs/contracts/source_contract.md)."""
        session = _make_mock_session(json_data=SAMPLE_KLINES)
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        client.get_klines(
            symbol="BTCUSDT",
            interval="1m",
            limit=2,
            start_time=1752307200000,
            end_time=1752307319999,
        )

        call_kwargs = session.get.call_args.kwargs
        assert call_kwargs["params"]["startTime"] == 1752307200000
        assert call_kwargs["params"]["endTime"] == 1752307319999

    def test_optional_params_omitted_when_not_provided(self) -> None:
        session = _make_mock_session(json_data=SAMPLE_KLINES)
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        call_kwargs = session.get.call_args.kwargs
        assert "startTime" not in call_kwargs["params"]
        assert "endTime" not in call_kwargs["params"]

    def test_empty_response_returns_empty_list(self) -> None:
        session = _make_mock_session(status_code=200, json_data=[])
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=10, session=session
        )

        result = client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        assert result == []


class TestGetKlinesErrors:
    """Cac truong hop loi - phai raise dung custom exception, khong de
    leak requests.exceptions.* ra ngoai."""

    def test_timeout_raises_binance_timeout_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = requests.exceptions.Timeout("simulated timeout")
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceTimeoutError):
            client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

    def test_connection_error_raises_binance_connection_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = requests.exceptions.ConnectionError("simulated conn error")
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceConnectionError):
            client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

    def test_other_request_exception_also_raises_connection_error(self) -> None:
        """Cac loi requests khac (khong phai Timeout/ConnectionError rieng
        biet) van phai duoc bat va wrap, khong duoc leak ra ngoai."""
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = requests.exceptions.TooManyRedirects("simulated")
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceConnectionError):
            client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

    def test_http_error_status_raises_binance_http_error_with_status_code(self) -> None:
        session = _make_mock_session(status_code=418, text="I'm a teapot (rate limited)")
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceHTTPError) as exc_info:
            client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

        assert exc_info.value.status_code == 418

    def test_invalid_json_raises_binance_invalid_response_error(self) -> None:
        session = _make_mock_session(
            status_code=200, json_side_effect=ValueError("not valid json")
        )
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceInvalidResponseError):
            client.get_klines(symbol="BTCUSDT", interval="1m", limit=2)

    def test_non_list_response_raises_binance_invalid_response_error(self) -> None:
        """Binance tra ve object (vi du khi symbol sai: {"code":-1121,...})
        thay vi list - client phai phat hien va raise, khong duoc coi day
        la thanh cong."""
        session = _make_mock_session(
            status_code=200,
            json_data={"code": -1121, "msg": "Invalid symbol."},
        )
        client = BinanceClient(
            base_url="https://api.binance.com", timeout_seconds=5, session=session
        )

        with pytest.raises(BinanceInvalidResponseError):
            client.get_klines(symbol="INVALID", interval="1m", limit=2)