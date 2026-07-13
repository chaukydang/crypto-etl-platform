# Crypto Ingestion Service

Service chiu trach nhiem lay du lieu Binance Klines va ghi vao Landing
zone. Xem `docs/contracts/` o repo root cho day du data contract.

**Trang thai hien tai (PR-3.2):** co BinanceClient goi API that (1 lan,
chua retry), config + logging tu PR-3.1. Chua ghi Landing/MinIO - xem
`src/ingestion/` cho chi tiet tung PR.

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

**Trang thai (PR-3.2):** goi Binance API that (`GET /api/v3/klines`)
**dung 1 lan**, log ket qua tom tat. Chua co retry (neu API loi, chuong
trinh dung ngay va raise exception) - retry se co o PR-3.3. Chua ghi
Landing/MinIO.

Vi du output: