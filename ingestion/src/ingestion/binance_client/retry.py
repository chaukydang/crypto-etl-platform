"""Retry wrapper cho `BinanceClient.get_klines` - tenacity + exponential
backoff.

TACH HOAN TOAN khoi `BinanceClient` (Open/Closed Principle): module nay
wrap loi goi `client.get_klines(...)` tu BEN NGOAI, khong sua doi
`client.py` chut nao. Neu sau nay can retry cho endpoint Binance khac,
viet wrapper tuong tu (hoac tong quat hoa module nay khi thuc su can,
khong lam truoc khi chua co nhu cau ro rang - tranh over-engineering).
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from ingestion.binance_client.client import BinanceClient
from ingestion.binance_client.exceptions import (
    BinanceConnectionError,
    BinanceHTTPError,
    BinanceTimeoutError,
)

logger = logging.getLogger("ingestion.binance_client.retry")

# HTTP status duoc phep retry: 429 (rate limit) va toan bo 5xx (loi
# phia server Binance, thuong la tam thoi). KHONG retry 4xx con lai
# (400/401/403/404...) vi day la loi do request sai/khong hop le - goi
# lai voi cung tham so se luon that bai giong nhau, retry chi ton thoi
# gian va lam cham fail-fast.
_RETRYABLE_HTTP_MIN_5XX = 500
_RETRYABLE_HTTP_MAX_5XX = 599
_RETRYABLE_HTTP_RATE_LIMIT = 429


def _is_retryable_exception(exc: BaseException) -> bool:
    """Xac dinh 1 exception co duoc phep retry hay khong.

    Retry: BinanceTimeoutError, BinanceConnectionError, va
    BinanceHTTPError voi status_code = 429 hoac 5xx.
    Khong retry: BinanceHTTPError voi 4xx khac (400/401/403/404...),
    BinanceInvalidResponseError, va bat ky exception nao khac (loi lap
    trinh, ValueError, v.v. - khong nen retry mu quang).
    """
    if isinstance(exc, (BinanceTimeoutError, BinanceConnectionError)):
        return True
    if isinstance(exc, BinanceHTTPError):
        return (
            exc.status_code == _RETRYABLE_HTTP_RATE_LIMIT
            or _RETRYABLE_HTTP_MIN_5XX <= exc.status_code <= _RETRYABLE_HTTP_MAX_5XX
        )
    return False


def _log_before_sleep(retry_state: RetryCallState) -> None:
    """Callback cua tenacity - goi truoc MOI lan sleep giua 2 lan thu.

    Log attempt number, ten exception, va thoi gian se cho - KHONG log
    payload/response body (yeu cau PR-3.3 muc 5: khong log payload).
    """
    exception = retry_state.outcome.exception() if retry_state.outcome else None
    wait_seconds = (
        retry_state.next_action.sleep if retry_state.next_action is not None else 0.0
    )
    logger.warning(
        "Retry attempt=%d exception=%s waiting=%.2fs",
        retry_state.attempt_number,
        type(exception).__name__ if exception is not None else "unknown",
        wait_seconds,
    )


def get_klines_with_retry(
    client: BinanceClient,
    *,
    symbol: str,
    interval: str,
    limit: int,
    max_retries: int,
    min_wait_seconds: float,
    max_wait_seconds: float,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
) -> list[Any]:
    """Goi `client.get_klines(...)` voi retry + exponential backoff.

    Args:
        client: `BinanceClient` instance da khoi tao san (khong tao ben
            trong ham nay - Dependency Injection, giup test de dang).
        symbol, interval, limit, start_time, end_time: tham so truyen
            thang cho `client.get_klines(...)`, xem `client.py`.
        max_retries: so lan THU LAI toi da (khong tinh lan goi dau
            tien). `max_retries=3` nghia la toi da 4 lan goi tong cong.
        min_wait_seconds: thoi gian cho toi thieu truoc lan retry dau.
        max_wait_seconds: thoi gian cho toi da - exponential backoff se
            khong bao gio vuot qua gia tri nay du con nhieu lan retry.

    Returns:
        Ket qua tu `client.get_klines(...)` - raw JSON, khong doi gi ca.

    Raises:
        BinanceTimeoutError, BinanceConnectionError, BinanceHTTPError:
            neu day la loi RETRYABLE nhung da het `max_retries` lan thu,
            exception cua LAN THU CUOI CUNG duoc raise lai nguyen ven
            (khong bi tenacity boc thanh `RetryError`).
        BinanceHTTPError (4xx khac 429), BinanceInvalidResponseError:
            raise NGAY LAP TUC, khong retry (xem `_is_retryable_exception`).
    """
    retryer: Retrying = Retrying(
        stop=stop_after_attempt(max_retries + 1),
        wait=wait_exponential(min=min_wait_seconds, max=max_wait_seconds),
        retry=retry_if_exception(_is_retryable_exception),
        before_sleep=_log_before_sleep,
        reraise=True,
    )
    return retryer(
        client.get_klines,
        symbol=symbol,
        interval=interval,
        limit=limit,
        start_time=start_time,
        end_time=end_time,
    )