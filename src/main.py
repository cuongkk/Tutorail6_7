"""Điểm khởi tạo ứng dụng FastAPI theo mô hình app factory, không dùng trạng thái toàn cục."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.api.auth_router import router as auth_router
from src.api.job_router import router as job_router
from src.api.notification_router import router as notification_router
from src.config import AppConfig
from src.db.database import create_db_engine, create_session_factory, init_db
from src.domain.repair_job import DomainError
from src.notification.dispatcher import InAppNotificationDispatcher
from src.repository.job_repository import SQLAlchemyJobRepository
from src.repository.notification_repository import SQLAlchemyNotificationRepository
from src.service.job_service import AssignJobService, JobManagementService

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(config: AppConfig | None = None) -> FastAPI:
    """Khởi tạo FastAPI và tiêm toàn bộ phụ thuộc vào app.state."""
    resolved_config = config or AppConfig.from_env()
    engine = create_db_engine(resolved_config.database_url)
    session_factory = create_session_factory(engine)

    job_repo = SQLAlchemyJobRepository(engine=engine, session_factory=session_factory)
    notification_repo = SQLAlchemyNotificationRepository(session_factory=session_factory)
    notification_dispatcher = InAppNotificationDispatcher(notification_repo=notification_repo)
    assign_job_service = AssignJobService(
        job_repo=job_repo,
        notification_dispatcher=notification_dispatcher,
    )
    job_management_service = JobManagementService(job_repo=job_repo)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Hệ thống Điều phối Sự cố Phòng học A101",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.config = resolved_config
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.job_repo = job_repo
    app.state.notification_repo = notification_repo
    app.state.notification_dispatcher = notification_dispatcher
    app.state.assign_job_service = assign_job_service
    app.state.job_management_service = job_management_service

    @app.exception_handler(DomainError)
    async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Chuyển lỗi kiểm tra dữ liệu mặc định (422) của FastAPI sang 400 theo hợp đồng API.
        errors = exc.errors()
        for err in errors:
            loc = err.get("loc", ())
            if "job_id" in loc:
                return JSONResponse(
                    status_code=400,
                    content={
                        "code": "INVALID_JOB_ID",
                        "message": "Mã phiếu (job_id) không đúng định dạng UUID.",
                    },
                )
        return JSONResponse(
            status_code=400,
            content={
                "code": "INVALID_REQUEST",
                "message": "Dữ liệu yêu cầu không hợp lệ.",
            },
        )

    app.include_router(auth_router)
    app.include_router(job_router)
    app.include_router(notification_router)

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(str(STATIC_DIR / "index.html"))

    return app
