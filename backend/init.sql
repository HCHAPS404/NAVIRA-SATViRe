CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS sensor_readings (
    time TIMESTAMPTZ NOT NULL,
    node_id TEXT NOT NULL,
    precip_mm DOUBLE PRECISION NOT NULL DEFAULT 0,
    lvdt_mm DOUBLE PRECISION NOT NULL DEFAULT 0,
    payload JSONB
);

SELECT create_hypertable('sensor_readings', 'time', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_sensor_node_time ON sensor_readings (node_id, time DESC);

CREATE TABLE IF NOT EXISTS predictions (
    time TIMESTAMPTZ NOT NULL,
    node_id TEXT NOT NULL,
    probability_max DOUBLE PRECISION NOT NULL,
    alert_level INT NOT NULL,
    model_version TEXT
);

SELECT create_hypertable('predictions', 'time', if_not_exists => TRUE);

CREATE TABLE IF NOT EXISTS alerts (
    time TIMESTAMPTZ NOT NULL,
    node_id TEXT NOT NULL,
    alert_level INT NOT NULL,
    channel TEXT NOT NULL,
    detail JSONB
);

SELECT create_hypertable('alerts', 'time', if_not_exists => TRUE);
