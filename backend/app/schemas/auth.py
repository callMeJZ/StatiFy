from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuthenticatedUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    supabase_user_id: str
    email: str | None

