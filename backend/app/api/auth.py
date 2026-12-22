"""
Auth router — login, register, and profile endpoints.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_user,
    get_db,
    get_optional_current_user,
    get_redis,
    require_role,
)
from app.core.audit import get_client_ip, log_audit
from app.core.config import settings
from app.core.exceptions import ForbiddenError
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    CompanyOption,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SignupRequest,
    SwitchCompanyRequest,
    TokenResponse,
    UserRead,
    VisitTrackRequest,
)
from app.services import auth_service, excel_log_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate with email + password, receive a JWT.
    """
    user = await auth_service.authenticate_user(db, body.email, body.password)
    token_data = auth_service.build_token_for_user(user)
    ip_addr = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "")[:300]

    org_name: str | None = None
    try:
        org_res = await db.execute(
            text("SELECT name FROM orgs WHERE id = :org_id"),
            {"org_id": str(user.org_id)},
        )
        org_row = org_res.first()
        org_name = org_row[0] if org_row else None
    except Exception:
        org_name = None

    # Audit log & visitor Excel log (no passwords)
    await log_audit(
        db,
        action="login",
        resource="user",
        resource_id=str(user.id),
        user_id=user.id,
        org_id=user.org_id,
        details={
            "email": user.email,
            "full_name": user.full_name,
            "org_name": org_name,
            "role": user.role,
            "page_path": "/login",
            "user_agent": user_agent,
        },
        ip_address=ip_addr,
    )
    await excel_log_service.record_customer_visit(
        event_type="login",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        company_name=org_name,
        role=user.role,
        page_path="/login",
        ip_address=ip_addr,
        user_agent=user_agent,
    )

    return TokenResponse(**token_data)


@router.post(
    "/register",
    response_model=UserRead,
    status_code=201,
    dependencies=[Depends(require_role("admin"))],
)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserRead:
    """
    Register a new user (admin-only).
    The new user is created in the same org as the admin.
    """
    user = await auth_service.create_user(
        db,
        org_id=current_user.org_id,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=body.role,
    )

    org = await auth_service.get_user_org(db, current_user.org_id)
    ip_addr = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "")[:300]
    await excel_log_service.record_user_created(
        user_id=user.id,
        org_id=user.org_id,
        org_name=org.name if org else "Organization",
        org_slug=org.slug if org else "",
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        source="admin_register",
        created_at=user.created_at,
    )
    await excel_log_service.record_customer_visit(
        event_type="admin_register",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        company_name=org.name if org else "Organization",
        role=user.role,
        page_path="/admin",
        ip_address=ip_addr,
        user_agent=user_agent,
    )

    # Audit log
    await log_audit(
        db,
        action="register",
        resource="user",
        resource_id=str(user.id),
        user_id=current_user.id,
        org_id=current_user.org_id,
        details={
            "email": body.email,
            "full_name": body.full_name,
            "org_name": org.name if org else "Organization",
            "role": body.role,
            "page_path": "/admin",
            "user_agent": user_agent,
        },
        ip_address=ip_addr,
    )

    return UserRead.model_validate(user)


