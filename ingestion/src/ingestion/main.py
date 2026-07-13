"""Entrypoint cua ingestion service.

PR-3.1: load config + khoi tao logger.
PR-3.2 (hien tai): khoi tao BinanceClient, goi get_klines() DUNG 1 LAN,
log thong tin tom tat (symbol/interval/record count/first-last open_time)
- KHONG log toan bo payload (tranh log qua lon va leak du lieu khong can
thiet ra file log).

Retry/polling/scheduler/ghi MinIO se duoc them o PR-3.3 tro di - main()
o day van la 1 lan chay don gian, chua co vong lap hay lich chay.
"""
from __future__ import annotations

from ingestion.binance_client import BinanceClient, BinanceClientError
from ingestion.config import get_settings
from ingestion.logger import setup_logging


def main() -> None:
    """Khoi dong ingestion service va goi Binance API mot lan.

    Thu tu: load config -> setup logger -> khoi tao BinanceClient ->
    goi get_klines() -> log ket qua tom tat. Neu goi API that bai, loi
    duoc log day du (kem stack trace) roi raise lai - o PR nay CHUA co
    retry, nen that bai se dung chuong trinh ngay (dung, khong che giau).
    """
    settings = get_settings()
    logger = setup_logging(settings)

    logger.info("Starting %s (environment=%s)", settings.app_name, settings.environment)
    logger.info(
        "Config loaded: symbol=%s interval=%s binance_base_url=%s timeout=%.1fs",
        settings.binance_symbol,
        settings.binance_interval,
        settings.binance_base_url,
        settings.binance_timeout_seconds,
    )

    client = BinanceClient(
        base_url=settings.binance_base_url,
        timeout_seconds=settings.binance_timeout_seconds,
    )

    try:
        klines = client.get_klines(
            symbol=settings.binance_symbol,
            interval=settings.binance_interval,
            limit=settings.binance_klines_limit,
        )
    except BinanceClientError:
        logger.exception(
            "Goi Binance API that bai (symbol=%s interval=%s)",
            settings.binance_symbol,
            settings.binance_interval,
        )
        raise

    record_count = len(klines)
    first_open_time = klines[0][0] if record_count > 0 else None
    last_open_time = klines[-1][0] if record_count > 0 else None

    # CHI log thong tin tom tat - KHONG log toan bo `klines` (payload co
    # the co hang tram dong, va khong co ly do gi phai ghi het vao log
    # file o buoc nay, du lieu that se duoc ghi vao Landing o PR-3.3).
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
        "Ghi Landing (MinIO) chua duoc implement o PR nay - se co o PR-3.3."
    )


if __name__ == "__main__":
    main()