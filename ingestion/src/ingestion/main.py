"""Entrypoint cua ingestion service.

PR-3.1: load config + khoi tao logger.
PR-3.2: khoi tao BinanceClient, goi get_klines() truc tiep (chua retry).
PR-3.3: goi Binance qua get_klines_with_retry() (tenacity backoff).
PR-3.4: ghi envelope JSON (dung docs/contracts/landing_contract.md)
xuong Landing Zone tren LOCAL DISK bang LandingWriter.
PR-3.5 (hien tai): sau khi ghi local thanh cong, upload file do len
MinIO bucket `landing` bang MinIOUploader. CHUA polling, CHUA Airflow,
CHUA Databricks - se o cac PR sau (xem PROJECT_CONTEXT.md muc Roadmap).
"""
from __future__ import annotations

from datetime import datetime, timezone

from ingestion.binance_client import BinanceClient, BinanceClientError, get_klines_with_retry
from ingestion.config import get_settings
from ingestion.landing import LandingWriteError, LandingWriter
from ingestion.logger import setup_logging
from ingestion.storage import MinIOUploadError, MinIOUploader

# Path cua Binance Klines endpoint - PHAI khop voi _KLINES_PATH (private)
# trong binance_client/client.py. Khong import truc tiep tu client.py vi
# do la bien private (khong thuoc public API cua module) - client.py
# nam ngoai scope sua doi cua PR nay, nen chap nhan 1 hang so trung lap
# nho o day thay vi doi API cong khai cua client chi de phuc vu logging.
_BINANCE_KLINES_ENDPOINT_PATH = "/api/v3/klines"


def main() -> None:
    """Khoi dong ingestion service, lay du lieu Binance (co retry), ghi
    envelope JSON xuong Landing Zone (local disk), roi upload len MinIO.

    Thu tu: load config -> setup logger -> khoi tao BinanceClient ->
    get_klines_with_retry() -> ghi nhan fetched_at (UTC) -> build
    request_params tu config thuc te -> LandingWriter.write() (local) ->
    MinIOUploader.upload() (remote) -> log ket qua. Loi o buoc nao cung
    duoc log day du (kem stack trace) roi raise lai - khong che giau.
    """
    settings = get_settings()
    logger = setup_logging(settings)

    logger.info("Starting %s (environment=%s)", settings.app_name, settings.environment)
    logger.info(
        "Config loaded: symbol=%s interval=%s binance_base_url=%s timeout=%.1fs "
        "max_retries=%d retry_wait=[%.1fs, %.1fs] landing_root=%s minio_endpoint=%s "
        "minio_bucket=%s",
        settings.binance_symbol,
        settings.binance_interval,
        settings.binance_base_url,
        settings.binance_timeout_seconds,
        settings.binance_max_retries,
        settings.binance_retry_min_wait_seconds,
        settings.binance_retry_max_wait_seconds,
        settings.landing_root_directory,
        settings.minio_endpoint,
        settings.minio_landing_bucket,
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

    # fetched_at: thoi diem ingestion service NHAN duoc response thanh
    # cong - ghi nhan NGAY SAU khi get_klines_with_retry() tra ve, dung
    # dinh nghia trong docs/contracts/landing_contract.md.
    fetched_at = datetime.now(timezone.utc)

    record_count = len(klines)
    first_open_time = klines[0][0] if record_count > 0 else None
    last_open_time = klines[-1][0] if record_count > 0 else None

    # CHI log thong tin tom tat - KHONG log toan bo `klines` (payload co
    # the co hang tram dong, khong can ghi het vao log file).
    logger.info(
        "Fetched klines: symbol=%s interval=%s record_count=%d "
        "first_open_time=%s last_open_time=%s",
        settings.binance_symbol,
        settings.binance_interval,
        record_count,
        first_open_time,
        last_open_time,
    )

    source_endpoint = f"{settings.binance_base_url}{_BINANCE_KLINES_ENDPOINT_PATH}"
    # request_params: dung DUNG NHUNG GIA TRI THAT DA GUI cho Binance
    # (qua get_klines_with_retry -> client.get_klines) - khong bia them
    # tham so nao khong thuc su duoc gui (vi du start_time/end_time
    # khong dung o PR nay nen khong dua vao day).
    request_params = {
        "symbol": settings.binance_symbol,
        "interval": settings.binance_interval,
        "limit": settings.binance_klines_limit,
    }

    writer = LandingWriter(root_directory=settings.landing_root_directory)
    try:
        write_result = writer.write(
            symbol=settings.binance_symbol,
            interval=settings.binance_interval,
            fetched_at=fetched_at,
            source_endpoint=source_endpoint,
            request_params=request_params,
            raw_response=klines,
        )
    except LandingWriteError:
        logger.exception(
            "Ghi Landing Zone that bai (symbol=%s interval=%s)",
            settings.binance_symbol,
            settings.binance_interval,
        )
        raise

    logger.info(
        "Landing write thanh cong: output_path=%s file_size_bytes=%d record_count=%d",
        write_result.output_path,
        write_result.file_size_bytes,
        write_result.record_count,
    )

    # object_key PHAI la path tuong doi tu LANDING_ROOT_DIRECTORY (khong
    # bao gom ten bucket, khong bao gom chinh LANDING_ROOT_DIRECTORY) -
    # xem yeu cau trong storage/minio_uploader.py. Dung .as_posix() de
    # dam bao dung dau "/" lam separator du chay tren OS nao (S3 key
    # luon dung "/", khong phai "\\" nhu Windows path).
    object_key = write_result.output_path.relative_to(
        settings.landing_root_directory
    ).as_posix()

    uploader = MinIOUploader(
        endpoint_url=settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        bucket=settings.minio_landing_bucket,
    )
    try:
        upload_result = uploader.upload(
            local_path=write_result.output_path, object_key=object_key
        )
    except MinIOUploadError:
        logger.exception(
            "Upload MinIO that bai (local_path=%s bucket=%s object_key=%s)",
            write_result.output_path,
            settings.minio_landing_bucket,
            object_key,
        )
        raise

    logger.info(
        "MinIO upload thanh cong: bucket=%s object_key=%s",
        upload_result.bucket,
        upload_result.object_key,
    )


if __name__ == "__main__":
    main()