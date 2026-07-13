"""Entrypoint cua ingestion service.

PR-3.1: load config + khoi tao logger.
PR-3.2: khoi tao BinanceClient, goi get_klines() truc tiep (chua retry).
PR-3.3 (hien tai): main() KHONG con goi `client.get_klines()` truc tiep
nua - moi loi goi API deu di qua `get_klines_with_retry()` (tenacity +
exponential backoff). main() van chi goi Binance DUNG 1 "logical call"
(co the la nhieu HTTP request that su ben trong do retry, nhung tu goc
nhin cua main(), day van la 1 lan lay du lieu duy nhat).

Landing writer/MinIO upload/polling/Airflow se duoc them o PR-3.4 tro
di - main() o day van la 1 lan chay don gian, chua co vong lap.
"""
from __future__ import annotations

from ingestion.binance_client import BinanceClient, BinanceClientError, get_klines_with_retry
from ingestion.config import get_settings
from ingestion.logger import setup_logging


def main() -> None:
    """Khoi dong ingestion service va lay du lieu Binance (co retry).

    Thu tu: load config -> setup logger -> khoi tao BinanceClient ->
    goi get_klines_with_retry() -> log ket qua tom tat. Neu het so lan
    retry ma van that bai (hoac gap loi khong duoc phep retry), loi
    duoc log day du (kem stack trace) roi raise lai - khong che giau.
    """
    settings = get_settings()
    logger = setup_logging(settings)

    logger.info("Starting %s (environment=%s)", settings.app_name, settings.environment)
    logger.info(
        "Config loaded: symbol=%s interval=%s binance_base_url=%s timeout=%.1fs "
        "max_retries=%d retry_wait=[%.1fs, %.1fs]",
        settings.binance_symbol,
        settings.binance_interval,
        settings.binance_base_url,
        settings.binance_timeout_seconds,
        settings.binance_max_retries,
        settings.binance_retry_min_wait_seconds,
        settings.binance_retry_max_wait_seconds,
    )

    client = BinanceClient(
        base_url=settings.binance_base_url,
        timeout_seconds=settings.binance_timeout_seconds,
    )

    try:
        klines = get_klines_with_retry(
            client,
            symbol=settings.binance_symbol,
            interval=settings.binance_interval,
            limit=settings.binance_klines_limit,
            max_retries=settings.binance_max_retries,
            min_wait_seconds=settings.binance_retry_min_wait_seconds,
            max_wait_seconds=settings.binance_retry_max_wait_seconds,
        )
    except BinanceClientError:
        logger.exception(
            "Goi Binance API that bai sau khi da retry (symbol=%s interval=%s)",
            settings.binance_symbol,
            settings.binance_interval,
        )
        raise

    record_count = len(klines)
    first_open_time = klines[0][0] if record_count > 0 else None
    last_open_time = klines[-1][0] if record_count > 0 else None

    # CHI log thong tin tom tat - KHONG log toan bo `klines` (payload co
    # the co hang tram dong, va khong co ly do gi phai ghi het vao log
    # file o buoc nay, du lieu that se duoc ghi vao Landing o PR-3.4).
    logger.info(
        "Fetched klines: symbol=%s interval=%s record_count=%d "
        "first_open_time=%s last_open_time=%s",
        settings.binance_symbol,
        settings.binance_interval,
        record_count,
        first_open_time,
        last_open_time,
    )
    logger.info(
        "Ghi Landing (MinIO) chua duoc implement o PR nay - se co o PR-3.4."
    )


if __name__ == "__main__":
    main()