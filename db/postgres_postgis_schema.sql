"""Production PostgreSQL + PostGIS reference schema for CivicPredict.

The local prototype runs on SQLite with Haversine helpers (backend/app/geo.py)
for zero-config portability. For production deployment on Supabase / PostgreSQL
with PostGIS, execute this migration and point DATABASE_URL at Postgres.
"""

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS wards (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    zone VARCHAR(80) NOT NULL DEFAULT 'Central Zone',
    center_geom GEOGRAPHY(POINT, 4326) NOT NULL,
    boundary_geom GEOGRAPHY(POLYGON, 4326),
    area_sq_km DOUBLE PRECISION DEFAULT 2.4,
    population INTEGER DEFAULT 42000,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS departments (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    asset_type VARCHAR(40) NOT NULL,
    head_name VARCHAR(120),
    sla_hours INTEGER DEFAULT 48,
    contact_email VARCHAR(120)
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    role VARCHAR(32) NOT NULL CHECK (role IN ('citizen', 'staff', 'officer', 'super_admin')),
    name VARCHAR(120) NOT NULL,
    phone VARCHAR(20) UNIQUE NOT NULL,
    email VARCHAR(120),
    ward_id INTEGER REFERENCES wards(id),
    department_id INTEGER REFERENCES departments(id),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS assets (
    id SERIAL PRIMARY KEY,
    asset_code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(160) NOT NULL,
    asset_type VARCHAR(32) NOT NULL CHECK (asset_type IN ('streetlight', 'pothole', 'drain')),
    geometry_type VARCHAR(16) DEFAULT 'point',
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    line_geom GEOGRAPHY(LINESTRING, 4326),
    address VARCHAR(220),
    install_date DATE NOT NULL,
    ward_id INTEGER NOT NULL REFERENCES wards(id),
    department_id INTEGER REFERENCES departments(id),
    status VARCHAR(32) DEFAULT 'active',
    expected_lifespan_years DOUBLE PRECISION DEFAULT 10.0,
    replacement_cost_inr DOUBLE PRECISION DEFAULT 18000.0,
    avg_repair_cost_inr DOUBLE PRECISION DEFAULT 2400.0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assets_geom ON assets USING GIST (geom);

CREATE TABLE IF NOT EXISTS complaints (
    id SERIAL PRIMARY KEY,
    complaint_code VARCHAR(32) UNIQUE NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id),
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    ward_id INTEGER NOT NULL REFERENCES wards(id),
    assigned_to_id INTEGER REFERENCES users(id),
    contractor_name VARCHAR(120),
    category VARCHAR(32) NOT NULL,
    title VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    photo_url VARCHAR(300),
    ai_verified_category VARCHAR(32),
    ai_confidence DOUBLE PRECISION,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    severity DOUBLE PRECISION DEFAULT 3.0,
    status VARCHAR(32) DEFAULT 'submitted',
    upvotes INTEGER DEFAULT 1,
    is_repeat_failure BOOLEAN DEFAULT FALSE,
    source VARCHAR(32) DEFAULT 'citizen_portal',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    assigned_at TIMESTAMPTZ,
    in_progress_at TIMESTAMPTZ,
    resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_complaints_geom ON complaints USING GIST (geom);

-- Example PostGIS duplicate check within 28 meters:
-- SELECT id, complaint_code, title, ST_Distance(geom, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) AS distance_m
-- FROM complaints
-- WHERE category = :category AND status <> 'resolved'
--   AND ST_DWithin(geom, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, 28)
-- ORDER BY distance_m ASC LIMIT 5;

CREATE TABLE IF NOT EXISTS maintenance_records (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    complaint_id INTEGER REFERENCES complaints(id),
    performed_by_id INTEGER REFERENCES users(id),
    maintenance_date TIMESTAMPTZ DEFAULT NOW(),
    action VARCHAR(160) NOT NULL,
    root_cause VARCHAR(200) NOT NULL,
    cost_inr DOUBLE PRECISION DEFAULT 0.0,
    contractor VARCHAR(120),
    is_replacement BOOLEAN DEFAULT FALSE,
    before_photo_url VARCHAR(300),
    after_photo_url VARCHAR(300),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS risk_scores (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    run_id VARCHAR(64) NOT NULL,
    score DOUBLE PRECISION NOT NULL,
    rule_score DOUBLE PRECISION NOT NULL,
    ml_probability_30d DOUBLE PRECISION,
    ml_score DOUBLE PRECISION,
    risk_level VARCHAR(16) NOT NULL,
    recommendation VARCHAR(32) NOT NULL,
    recommendation_reason TEXT NOT NULL,
    factors JSONB NOT NULL,
    cluster_id INTEGER,
    model_version VARCHAR(40) DEFAULT 'hybrid-v1.0',
    computed_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_risk_scores_asset_time ON risk_scores (asset_id, computed_at DESC);
