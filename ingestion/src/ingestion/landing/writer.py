"""LandingWriter - ghi envelope JSON (dung `docs/contracts/landing_contract.md`)
xuong Landing Zone tren local disk (PR-3.4). CHUA upload MinIO/S3 - chi
ghi local disk.

Sua lai theo dung contract da freeze o Phase 2 (khong sua contract de
hop thuc hoa code) - xem PROJECT_CONTEXT.md muc lich su thay doi.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ingestion.landing.exceptions import LandingWriteError


@dataclass(frozen=True)
class LandingWriteResult:
    """Ket qua tra ve sau khi ghi file thanh cong - dung de log o main.py."""

    output_path: Path
    file_size_bytes: int
    record_count: int


class LandingWriter:
    """Ghi envelope JSON (bao boc `raw_response` cung metadata) xuong
    Landing Zone tren local disk, dung 100% cau truc folder/filename/
    noi dung file theo `docs/contracts/landing_contract.md`.

    Thread-safe: dung 1 `threading.Lock` instance-level de serialize
    thao tac tao thu muc + ghi file.

    Idempotent / khong ghi de: dung `open(path, "x")` (exclusive create
    mode) - thao tac ATOMIC o muc he dieu hanh (tranh TOCTOU race
    condition), file da ton tai se raise `FileExistsError` ngay, duoc
    wrap thanh `LandingWriteError`. Vi path/filename duoc xay dung
    hoan toan tu `(symbol, interval, fetched_at)`, cung bo 3 gia tri
    nay luon tao ra CUNG 1 path - dung yeu cau idempotency.
    """

    def __init__(self, root_directory: str | Path) -> None:
        """Khoi tao writer.

        Args:
            root_directory: thu muc goc cua Landing Zone (vi du
                `LANDING_ROOT_DIRECTORY` tu config.py, mac dinh "landing").
                Writer se tu them "binance/klines/..." ben duoi thu muc
                nay theo dung contract - KHONG can cau hinh rieng cho
                phan nay vi day la cau truc co dinh cua nguon Binance
                Klines (neu sau nay them nguon du lieu khac ngoai
                Binance, se can 1 writer/contract rieng, khong tai su
                dung class nay).
        """
        self._root_directory = Path(root_directory)
        self._lock = threading.Lock()

    def write(
        self,
        *,
        symbol: str,
        interval: str,
        fetched_at: datetime,
        source_endpoint: str,
        request_params: dict[str, Any],
        raw_response: list[Any],
    ) -> LandingWriteResult:
        """Ghi 1 envelope JSON xuong Landing Zone, dung contract.

        Args:
            symbol: symbol da request, vi du "BTCUSDT".
            interval: interval da request, vi du "1m".
            fetched_at: thoi diem ingestion service nhan response tu
                Binance. BAT BUOC timezone-aware (UTC) - naive datetime
                se raise loi ngay, tranh nham lan gio local/UTC. Dung de
                tao ca folder (year/month/day) lan filename, VA duoc
                ghi vao envelope duoi dang ISO 8601 string.
            source_endpoint: URL day du da goi (vi du
                "https://api.binance.com/api/v3/klines") - ghi cung vao
                envelope, khong tu suy luan trong writer.
            request_params: toan bo query params da gui toi Binance
                (symbol/interval/limit/startTime/endTime...) - ghi
                nguyen vao envelope de debug sau nay.
            raw_response: response GOC tu Binance (list cua list) - GIU
                NGUYEN 100%, KHONG parse/convert/sua bat ky gia tri nao,
                duoc gan thang vao envelope["raw_response"].

        Returns:
            `LandingWriteResult` gom duong dan file, kich thuoc file
            (byte), va so luong record trong `raw_response`.

        Raises:
            LandingWriteError: symbol/interval rong, fetched_at khong
                co timezone, khong tao duoc thu muc, file da ton tai
                (overwrite protection), hoac loi I/O khac khi ghi file.
        """
        if not symbol or not symbol.strip():
            raise LandingWriteError("symbol khong duoc rong")
        if not interval or not interval.strip():
            raise LandingWriteError("interval khong duoc rong")

        ts = fetched_at
        if ts.tzinfo is None:
            raise LandingWriteError(
                "fetched_at phai la timezone-aware (UTC) - khong chap nhan "
                "naive datetime de tranh nham lan gio local/UTC"
            )
        ts = ts.astimezone(timezone.utc)

        dir_path = self._build_directory(symbol, interval, ts)
        file_path = dir_path / self._build_filename(symbol, interval, ts)
        envelope = self._build_envelope(
            symbol=symbol,
            interval=interval,
            fetched_at=ts,
            source_endpoint=source_endpoint,
            request_params=request_params,
            raw_response=raw_response,
        )

        with self._lock:
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise LandingWriteError(
                    f"Khong tao duoc thu muc {dir_path}: {exc}"
                ) from exc

            try:
                # Mode "x": exclusive create - raise FileExistsError NGAY
                # neu file da ton tai, atomic o muc OS (khong co khoang
                # ho race condition giua "kiem tra ton tai" va "ghi").
                with open(file_path, "x", encoding="utf-8") as f:
                    json.dump(envelope, f)
            except FileExistsError as exc:
                raise LandingWriteError(
                    f"File {file_path} da ton tai - tu choi ghi de "
                    "(overwrite protection)"
                ) from exc
            except OSError as exc:
                raise LandingWriteError(
                    f"Khong ghi duoc file {file_path}: {exc}"
                ) from exc

        file_size_bytes = file_path.stat().st_size
        record_count = len(raw_response) if isinstance(raw_response, list) else 0

        return LandingWriteResult(
            output_path=file_path,
            file_size_bytes=file_size_bytes,
            record_count=record_count,
        )

    def _build_directory(self, symbol: str, interval: str, ts: datetime) -> Path:
        """Duong dan dung 100% contract:
        {root}/binance/klines/symbol={symbol}/interval={interval}/
        year={YYYY}/month={MM}/day={DD}/
        """
        return (
            self._root_directory
            / "binance"
            / "klines"
            / f"symbol={symbol}"
            / f"interval={interval}"
            / f"year={ts.year:04d}"
            / f"month={ts.month:02d}"
            / f"day={ts.day:02d}"
        )

    @staticmethod
    def _build_filename(symbol: str, interval: str, ts: datetime) -> str:
        """Ten file: {symbol}_{interval}_{YYYYMMDDTHHMMSSmmm}Z.json
        (vi du BTCUSDT_1m_20260714T123456789Z.json)."""
        millis = ts.microsecond // 1000
        compact = ts.strftime("%Y%m%dT%H%M%S") + f"{millis:03d}Z"
        return f"{symbol}_{interval}_{compact}.json"

    @staticmethod
    def _build_envelope(
        *,
        symbol: str,
        interval: str,
        fetched_at: datetime,
        source_endpoint: str,
        request_params: dict[str, Any],
        raw_response: list[Any],
    ) -> dict[str, Any]:
        """Xay dung envelope dung schema `landing_contract.md`.
        `raw_response` duoc gan THANG (khong copy/bien doi) - dam bao
        khong co buoc trung gian nao co the vo tinh sua doi gia tri.
        """
        millis = fetched_at.microsecond // 1000
        fetched_at_str = fetched_at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{millis:03d}Z"
        return {
            "symbol": symbol,
            "interval": interval,
            "fetched_at": fetched_at_str,
            "source_endpoint": source_endpoint,
            "request_params": request_params,
            "raw_response": raw_response,
        }