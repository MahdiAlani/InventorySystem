import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.security import get_current_user


def _signup_payload(email: str = "user@example.com", password: str = "mypassword123"):
    return {
        "email": email,
        "first_name": "John",
        "last_name": "Doe",
        "password": password,
    }


# ---------------------------------------------------------------------------
# Signup
# ---------------------------------------------------------------------------

def test_signup_success(client: TestClient):
    resp = client.post("/auth/signup", json=_signup_payload("newuser@example.com"))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["email"] == "newuser@example.com"
    assert "id" in body


def test_signup_duplicate(client: TestClient):
    payload = _signup_payload("dup@example.com")
    client.post("/auth/signup", json=payload)
    resp = client.post("/auth/signup", json=payload)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

def test_login_success_sets_tokens(client: TestClient):
    email = "login@example.com"
    password = "pass12345"
    client.post("/auth/signup", json=_signup_payload(email, password))

    # OAuth2PasswordRequestForm requires form data (application/x-www-form-urlencoded)
    resp = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert resp.status_code == 200, resp.text

    data = resp.json()
    assert "access_token" in data and data["access_token"]
    assert data["token_type"] == "bearer"

    # Refresh token should be set as secure HTTP-only cookie
    assert resp.cookies.get("refresh_token") is not None


def test_login_invalid_credentials(client: TestClient):
    email = "bad@example.com"
    password = "correctpass"
    client.post("/auth/signup", json=_signup_payload(email, password))

    resp = client.post("/auth/login", data={"username": email, "password": "wrongpass"})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Protected Me endpoint
# ---------------------------------------------------------------------------

def test_get_me_requires_valid_token(client: TestClient):
    email = "me@example.com"
    password = "pass12345"
    client.post("/auth/signup", json=_signup_payload(email, password))

    login_resp = client.post("/auth/login", data={"username": email, "password": password})
    token = login_resp.json()["access_token"]

    # Temporarily restore the real dependency for this test
    previous_override = app.dependency_overrides.pop(get_current_user, None)
    try:
        resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200, resp.text
        assert resp.json()["email"] == email
    finally:
        # Put back the original override so other tests stay isolated
        if previous_override is not None:
            app.dependency_overrides[get_current_user] = previous_override


# ---------------------------------------------------------------------------
# Refresh token flow
# ---------------------------------------------------------------------------

def test_refresh_token_returns_new_access_token(client: TestClient):
    email = "refresh@example.com"
    password = "pass12345"
    client.post("/auth/signup", json=_signup_payload(email, password))
    login_resp = client.post("/auth/login", data={"username": email, "password": password})

    refresh_cookie = login_resp.cookies.get("refresh_token")
    assert refresh_cookie is not None

    # The TestClient will automatically send stored cookies on subsequent requests
    refresh_resp = client.post("/auth/refresh")
    assert refresh_resp.status_code == 200, refresh_resp.text
    assert refresh_resp.json()["access_token"] 