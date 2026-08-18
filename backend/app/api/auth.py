from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user
from app.models import User
from app.schemas.auth import AuthenticatedUserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=AuthenticatedUserResponse)
def me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user

