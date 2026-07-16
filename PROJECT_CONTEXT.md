# PROJECT_CONTEXT.md

Tai lieu nay la **single source of truth** cua Crypto Market Data
Platform. Moi quyet dinh kien truc, tien do, va quy uoc coding deu duoc
phan anh o day. Cap nhat file nay sau MOI PR/Phase duoc merge - khong
de tai lieu lech khoi trang thai that cua repo.

---

# Project Overview

## Business Problem

Thi truong crypto (cu the: Binance) tao ra du lieu gia/khoi luong lien
tuc, nhung khong co san mot nen tang du lieu (data platform) nao thu
thap, luu tru co cau truc, va lam sach du lieu nay de phuc vu phan tich
hoac bao cao. Muc tieu la xay dung mot he thong tu dong: lay du lieu
tho tu Binance, chuan hoa qua nhieu tang xu ly, va cung cap du lieu
sach, dang tin cay cho dashboard/bao cao.

## Learning Objective

Day KHONG phai bai tap hoc Databricks rieng le. Muc tieu la hoc va
thuc hanh **tu duy Data Engineering toan dien**: Data Lake vs Lakehouse,
ETL/ELT, Medallion Architecture, Spark/Delta Lake, orchestration bang
Airflow, containerization bang Docker, data modeling, data quality,
va quy trinh phat trien chuan (PR nho, Definition of Done, review
checklist) - du de trinh bay trong portfolio va tra loi phong van
Data Engineer o muc Junior/Mid.

## Scope

- Nguon du lieu: Binance REST API (Klines endpoint), 1 symbol (BTCUSDT)
  hien tai, kien truc du kha nang mo rong sang nhieu symbol.
- Kien truc Medallion day du: Landing -> Bronze -> Silver -> Gold ->
  Serving -> Dashboard.
- Ha tang: Docker Compose (local) cho Airflow, MinIO, PostgreSQL;
  Databricks Free Edition (cloud that) cho Spark/Delta Lake/Unity
  Catalog.
- Quy trinh phat trien theo PR nho, co Definition of Done va review
  checklist cho tung PR/Phase, mo phong dung workflow cua 1 team Data
  Engineering that.

## Non-Goals

- **KHONG phai Trading Bot.** Khong co logic mua/ban, khong ket noi
  Binance trading API (chi dung public market data API).
- **KHONG lam ML/Model** trong scope hien tai - `gold.features` chi
  dung lam nen tang (feature engineering co ban), ML se la downstream
  consumer trong tuong lai, ngoai scope Data Engineering hien tai.
- **KHONG phai enterprise production system** - day la "production-like
  portfolio project": ap dung dung best practice khi hop ly, nhung
  khong bat buoc co IAM/Secret Manager/Terraform/Kubernetes/multi-region
  that (nhung van duoc ghi chu la Future Enhancement de biet gioi han).
- **KHONG ho tro nhieu san giao dich** (chi Binance) trong scope hien
  tai.

---

# Architecture

```
Binance REST API (Klines)
        |
        v
    Landing            <- raw JSON, immutable, MinIO (local) + Databricks Volumes
        |
        v
    Bronze             <- parse positional array -> named fields, Delta, append-only
        |
        v
    Silver             <- validate, dedup, typed (decimal), MERGE INTO, canonical source of truth
        |
        v
    Gold               <- OHLCV 1m/5m/1h + features (return/SMA/volatility), toi uu doc BI
        |
        v
    Serving            <- PostgreSQL, export tu Gold
        |
        v
    Power BI Dashboard
```

**Landing:** Ban sao trung thuc 100% response tu Binance, boc them
envelope metadata (symbol, interval, fetched_at, request_params). Muc
dich: co the replay lai tu dau ma khong can goi lai API (tranh rate
limit, tranh truong hop du lieu nguon da doi). Chi tiet:
`docs/contracts/landing_contract.md`.

