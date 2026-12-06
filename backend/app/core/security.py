"""Authentication, JWT tokens, password hashing, and 7-role RBAC enforcement."""

from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Dict, Set
import uuid

import bcrypt
import jwt

from app.core.config import get_settings


class Role(str, Enum):
    SUPER_ADMIN = "Super Admin"
    ORG_ADMIN = "Organization Admin"
    PROJECT_ADMIN = "Project Admin"
    DEVELOPER = "Developer"
    SECURITY_ENGINEER = "Security Engineer"
    AUDITOR = "Auditor"
    VIEWER = "Viewer"


class Permission(str, Enum):
    PLATFORM_ADMIN = "platform:admin"
    ORG_MANAGE = "org:manage"
    PROJECT_CONFIGURE = "project:configure"
    COUNCIL_RUN = "council:run"
    BLACKBOARD_WRITE_REQUEST = "blackboard:write_request"
    BLACKBOARD_COMMIT = "blackboard:commit"
    FINDINGS_VIEW = "findings:view"
    FINDINGS_REMEDIATE = "findings:remediate"
    APPROVAL_DECIDE = "approval:decide"
    EXCEPTION_APPROVE = "exception:approve"
    AUDIT_VIEW = "audit:view"
    AUDIT_EXPORT = "audit:export"
    DASHBOARD_VIEW = "dashboard:view"


ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.SUPER_ADMIN: set(Permission),
    Role.ORG_ADMIN: {
        Permission.ORG_MANAGE,
        Permission.PROJECT_CONFIGURE,
        Permission.COUNCIL_RUN,
        Permission.BLACKBOARD_WRITE_REQUEST,
        Permission.BLACKBOARD_COMMIT,
        Permission.FINDINGS_VIEW,
        Permission.FINDINGS_REMEDIATE,
        Permission.APPROVAL_DECIDE,
        Permission.EXCEPTION_APPROVE,
        Permission.AUDIT_VIEW,
        Permission.AUDIT_EXPORT,
        Permission.DASHBOARD_VIEW,
    },
    Role.PROJECT_ADMIN: {
        Permission.PROJECT_CONFIGURE,
        Permission.COUNCIL_RUN,
        Permission.BLACKBOARD_WRITE_REQUEST,
        Permission.BLACKBOARD_COMMIT,
        Permission.FINDINGS_VIEW,
        Permission.FINDINGS_REMEDIATE,
        Permission.APPROVAL_DECIDE,
        Permission.EXCEPTION_APPROVE,
        Permission.AUDIT_VIEW,
        Permission.AUDIT_EXPORT,
        Permission.DASHBOARD_VIEW,
    },
    Role.DEVELOPER: {
        Permission.COUNCIL_RUN,
        Permission.BLACKBOARD_WRITE_REQUEST,
        Permission.FINDINGS_VIEW,
        Permission.FINDINGS_REMEDIATE,
        Permission.DASHBOARD_VIEW,
    },
    Role.SECURITY_ENGINEER: {
        Permission.COUNCIL_RUN,
        Permission.BLACKBOARD_WRITE_REQUEST,
        Permission.FINDINGS_VIEW,
        Permission.FINDINGS_REMEDIATE,
        Permission.APPROVAL_DECIDE,
        Permission.EXCEPTION_APPROVE,
        Permission.AUDIT_VIEW,
        Permission.DASHBOARD_VIEW,
    },
    Role.AUDITOR: {
        Permission.FINDINGS_VIEW,
        Permission.AUDIT_VIEW,
        Permission.AUDIT_EXPORT,
        Permission.DASHBOARD_VIEW,
    },
    Role.VIEWER: {
        Permission.FINDINGS_VIEW,
        Permission.DASHBOARD_VIEW,
    },
}


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def has_permission(role: str, permission: Permission) -> bool:
    try:
        role_enum = Role(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, set())


def create_access_token(subject: str, org_id: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "org_id": org_id,
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, org_id: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "org_id": org_id,
        "role": role,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
