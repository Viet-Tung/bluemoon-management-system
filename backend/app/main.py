import logging
from typing import Any, Dict
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.rbac_middleware import AppAPIException
from app.routers import (
    apartments_router,
    audit_logs_router,
    auth_router,
    billing_router,
    cashier_router,
    donations_router,
    fee_exemptions_router,
    fee_types_router,
    households_router,
    import_data_router,
    portal_router,
    reports_router,
    residents_router,
    roles_router,
    search_router,
    service_providers_router,
    system_router,
    temporary_stays_router,
    users_router,
    utilities_router,
    vehicles_router,
)
from app.schemas.common import Error, ErrorDetail

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Receipt-Print-Count"],
)


# =====================================================================
# GLOBAL EXCEPTION HANDLERS (Standardized Error Envelope)
# =====================================================================

@app.exception_handler(AppAPIException)
async def app_api_exception_handler(request: Request, exc: AppAPIException):
    """Handle custom application exceptions conforming to docs/openapi.yaml."""
    error_payload = Error(
        code=exc.code,
        message=exc.message,
        details=[ErrorDetail(**d) if isinstance(d, dict) else d for d in exc.details]
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload.model_dump(exclude_none=True)
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Transform Pydantic validation errors into compliant VALIDATION_ERROR response."""
    details = []
    for err in exc.errors():
        field_path = " -> ".join(str(loc) for loc in err.get("loc", []))
        details.append(
            ErrorDetail(
                field=field_path,
                message=err.get("msg", "Dữ liệu không hợp lệ")
            )
        )
    error_payload = Error(
        code="VALIDATION_ERROR",
        message="Dữ liệu đầu vào không hợp lệ.",
        details=details
    )
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_payload.model_dump(exclude_none=True)
    )


@app.exception_handler(DataError)
async def data_error_exception_handler(request: Request, exc: DataError):
    """Transform PostgreSQL DataError (e.g. bigint/smallint/numeric overflow) into 400."""
    error_payload = Error(
        code="VALIDATION_ERROR",
        message="Giá trị tham số hoặc dữ liệu vượt quá phạm vi cho phép.",
        details=[],
    )
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_payload.model_dump(exclude_none=True),
    )


@app.exception_handler(IntegrityError)
async def integrity_error_exception_handler(request: Request, exc: IntegrityError):
    """Transform unhandled PostgreSQL CHECK constraint violations (pgcode 23514) into 400."""
    orig = getattr(exc, "orig", None)
    pgcode = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    if pgcode == "23514":
        error_payload = Error(
            code="VALIDATION_ERROR",
            message="Dữ liệu không thỏa mãn ràng buộc hợp lệ của hệ thống.",
            details=[],
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=error_payload.model_dump(exclude_none=True),
        )
    logging.getLogger("bluemoon.api").exception("Unhandled IntegrityError at %s %s", request.method, request.url.path)
    error_payload = Error(
        code="INTERNAL_ERROR",
        message="Đã xảy ra lỗi hệ thống nội bộ.",
        details=[],
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_payload.model_dump(exclude_none=True),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle standard Starlette / FastAPI HTTPExceptions."""
    code = "HTTP_ERROR"
    if exc.status_code == status.HTTP_401_UNAUTHORIZED:
        code = "UNAUTHENTICATED"
    elif exc.status_code == status.HTTP_403_FORBIDDEN:
        code = "FORBIDDEN"
    elif exc.status_code == status.HTTP_404_NOT_FOUND:
        code = "NOT_FOUND"

    error_payload = Error(
        code=code,
        message=str(exc.detail) if exc.detail else "Lỗi HTTP.",
        details=[]
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload.model_dump(exclude_none=True)
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Catch unhandled errors and prevent leaking internal stacktraces."""
    logging.getLogger("bluemoon.api").exception("Unhandled exception at %s %s", request.method, request.url.path)
    error_payload = Error(
        code="INTERNAL_ERROR",
        message="Đã xảy ra lỗi hệ thống nội bộ.",
        details=[]
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_payload.model_dump(exclude_none=True)
    )


# =====================================================================
# API ROUTERS
# =====================================================================

app.include_router(auth_router, prefix=f"{settings.API_V1_STR}/auth")
app.include_router(roles_router, prefix=f"{settings.API_V1_STR}/roles")
app.include_router(users_router, prefix=f"{settings.API_V1_STR}/users")
app.include_router(audit_logs_router, prefix=f"{settings.API_V1_STR}/audit-logs")
app.include_router(apartments_router, prefix=f"{settings.API_V1_STR}/apartments")
app.include_router(households_router, prefix=f"{settings.API_V1_STR}/households")
app.include_router(residents_router, prefix=f"{settings.API_V1_STR}")
app.include_router(temporary_stays_router, prefix=f"{settings.API_V1_STR}")
app.include_router(portal_router, prefix=f"{settings.API_V1_STR}")
app.include_router(service_providers_router, prefix=f"{settings.API_V1_STR}")
app.include_router(utilities_router, prefix=f"{settings.API_V1_STR}")
app.include_router(import_data_router, prefix=f"{settings.API_V1_STR}")
app.include_router(fee_types_router, prefix=f"{settings.API_V1_STR}/fee-types")
app.include_router(fee_exemptions_router, prefix=f"{settings.API_V1_STR}/fee-exemptions")
app.include_router(vehicles_router, prefix=f"{settings.API_V1_STR}/vehicles")
app.include_router(billing_router, prefix=f"{settings.API_V1_STR}")
app.include_router(cashier_router, prefix=f"{settings.API_V1_STR}")
app.include_router(donations_router, prefix=f"{settings.API_V1_STR}")
app.include_router(search_router, prefix=f"{settings.API_V1_STR}")
app.include_router(reports_router, prefix=f"{settings.API_V1_STR}")
app.include_router(system_router, prefix=f"{settings.API_V1_STR}/system")


# =====================================================================
# SPRINT 1 FOUNDATION & HEALTH ROUTES
# =====================================================================

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str


@app.get(f"{settings.API_V1_STR}/health", tags=["System"], operation_id="healthCheck", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint for container orchestrators and baseline monitoring."""
    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        version="1.0.0",
    )
