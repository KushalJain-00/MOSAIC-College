PRAGMA foreign_keys = ON;

BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS book (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    initial_cash_paise INTEGER NOT NULL CHECK (initial_cash_paise > 0),
    cash_paise INTEGER NOT NULL CHECK (cash_paise >= 0),
    peak_equity_paise INTEGER NOT NULL CHECK (peak_equity_paise > 0),
    realized_pnl_paise INTEGER NOT NULL DEFAULT 0,
    kill_switch INTEGER NOT NULL DEFAULT 0 CHECK (kill_switch IN (0, 1)),
    risk_policy TEXT NOT NULL,
    execution_policy TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bars (
    symbol TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    open_paise INTEGER NOT NULL CHECK (open_paise > 0),
    high_paise INTEGER NOT NULL,
    low_paise INTEGER NOT NULL CHECK (low_paise > 0),
    close_paise INTEGER NOT NULL CHECK (close_paise > 0),
    volume INTEGER NOT NULL CHECK (volume >= 0),
    CHECK (low_paise <= min(open_paise, close_paise)),
    CHECK (high_paise >= max(open_paise, close_paise)),
    PRIMARY KEY (symbol, timestamp)
);
CREATE TABLE IF NOT EXISTS marks (
    symbol TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    price_paise INTEGER NOT NULL CHECK (price_paise > 0),
    FOREIGN KEY (symbol, timestamp) REFERENCES bars(symbol, timestamp)
);
CREATE TABLE IF NOT EXISTS positions (
    symbol TEXT PRIMARY KEY REFERENCES marks(symbol),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    cost_paise INTEGER NOT NULL CHECK (cost_paise > 0)
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    client_order_id TEXT UNIQUE,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('buy', 'sell')),
    order_type TEXT NOT NULL CHECK (order_type IN ('market', 'limit', 'stop', 'stop_limit')),
    time_in_force TEXT NOT NULL CHECK (time_in_force IN ('gtc', 'day')),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    filled_quantity INTEGER NOT NULL DEFAULT 0 CHECK (filled_quantity BETWEEN 0 AND quantity),
    limit_price_paise INTEGER,
    stop_price_paise INTEGER,
    reserve_price_paise INTEGER NOT NULL DEFAULT 0 CHECK (reserve_price_paise >= 0),
    triggered INTEGER NOT NULL DEFAULT 0 CHECK (triggered IN (0, 1)),
    status TEXT NOT NULL CHECK (
        status IN ('accepted', 'partially_filled', 'filled', 'rejected', 'cancelled', 'expired')
    ),
    submitted_at TEXT,
    reason TEXT,
    CHECK ((order_type IN ('limit', 'stop_limit')) = (limit_price_paise IS NOT NULL)),
    CHECK ((order_type IN ('stop', 'stop_limit')) = (stop_price_paise IS NOT NULL)),
    CHECK (status != 'filled' OR filled_quantity = quantity)
);
CREATE INDEX IF NOT EXISTS orders_symbol_status ON orders (symbol, status, id);
CREATE TABLE IF NOT EXISTS fills (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    symbol TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price_paise INTEGER NOT NULL CHECK (price_paise > 0),
    fee_paise INTEGER NOT NULL CHECK (fee_paise >= 0),
    realized_pnl_paise INTEGER NOT NULL,
    FOREIGN KEY (symbol, timestamp) REFERENCES bars(symbol, timestamp),
    UNIQUE (order_id, timestamp)
);
CREATE TABLE IF NOT EXISTS cash_ledger (
    id INTEGER PRIMARY KEY,
    fill_id INTEGER UNIQUE REFERENCES fills(id),
    timestamp TEXT,
    amount_paise INTEGER NOT NULL,
    balance_paise INTEGER NOT NULL CHECK (balance_paise >= 0)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    timestamp TEXT,
    order_id INTEGER REFERENCES orders(id),
    kind TEXT NOT NULL,
    detail TEXT NOT NULL
);
PRAGMA user_version = 1;
COMMIT;
