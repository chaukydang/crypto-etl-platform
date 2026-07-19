"""Custom exception cho Landing Writer.

Tach rieng khoi exception cua binance_client (Single Responsibility -
loi ghi file va loi goi API la 2 domain khac nhau, khong nen dung chung
1 exception hierarchy, de caller phan biet ro nguon goc loi).
"""
from __future__ import annotations


class LandingWriteError(Exception):
    """Loi khi ghi file xuong Landing Zone.

    Bao gom: khong tao duoc thu muc (permission/invalid path), file da
    ton tai (tu choi ghi de - overwrite protection), hoac loi I/O khac
    khi ghi noi dung file.
    """
    