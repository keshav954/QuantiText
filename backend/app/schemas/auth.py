"""
Auth schemas — login, registration, and token response models.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Credentials for login."""

    email: str = Field(..., min_length=3, max_length=320, examples=["user@example.com"])
    password: str = Field(..., min_length=6, max_length=128)


class RegisterRequest(BaseModel):
    """New user registration (admin-only)."""

    email: str = Field(..., min_length=3, max_length=320)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    role: str = Field(default="viewer", pattern="^(admin|manager|analyst|viewer)$")


class SignupRequest(BaseModel):
    """Self-service user ID + workspace creation."""

    email: str = Field(..., min_length=3, max_length=320)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)


class TokenResponse(BaseModel):
    """JWT token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class UserRead(BaseModel):
    """User profile (no password exposed)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    org_id: UUID
    org_name: str | None = None
    org_slug: str | None = None
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class CompanyOption(BaseModel):
    """Switchable organization summary exposed for demo/multi-company navigation."""

    id: UUID
    name: str
    slug: str
    source: str = "seeded"
    admin_email: str | None = None


class SwitchCompanyRequest(BaseModel):
    """Request body to switch active organization (demo/debug mode only)."""

    org_id: UUID


class UserCreate(BaseModel):
    """Internal user creation model (used by auth service)."""

    org_id: UUID
    email: str
    password: str
    full_name: str
    role: str = "viewer"


class ChangePasswordRequest(BaseModel):
    """Request body for password change."""

    current_password: str = Field(..., min_length=6, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class VisitTrackRequest(BaseModel):
    """Lightweight page visit payload (never includes passwords or secrets)."""

    page_path: str = Field(..., min_length=1, max_length=255)
    referrer: str | None = Field(default=None, max_length=500)


class ProfileUpdateRequest(BaseModel):
    """Request body for updating user profile details."""

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    company_name: str | None = Field(default=None, min_length=1, max_length=255)


class ForgotPasswordRequest(BaseModel):
    """Request body to initiate a password reset."""

    email: str = Field(..., min_length=3, max_length=320)


class ForgotPasswordResponse(BaseModel):
    """Response for forgot-password request (never leaks account existence)."""

    message: str
    email_configured: bool
    dev_reset_token: str | None = None


class ResetPasswordRequest(BaseModel):
    """Complete password reset using a valid reset token."""

    token: str = Field(..., min_length=10, max_length=2048)
    new_password: str = Field(..., min_length=8, max_length=128)
