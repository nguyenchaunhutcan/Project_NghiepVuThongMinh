-- Forecast inputs are observational only: no asset, cash, ledger or order writes.
CREATE TABLE stock_forecast_bars (
 symbol varchar(12) NOT NULL,
 trade_date date NOT NULL,
 close_price numeric(19,4) NOT NULL CHECK(close_price>0),
 volume numeric(24,4) NOT NULL CHECK(volume>=0),
 PRIMARY KEY(symbol,trade_date)
);
CREATE TABLE stock_forecast_fetch_state (
 symbol varchar(12) PRIMARY KEY,
 fetched_at timestamptz NOT NULL
);
