from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from fastapi import HTTPException
from cryptography.hazmat.primitives.asymmetric import rsa

from app.auth.jwks import SupabaseTokenVerifier
from app.config import Settings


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
