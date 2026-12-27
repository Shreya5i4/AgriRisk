import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.assessment_routes import router as assessment_router
from app.api.routes.auth_routes import router as auth_router
from app.api.routes.dashboard_routes import router as dashboard_router
from app.api.routes.prediction_routes import router as prediction_router
from app.api.routes.rag_routes import router as rag_router
from app.api.routes.recommendation_routes import router as recommendation_router
from app.api.routes.health import router as health_router
from app.api.routes.risk_context_routes import router as risk_context_router
from app.api.routes.weather_routes import router as weather_router
from app.api.routes.claim_routes import router as claim_router
from app.core.config import get_settings
from app.services.auth_store import SESSION_COOKIE, get_auth_store
from app.services.errors import AppServiceError

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def require_authentication(request: Request, call_next):
    path = request.url.path
    is_public = path in {"/health", "/api/health"} or path.startswith("/api/auth/")
    if request.method == "OPTIONS" or not path.startswith("/api/") or is_public:
        return await call_next(request)
    user = get_auth_store().get_user_for_token(request.cookies.get(SESSION_COOKIE))
    if user is None:
        return JSONResponse(
            status_code=401,
            content={"detail": "Sign in to continue.", "code": "authentication_required"},
        )
    request.state.user = user
    if path.startswith("/api/admin/") and user.get("role") != "admin":
        return JSONResponse(status_code=403, content={"detail": "Administrator access required.", "code": "admin_required"})
    return await call_next(request)


@app.exception_handler(AppServiceError)
async def service_error_handler(request: Request, exc: AppServiceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Keep internal exception details and credentials out of API responses.
    logger.exception("Unhandled API error for %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred.", "code": "internal_error"},
    )


app.include_router(health_router, tags=["health"])
app.include_router(health_router, prefix="/api", tags=["health"])
app.include_router(auth_router, prefix="/api", tags=["authentication"])
app.include_router(assessment_router, prefix="/api", tags=["assessment"])
app.include_router(risk_context_router, prefix="/api", tags=["agricultural context"])
app.include_router(prediction_router, prefix="/api", tags=["predictions"])
app.include_router(rag_router, prefix="/api", tags=["retrieval"])
app.include_router(recommendation_router, prefix="/api", tags=["recommendations"])
app.include_router(dashboard_router, prefix="/api", tags=["dashboard"])
app.include_router(weather_router, prefix="/api", tags=["weather"])
app.include_router(claim_router, prefix="/api", tags=["insurance claims"])
