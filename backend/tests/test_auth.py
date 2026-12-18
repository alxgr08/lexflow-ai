from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings


def test_register_login_and_me(client, register):
    headers = register("luis@example.com", "Luis Gómez")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "luis@example.com"
    assert me.json()["role"] == "user"

    login = client.post("/api/auth/login", json={"email": "LUIS@example.com", "password": "Secreta123"})
    assert login.status_code == 200
    assert login.json()["user"]["name"] == "Luis Gómez"


def test_register_rejects_duplicate_email(client, register):
    register("dup@example.com")
    res = client.post(
        "/api/auth/register", json={"name": "Otro", "email": "dup@example.com", "password": "Secreta123"}
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "email_taken"


def test_register_rejects_weak_password(client):
    res = client.post("/api/auth/register", json={"name": "Ana", "email": "a@example.com", "password": "corta"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_login_with_wrong_password(client, register):
    register("eva@example.com")
    res = client.post("/api/auth/login", json={"email": "eva@example.com", "password": "Incorrecta1"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_credentials"


def test_password_is_hashed(client, register):
    from sqlalchemy import select

    from app.core.database import SessionLocal
    from app.models import User

    register("hash@example.com")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "hash@example.com"))
    assert user.password_hash != "Secreta123"
    assert user.password_hash.startswith("$2")


def test_protected_routes_require_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/documents").status_code == 401
    bad = client.get("/api/documents", headers={"Authorization": "Bearer no-es-un-token"})
    assert bad.status_code == 401


def test_expired_token_is_rejected(client, register):
    register("exp@example.com")
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        get_settings().secret_key,
        algorithm="HS256",
    )
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401


def test_seeded_admin_can_log_in(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers)
    assert me.json()["role"] == "admin"
