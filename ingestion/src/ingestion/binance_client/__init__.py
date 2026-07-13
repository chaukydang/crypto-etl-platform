"""Binance REST client package.

Public API: `BinanceClient` (client.py) va 5 exception (exceptions.py).
Import tu day (`from ingestion.binance_client import BinanceClient`)
thay vi import truc tiep tu `ingestion.binance_client.client` - giu 1
diem import on dinh, cho phep tai cau truc file ben trong package nay
sau nay (vi du tach client.py thanh nhieu file) ma khong lam vo import
o main.py hay noi khac.
"""
from ingestion.binance_client.client import BinanceClient
from ingestion.binance_client.exceptions import (
    BinanceClientError,
    BinanceConnectionError,
    BinanceHTTPError,
    BinanceInvalidResponseError,
    BinanceTimeoutError,
)
from ingestion.binance_client.retry import get_klines_with_retry

__all__ = [
    "BinanceClient",
    "BinanceClientError",
    "BinanceConnectionError",
    "BinanceHTTPError",
    "BinanceInvalidResponseError",
    "BinanceTimeoutError",
    "get_klines_with_retry",
]