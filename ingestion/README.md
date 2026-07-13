# Crypto Ingestion Service

Service chiu trach nhiem lay du lieu Binance Klines va ghi vao Landing
zone. Xem `docs/contracts/` o repo root cho day du data contract.

**Trang thai hien tai (PR-3.3):** co retry + exponential backoff (tenacity)
boc quanh `BinanceClient.get_klines` - tach rieng hoan toan, khong sua
`client.py`. Chua ghi Landing/MinIO - xem `src/ingestion/` cho chi tiet
tung PR.

## Kien truc

Package dung **src-layout** (`src/ingestion/`) thay vi dat code truc
tiep o thu muc goc - day la best practice chuan cua Python packaging,
tranh nham lan khi `setuptools` discover package (thu muc project va
thu muc package trung ten se gay loi khi cai dat editable mode).

## Setup

### 1. Tao virtual environment

```bash
cd ingestion
python3.11 -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows
```

### 2. Cai dependency

Co 2 cach, chon 1:

```bash
# Cach A: cai truc tiep tu requirements.txt (runtime only, khong co pytest)
pip install -r requirements.txt

# Cach B: cai editable mode + dev dependency (khuyen dung neu ban se
# viet/chay test - cai ca pytest luon qua extras "dev")
pip install -e ".[dev]"
# hoac: pip install -e . -r requirements-dev.txt
```

### 3. Tao file `.env` (tuy chon)

```bash
cp .env.example .env
```

Moi field deu co default hop ly trong `config.py` — chi can sua `.env`
neu ban muon override (vi du doi `LOG_LEVEL` sang `DEBUG`).

## Chay test

```bash
pytest
```

Toan bo test **mock `requests.Session` hoan toan** - khong co test nao
goi Binance API that (khong can internet, khong bi anh huong boi rate
limit). Ky vong: tat ca test PASS, không có test nào bị skip.

## Chay project

```bash
python -m ingestion.main
```

**Trang thai (PR-3.3):** goi Binance API voi **retry + exponential
backoff** (`BINANCE_MAX_RETRIES`, `BINANCE_RETRY_MIN_WAIT_SECONDS`,
`BINANCE_RETRY_MAX_WAIT_SECONDS` trong `.env`). Retry cac loi tam thoi
(timeout/connection/HTTP 429/5xx), khong retry loi request sai (HTTP
400/401/403/404) hay response sai schema. Chua ghi Landing/MinIO.

Vi du output (thanh cong ngay lan dau):
```
2026-07-12 10:00:00 | INFO     | ingestion | Starting crypto-ingestion-service (environment=local)
2026-07-12 10:00:00 | INFO     | ingestion | Config loaded: symbol=BTCUSDT interval=1m binance_base_url=https://api.binance.com timeout=10.0s max_retries=3 retry_wait=[1.0s, 10.0s]
2026-07-12 10:00:01 | INFO     | ingestion | Fetched klines: symbol=BTCUSDT interval=1m record_count=5 first_open_time=1752307200000 last_open_time=1752307440000
2026-07-12 10:00:01 | INFO     | ingestion | Ghi Landing (MinIO) chua duoc implement o PR nay - se co o PR-3.4.
```

Vi du output (co retry truoc khi thanh cong):
```
2026-07-12 10:00:00 | WARNING  | ingestion.binance_client.retry | Retry attempt=1 exception=BinanceTimeoutError waiting=1.00s
2026-07-12 10:00:02 | INFO     | ingestion | Fetched klines: symbol=BTCUSDT interval=1m record_count=5 ...
```

## Cau truc thu muc

```
ingestion/
  pyproject.toml         # metadata + package config (src-layout) + extras "dev"
  requirements.txt        # dependency runtime (pydantic, requests, tenacity)
  requirements-dev.txt      # + pytest, cho phat trien/test
  .env.example
  README.md
  src/
    ingestion/
      __init__.py
      config.py            # Pydantic Settings + validation (timeout/limit/symbol/retry)
      logger.py             # console + rotating file handler
      main.py                # entrypoint - goi retry wrapper
      binance_client/
        __init__.py          # export BinanceClient + exceptions + get_klines_with_retry
        client.py             # BinanceClient - HTTP client thuan, tra raw JSON
        exceptions.py          # 5 custom exception
        retry.py               # retry wrapper (tenacity) - tach rieng khoi client
  tests/
    test_binance_client.py    # mock requests.Session, khong goi internet
    test_config.py             # test validation cua Settings
    test_retry.py                # mock BinanceClient, test retry logic (wait time nho)
```