-- PostgreSQL database initialization script for autonomous trading system
-- This script creates the database schema with TimescaleDB extension

-- Create TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Market data with time-series optimization
CREATE TABLE IF NOT EXISTS market_data (
    timestamp TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(10) NOT NULL,
    open_price DECIMAL(15,6),
    high_price DECIMAL(15,6),
    low_price DECIMAL(15,6),
    close_price DECIMAL(15,6),
    volume BIGINT,
    market_cap DECIMAL(20,2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Convert to hypertable for time-series optimization
SELECT create_hypertable('market_data', 'timestamp', if_not_exists => TRUE);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timestamp ON market_data (symbol, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_market_data_timestamp ON market_data (timestamp DESC);

-- Trading decisions and AI reasoning
CREATE TABLE IF NOT EXISTS trading_decisions (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    decision_type VARCHAR(20) NOT NULL, -- BUY, SELL, HOLD
    confidence_score DECIMAL(5,3),
    ai_reasoning TEXT,
    market_analysis JSONB,
    risk_assessment JSONB,
    decision_time TIMESTAMPTZ NOT NULL,
    executed BOOLEAN DEFAULT FALSE,
    execution_time TIMESTAMPTZ,
    outcome_pnl DECIMAL(15,2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_trading_decisions_symbol ON trading_decisions (symbol);
CREATE INDEX IF NOT EXISTS idx_trading_decisions_decision_time ON trading_decisions (decision_time DESC);
CREATE INDEX IF NOT EXISTS idx_trading_decisions_executed ON trading_decisions (executed);

-- Trade executions
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    alpaca_order_id VARCHAR(100) UNIQUE,
    symbol VARCHAR(10) NOT NULL,
    side VARCHAR(4) NOT NULL, -- BUY, SELL
    quantity DECIMAL(15,6) NOT NULL,
    price DECIMAL(15,6) NOT NULL,
    execution_time TIMESTAMPTZ NOT NULL,
    trade_value DECIMAL(15,2) NOT NULL,
    fees DECIMAL(8,2) DEFAULT 0,
    strategy_id VARCHAR(50),
    decision_id INTEGER REFERENCES trading_decisions(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades (symbol);
CREATE INDEX IF NOT EXISTS idx_trades_execution_time ON trades (execution_time DESC);
CREATE INDEX IF NOT EXISTS idx_trades_alpaca_order_id ON trades (alpaca_order_id);

-- Portfolio positions
CREATE TABLE IF NOT EXISTS positions (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL UNIQUE,
    quantity DECIMAL(15,6) NOT NULL,
    average_cost DECIMAL(15,6) NOT NULL,
    current_price DECIMAL(15,6),
    market_value DECIMAL(15,2),
    unrealized_pnl DECIMAL(15,2),
    last_updated TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions (symbol);

-- Portfolio snapshots for performance tracking
CREATE TABLE IF NOT EXISTS portfolio_snapshots (
    id SERIAL PRIMARY KEY,
    snapshot_date DATE NOT NULL UNIQUE,
    total_value DECIMAL(15,2) NOT NULL,
    cash_balance DECIMAL(15,2) NOT NULL,
    positions_value DECIMAL(15,2) NOT NULL,
    daily_pnl DECIMAL(15,2),
    total_return DECIMAL(8,4),
    max_drawdown DECIMAL(8,4),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_portfolio_snapshots_date ON portfolio_snapshots (snapshot_date DESC);

-- Small-cap stock screening results
CREATE TABLE IF NOT EXISTS small_cap_universe (
    symbol VARCHAR(10) PRIMARY KEY,
    company_name VARCHAR(200),
    market_cap DECIMAL(20,2),
    daily_volume BIGINT,
    sector VARCHAR(100),
    screening_score DECIMAL(5,3),
    is_tradeable BOOLEAN DEFAULT TRUE,
    last_screened TIMESTAMPTZ DEFAULT NOW(),
    fundamentals JSONB,
    technicals JSONB
);

CREATE INDEX IF NOT EXISTS idx_small_cap_universe_market_cap ON small_cap_universe (market_cap);
CREATE INDEX IF NOT EXISTS idx_small_cap_universe_screening_score ON small_cap_universe (screening_score DESC);
CREATE INDEX IF NOT EXISTS idx_small_cap_universe_last_screened ON small_cap_universe (last_screened DESC);

-- System configuration and settings
CREATE TABLE IF NOT EXISTS system_config (
    key VARCHAR(100) PRIMARY KEY,
    value JSONB,
    description TEXT,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Audit log for all system activities
CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    event_description TEXT,
    user_id VARCHAR(100),
    ip_address INET,
    user_agent TEXT,
    event_data JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_log_event_type ON audit_log (event_type);
CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON audit_log (created_at DESC);

-- Risk management limits and controls
CREATE TABLE IF NOT EXISTS risk_limits (
    id SERIAL PRIMARY KEY,
    limit_type VARCHAR(50) NOT NULL UNIQUE,
    limit_value DECIMAL(15,6) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Insert default risk limits
INSERT INTO risk_limits (limit_type, limit_value, description) VALUES
    ('max_portfolio_risk', 0.20, 'Maximum portfolio risk as percentage'),
    ('max_position_size', 0.15, 'Maximum position size as percentage of portfolio'),
    ('max_daily_loss', 0.05, 'Maximum daily loss as percentage'),
    ('max_drawdown', 0.15, 'Maximum portfolio drawdown'),
    ('min_cash_reserve', 0.10, 'Minimum cash reserve percentage')
ON CONFLICT (limit_type) DO NOTHING;

-- Insert default system configuration
INSERT INTO system_config (key, value, description) VALUES
    ('trading_enabled', 'true', 'Whether automated trading is enabled'),
    ('emergency_stop', 'false', 'Emergency stop flag'),
    ('last_backup_time', 'null', 'Timestamp of last database backup')
ON CONFLICT (key) DO NOTHING;

-- Create views for common queries
CREATE OR REPLACE VIEW portfolio_summary AS
SELECT
    p.symbol,
    p.quantity,
    p.average_cost,
    p.current_price,
    p.market_value,
    p.unrealized_pnl,
    (p.unrealized_pnl / (p.quantity * p.average_cost)) * 100 as pnl_percentage,
    t.execution_time as last_trade_time
FROM positions p
LEFT JOIN (
    SELECT symbol, MAX(execution_time) as execution_time
    FROM trades
    GROUP BY symbol
) t ON p.symbol = t.symbol;

CREATE OR REPLACE VIEW recent_trading_decisions AS
SELECT
    td.*,
    CASE WHEN td.executed THEN 'Executed' ELSE 'Pending' END as status
FROM trading_decisions td
WHERE td.decision_time >= NOW() - INTERVAL '7 days'
ORDER BY td.decision_time DESC;

-- Create function to update portfolio snapshots
CREATE OR REPLACE FUNCTION update_portfolio_snapshot()
RETURNS VOID AS $$
DECLARE
    total_value DECIMAL(15,2);
    cash_balance DECIMAL(15,2);
    positions_value DECIMAL(15,2);
    daily_pnl DECIMAL(15,2);
BEGIN
    -- Calculate total portfolio value
    SELECT COALESCE(SUM(market_value), 0) INTO positions_value FROM positions;

    -- Get cash balance (this would come from Alpaca API)
    cash_balance := 10000.00; -- Placeholder - should be from account API

    total_value := cash_balance + positions_value;

    -- Calculate daily P&L (simplified)
    SELECT COALESCE(SUM(unrealized_pnl), 0) INTO daily_pnl FROM positions;

    -- Insert or update snapshot
    INSERT INTO portfolio_snapshots (snapshot_date, total_value, cash_balance, positions_value, daily_pnl)
    VALUES (CURRENT_DATE, total_value, cash_balance, positions_value, daily_pnl)
    ON CONFLICT (snapshot_date) DO UPDATE SET
        total_value = EXCLUDED.total_value,
        cash_balance = EXCLUDED.cash_balance,
        positions_value = EXCLUDED.positions_value,
        daily_pnl = EXCLUDED.daily_pnl,
        created_at = NOW();
END;
$$ LANGUAGE plpgsql;

-- Create function to calculate performance metrics
CREATE OR REPLACE FUNCTION calculate_performance_metrics()
RETURNS TABLE (
    total_return DECIMAL(8,4),
    max_drawdown DECIMAL(8,4),
    sharpe_ratio DECIMAL(8,4),
    win_rate DECIMAL(5,3)
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COALESCE(
            (MAX(ps.total_value) - MIN(ps.total_value)) / MIN(ps.total_value),
            0
        )::DECIMAL(8,4) as total_return,

        COALESCE(
            (MAX(ps.total_value) - MIN(ps.total_value)) / MAX(ps.total_value),
            0
        )::DECIMAL(8,4) as max_drawdown,

        0::DECIMAL(8,4) as sharpe_ratio, -- Placeholder for Sharpe ratio calculation

        COALESCE(
            COUNT(CASE WHEN ps.daily_pnl > 0 THEN 1 END)::DECIMAL /
            NULLIF(COUNT(*), 0),
            0
        )::DECIMAL(5,3) as win_rate

    FROM portfolio_snapshots ps
    WHERE ps.snapshot_date >= NOW() - INTERVAL '30 days';
END;
$$ LANGUAGE plpgsql;

-- Grant permissions (adjust as needed for your setup)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO trader;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO trader;

COMMENT ON DATABASE CURRENT_DATABASE IS 'Autonomous Trading System Database';

COMMIT;
