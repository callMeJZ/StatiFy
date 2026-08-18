from functools import lru_cache

import jwt
from fastapi import HTTPException, status
from jwt import PyJWKClient

from app.config import Settings, get_settings


class SupabaseTokenVerifier:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.jwks_client = PyJWKClient(settings.resolved_jwks_url, cache_jwk_set=True, lifespan=300)

    def verify(self, token: str) -> dict:
        try:
            signing_key = self.jwks_client.get_signing_key_from_jwt(token)
            return jwt.decode(token, signing_key.key, algorithms=["RS256", "ES256"], audience=self.settings.supabase_jwt_audience, issuer=self.settings.resolved_issuer, options={"require": ["sub", "exp", "iat"]})
        except Exception as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token") from None


@lru_cache
def get_token_verifier() -> SupabaseTokenVerifier:
    return SupabaseTokenVerifier(get_settings())

