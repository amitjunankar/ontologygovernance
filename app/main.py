from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings, get_settings
from app.database import get_db, init_db
from app.models import AuditLog, ChangeStatus, OntologyChangeRequest
from app.schemas import AuditLogOut, ChangeRequestCreate, ChangeRequestOut, ReviewDecision
from app.services.github import GitHubIntegrationError, GitHubService
from app.services.validator import OntologyValidationError, validate_ontology_syntax


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Ontology Governance & GitHub Sync API",
    version="1.0.0",
    lifespan=lifespan,
)


async def _get_change_or_404(change_id: int, db: AsyncSession) -> OntologyChangeRequest:
    stmt = (
        select(OntologyChangeRequest)
        .options(selectinload(OntologyChangeRequest.audit_logs))
        .where(OntologyChangeRequest.id == change_id)
    )
    result = await db.execute(stmt)
    change = result.scalar_one_or_none()
    if not change:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Change request not found.")
    return change


@app.post("/changes", response_model=ChangeRequestOut, status_code=status.HTTP_201_CREATED)
async def submit_change(payload: ChangeRequestCreate, db: AsyncSession = Depends(get_db)):
    try:
        triple_count = validate_ontology_syntax(payload.content, payload.ontology_format)
    except OntologyValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    change = OntologyChangeRequest(
        file_path=payload.file_path,
        ontology_format=payload.ontology_format,
        content=payload.content,
        submitted_by=payload.submitted_by,
        description=payload.description,
    )
    db.add(change)
    await db.flush()

    db.add(
        AuditLog(
            change_request_id=change.id,
            action="SUBMITTED",
            actor=payload.submitted_by,
            comment=f"{payload.description} (validated {triple_count} triples)",
        )
    )
    await db.commit()
    return await _get_change_or_404(change.id, db)


@app.get("/changes", response_model=list[ChangeRequestOut])
async def list_changes(
    status_filter: ChangeStatus | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(OntologyChangeRequest).options(selectinload(OntologyChangeRequest.audit_logs))
    if status_filter:
        stmt = stmt.where(OntologyChangeRequest.status == status_filter)
    result = await db.execute(stmt.order_by(OntologyChangeRequest.created_at.desc()))
    return list(result.scalars().all())


@app.post("/changes/{change_id}/approve", response_model=ChangeRequestOut)
async def approve_change(
    change_id: int,
    decision: ReviewDecision,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    change = await _get_change_or_404(change_id, db)
    if change.status != ChangeStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Change request is already {change.status.value}.",
        )

    github = GitHubService(settings)
    try:
        commit_sha = await github.push_ontology_change(
            file_path=change.file_path,
            content=change.content,
            reviewer=decision.reviewer,
            comment=decision.comment,
            change_id=change.id,
            repo_override=decision.target_repo,
        )
    except GitHubIntegrationError as exc:
        change.status = ChangeStatus.FAILED_PUSH
        db.add(
            AuditLog(
                change_request_id=change.id,
                action="PUSH_FAILED",
                actor=decision.reviewer,
                comment=f"{decision.comment} | Error: {exc}",
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    change.status = ChangeStatus.APPROVED
    change.github_commit_sha = commit_sha
    db.add(
        AuditLog(
            change_request_id=change.id,
            action="APPROVED_AND_PUSHED",
            actor=decision.reviewer,
            comment=f"{decision.comment} | Commit: {commit_sha}",
        )
    )
    await db.commit()
    return await _get_change_or_404(change.id, db)


@app.post("/changes/{change_id}/reject", response_model=ChangeRequestOut)
async def reject_change(
    change_id: int,
    decision: ReviewDecision,
    db: AsyncSession = Depends(get_db),
):
    change = await _get_change_or_404(change_id, db)
    if change.status != ChangeStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Change request is already {change.status.value}.",
        )

    change.status = ChangeStatus.REJECTED
    db.add(
        AuditLog(
            change_request_id=change.id,
            action="REJECTED",
            actor=decision.reviewer,
            comment=decision.comment,
        )
    )
    await db.commit()
    return await _get_change_or_404(change.id, db)


@app.get("/audit-logs", response_model=list[AuditLogOut])
async def get_audit_logs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AuditLog).order_by(AuditLog.timestamp.desc()))
    return list(result.scalars().all())
