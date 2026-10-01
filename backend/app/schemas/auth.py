import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.schemas.phone import PhoneStr


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    phone: PhoneStr = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token: str
    user_id: uuid.UUID
    name: str
    email: str


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class MessageResponse(BaseModel):
    message: str


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    phone: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserBankAccountUpdate(BaseModel):
    bank_bin: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None


class UserBankAccountResponse(BaseModel):
    bank_bin: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None
    is_configured: bool


class UserWebhookSecretResponse(BaseModel):
    webhook_secret: str
