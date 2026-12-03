import enum
from datetime import datetime, timezone
from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ChangeStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    FAILED_PUSH = "FAILED_PUSH"


class OntologyChangeRequest(Base):
    __tablename__ = "ontology_change_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)  # e.g., "ontologies/core.ttl"
    ontology_format: Mapped[str] = mapped_column(String(20), default="turtle")  # turtle, xml, json-ld
    content: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_by: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ChangeStatus] = mapped_column(Enum(ChangeStatus), default=ChangeStatus.PENDING, index=True)
    github_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="change_request", cascade="all, delete-orphan"
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    change_request_id: Mapped[int] = mapped_column(ForeignKey("ontology_change_requests.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)  # SUBMITTED, APPROVED, REJECTED, PUSHED
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    change_request: Mapped["OntologyChangeRequest"] = relationship(back_populates="audit_logs")
