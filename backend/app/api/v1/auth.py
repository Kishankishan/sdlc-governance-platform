"""Authentication endpoints: register, login, refresh, logout, profile."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import bearer_scheme, get_current_user
from app.core.security import (
    Role,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.models import Organization, RevokedToken, User
from app.db.session import get_db
from app.schemas.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    try:
        Role(payload.role)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role specified.")

    slug = payload.org_name.lower().replace(" ", "-")
    org = (await db.execute(select(Organization).where(Organization.slug == slug))).scalar_one_or_none()
    if not org:
        org = Organization(name=payload.org_name, slug=slug)
        db.add(org)
        await db.flush()

    user = User(
        org_id=org.id,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    await db.flush()

    await SessionRecorderService.append_audit_event(
        db,
        org_id=org.id,
        project_id=None,
        actor_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        result="Success",
        details={"role": user.role},
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(user.id, org.id, user.role),
        refresh_token=create_refresh_token(user.id, org.id, user.role),
        role=user.role,
        org_id=org.id,
        user_id=user.id,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    await SessionRecorderService.append_audit_event(
        db,
        org_id=user.org_id,
        project_id=None,
        actor_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        result="Success",
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(user.id, user.org_id, user.role),
        refresh_token=create_refresh_token(user.id, user.org_id, user.role),
        role=user.role,
        org_id=user.org_id,
        user_id=user.id,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")

    user = (await db.execute(select(User).where(User.id == decoded["sub"]))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive.")

    return TokenResponse(
        access_token=create_access_token(user.id, user.org_id, user.role),
        refresh_token=create_refresh_token(user.id, user.org_id, user.role),
        role=user.role,
        org_id=user.org_id,
        user_id=user.id,
    )


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    decoded = decode_token(credentials.credentials)
    jti = decoded.get("jti")
    if jti:
        db.add(RevokedToken(jti=jti))
        await db.commit()
    return {"status": "logged_out"}


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "org_id": current_user.org_id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
    }
