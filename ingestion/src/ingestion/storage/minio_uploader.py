"""MinIOUploader - upload file Landing (da ghi local boi LandingWriter)
len MinIO bucket, dung boto3 (MinIO tuong thich S3 API).

Single Responsibility: class nay CHI upload 1 file len object storage -
KHONG tao bucket (bucket duoc tao san boi service `minio-init` trong
infra/docker/docker-compose.yml), KHONG xoa file local sau khi upload
(viec don dep file local, neu can trong tuong lai, thuoc trach nhiem
cua 1 module/policy rieng - retention policy - khong phai trach nhiem
cua uploader).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from ingestion.storage.exceptions import MinIOUploadError

logger = logging.getLogger("ingestion.storage.minio_uploader")


@dataclass(frozen=True)
class MinIOUploadResult:
    """Ket qua tra ve sau khi upload thanh cong - dung de log o main.py."""

    bucket: str
    object_key: str
    local_path: Path


class MinIOUploader:
    """Upload file tu local disk len MinIO bucket, dung boto3 S3 client.

    Dependency Injection: boto3 client co the inject tu ben ngoai (qua
    tham so `client`) - cho phep unit test mock hoan toan, khong can
    MinIO that dang chay va khong goi mang that (Dependency Inversion,
    cung nguyen tac da ap dung cho `requests.Session` trong
    `binance_client/client.py`).
    """

    def __init__(
        self,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        client: Optional[Any] = None,
    ) -> None:
        """Khoi tao uploader.

        Args:
            endpoint_url: MinIO endpoint, vi du "http://localhost:9000"
                (local) hoac "http://minio:9000" (trong Docker network -
                xem MINIO_ENDPOINT trong config.py).
            access_key: MinIO access key (MINIO_ACCESS_KEY).
            secret_key: MinIO secret key (MINIO_SECRET_KEY).
            bucket: ten bucket dich (MINIO_LANDING_BUCKET) - KHONG duoc
                tu dong tao neu chua ton tai (xem class docstring).
            client: boto3 S3 client injectable - neu khong truyen,
                uploader tu tao 1 client moi qua `boto3.client("s3", ...)`.
                Type hint la `Any` (khong phai type cu the cua boto3) vi
                boto3 sinh client dong (khong co class tinh de import
                truc tiep) - day la han che cua chinh thu vien boto3,
                khong phai thieu sot trong thiet ke o day.
        """
        self._bucket = bucket
        self._client = (
            client
            if client is not None
            else boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
            )
        )

    def upload(self, *, local_path: Path, object_key: str) -> MinIOUploadResult:
        """Upload 1 file local len bucket da cau hinh.

        Args:
            local_path: duong dan file local can upload - thuong la
                `write_result.output_path` tra ve tu `LandingWriter.write()`.
            object_key: key cua object tren MinIO. PHAI la path TUONG
                DOI tu `LANDING_ROOT_DIRECTORY` (vi du
                "binance/klines/symbol=BTCUSDT/interval=1m/year=2026/
                month=07/day=14/BTCUSDT_1m_....json") - KHONG bao gom
                ten bucket, va KHONG bao gom chinh `LANDING_ROOT_DIRECTORY`.
                Viec tinh toan object_key tu `write_result.output_path`
                va `LANDING_ROOT_DIRECTORY` la trach nhiem cua caller
                (main.py), khong phai cua uploader - uploader khong can
                biet gi ve cau truc Landing Zone.

        Returns:
            `MinIOUploadResult` gom bucket, object_key, local_path.

        Raises:
            MinIOUploadError: file local khong ton tai, hoac boto3/
                botocore bao loi trong qua trinh upload (network, xac
                thuc sai, bucket khong ton tai...).
        """
        if not local_path.is_file():
            raise MinIOUploadError(
                f"File local khong ton tai, khong the upload: {local_path}"
            )

        try:
            self._client.upload_file(str(local_path), self._bucket, object_key)
        except (BotoCoreError, ClientError) as exc:
            raise MinIOUploadError(
                f"Upload that bai: {local_path} -> "
                f"s3://{self._bucket}/{object_key}: {exc}"
            ) from exc

        logger.debug(
            "Upload thanh cong: %s -> s3://%s/%s",
            local_path,
            self._bucket,
            object_key,
        )

        return MinIOUploadResult(
            bucket=self._bucket,
            object_key=object_key,
            local_path=local_path,
        )