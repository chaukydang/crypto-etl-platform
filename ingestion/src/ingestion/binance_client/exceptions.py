"""Custom exceptions cho Binance REST client.

Tach biet hoan toan khoi requests.exceptions.* - caller (main.py, va sau
nay la Airflow task) chi can biet 5 exception nay, khong can import hay
xu ly truc tiep requests.exceptions o bat ky dau khac ngoai client.py.
Day la ap dung Dependency Inversion: module cap cao (caller) phu thuoc
vao abstraction (exception cua chinh package nay), khong phu thuoc vao
chi tiet implementation (thu vien requests).
"""
from __future__ import annotations


class BinanceClientError(Exception):
    """Base exception cho toan bo loi tu Binance client.

    Cho phep caller bat 1 exception duy nhat (`except BinanceClientError`)
    neu khong can phan biet loai loi cu the, hoac bat tung loai con ben
    duoi neu can xu ly khac nhau (vi du: timeout thi retry, HTTP 418 thi
    backoff lau hon).
    """


class BinanceTimeoutError(BinanceClientError):
    """Request toi Binance vuot qua timeout da cau hinh (timeout_seconds)."""


class BinanceConnectionError(BinanceClientError):
    """Khong ket noi duoc toi Binance (DNS fail, connection refused,
    network khong on dinh, hoac bat ky loi requests nao khac chua duoc
    phan loai rieng)."""


class BinanceHTTPError(BinanceClientError):
    """Binance tra ve HTTP status code loi (4xx/5xx).

    Giu lai `status_code` de caller phan biet duoc cac truong hop can
    xu ly khac nhau sau nay (vi du 418/429 la rate limit can backoff lau
    hon, 5xx la loi phia Binance nen retry binh thuong) - viec QUYET DINH
    xu ly the nao thuoc ve PR-3.3 (retry), o day chi bao dam thong tin
    can thiet duoc giu lai, khong bi mat.
    """

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(message)


class BinanceInvalidResponseError(BinanceClientError):
    """Response tu Binance khong phai JSON hop le, hoac JSON hop le nhung
    khong dung schema mong doi cua Klines endpoint (phai la list cua
    list - xem docs/contracts/source_contract.md)."""