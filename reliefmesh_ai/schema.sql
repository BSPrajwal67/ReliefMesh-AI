-- ReliefMesh AI v2.0 — Supabase / PostgreSQL Schema & RLS Policies
-- Run this in your Supabase SQL Editor before deploying with Supabase.

CREATE TABLE IF NOT EXISTS users_roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('coordinator', 'requester')),
    organisation TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS emergency_requests (
    id TEXT PRIMARY KEY,
    tracking_token TEXT NOT NULL,
    idempotency_key TEXT UNIQUE NOT NULL,
    requester_name TEXT NOT NULL,
    organisation TEXT NOT NULL,
    disaster_type TEXT NOT NULL,
    area TEXT NOT NULL,
    supply_item TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    priority TEXT NOT NULL CHECK (priority IN ('Critical', 'High', 'Medium', 'Low')),
    description TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PLANNED', 'APPROVED', 'REJECTED', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dispatch_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id TEXT NOT NULL REFERENCES emergency_requests(id) ON DELETE CASCADE,
    allocations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    vehicles_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    routes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    failure_reason TEXT,
    agent_logs_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS approval_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id TEXT NOT NULL REFERENCES emergency_requests(id) ON DELETE CASCADE,
    coordinator_email TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('APPROVED', 'REJECTED')),
    notes TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dispatch_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id TEXT NOT NULL REFERENCES emergency_requests(id) ON DELETE CASCADE,
    warehouses_summary TEXT NOT NULL,
    vehicles_summary TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable Row-Level Security (RLS)
ALTER TABLE users_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE emergency_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE approval_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch_records ENABLE ROW LEVEL SECURITY;

-- Public requesters can only INSERT new emergency requests (no broad SELECT).
CREATE POLICY "Public can insert emergency requests"
    ON emergency_requests FOR INSERT
    TO anon, authenticated
    WITH CHECK (status = 'PENDING');

-- Coordinators (authenticated with role = 'coordinator') have full access.
CREATE POLICY "Coordinators full access on requests"
    ON emergency_requests FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM users_roles ur
            WHERE ur.email = auth.jwt() ->> 'email' AND ur.role = 'coordinator'
        )
    );

CREATE POLICY "Coordinators full access on recommendations"
    ON dispatch_recommendations FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM users_roles ur
            WHERE ur.email = auth.jwt() ->> 'email' AND ur.role = 'coordinator'
        )
    );

CREATE POLICY "Coordinators full access on approval_history"
    ON approval_history FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM users_roles ur
            WHERE ur.email = auth.jwt() ->> 'email' AND ur.role = 'coordinator'
        )
    );

CREATE POLICY "Coordinators full access on dispatch_records"
    ON dispatch_records FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM users_roles ur
            WHERE ur.email = auth.jwt() ->> 'email' AND ur.role = 'coordinator'
        )
    );

