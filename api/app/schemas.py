from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

class BookingCreateIn(BaseModel):
    starts_at: datetime  # ISO8601 in request
    # ends_at is computed as +4 hours by API

class BookingOut(BaseModel):
    id: int
    starts_at: datetime
    ends_at: datetime
    status: str
    lab_name: str | None = None
    open_lab_url: str | None = None

    class Config:
        from_attributes = True