**Bronze:** Parse mang vi tri (positional array) cua Binance thanh
field co ten - transform TOI THIEU, khong lam sach nghiep vu. Them
audit column (`_ingested_at`, `_source_file`, `_ingestion_date`).
Partition theo ingestion time (system time, khong phai event time).
Chi tiet: `docs/contracts/bronze_contract.md`.

**Silver:** Convert kieu du lieu (string -> decimal, epoch ms ->
timestamp), validate 6 rule nghiep vu, dedup theo `(symbol, open_time)`
uu tien ban ghi moi nhat (`_ingested_at` lon nhat). Day la **nguon su
that** (source of truth) cua toan bo pipeline - moi truy van phan tich
nen dua vao Silver, khong dua thang vao Bronze. Chi tiet:
`docs/contracts/silver_contract.md`.

**Gold:** 4 bang phuc vu truc tiep bao cao: `ohlcv_1m` (pass-through,
doi ten cot BI-friendly), `ohlcv_5m`/`ohlcv_1h` (aggregate theo cua so
thoi gian), `features` (return/log_return/SMA/rolling_volatility qua
Window Function). Partition theo `(symbol, date)` - event time. Chi
tiet: `docs/contracts/gold_contract.md`.

**Serving:** Export tu Gold sang PostgreSQL (bang riêng biet voi
metadata DB cua Airflow) de Power BI doc truc tiep.

---

# Tech Stack

| Cong nghe | Vai tro |
|---|---|
| **Python 3.11** | Ngon ngu chinh cho ingestion service va transform logic |
| **Docker / Docker Compose** | Dong goi va chay toan bo ha tang local (Airflow, MinIO, Postgres) mot cach nhat quan, tai lap lai duoc |
| **Airflow (CeleryExecutor)** | Orchestrator toan platform - lich chay, retry cap task, dependency giua cac buoc (ingestion -> Databricks job -> export Postgres) |
| **MinIO** | Object storage S3-compatible, dong vai tro Landing zone / backup store o local |
| **Databricks (Free Edition)** | Compute engine chay Spark/Delta Lake that, Unity Catalog quan ly catalog/schema/volume |
| **Delta Lake** | Storage format cho Bronze/Silver/Gold - ACID transaction, schema enforcement, MERGE INTO, Time Travel tren nen object storage |
| **PostgreSQL** | Serving layer - luu du lieu Gold da export, phuc vu Power BI doc. Tach biet metadata DB cua Airflow va serving DB |
| **Power BI** | Dashboard truc quan hoa du lieu OHLCV/features |
| **PySpark** | API xu ly du lieu tren Databricks cho Bronze/Silver/Gold transform (Phase 6-8, chua implement) |
| **Pydantic (+ pydantic-settings)** | Type-safe configuration cho ingestion service - validate config ngay luc khoi dong (fail fast) |
| **Tenacity** | Retry + exponential backoff cho Binance REST client (PR-3.3) - tach biet khoi business logic |
| **Requests** | HTTP client (qua `requests.Session`) cho Binance REST API |

---

# Repository Structure

