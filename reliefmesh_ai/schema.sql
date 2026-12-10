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



-- Warehouse Inventory & Vehicle Fleet tables for persistent PostgreSQL state
CREATE TABLE IF NOT EXISTS warehouses_inventory (
    warehouse TEXT PRIMARY KEY,
    location TEXT NOT NULL,
    water_units INTEGER NOT NULL CHECK (water_units >= 0),
    food_units INTEGER NOT NULL CHECK (food_units >= 0),
    medicine_units INTEGER NOT NULL CHECK (medicine_units >= 0)
);

CREATE TABLE IF NOT EXISTS vehicles_fleet (
    vehicle TEXT PRIMARY KEY,
    location TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    available BOOLEAN NOT NULL DEFAULT TRUE
);

ALTER TABLE warehouses_inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicles_fleet ENABLE ROW LEVEL SECURITY;

-- Atomic approval RPC with row-level locking (FOR UPDATE)
CREATE OR REPLACE FUNCTION approve_dispatch_atomic(
    p_request_id TEXT,
    p_decision TEXT,
    p_coordinator_email TEXT,
    p_item TEXT,
    p_allocations JSONB,
    p_vehicles TEXT[]
)
RETURNS TABLE(ok BOOLEAN, message TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_status TEXT;
    v_alloc JSONB;
    v_wh TEXT;
    v_qty INTEGER;
    v_curr INTEGER;
    v_veh TEXT;
    v_avail BOOLEAN;
    v_wh_summary TEXT := '';
    v_veh_summary TEXT := '';
BEGIN
    -- Lock request row
    SELECT status INTO v_status FROM emergency_requests WHERE id = p_request_id FOR UPDATE;
    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 'Request not found.';
        RETURN;
    END IF;
    IF v_status IN ('APPROVED', 'REJECTED') THEN
        RETURN QUERY SELECT FALSE, 'Conflict: request already ' || v_status;
        RETURN;
    END IF;

    IF p_decision = 'REJECTED' THEN
        UPDATE emergency_requests SET status = 'REJECTED' WHERE id = p_request_id;
        INSERT INTO approval_history (request_id, coordinator_email, decision, notes)
        VALUES (p_request_id, p_coordinator_email, 'REJECTED', 'Rejected by coordinator');
        RETURN QUERY SELECT TRUE, 'Request rejected.';
        RETURN;
    END IF;

    -- Lock and validate warehouse inventory rows
    FOR v_alloc IN SELECT * FROM jsonb_array_elements(p_allocations)
    LOOP
        v_wh := v_alloc->>'warehouse';
        v_qty := (v_alloc->>'allocated')::INTEGER;
        IF p_item = 'Water' THEN
            SELECT water_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
            IF v_curr < v_qty THEN
                RETURN QUERY SELECT FALSE, 'Insufficient Water in ' || v_wh;
                RETURN;
            END IF;
            UPDATE warehouses_inventory SET water_units = water_units - v_qty WHERE warehouse = v_wh;
        ELSIF p_item = 'Food' THEN
            SELECT food_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
            IF v_curr < v_qty THEN
                RETURN QUERY SELECT FALSE, 'Insufficient Food in ' || v_wh;
                RETURN;
            END IF;
            UPDATE warehouses_inventory SET food_units = food_units - v_qty WHERE warehouse = v_wh;
        ELSIF p_item = 'Medicine' THEN
            SELECT medicine_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
            IF v_curr < v_qty THEN
                RETURN QUERY SELECT FALSE, 'Insufficient Medicine in ' || v_wh;
                RETURN;
            END IF;
            UPDATE warehouses_inventory SET medicine_units = medicine_units - v_qty WHERE warehouse = v_wh;
        END IF;
        v_wh_summary := v_wh_summary || CASE WHEN v_wh_summary = '' THEN '' ELSE ', ' END || v_wh || ' (' || v_qty || 'u)';
    END LOOP;

    -- Lock and validate vehicle rows
    FOREACH v_veh IN ARRAY p_vehicles
    LOOP
        SELECT available INTO v_avail FROM vehicles_fleet WHERE vehicle = v_veh FOR UPDATE;
        IF NOT FOUND OR NOT v_avail THEN
            RETURN QUERY SELECT FALSE, 'Vehicle ' || v_veh || ' is no longer available.';
            RETURN;
        END IF;
        UPDATE vehicles_fleet SET available = FALSE WHERE vehicle = v_veh;
        v_veh_summary := v_veh_summary || CASE WHEN v_veh_summary = '' THEN '' ELSE ', ' END || v_veh;
    END LOOP;

    UPDATE emergency_requests SET status = 'APPROVED' WHERE id = p_request_id;
    INSERT INTO approval_history (request_id, coordinator_email, decision, notes)
    VALUES (p_request_id, p_coordinator_email, 'APPROVED', 'Approved atomically');
    INSERT INTO dispatch_records (request_id, warehouses_summary, vehicles_summary)
    VALUES (p_request_id, v_wh_summary, v_veh_summary);

    RETURN QUERY SELECT TRUE, 'Dispatch approved atomically.';
END;
$$;
