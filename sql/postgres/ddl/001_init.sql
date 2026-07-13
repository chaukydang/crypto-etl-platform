-- File nay duoc Postgres tu dong chay khi container postgres-serving khoi
-- dong LAN DAU (volume rong). Neu volume da co du lieu, file nay se KHONG
-- chay lai - day la hanh vi mac dinh cua Postgres docker image (moi file
-- .sql trong /docker-entrypoint-initdb.d chay 1 lan, theo thu tu ten file).
--
-- Schema OHLCV thuc te (Bronze/Silver/Gold mapping xuong serving layer)
-- se duoc thiet ke chi tiet o Phase 2 (Data Modeling). O Phase 1, chi tao
-- 1 bang placeholder de xac nhan pipeline serving connect duoc va init
-- script chay dung - chua phai final schema.

CREATE TABLE IF NOT EXISTS _healthcheck (
    id SERIAL PRIMARY KEY,
    checked_at TIMESTAMP DEFAULT now(),
    note TEXT
);

INSERT INTO _healthcheck (note) VALUES ('serving db initialized - phase 1');