```
crypto-data-platform/
  README.md                     # tong quan project
  Makefile                      # lenh Docker Compose pho bien (up/down/logs/psql...)
  .gitignore

  docs/
    adr/                        # Architecture Decision Records (0001, 0002...)
    architecture/                # git-strategy.md va cac design doc khac
    contracts/                   # data contract chinh thuc cho tung layer
      source_contract.md          # Binance API contract
      landing_contract.md          # Landing file structure/naming/folder
      bronze_contract.md            # Bronze schema/audit/partition/lineage
      silver_contract.md             # Silver schema/decimal/dedup/MERGE/validation
      gold_contract.md                # Gold 4 bang, business meaning
    data_lineage.md               # Mermaid diagram Landing->Serving
    data_dictionary.md             # tat ca cot, moi layer

  infra/
    docker/
      docker-compose.yml          # CeleryExecutor + Redis + 2 Postgres + MinIO
      .env.example
      airflow/
        Dockerfile                  # custom Airflow image (constraints file)
        requirements.txt

  airflow/
    dags/                        # (chua co DAG - se them tu PR-3.7)
    plugins/

  ingestion/                     # Python ingestion service (src-layout)
    pyproject.toml
    requirements.txt
    requirements-dev.txt
    .env.example
    README.md
    src/ingestion/
      __init__.py
      config.py                   # Pydantic Settings + validation
      logger.py                    # console + rotating file handler
      main.py                       # entrypoint
      binance_client/
        __init__.py
        client.py                    # BinanceClient - HTTP client thuan
        exceptions.py                 # 5 custom exception
        retry.py                       # retry wrapper (PR-3.3, tach rieng khoi client)
      landing/
        __init__.py                    # export LandingWriter + LandingWriteResult + LandingWriteError
        writer.py                       # LandingWriter (PR-3.4, ghi envelope JSON dung landing_contract.md)
        exceptions.py                    # LandingWriteError
    tests/
      test_binance_client.py        # mock requests.Session
      test_config.py                 # test validation cua Settings
      test_retry.py                   # mock BinanceClient, test retry logic (PR-3.3)
      test_landing_writer.py           # mock filesystem, test LandingWriter (PR-3.4)

  databricks/
    schemas/                     # PySpark StructType (bronze/silver/gold)
    notebooks/                    # (chua implement - Phase 5-8)
    jobs/                         # (chua implement)

  sql/
    postgres/ddl/                 # DDL cho serving DB (Postgres)
    databricks/                    # DDL cho Bronze/Silver/Gold (Unity Catalog)

  tests/
    sample_data/                 # landing/bronze/silver/gold sample, nhat quan xuyen suot
```

---

# ADR Summary

**ADR-0001 - Ingestion Strategy (REST vs WebSocket):** Chon REST polling
(1-5 phut/lan) thay vi WebSocket streaming. Ly do: yeu cau freshness la
"vai phut", khong phai tick-by-tick; WebSocket doi hoi service chay 24/7
+ message broker (Kafka) de buffer - do phuc tap khong can thiet cho
yeu cau nay. Trade-off: co the miss bien dong gia giua 2 lan poll -
chap nhan duoc vi day khong phai trading bot.

**ADR-0002 - Storage Boundary (MinIO local vs Databricks cloud):**
Ingestion service ghi SONG SONG vao MinIO (local backup/replay store)
va Databricks Volumes (nguon Auto Loader doc) thay vi expose MinIO ra
internet qua tunnel. Ly do: tranh them attack surface khong can thiet
cho du lieu public (Binance market data), trong khi van giu duoc kha
nang replay doc lap voi Databricks. Trade-off: ingestion phuc tap hon
(2 write target, can idempotency + reconciliation).

---

# Data Contracts Summary

**Landing:** JSON envelope (`symbol`, `interval`, `fetched_at`,
`source_endpoint`, `request_params`, `raw_response`) - `raw_response`
la ban sao 100% tu Binance, khong sua doi. Naming:
`{symbol}_{interval}_{fetched_at_compact}.json` (fetched_at_compact
dung ISO8601 UTC milliseconds). Folder: Hive-style
`binance/klines/symbol=X/interval=Y/year=/month=/day=/`. Implementation
(`ingestion/src/ingestion/landing/writer.py`, PR-3.4) khop 100% voi
contract nay.

**Bronze:** Field co ten (parse tu positional array), gia/volume GIU
STRING. Audit: `_ingested_at`, `_source_file`, `_ingestion_date`
(partition column). Khong validation nghiep vu.

**Silver:** Gia/volume convert sang `decimal(18,8)`/`decimal(24,8)`
(KHONG dung double - tranh sai so floating point). `open_time`/
`close_time` convert sang `timestamp`. MERGE key: `(symbol, open_time)`.
Dedup: giu ban ghi `_ingested_at` moi nhat. 6 validation rule (high/low
hop le, volume khong am, thoi gian hop le, khong null field loi) - ban
ghi fail duoc ghi vao bucket `error` (MinIO), khong bi drop am tham.

