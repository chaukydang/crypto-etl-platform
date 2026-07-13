"""Logging setup cho ingestion service.

Dung module `logging` chuan cua Python (khong dung thu vien ngoai nhu
structlog/loguru) - vi o quy mo 1 service portfolio, logging chuan da
du dung, them thu vien ngoai cho logging la over-engineering khong can
thiet. Neu sau nay can log co cau truc (JSON) de day vao he thong
monitoring tap trung, day se la diem mo rong ro rang (Future Enhancement,
khong lam o PR nay).

2 handler tach biet:
- Console handler: format ngan gon, de doc khi debug truc tiep (docker
  compose logs).
- File handler (RotatingFileHandler): format chi tiet hon (them
  module/funcName/lineno), ghi vao file de giu lai lich su chay, tu
  dong xoay vong de khong phinh to vo han dung dia.
"""
from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from ingestion.config import Settings

_LOGGER_NAME = "ingestion"

_CONSOLE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_FILE_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)s | "
    "%(module)s:%(funcName)s:%(lineno)d | %(message)s"
)
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_MAX_LOG_FILE_BYTES = 5 * 1024 * 1024  # 5 MB moi file log
_LOG_FILE_BACKUP_COUNT = 3  # giu toi da 3 file cu (ingestion.log.1, .2, .3)


def setup_logging(settings: Settings) -> logging.Logger:
    """Cau hinh va tra ve logger chinh cua ingestion service.

    Goi ham nay DUY NHAT 1 LAN luc khoi dong app (trong main.py). Cac
    module khac trong package chi can `logging.getLogger("ingestion")`
    (hoac `logging.getLogger(__name__)` voi __name__ bat dau bang
    "ingestion.") de ke thua cau hinh nay, khong can setup lai.

    Args:
        settings: Config da load, dung de lay log_level va log_dir.

    Returns:
        Logger da duoc cau hinh day du (console + file handler).
    """
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(settings.log_level.upper())

    # Tranh add handler trung lap neu setup_logging vo tinh duoc goi
    # nhieu lan (vi du trong unit test import module nhieu lan).
    if logger.handlers:
        return logger

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter(fmt=_CONSOLE_FORMAT, datefmt=_DATE_FORMAT)
    )
    logger.addHandler(console_handler)

    log_dir: Path = settings.log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_dir / "ingestion.log",
        maxBytes=_MAX_LOG_FILE_BYTES,
        backupCount=_LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(fmt=_FILE_FORMAT, datefmt=_DATE_FORMAT))
    logger.addHandler(file_handler)

    # Khong propagate len root logger - tranh log bi in 2 lan neu code
    # khac (vi du Airflow) cung co cau hinh root logger rieng.
    logger.propagate = False

    return logger