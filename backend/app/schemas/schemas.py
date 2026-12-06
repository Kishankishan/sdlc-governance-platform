"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    org_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: str = "Organization Admin"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    org_id: str
    user_id: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    license_type: str = "proprietary"
    blackboard_retention_depth: int = Field(default=50, ge=5, le=1000)


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    remote_url: str = ""
    default_branch: str = "main"
    local_path: str = ""


class RequirementCreate(BaseModel):
    req_id: str = Field(min_length=3, max_length=50)
    title: str = Field(min_length=3, max_length=300)
    description: str = Field(min_length=5)
    acceptance_criteria: str = ""
    nfr_category: str = "Functional"
    linked_tests: List[str] = Field(default_factory=list)
    linked_commits: List[str] = Field(default_factory=list)


class CouncilRunRequest(BaseModel):
    council_id: str
    artifact_context: dict[str, Any] = Field(default_factory=dict)
    max_iterations: int = Field(default=2, ge=1, le=5)
    escalate_to_llm: bool = False
    request_central_commit: bool = True


class BlackboardChangeRequest(BaseModel):
    requesting_council: str
    reason: str = Field(min_length=3)
    state_patch: dict[str, Any]
    expected_version: Optional[int] = None


class BlackboardRollbackRequest(BaseModel):
    target_version: int = Field(ge=1)
    reason: str = Field(min_length=3)


class FindingCreate(BaseModel):
    source_tool: str = "manual"
    category: str = "Security"
    severity: str = Field(pattern="^(Critical|High|Medium|Low)$")
    title: str = Field(min_length=3, max_length=300)
    description: str
    file_path: str = ""
    line_number: int = 0
    req_id: Optional[str] = None
    remediation: str = ""


class FindingSuppressRequest(BaseModel):
    reason: str = Field(min_length=5)
    expires_at: datetime


class ScannerRunRequest(BaseModel):
    scanner_name: str
    target_path: str


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(Approved|Rejected)$")
    decision_note: str = ""


class PolicyEvaluateRequest(BaseModel):
    req_traceability_pct: float = 100.0
    critical_unresolved_findings: int = 0
    scanner_failed: bool = False
    cicd_passed: bool = True
    human_approved: bool = False
    project_license: str = "proprietary"
    detected_licenses: List[str] = Field(default_factory=list)
