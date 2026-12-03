from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from app.models import ChangeStatus


class ChangeRequestCreate(BaseModel):
    file_path: str = Field(..., examples=["ontologies/domain.ttl"])
    ontology_format: Literal["turtle", "xml", "json-ld", "nt"] = "turtle"
    content: str = Field(..., min_length=1)
    submitted_by: str = Field(..., min_length=2)
    description: str = Field(..., min_length=5)


class ReviewDecision(BaseModel):
    reviewer: str = Field(..., min_length=2)
    comment: str = Field(..., min_length=3)
    target_repo: str | None = Field(
        default=None,
        description="Optional override for the configured GitHub repo (owner/repo).",
    )


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    actor: str
    comment: str | None
    timestamp: datetime


class ChangeRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_path: str
    ontology_format: str
    submitted_by: str
    description: str
    status: ChangeStatus
    github_commit_sha: str | None
    created_at: datetime
    audit_logs: list[AuditLogOut] = []
