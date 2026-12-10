"""
ReliefMesh AI v2.0 — Server-Side Coordinator Authentication & Role Verification
Credentials are read from Streamlit secrets or environment variables.
"""

import hmac
import os
import streamlit as st


def _get_coordinator_credentials() -> tuple[str, str, bool]:
    """
    Returns (email, password, is_demo_default).
    Never hardcodes production secrets; falls back to a clearly-labelled
    local demo credential only when no env/secrets are configured.
    """
    env_email = os.getenv("COORDINATOR_EMAIL")
    env_pass = os.getenv("COORDINATOR_PASSWORD")
    if env_email and env_pass:
        return env_email, env_pass, False

    try:
        sec_email = st.secrets.get("COORDINATOR_EMAIL")
        sec_pass = st.secrets.get("COORDINATOR_PASSWORD")
        if sec_email and sec_pass:
            return str(sec_email), str(sec_pass), False
    except Exception:
        pass

    return "coordinator@reliefmesh.local", "ReliefMeshDemo2026!", True


def verify_coordinator_login(email: str, password: str) -> tuple[bool, str]:
    """Constant-time server-side credential verification."""
    expected_email, expected_pass, _ = _get_coordinator_credentials()
    email_ok = hmac.compare_digest(email.strip().lower(), expected_email.strip().lower())
    pass_ok = hmac.compare_digest(password, expected_pass)
    if email_ok and pass_ok:
        st.session_state["auth_role"] = "coordinator"
        st.session_state["auth_email"] = expected_email
        return True, "Authenticated as Coordinator."
    return False, "Invalid coordinator email or password."


def is_coordinator_authenticated() -> bool:
    """Server-side role check."""
    return st.session_state.get("auth_role") == "coordinator"


def logout_coordinator() -> None:
    st.session_state.pop("auth_role", None)
    st.session_state.pop("auth_email", None)