**Gold:** 4 bang - `ohlcv_1m` (pass-through, doi ten cot), `ohlcv_5m`/
`ohlcv_1h` (aggregate first/last/max/min/sum tu `ohlcv_1m`), `features`
(return_pct/log_return/sma_10/sma_20/rolling_volatility qua Window
Function - NULL o dau moi symbol la hanh vi DUNG, khong phai loi).
Partition: `(symbol, date)` tu event time.

---

# Coding Standards

- **SOLID:** Single Responsibility ap dung nghiem cho tung class/module
  (vi du: `BinanceClient` chi goi HTTP, khong retry/validate/ghi file).
  Open/Closed: tinh nang moi (retry, upload...) duoc THEM bang wrapper/
  module moi, khong sua code da on dinh cua PR truoc. Dependency
  Inversion: dependency ngoai (HTTP session, v.v.) duoc inject qua
  constructor, khong tu class tao ben trong - cho phep test bang mock.
- **Clean Architecture (o muc hop ly, khong over-engineer):** tach
  ro Configuration / Logging / External Client / Retry / Entrypoint
  thanh module rieng, moi module co 1 ly do de thay doi.
- **Type Hint:** BAT BUOC day du cho moi function/method public (tham
  so va return type), dung `from __future__ import annotations` de ho
  tro cu phap generic hien dai (`list[Any]`) tren Python 3.11.
- **Dependency Injection:** moi dependency ngoai (HTTP session, config,
  logger) duoc truyen qua constructor/tham so, khong hardcode/tu tao
  ben trong ham - dieu kien tien quyet de unit test khong can goi
  internet/he thong that.
- **Config First:** moi bien cau hinh (URL, timeout, retry, credential)
  nam trong `config.py` (Pydantic Settings) - KHONG hardcode ky tu cung
  (magic string/number) trong logic nghiep vu.
- **Test First (o muc PR):** moi PR co logic moi deu phai co unit test
  mock hoan toan, khong goi internet/he thong that. Test duoc viet va
  chay PASS truoc khi PR duoc coi la hoan thanh.
- **Production First (o muc hop ly cho portfolio):** code luon tinh den
  truong hop loi that (timeout, network, HTTP error, invalid response)
  ngay tu dau, khong chi xu ly "happy path" roi vá sau.
- **Logging Convention:** dung module `logging` chuan (khong dung thu
  vien ngoai nhu structlog/loguru - tranh over-engineering o quy mo
  nay). Console handler (format ngan gon) + RotatingFileHandler (format
  chi tiet hon, co module/funcName/lineno). KHONG log toan bo payload/
  du lieu nhay cam - chi log thong tin tom tat (symbol, record count,
  timestamp...).
- **Exception Convention:** moi module giao tiep he thong ngoai (HTTP,
  database...) dinh nghia custom exception hierarchy rieng (vi du
  `BinanceClientError` va 4 subclass), khong de exception cua thu vien
  ben thu 3 (`requests.exceptions.*`) leak ra ngoai module - caller chi
  can biet exception cua chinh package.

---

# Development Rules

- **Khong sua ngoai scope PR.** Moi PR co muc tieu ro rang duoc thong
  nhat truoc khi code - khong tien them tinh nang cua PR sau "cho tien".
- **Khong rewrite file khong lien quan.** Sua dung file/dong can sua,
  dung dung toan bo file de "don dep" ngoai y muon.
- **Luon giu backward compatibility.** Thay doi `config.py`/schema
  khong duoc lam vo code da hoat dong cua PR truoc (vi du: them field
  moi phai co default value hop ly).
- **Moi PR chi lam dung mot feature.** Scope nho, de review, de revert
  neu co van de.
- **Luon review truoc khi merge.** Moi PR co Definition of Done + review
  checklist rieng, phai xac nhan chay that (khong chi doc code) truoc
  khi coi la hoan thanh.

---

# Current Progress

- ✅ Phase 0 - Requirement Analysis & Architecture Design
- ✅ Phase 1 - Infrastructure (Docker Compose: Airflow CeleryExecutor,
  Redis, MinIO, 2 Postgres)
