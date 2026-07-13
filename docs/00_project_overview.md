# Crypto Data Platform

## Project Goal

Build an end-to-end ETL/ELT Data Platform for cryptocurrency market data using Databricks.

The primary objective is to learn modern Data Engineering concepts, including:

- ETL / ELT
- Medallion Architecture
- Delta Lake
- Databricks
- Apache Airflow
- Object Storage
- Data Quality
- Orchestration

This project is designed as a production-like data platform instead of a simple tutorial.

---

## Business Context

A future trading system requires reliable historical market data.

Instead of building a trading bot immediately, this project focuses on building a reusable data foundation.

Future downstream consumers may include:

- Trading Bot
- Machine Learning
- Backtesting Engine
- Dashboard
- Analytics

---

## Project Scope

Included

- Binance REST API
- OHLCV Market Data
- ETL / ELT Pipeline
- Medallion Architecture
- Delta Lake
- Airflow
- PostgreSQL
- Power BI

Out of Scope

- Trading Strategy
- Machine Learning
- Order Execution
- Portfolio Management
- Risk Management

---

## Success Criteria

A successful project should:

✔ Automatically ingest market data

✔ Store raw data safely

✔ Build Bronze / Silver / Gold layers

✔ Run automatically via Airflow

✔ Produce Gold tables ready for analytics

✔ Be easy to extend in the future


Binance REST API
        │
        ▼
Landing (MinIO JSON)
        │
        ▼
Bronze Delta
        │
        ▼
Silver Delta
        │
        ▼
Gold Delta
        │
        ├──► PostgreSQL
        │         │
        │         ▼
        │      Power BI
        │
        └──► Feature Table