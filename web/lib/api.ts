export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || data.message || `Request failed (${res.status})`);
  }
  return data as T;
}

export interface SubmitRequestPayload {
  requester_name: string;
  organisation: string;
  disaster_type: "Flood" | "Cyclone" | "Supply disruption";
  area: "North" | "Central" | "South" | "East" | "West";
  supply_item: "Water" | "Food" | "Medicine";
  quantity: number;
  priority: "Critical" | "High" | "Medium" | "Low";
  description: string;
  idempotency_key: string;
}

export interface SubmitRequestResponse {
  id: string;
  tracking_token: string;
  status: string;
  created_at: string;
}

export interface TrackResponse {
  id: string;
  disaster_type: string;
  area: string;
  supply_item: string;
  quantity: number;
  priority: string;
  status: "PENDING" | "PLANNED" | "APPROVED" | "REJECTED" | "FAILED";
  created_at: string;
}

export const submitEmergencyRequest = (payload: SubmitRequestPayload) =>
  apiFetch<SubmitRequestResponse>("/api/requests", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const trackEmergencyRequest = (id: string, token: string) =>
  apiFetch<TrackResponse>(
    `/api/requests/track?id=${encodeURIComponent(id.trim())}&token=${encodeURIComponent(token.trim())}`
  );

export const loginCoordinator = (email: string, password: string) =>
  apiFetch<{ ok: boolean; email: string; role: string; csrf_token: string }>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

export const logoutCoordinator = () =>
  apiFetch<{ ok: boolean }>("/api/auth/logout", { method: "POST" });

export const getCoordinatorMe = () =>
  apiFetch<{ ok: boolean; email: string; role: string; csrf_token: string }>("/api/auth/me");

export const getCoordinatorOverview = () =>
  apiFetch<{
    requests: any[];
    inventory: any[];
    vehicles: any[];
    dispatch_history: any[];
  }>("/api/coordinator/overview");

export const runCoordinatorPlan = (csrfToken: string) =>
  apiFetch<{ results: any[]; logs: any[] }>("/api/coordinator/plan", {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
  });

export const decideCoordinatorRequest = (
  csrfToken: string,
  request_id: string,
  decision: "APPROVED" | "REJECTED",
  recommendation: any | null
) =>
  apiFetch<{ ok: boolean; message: string }>("/api/coordinator/decide", {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
    body: JSON.stringify({ request_id, decision, recommendation }),
  });

