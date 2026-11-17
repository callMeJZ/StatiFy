from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from fastapi import HTTPException
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.exceptions import PyJWKClientConnectionError
from sqlalchemy.exc import SQLAlchemyError

from app.auth.dependencies import get_verified_claims
from app.auth.jwks import SupabaseTokenVerifier
from app.config import Settings
from app.db.session import get_db
from app.main import app


def make_verifier(monkeypatch):
    settings = Settings(database_url="sqlite+pysqlite:///:memory:", supabase_url="https://example.supabase.co")
    verifier = SupabaseTokenVerifier(settings)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    key_id = "test-key"
    token = jwt.encode({"sub": str(uuid4()), "iat": datetime.now(timezone.utc), "exp": datetime.now(timezone.utc) + timedelta(minutes=5), "iss": settings.resolved_issuer, "aud": settings.supabase_jwt_audience}, private_key, algorithm="RS256", headers={"kid": key_id})

    class FakeSigningKey:
        key = public_key

    verifier.jwks_client.get_signing_key_from_jwt = lambda _: FakeSigningKey()
    return verifier, token, private_key, settings


def test_valid_token(monkeypatch):
    verifier, token, _, _ = make_verifier(monkeypatch)
    assert verifier.verify(token)["sub"]


def test_expired_token(monkeypatch):
    verifier, _, private_key, settings = make_verifier(monkeypatch)
    token = jwt.encode({"sub": str(uuid4()), "iat": datetime.now(timezone.utc) - timedelta(minutes=10), "exp": datetime.now(timezone.utc) - timedelta(minutes=5), "iss": settings.resolved_issuer, "aud": settings.supabase_jwt_audience}, private_key, algorithm="RS256", headers={"kid": "test-key"})
    try:
        verifier.verify(token)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("expired token was accepted")


def test_malformed_token_is_rejected(monkeypatch):
    verifier, _, _, _ = make_verifier(monkeypatch)
    try:
        verifier.verify("not-a-jwt")
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("malformed token was accepted")


def test_wrong_issuer_and_audience_are_rejected(monkeypatch):
    verifier, _, private_key, settings = make_verifier(monkeypatch)
    for claim in ({"iss": "https://wrong.example", "aud": settings.supabase_jwt_audience}, {"iss": settings.resolved_issuer, "aud": "wrong"}):
        token = jwt.encode({"sub": str(uuid4()), "iat": datetime.now(timezone.utc), "exp": datetime.now(timezone.utc) + timedelta(minutes=5), **claim}, private_key, algorithm="RS256", headers={"kid": "test-key"})
        try:
            verifier.verify(token)
        except HTTPException as exc:
            assert exc.status_code == 401
        else:
            raise AssertionError("invalid claims were accepted")


def test_unknown_key_is_rejected(monkeypatch):
    verifier, token, _, _ = make_verifier(monkeypatch)
    verifier.jwks_client.get_signing_key_from_jwt = lambda _: (_ for _ in ()).throw(RuntimeError("unknown key"))
    try:
        verifier.verify(token)
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("unknown key was accepted")


def test_signing_key_service_failure_is_reported_as_unavailable(monkeypatch):
    verifier, token, _, _ = make_verifier(monkeypatch)
    verifier.jwks_client.get_signing_key_from_jwt = lambda _: (_ for _ in ()).throw(PyJWKClientConnectionError("offline"))
    try:
        verifier.verify(token)
    except HTTPException as exc:
        assert exc.status_code == 503
        assert exc.detail == "Authentication service is temporarily unavailable. Please try again shortly."
    else:
        raise AssertionError("unavailable signing keys were treated as a valid token")


def test_database_failure_during_sign_in_returns_cors_visible_error():
    class UnavailableDatabase:
        def scalar(self, _query):
            raise SQLAlchemyError("database unavailable")

    app.dependency_overrides[get_verified_claims] = lambda: {"sub": str(uuid4())}
    app.dependency_overrides[get_db] = lambda: UnavailableDatabase()
    try:
        with TestClient(app) as client:
            response = client.get("/api/auth/me", headers={"Origin": "http://localhost:5173"})
    finally:
        app.dependency_overrides.pop(get_verified_claims, None)
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.json()["detail"] == "Database unavailable. Check the backend database connection and try again."
