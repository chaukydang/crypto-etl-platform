"""Unit test cho validation cua Settings (config.py) - them o PR-3.2.

Test bang cach goi truc tiep `Settings(**overrides)` thay vi qua bien moi
truong that - don gian hon va khong phu thuoc trang thai he thong (bien
moi truong co san tren may chay test).
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from ingestion.config import Settings


class TestBinanceTimeoutValidation:
    def test_positive_timeout_is_valid(self) -> None:
        settings = Settings(binance_timeout_seconds=5.0)
        assert settings.binance_timeout_seconds == 5.0

    def test_zero_timeout_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_timeout_seconds=0)

    def test_negative_timeout_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_timeout_seconds=-1.0)


class TestBinanceLimitValidation:
    def test_limit_within_range_is_valid(self) -> None:
        settings = Settings(binance_klines_limit=500)
        assert settings.binance_klines_limit == 500

    def test_limit_below_1_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_klines_limit=0)

    def test_limit_above_1000_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_klines_limit=1001)


class TestBinanceSymbolValidation:
    def test_non_empty_symbol_is_valid(self) -> None:
        settings = Settings(binance_symbol="ETHUSDT")
        assert settings.binance_symbol == "ETHUSDT"

    def test_empty_symbol_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_symbol="")

    def test_whitespace_only_symbol_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            Settings(binance_symbol="   ")