@router.post("/signup", response_model=TokenResponse, status_code=201)
async def signup(
    body: SignupRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Create a new user ID and organization workspace, log the ID + domain event
    to the multi-domain Excel workbook, and return a JWT token.
    """
    user, org = await auth_service.create_org_and_admin_user(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        company_name=body.company_name,
    )
    ip_addr = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "")[:300]
    await excel_log_service.record_user_created(
        user_id=user.id,
        org_id=org.id,
        org_name=org.name,
        org_slug=org.slug,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        source="self_signup",
        created_at=user.created_at,
    )
    await excel_log_service.record_customer_visit(
        event_type="create_id",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        company_name=org.name,
        role=user.role,
        page_path="/login",
        ip_address=ip_addr,
        user_agent=user_agent,
    )
    await log_audit(
        db,
        action="create_id",
        resource="user",
        resource_id=str(user.id),
        user_id=user.id,
        org_id=org.id,
        details={
            "email": user.email,
            "full_name": user.full_name,
            "org_name": org.name,
            "role": user.role,
            "page_path": "/login",
            "user_agent": user_agent,
        },
        ip_address=ip_addr,
    )
    token_data = auth_service.build_token_for_user(user)
    return TokenResponse(**token_data)


@router.get("/me", response_model=UserRead)
async def get_me(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserRead:
    """
    Get the currently authenticated user's profile including active organization name.
    """
    org = await auth_service.get_user_org(db, current_user.org_id)
    return UserRead(
        id=current_user.id,
        org_id=current_user.org_id,
        org_name=org.name if org else None,
        org_slug=org.slug if org else None,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
    )


@router.patch("/me", response_model=UserRead)
async def update_me(
    body: ProfileUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserRead:
    """
    Update the currently authenticated user's full name and (if admin) company name.
    """
    updated_user, org = await auth_service.update_user_profile(
        db,
        user=current_user,
        full_name=body.full_name,
        company_name=body.company_name,
    )
    ip_addr = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "")[:300]
    await log_audit(
        db,
        action="update_profile",
        resource="user",
        resource_id=str(updated_user.id),
        user_id=updated_user.id,
        org_id=updated_user.org_id,
        details={
            "email": updated_user.email,
            "full_name": updated_user.full_name,
            "org_name": org.name if org else None,
        },
        ip_address=ip_addr,
    )
    await excel_log_service.record_customer_visit(
        event_type="update_profile",
        user_id=updated_user.id,
        email=updated_user.email,
        full_name=updated_user.full_name,
        company_name=org.name if org else None,
        role=updated_user.role,
        page_path="/profile",
        ip_address=ip_addr,
        user_agent=user_agent,
    )
    return UserRead(
        id=updated_user.id,
        org_id=updated_user.org_id,
        org_name=org.name if org else None,
        org_slug=org.slug if org else None,
        email=updated_user.email,
        full_name=updated_user.full_name,
        role=updated_user.role,
        is_active=updated_user.is_active,
        created_at=updated_user.created_at,
    )


def _demo_switcher_enabled() -> bool:
    """Allow cross-company demo switching only in debug mode or when explicitly enabled."""
    return bool(settings.DEBUG or settings.ALLOW_DEMO_ORG_SWITCHER)


@router.get("/demo-companies", response_model=list[CompanyOption])
async def list_demo_companies(
    db: AsyncSession = Depends(get_db),
) -> list[CompanyOption]:
    """List seeded demo companies for the login quick-selector (disabled in strict prod)."""
    if not _demo_switcher_enabled():
        return []
    items = await auth_service.list_switchable_companies(db)
    return [CompanyOption(**item) for item in items]


@router.get("/companies", response_model=list[CompanyOption])
async def list_companies(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CompanyOption]:
    """List companies visible to the authenticated user (all when demo switcher is enabled)."""
    if _demo_switcher_enabled():
        items = await auth_service.list_switchable_companies(db)
        return [CompanyOption(**item) for item in items]

    org = await auth_service.get_user_org(db, current_user.org_id)
    if not org:
        return []
    return [
        CompanyOption(
            id=org.id,
            name=org.name,
            slug=org.slug,
            source=auth_service.infer_org_source(org),
            admin_email=current_user.email,
        )
    ]


@router.post("/switch-company", response_model=TokenResponse)
async def switch_company(
    body: SwitchCompanyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TokenResponse:
    """Issue a new JWT scoped to the target company (only when demo switcher is enabled)."""
    if not _demo_switcher_enabled():
        raise ForbiddenError("Company switching is disabled in strict production mode")

    token_data, target_user = await auth_service.switch_company_token(db, target_org_id=body.org_id)
    await log_audit(
        db,
        action="switch_company",
        resource="org",
        resource_id=str(target_user.org_id),
        user_id=current_user.id,
        org_id=target_user.org_id,
        details={"from_org_id": str(current_user.org_id), "as_email": target_user.email},
        ip_address=get_client_ip(request),
    )
    return TokenResponse(**token_data)


@router.post("/change-password", status_code=200)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Change the current user's password. Requires the current password for verification.
    """
    await auth_service.change_password(
        db,
        user=current_user,
        current_password=body.current_password,
        new_password=body.new_password,
    )

    await log_audit(
        db,
        action="change_password",
        resource="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
        org_id=current_user.org_id,
        ip_address=get_client_ip(request),
    )

    return {"status": "password_changed"}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
) -> ForgotPasswordResponse:
    """
    Initiate a 15-minute password reset without revealing whether the email exists.
    Sends an email when SMTP is configured.
    """
    user, smtp_ready, dev_token = await auth_service.initiate_password_reset(
        db,
        redis,
        email=body.email,
    )
    if user:
        await log_audit(
            db,
            action="forgot_password",
            resource="user",
            resource_id=str(user.id),
            user_id=user.id,
            org_id=user.org_id,
            details={"email": user.email, "email_configured": smtp_ready},
            ip_address=get_client_ip(request),
        )

    message = (
        "If an account exists for that email, a password reset link has been sent."
        if smtp_ready or dev_token
        else "Email sending is not set up on this server yet. Ask your administrator or configure SMTP settings (SMTP_HOST, SMTP_USER, SMTP_PASSWORD)."
    )
    return ForgotPasswordResponse(
        message=message,
        email_configured=smtp_ready,
        dev_reset_token=dev_token,
    )


