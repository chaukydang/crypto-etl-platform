# Crypto Ingestion Service

Service chiu trach nhiem lay du lieu Binance Klines va ghi vao Landing
zone. Xem `docs/contracts/` o repo root cho day du data contract.

**Trang thai hien tai (PR-3.4):** sau khi lay du lieu (co retry), ghi
envelope JSON xuong Landing Zone tren LOCAL DISK bang `LandingWriter`,
dung 100% cau truc va schema trong `docs/contracts/landing_contract.md`.
Chua upload MinIO/S3 - xem `src/ingestion/` cho chi tiet tung PR.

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

Toan bo test **mock filesystem / requests.Session hoan toan** - khong
co test nao goi Binance API that hay ghi file that len disk. Ky vong:
tat ca test PASS, khong co test nao bi skip.

## Chay project

```bash
python -m ingestion.main
```

**Trang thai (PR-3.4):** goi Binance API voi retry + exponential
backoff (`BINANCE_MAX_RETRIES`, `BINANCE_RETRY_MIN_WAIT_SECONDS`,
`BINANCE_RETRY_MAX_WAIT_SECONDS`), sau do ghi envelope JSON xuong
Landing Zone tren local disk (`LANDING_ROOT_DIRECTORY`). Chua upload
MinIO/S3.

Vi du output (thanh cong):
```
2026-07-14 12:34:56 | INFO     | ingestion | Starting crypto-ingestion-service (environment=local)
2026-07-14 12:34:56 | INFO     | ingestion | Config loaded: symbol=BTCUSDT interval=1m binance_base_url=https://api.binance.com timeout=10.0s max_retries=3 retry_wait=[1.0s, 10.0s] landing_root=landing
2026-07-14 12:34:57 | INFO     | ingestion | Fetched klines: symbol=BTCUSDT interval=1m record_count=5 first_open_time=1752307200000 last_open_time=1752307440000
2026-07-14 12:34:57 | INFO     | ingestion | Landing write thanh cong: output_path=landing/binance/klines/symbol=BTCUSDT/interval=1m/year=2026/month=07/day=14/BTCUSDT_1m_20260714T123457001Z.json file_size_bytes=780 record_count=5
```

Vi du output (co retry truoc khi thanh cong):
```
2026-07-14 12:34:56 | WARNING  | ingestion.binance_client.retry | Retry attempt=1 exception=BinanceTimeoutError waiting=1.00s
2026-07-14 12:34:58 | INFO     | ingestion | Fetched klines: symbol=BTCUSDT interval=1m record_count=5 ...
```

## Landing Zone

`LandingWriter` ghi **envelope JSON** (bọc `raw_response` cùng metadata)
xuống local disk, đúng 100% `docs/contracts/landing_contract.md`:

**Folder:**
```
{LANDING_ROOT_DIRECTORY}/binance/klines/symbol={SYMBOL}/interval={INTERVAL}/year={YYYY}/month={MM}/day={DD}/
```

**Filename:**
```
{SYMBOL}_{INTERVAL}_{YYYYMMDDTHHMMSSmmm}Z.json
```

Ví dụ đầy đủ:
```
landing/binance/klines/symbol=BTCUSDT/interval=1m/year=2026/month=07/day=14/BTCUSDT_1m_20260714T123456789Z.json
```

**Nội dung file (envelope):**
```json
{
  "symbol": "BTCUSDT",
  "interval": "1m",
  "fetched_at": "2026-07-14T12:34:56.789Z",
  "source_endpoint": "https://api.binance.com/api/v3/klines",
  "request_params": {"symbol": "BTCUSDT", "interval": "1m", "limit": 5},
  "raw_response": [[1752307200000, "65000.10000000", ...]]
}
```

Dac diem:
- **`raw_response` giữ nguyên 100%** — không parse, không convert float,
  không đổi field, không parse positional array. Giá/volume vẫn là
  string y hệt Binance trả về.
- **Idempotent theo `(symbol, interval, fetched_at)`**: cùng 3 giá trị
  này luôn tạo ra cùng 1 path — không có yếu tố ngẫu nhiên nào khác.
- **Không ghi đè file cũ**: dùng `open(path, "x")` (exclusive create) —
  nếu file đã tồn tại, ghi sẽ thất bại với `LandingWriteError` thay vì
  âm thầm ghi đè.
- **Thread-safe**: `LandingWriter` dùng `threading.Lock` để serialize
  thao tác tạo thư mục + ghi file.

Implementation này khớp hoàn toàn với `docs/contracts/landing_contract.md`
— không còn deviation nào so với contract đã freeze ở Phase 2.

## Cau hinh Landing

| Bien | Mac dinh | Y nghia |
|---|---|---|
| `LANDING_ROOT_DIRECTORY` | `landing` | Thu muc goc tren local disk. `LandingWriter` tu them `binance/klines/...` ben duoi theo dung contract. |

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
      config.py            # Pydantic Settings + validation (timeout/limit/symbol/retry/landing)
      logger.py             # console + rotating file handler
      main.py                # entrypoint - retry -> build envelope -> landing write
      binance_client/
        __init__.py          # export BinanceClient + exceptions + get_klines_with_retry
        client.py             # BinanceClient - HTTP client thuan, tra raw JSON
        exceptions.py          # 5 custom exception
        retry.py               # retry wrapper (tenacity) - tach rieng khoi client
      landing/
        __init__.py            # export LandingWriter + LandingWriteResult + LandingWriteError
        writer.py               # LandingWriter - ghi envelope JSON dung landing_contract.md
        exceptions.py            # LandingWriteError
  tests/
    test_binance_client.py    # mock requests.Session, khong goi internet
    test_config.py             # test validation cua Settings
    test_retry.py                # mock BinanceClient, test retry logic (wait time nho)
    test_landing_writer.py         # mock filesystem, verify path/envelope dung contract
```