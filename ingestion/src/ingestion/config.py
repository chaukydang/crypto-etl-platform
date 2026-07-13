"""Application configuration.

Dung Pydantic Settings (khong phai Pydantic BaseModel thuong) vi day la
cach chuan de load config tu bien moi truong / file .env voi validation
va type-safety, thay vi tu parse os.environ bang tay - giam loi runtime
do thieu bien hoac sai kieu du lieu, phat hien ngay luc khoi dong app
(fail fast) thay vi fail giua chung khi dang chay pipeline.

Cac gia tri MinIO/Binance duoc dinh nghia san o day (chua duoc SU DUNG
o PR-3.1 - implementation client/upload thuoc PR-3.2/PR-3.3) vi day la
PR "Configuration": muc tieu la co 1 nguon cau hinh duy nhat (single
source of truth) ma cac PR sau chi viec import, khong phai tu dinh
nghia lai bien moi truong rai rac o nhieu noi.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Toan bo cau hinh cua ingestion service, load tu bien moi truong.

    Thu tu uu tien (theo hanh vi mac dinh cua pydantic-settings):
    1. Bien moi truong that (vi du set boi Docker Compose khi chay trong
       container Airflow - xem infra/docker/docker-compose.yml).
    2. File `.env` (dung khi chay local, ngoai Docker).
    3. Gia tri default khai bao duoi day.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # bo qua bien moi truong khong lien quan (vi du AIRFLOW__*)
    )

    # --- Application ---
    app_name: str = "crypto-ingestion-service"
    environment: Literal["local", "docker"] = "local"

    # --- Logging ---
    log_level: str = "INFO"
    log_dir: Path = Path("logs")

    # --- Binance source (dinh nghia o day, SU DUNG o PR-3.2) ---
    binance_base_url: str = "https://api.binance.com"
    binance_symbol: str = "BTCUSDT"
    binance_interval: str = "1m"
    binance_klines_limit: int = 5
    binance_timeout_seconds: float = 10.0

    # --- MinIO / Landing zone (dinh nghia o day, SU DUNG o PR-3.3) ---
    # Ten bien trung voi MINIO_ENDPOINT/MINIO_ACCESS_KEY/MINIO_SECRET_KEY
    # da duoc set san trong infra/docker/docker-compose.yml (x-airflow-common)
    # - khong doi ten o day de tranh phai maintain 2 bo ten bien khac nhau.
    minio_endpoint: str = "http://localhost:9000"
    minio_access_key: str = "minio"
    minio_secret_key: str = "minio123"
    minio_landing_bucket: str = "landing"
    minio_error_bucket: str = "error"

    # --- Validation ---
    # Dung field_validator (Pydantic v2) thay vi kiem tra thu cong trong
    # code goi Settings() o noi khac - dam bao config luon dung ngay tu
    # luc khoi tao (fail fast), khong the tao ra 1 Settings instance voi
    # gia tri vo ly roi truyen di khap noi trong app.

    @field_validator("binance_timeout_seconds")
    @classmethod
    def _validate_timeout_positive(cls, v: float) -> float:
        """timeout phai > 0 - timeout <= 0 khong co y nghia (request se
        fail ngay lap tuc hoac khong bao gio timeout)."""
        if v <= 0:
            raise ValueError(
                f"binance_timeout_seconds phai > 0, nhan duoc: {v}"
            )
        return v

    @field_validator("binance_klines_limit")
    @classmethod
    def _validate_limit_range(cls, v: int) -> int:
        """Binance Klines endpoint chi chap nhan limit trong khoang
        1-1000 (xem docs/contracts/source_contract.md) - validate o day
        de fail ngay luc load config, khong phai luc goi API that moi
        phat hien limit sai."""
        if not (1 <= v <= 1000):
            raise ValueError(
                f"binance_klines_limit phai trong khoang 1-1000, nhan duoc: {v}"
            )
        return v

    @field_validator("binance_symbol")
    @classmethod
    def _validate_symbol_not_empty(cls, v: str) -> str:
        """symbol rong se khien Binance tra ve loi -1102/-1121 kho hieu -
        chan truoc o day voi thong bao ro rang hon."""
        if not v or not v.strip():
            raise ValueError("binance_symbol khong duoc rong")
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Tra ve Settings instance duy nhat (cached).

    Dung lru_cache thay vi tao Settings() moi lan can dung, vi doc file
    .env / bien moi truong nhieu lan trong 1 lan chay chuong trinh la
    khong can thiet va co the gay inconsistency neu bien moi truong bi
    doi giua chung (khong nen xay ra trong 1 process dang chay, nhung
    cached singleton loai bo hoan toan kha nang do).
    """
    return Settings()