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
    request_id TEXT UNIQUE NOT NULL REFERENCES emergency_requests(id) ON DELETE CASCADE,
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

-- Secure coordinator-role helper for RLS (reads auth.jwt() internally; cannot be spoofed)
CREATE OR REPLACE FUNCTION is_coordinator()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1 FROM users_roles
        WHERE email = auth.jwt() ->> 'email' AND role = 'coordinator'
    );
$$;

REVOKE ALL ON FUNCTION is_coordinator() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION is_coordinator() TO authenticated, service_role;

-- Public requesters can only INSERT new emergency requests (no broad SELECT).
CREATE POLICY "Public can insert emergency requests"
    ON emergency_requests FOR INSERT
    TO anon, authenticated
    WITH CHECK (status = 'PENDING');

-- Coordinators (authenticated with role = 'coordinator') have full access.
CREATE POLICY "Coordinators full access on requests"
    ON emergency_requests FOR ALL
    TO authenticated
    USING (is_coordinator());

CREATE POLICY "Coordinators full access on recommendations"
    ON dispatch_recommendations FOR ALL
    TO authenticated
    USING (is_coordinator());

CREATE POLICY "Coordinators full access on approval_history"
    ON approval_history FOR ALL
    TO authenticated
    USING (is_coordinator());

CREATE POLICY "Coordinators full access on dispatch_records"
    ON dispatch_records FOR ALL
    TO authenticated
    USING (is_coordinator());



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

CREATE POLICY "Coordinators full access on warehouses_inventory"
    ON warehouses_inventory FOR ALL
    TO authenticated
    USING (is_coordinator());

CREATE POLICY "Coordinators full access on vehicles_fleet"
    ON vehicles_fleet FOR ALL
    TO authenticated
    USING (is_coordinator());

-- Atomic approval RPC with row-level locking (FOR UPDATE) and validate-before-mutate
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
SET search_path = public, pg_temp
AS $$
DECLARE
    v_status TEXT;
    v_req_qty INTEGER;
    v_req_item TEXT;
    v_alloc JSONB;
    v_wh TEXT;
    v_qty INTEGER;
    v_curr INTEGER;
    v_veh TEXT;
    v_cap INTEGER;
    v_avail BOOLEAN;
    v_seen_warehouses TEXT[] := ARRAY[]::TEXT[];
    v_seen_vehicles TEXT[] := ARRAY[]::TEXT[];
    v_total_allocated INTEGER := 0;
    v_total_capacity INTEGER := 0;
    v_wh_summary TEXT := '';
    v_veh_summary TEXT := '';
