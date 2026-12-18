"""Router quản lý phiếu sự cố và endpoint phân công POST /jobs/{job_id}/assign."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Query

from src.api.dependencies import (
    AssignJobServiceDep,
    CurrentUserDep,
    JobManagementServiceDep,
)
from src.api.schemas import (
    AssignJobRequest,
    AssignJobResponse,
    CreateJobRequest,
    JobOut,
    TechnicianOut,
)
from src.domain.repair_job import JobPriority, JobStatus, RepairJob

router = APIRouter(tags=["jobs"])


def _to_job_out(job: RepairJob) -> JobOut:
    return JobOut(
        job_id=str(job.job_id),
        room=job.room,
        title=job.title,
        description=job.description,
        priority=job.priority,
        status=job.status,
        assignee_email=job.assignee_email,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    current_user: CurrentUserDep,
    job_service: JobManagementServiceDep,
    status: Annotated[JobStatus | None, Query()] = None,
    priority: Annotated[JobPriority | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
) -> list[JobOut]:
    """Liệt kê phiếu theo quyền người dùng và bộ lọc tùy chọn."""
    jobs = job_service.list_jobs(
        actor=current_user,
        status=status,
        priority=priority,
        query=q,
    )
    return [_to_job_out(job) for job in jobs]


@router.post("/jobs", response_model=JobOut, status_code=201)
def create_job(
    payload: CreateJobRequest,
    current_user: CurrentUserDep,
    job_service: JobManagementServiceDep,
) -> JobOut:
    """Tạo phiếu sự cố mới (chỉ dành cho điều phối viên)."""
    job = job_service.create_job(
        actor=current_user,
        room=payload.room,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
    )
    return _to_job_out(job)


@router.post("/jobs/{job_id}/assign", response_model=AssignJobResponse)
def assign_job(
    job_id: UUID,
    payload: AssignJobRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUserDep,
    assign_service: AssignJobServiceDep,
) -> AssignJobResponse:
    """Phân công phiếu sự cố chưa giao cho kỹ thuật viên sẵn sàng (khớp spec_assign_job.md)."""
    updated_job = assign_service.assign(
        actor=current_user,
        job_id=job_id,
        assignee_email=payload.assignee_email,
        schedule_task=background_tasks.add_task,
    )
    return AssignJobResponse(
        job_id=str(updated_job.job_id),
        assignee_email=updated_job.assignee_email or "",
        status=updated_job.status.value,
    )


@router.get("/technicians", response_model=list[TechnicianOut])
def list_technicians(
    current_user: CurrentUserDep,
    job_service: JobManagementServiceDep,
) -> list[TechnicianOut]:
    """Trả về danh sách kỹ thuật viên kèm trạng thái AVAILABLE/BUSY cho điều phối viên."""
    technicians = job_service.list_technicians(actor=current_user)
    return [
        TechnicianOut(
            id=tech.id,
            email=tech.email,
            full_name=tech.full_name,
            availability=tech.availability,
            notification_channel=tech.notification_channel,
        )
        for tech in technicians
    ]
