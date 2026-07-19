"""Unit test cho MinIOUploader.

QUAN TRONG: toan bo test o day MOCK boto3 S3 client hoan toan - KHONG co
test nao goi MinIO/S3 that (khong can MinIO dang chay, khong goi mang).
"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from ingestion.storage.exceptions import MinIOUploadError
from ingestion.storage.minio_uploader import MinIOUploader, MinIOUploadResult


def _make_mock_boto3_client() -> MagicMock:
    """Mock boto3 S3 client. Khong dung spec=... vi boto3 sinh client
    dong luc runtime (khong co class tinh de import lam spec)."""
    return MagicMock()


class TestMinIOUploaderSuccess:
    """Requirement: upload file tu local_path len bucket, tra ve dung
    MinIOUploadResult."""

    def test_successful_upload_calls_upload_file_with_correct_args(
        self, tmp_path: Path
    ) -> None:
        local_file = tmp_path / "BTCUSDT_1m_20260714T123456789Z.json"
        local_file.write_text('{"symbol": "BTCUSDT"}', encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="minioadmin",
            secret_key="minioadmin",
            bucket="landing",
            client=mock_client,
        )

        object_key = (
            "binance/klines/symbol=BTCUSDT/interval=1m/year=2026/month=07/"
            "day=14/BTCUSDT_1m_20260714T123456789Z.json"
        )
        result = uploader.upload(local_path=local_file, object_key=object_key)

        mock_client.upload_file.assert_called_once_with(
            str(local_file), "landing", object_key
        )
        assert isinstance(result, MinIOUploadResult)
        assert result.bucket == "landing"
        assert result.object_key == object_key
        assert result.local_path == local_file

    def test_uses_injected_client_not_creates_new_one(self, tmp_path: Path) -> None:
        """Dependency Injection: neu truyen client, uploader PHAI dung
        chinh client do, khong tu tao client khac."""
        local_file = tmp_path / "file.json"
        local_file.write_text("[]", encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        uploader.upload(local_path=local_file, object_key="file.json")

        assert uploader._client is mock_client


class TestMinIOUploaderDoesNotCreateBucket:
    """Requirement: KHONG tu tao bucket."""

    def test_upload_never_calls_create_bucket(self, tmp_path: Path) -> None:
        local_file = tmp_path / "file.json"
        local_file.write_text("[]", encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        uploader.upload(local_path=local_file, object_key="file.json")

        mock_client.create_bucket.assert_not_called()
        mock_client.head_bucket.assert_not_called()


class TestMinIOUploaderDoesNotDeleteLocalFile:
    """Requirement: KHONG xoa file local sau upload."""

    def test_local_file_still_exists_after_upload(self, tmp_path: Path) -> None:
        local_file = tmp_path / "file.json"
        local_file.write_text("[]", encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        uploader.upload(local_path=local_file, object_key="file.json")

        assert local_file.exists()
        assert local_file.read_text(encoding="utf-8") == "[]"


class TestMinIOUploaderErrors:
    """Requirement: loi boto3 phai duoc wrap thanh MinIOUploadError."""

    def test_local_file_not_found_raises_minio_upload_error(
        self, tmp_path: Path
    ) -> None:
        missing_file = tmp_path / "khong_ton_tai.json"
        mock_client = _make_mock_boto3_client()
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        with pytest.raises(MinIOUploadError, match="khong ton tai"):
            uploader.upload(local_path=missing_file, object_key="file.json")

        mock_client.upload_file.assert_not_called()

    def test_client_error_raises_minio_upload_error(self, tmp_path: Path) -> None:
        local_file = tmp_path / "file.json"
        local_file.write_text("[]", encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        mock_client.upload_file.side_effect = ClientError(
            error_response={"Error": {"Code": "NoSuchBucket", "Message": "simulated"}},
            operation_name="PutObject",
        )
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        with pytest.raises(MinIOUploadError, match="Upload that bai"):
            uploader.upload(local_path=local_file, object_key="file.json")

    def test_connection_error_raises_minio_upload_error(self, tmp_path: Path) -> None:
        local_file = tmp_path / "file.json"
        local_file.write_text("[]", encoding="utf-8")

        mock_client = _make_mock_boto3_client()
        mock_client.upload_file.side_effect = EndpointConnectionError(
            endpoint_url="http://localhost:9000"
        )
        uploader = MinIOUploader(
            endpoint_url="http://localhost:9000",
            access_key="x",
            secret_key="y",
            bucket="landing",
            client=mock_client,
        )

        with pytest.raises(MinIOUploadError, match="Upload that bai"):
            uploader.upload(local_path=local_file, object_key="file.json")