- ✅ Phase 2 - Data Modeling (contracts, schema, DDL, sample data,
  lineage, dictionary)
- ✅ PR-3.1 - Project Bootstrap & Configuration (src-layout, Pydantic
  Settings, logger, entrypoint)
- ✅ PR-3.2 - Binance REST Client (BinanceClient, custom exceptions,
  21 unit test, config validation)
- ✅ PR-3.3 - Retry & Backoff (tenacity, retry wrapper tach rieng khoi
  client, 35 unit test)
- ✅ PR-3.4 - Landing Writer (ghi envelope JSON xuong local disk dung
  100% docs/contracts/landing_contract.md, 55 unit test)

**Current:** ➡ PR-3.5 - MinIO Upload

---

# Roadmap

- PR-3.3 (✅ da xong) - Retry & Backoff (tenacity, tach rieng khoi client)
- PR-3.4 (✅ da xong) - Landing Writer (envelope JSON dung 100%
  landing_contract.md)
- PR-3.5 - MinIO Upload (dual-write theo ADR-0002)
- PR-3.6 - Polling (vong lap/schedule trong ingestion service)
- PR-3.7 - Airflow DAG (tich hop ingestion service vao Airflow)
- Phase 4 - Bronze (Auto Loader, Databricks)
- Phase 5 - Silver (validate, dedup, MERGE INTO)
- Phase 6 - Gold (aggregation, feature engineering)
- Phase 7 - Serving (export Postgres, tich hop Power BI)
- Phase 8 - Monitoring (metrics, alerting)
- Phase 9 - CI/CD (GitHub Actions, lint/test tu dong)
- Phase 10 - ML Feature Store (mo rong `gold.features` cho ML consumer)
- Phase 11 - Production (Secret Manager, Terraform, Disaster Recovery)

---

# Review Checklist (truoc khi merge bat ky PR nao)

- [ ] Scope PR co dung nhu muc tieu da thong nhat khong (khong lan sang
      PR sau)?
- [ ] Code co type hint + docstring day du cho function/class public?
- [ ] Co custom exception/error handling ro rang, khong de leak
      exception cua thu vien ben thu 3?
- [ ] Unit test moi/lien quan da chay va PASS (mock hoan toan, khong
      goi internet/he thong that)?
- [ ] Khong hardcode secret/credential that trong code?
- [ ] `README.md`/`PROJECT_CONTEXT.md` da cap nhat neu co thay doi kien
      truc hoac tien do?
- [ ] Da don dep artifact runtime (`.venv/`, `logs/`, `__pycache__/`,
      `*.egg-info`) truoc khi coi la hoan thanh?
- [ ] Da chay thu that (khong chi doc code) va xac nhan hanh vi dung
      nhu Definition of Done?

---

# Definition of Done (toan project)

Project duoc coi la hoan thanh khi:

1. Toan bo pipeline Landing -> Bronze -> Silver -> Gold -> Serving chay
   duoc end-to-end tren du lieu that (khong chi sample data).
2. Airflow DAG orchestrate toan bo pipeline theo lich, co retry/alert
   khi that bai.
3. Dashboard Power BI hien thi duoc OHLCV (1m/5m/1h) va features, doc
   tu PostgreSQL serving layer.
4. Moi layer co data contract, schema, va sample data nhat quan (da co
   tu Phase 2, duy tri xuyen suot khi implement).
5. Co unit test cho logic quan trong (ingestion, transform), chay PASS,
   khong phu thuoc internet/he thong ngoai.
6. README + PROJECT_CONTEXT.md phan anh dung trang thai that cua repo,
   du de nguoi khac (hoac chinh minh sau 6 thang) doc hieu va tiep tuc.
7. Co the trinh bay toan bo kien truc + tung quyet dinh thiet ke (qua
   ADR) mot cach mach lac trong buoi phong van, bao gom ca trade-off
   va gioi han da biet (known limitations) cua he thong.
8. Repo o trang thai co the day len GitHub lam portfolio: khong secret
   bi commit, cau truc ro rang, README huong dan chay duoc tu dau.