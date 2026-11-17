from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.jwks import SupabaseTokenVerifier, get_token_verifier
from app.db.session import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_verified_claims(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)], verifier: Annotated[SupabaseTokenVerifier, Depends(get_token_verifier)]) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return verifier.verify(credentials.credentials)


def get_current_user(claims: Annotated[dict, Depends(get_verified_claims)], db: Annotated[Session, Depends(get_db)]) -> User:
    try:
        user = db.scalar(select(User).where(User.supabase_user_id == claims["sub"]))
        if user is None:
            user = User(supabase_user_id=claims["sub"], email=claims.get("email"))
            db.add(user)
            db.commit()
            db.refresh(user)
        return user
    except SQLAlchemyError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable. Check the backend database connection and try again.") from None