@router.post("/reset-password", status_code=200)
async def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
) -> dict:
    """Complete a password reset using a single-use reset token."""
    user = await auth_service.complete_password_reset(
        db,
        redis,
        token=body.token,
        new_password=body.new_password,
    )
    ip_addr = get_client_ip(request)
    await log_audit(
        db,
        action="reset_password",
        resource="user",
        resource_id=str(user.id),
        user_id=user.id,
        org_id=user.org_id,
        details={"email": user.email},
        ip_address=ip_addr,
    )
    await excel_log_service.record_customer_visit(
        event_type="reset_password",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        page_path="/login",
        ip_address=ip_addr,
        user_agent=(request.headers.get("user-agent") or "")[:300],
    )
    return {"status": "password_reset"}


@router.post("/visit", status_code=202)
async def record_app_visit(
    body: VisitTrackRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> dict:
    """
    Record an application page visit in audit_log and Customer_Visits Excel sheet.
    Works for both anonymous visitors and signed-in users; never records passwords.
    """
    ip_addr = get_client_ip(request)
    user_agent = (request.headers.get("user-agent") or "")[:300]
    org_name: str | None = None

    if current_user:
        try:
            org = await auth_service.get_user_org(db, current_user.org_id)
            org_name = org.name if org else None
        except Exception:
            org_name = None

    await excel_log_service.record_customer_visit(
        event_type="app_visit",
        user_id=current_user.id if current_user else None,
        email=current_user.email if current_user else None,
        full_name=current_user.full_name if current_user else None,
        company_name=org_name,
        role=current_user.role if current_user else "visitor",
        page_path=body.page_path,
        ip_address=ip_addr,
        user_agent=user_agent,
    )
    await log_audit(
        db,
        action="app_visit",
        resource="visitor",
        resource_id=body.page_path,
        user_id=current_user.id if current_user else None,
        org_id=current_user.org_id if current_user else None,
        details={
            "page_path": body.page_path,
            "referrer": body.referrer,
            "email": current_user.email if current_user else None,
            "full_name": current_user.full_name if current_user else None,
            "org_name": org_name,
            "role": current_user.role if current_user else "visitor",
            "user_agent": user_agent,
        },
        ip_address=ip_addr,
    )
    return {"recorded": True}
