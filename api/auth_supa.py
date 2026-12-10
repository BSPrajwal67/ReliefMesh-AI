"""
ReliefMesh AI — Server-Side Coordinator Authentication, Role Check & CSRF
"""

import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException, Request

JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-jwt-secret-change-in-prod")
JWT_ALG = "HS256"
COOKIE_NAME = "rm_coord_session"


def authenticate_coordinator(email: str, password: str) -> tuple[bool, str, str | None]:
    """
    Verify coordinator credentials via Supabase Auth + users_roles when configured,
    or local demo credentials in non-production development.
    """
    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    if supabase_url and supabase_key:
        from supabase import create_client
        sb = create_client(supabase_url, supabase_key)
        try:
            auth_res = sb.auth.sign_in_with_password({"email": email.strip(), "password": password})
            if not auth_res or not auth_res.user:
                return False, "Invalid credentials.", None
            user_email = auth_res.user.email
            role_rows = sb.table("users_roles").select("role").eq("email", user_email).execute().data
            if not role_rows or role_rows[0].get("role") != "coordinator":
                return False, "Access denied: coordinator role required.", None
            return True, "Authenticated via Supabase.", user_email
        except Exception:
            return False, "Invalid coordinator credentials.", None

    if os.getenv("APP_ENV") == "production" or os.getenv("VERCEL") == "1":
        return False, "Server misconfiguration: Supabase Auth required in production.", None

    expected_email = os.getenv("COORDINATOR_EMAIL", "coordinator@reliefmesh.local")
    expected_pass = os.getenv("COORDINATOR_PASSWORD", "ReliefMeshDemo2026!")
    if hmac.compare_digest(email.strip().lower(), expected_email.lower()) and hmac.compare_digest(password, expected_pass):
        return True, "Authenticated (local demo mode).", expected_email
    return False, "Invalid coordinator email or password.", None


def create_session_token(email: str) -> tuple[str, str]:
    csrf_token = secrets.token_urlsafe(24)
    exp = datetime.now(timezone.utc) + timedelta(hours=8)
    token = jwt.encode(
        {"sub": email, "role": "coordinator", "csrf": csrf_token, "exp": exp},
        JWT_SECRET,
        algorithm=JWT_ALG,
    )
    return token, csrf_token


def require_coordinator(request: Request, check_csrf: bool = False) -> dict:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    if payload.get("role") != "coordinator" or not payload.get("sub"):
        raise HTTPException(status_code=403, detail="Coordinator role required.")

    if check_csrf:
        header_csrf = request.headers.get("X-CSRF-Token", "")
        if not header_csrf or not hmac.compare_digest(header_csrf, payload.get("csrf", "")):
            raise HTTPException(status_code=403, detail="Invalid CSRF token.")

    return {"email": payload["sub"], "role": payload["role"], "csrf": payload["csrf"]}