BEGIN
    IF p_decision IS NULL OR p_decision NOT IN ('APPROVED', 'REJECTED') THEN
        RETURN QUERY SELECT FALSE, 'Invalid decision.';
        RETURN;
    END IF;

    IF p_coordinator_email IS NULL OR NOT EXISTS (
        SELECT 1 FROM users_roles WHERE email = p_coordinator_email AND role = 'coordinator'
    ) THEN
        RETURN QUERY SELECT FALSE, 'Unauthorized: coordinator role required.';
        RETURN;
    END IF;

    -- Lock request row and fetch requested quantity and supply item
    SELECT status, quantity, supply_item INTO v_status, v_req_qty, v_req_item FROM emergency_requests WHERE id = p_request_id FOR UPDATE;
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

    -- Validate inputs before any mutation
    IF p_item IS NULL OR p_item NOT IN ('Water', 'Food', 'Medicine') THEN
        RETURN QUERY SELECT FALSE, 'Unsupported supply item.';
        RETURN;
    END IF;
    IF p_item <> v_req_item THEN
        RETURN QUERY SELECT FALSE, 'Supply item mismatch: request requires ' || v_req_item;
        RETURN;
    END IF;
    IF p_allocations IS NULL OR jsonb_typeof(p_allocations) <> 'array' OR jsonb_array_length(p_allocations) = 0 THEN
        RETURN QUERY SELECT FALSE, 'Allocations must be a non-empty array.';
        RETURN;
    END IF;
    IF p_vehicles IS NULL OR array_length(p_vehicles, 1) IS NULL OR array_length(p_vehicles, 1) = 0 THEN
        RETURN QUERY SELECT FALSE, 'Vehicles array must be non-empty.';
        RETURN;
    END IF;

    -- Phase 1: Lock and validate ALL warehouse inventory rows & reject duplicates (no writes yet)
    FOR v_alloc IN SELECT * FROM jsonb_array_elements(p_allocations)
    LOOP
        v_wh := v_alloc->>'warehouse';
        v_qty := (v_alloc->>'allocated')::INTEGER;
        IF v_wh IS NULL OR v_qty IS NULL OR v_qty <= 0 THEN
            RETURN QUERY SELECT FALSE, 'Invalid warehouse allocation quantity.';
            RETURN;
        END IF;
        IF v_wh = ANY(v_seen_warehouses) THEN
            RETURN QUERY SELECT FALSE, 'Duplicate warehouse allocation: ' || v_wh;
            RETURN;
        END IF;
        v_seen_warehouses := array_append(v_seen_warehouses, v_wh);
        v_total_allocated := v_total_allocated + v_qty;

        IF p_item = 'Water' THEN
            SELECT water_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
        ELSIF p_item = 'Food' THEN
            SELECT food_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
        ELSE
            SELECT medicine_units INTO v_curr FROM warehouses_inventory WHERE warehouse = v_wh FOR UPDATE;
        END IF;

        IF NOT FOUND OR v_curr < v_qty THEN
            RETURN QUERY SELECT FALSE, 'Insufficient ' || p_item || ' in ' || COALESCE(v_wh, 'unknown');
            RETURN;
        END IF;
    END LOOP;

    IF v_total_allocated <> v_req_qty THEN
        RETURN QUERY SELECT FALSE, 'Allocated total (' || v_total_allocated || ') does not match requested quantity (' || v_req_qty || ').';
        RETURN;
    END IF;

    -- Phase 2: Lock and validate ALL vehicle rows, reject duplicates, and verify combined capacity (no writes yet)
    FOREACH v_veh IN ARRAY p_vehicles
    LOOP
        IF v_veh = ANY(v_seen_vehicles) THEN
            RETURN QUERY SELECT FALSE, 'Duplicate vehicle allocation: ' || v_veh;
            RETURN;
        END IF;
        v_seen_vehicles := array_append(v_seen_vehicles, v_veh);

        SELECT capacity, available INTO v_cap, v_avail FROM vehicles_fleet WHERE vehicle = v_veh FOR UPDATE;
        IF NOT FOUND OR NOT v_avail THEN
            RETURN QUERY SELECT FALSE, 'Vehicle ' || COALESCE(v_veh, 'unknown') || ' is no longer available.';
            RETURN;
        END IF;
        v_total_capacity := v_total_capacity + v_cap;
    END LOOP;

    IF v_total_capacity < v_req_qty THEN
        RETURN QUERY SELECT FALSE, 'Combined vehicle capacity (' || v_total_capacity || ') is less than requested quantity (' || v_req_qty || ').';
        RETURN;
    END IF;

    -- Phase 3: All validations passed; apply atomic updates
    FOR v_alloc IN SELECT * FROM jsonb_array_elements(p_allocations)
    LOOP
        v_wh := v_alloc->>'warehouse';
        v_qty := (v_alloc->>'allocated')::INTEGER;
        IF p_item = 'Water' THEN
            UPDATE warehouses_inventory SET water_units = water_units - v_qty WHERE warehouse = v_wh;
        ELSIF p_item = 'Food' THEN
            UPDATE warehouses_inventory SET food_units = food_units - v_qty WHERE warehouse = v_wh;
        ELSE
            UPDATE warehouses_inventory SET medicine_units = medicine_units - v_qty WHERE warehouse = v_wh;
        END IF;
        v_wh_summary := v_wh_summary || CASE WHEN v_wh_summary = '' THEN '' ELSE ', ' END || v_wh || ' (' || v_qty || 'u)';
    END LOOP;

    FOREACH v_veh IN ARRAY p_vehicles
    LOOP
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

REVOKE ALL ON FUNCTION approve_dispatch_atomic(TEXT, TEXT, TEXT, TEXT, JSONB, TEXT[]) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION approve_dispatch_atomic(TEXT, TEXT, TEXT, TEXT, JSONB, TEXT[]) TO service_role;
