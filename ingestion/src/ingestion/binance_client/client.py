"""Binance REST client - chi chiu trach nhiem goi HTTP va tra ve raw JSON.

Single Responsibility: class nay CHI biet cach goi endpoint Klines va
map loi HTTP/network sang exception cua chinh package - khong retry,
khong polling, khong ghi file, khong convert schema. Cac trach nhiem do
thuoc ve PR khac/layer khac (Open/Closed Principle: khi PR-3.3 them
retry, code retry se WRAP client nay tu ben ngoai - vi du bang decorator
tenacity o call site trong main.py hoac 1 wrapper rieng - khong can sua
doi BinanceClient).
"""
from __future__ import annotations

import logging
from typing import Any, Optional

import requests

from ingestion.binance_client.exceptions import (
    BinanceConnectionError,
    BinanceHTTPError,
    BinanceInvalidResponseError,
    BinanceTimeoutError,
)

logger = logging.getLogger("ingestion.binance_client")

_KLINES_PATH = "/api/v3/klines"


class BinanceClient:
    """HTTP client cho Binance public REST API (hien tai chi ho tro
    endpoint Klines - `GET /api/v3/klines`).

    Client tra ve dung Y NGUYEN response JSON tu Binance (list cua list,
    gia/volume la string) - xem docs/contracts/source_contract.md. Khong
    parse float, khong doi ten field, khong them audit column - nhung
    viec do thuoc ve Landing/Bronze layer, khong phai trach nhiem cua
    client nay.
    """

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float,
        session: Optional[requests.Session] = None,
    ) -> None:
        """Khoi tao Binance client.

        Args:
            base_url: Base URL cua Binance API, vi du
                "https://api.binance.com" (khong can dau "/" o cuoi).
            timeout_seconds: Timeout (giay) ap dung cho moi request.
            session: `requests.Session` co the inject tu ben ngoai - neu
                khong truyen, client tu tao 1 session moi. Cho phep unit
                test truyen vao mock session thay vi goi internet that
                (Dependency Inversion: class nay phu thuoc vao abstraction
                `requests.Session`, khong tu quyet dinh cach tao no).
        """
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._session: requests.Session = session if session is not None else requests.Session()

    def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
    ) -> list[Any]:
        """Goi `GET /api/v3/klines`, tra ve raw JSON tu Binance khong doi.

        Args:
            symbol: Symbol can lay, vi du "BTCUSDT".
            interval: Interval, vi du "1m".
            limit: So nen toi da tra ve (Binance gioi han 1-1000 - viec
                validate gia tri nay thuoc ve `config.py`, khong lap lai
                o day de tranh validate 2 lan o 2 noi khac nhau).
            start_time: epoch ms, optional - map sang query param Binance
                "startTime" (camelCase, khac voi tham so ham nay - xem
                docs/contracts/source_contract.md muc Request Parameters).
            end_time: epoch ms, optional - map sang query param "endTime".

        Returns:
            List cua list, Y NGUYEN response Binance tra ve - khong
            convert kieu du lieu, khong parse float, khong them field.

        Raises:
            BinanceTimeoutError: request vuot qua `timeout_seconds`.
            BinanceConnectionError: loi ket noi (DNS/refused/network...).
            BinanceHTTPError: Binance tra ve HTTP status loi (4xx/5xx).
            BinanceInvalidResponseError: response khong phai JSON hop le,
                hoac JSON hop le nhung khong phai list (sai schema Klines).
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "interval": interval,
            "limit": limit,
        }
        if start_time is not None:
            params["startTime"] = start_time
        if end_time is not None:
            params["endTime"] = end_time

        url = f"{self._base_url}{_KLINES_PATH}"

        try:
            response = self._session.get(url, params=params, timeout=self._timeout_seconds)
        except requests.exceptions.Timeout as exc:
            raise BinanceTimeoutError(
                f"Request toi {url} vuot qua timeout {self._timeout_seconds}s"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise BinanceConnectionError(f"Khong ket noi duoc toi {url}") from exc
        except requests.exceptions.RequestException as exc:
            # Bat het cac loi requests con lai chua duoc phan loai rieng
            # (vi du InvalidURL, TooManyRedirects). Luu y thu tu except o
            # tren: Timeout va ConnectionError deu la subclass cua
            # RequestException, nen PHAI dat truoc block nay - neu dao
            # nguoc thu tu, 2 except cu the o tren se khong bao gio duoc
            # match (block RequestException se bat het truoc). Khong de
            # exception cua thu vien requests "leak" ra ngoai client nay.
            raise BinanceConnectionError(
                f"Loi khong xac dinh khi goi {url}: {exc}"
            ) from exc

        if response.status_code != 200:
            raise BinanceHTTPError(
                status_code=response.status_code,
                message=(
                    f"Binance tra ve HTTP {response.status_code} cho {url}: "
                    f"{response.text[:500]}"
                ),
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise BinanceInvalidResponseError(
                f"Response tu {url} khong phai JSON hop le"
            ) from exc

        if not isinstance(data, list):
            raise BinanceInvalidResponseError(
                f"Response tu {url} khong phai list nhu ky vong cua Klines "
                f"endpoint (nhan duoc kieu {type(data).__name__}): {data!r}"
            )

        logger.debug(
            "get_klines thanh cong: symbol=%s interval=%s record_count=%d",
            symbol,
            interval,
            len(data),
        )
        return data