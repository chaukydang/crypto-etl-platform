"""Custom exception cho MinIO uploader.

Tach rieng khoi exception cua landing/binance_client (Single
Responsibility - loi upload object storage la 1 domain khac voi loi
ghi file local hay loi goi API, khong nen dung chung 1 exception
hierarchy, de caller phan biet ro nguon goc loi va co the xu ly khac
nhau neu can - vi du: loi LandingWriteError co the retry ngay tai cho,
con MinIOUploadError co the can retry voi backoff giong Binance client).
"""
from __future__ import annotations


class MinIOUploadError(Exception):
    """Loi khi upload file len MinIO.

    Bao gom: file local khong ton tai luc upload, loi ket noi/xac thuc
    toi MinIO (network, sai access key/secret key), hoac bat ky loi
    boto3/botocore nao khac trong qua trinh upload (vi du bucket khong
    ton tai - LUU Y: module nay KHONG tu tao bucket, xem minio_uploader.py).
    """