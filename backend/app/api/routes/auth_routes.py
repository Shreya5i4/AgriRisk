from fastapi import APIRouter, Request, Response, status

from app.core.config import get_settings
from app.schemas.auth import AuthResponse, AuthUser, LoginRequest, RegisterRequest
from app.services.auth_store import SESSION_COOKIE, get_auth_store
from app.services.errors import AppServiceError


router = APIRouter(prefix="/auth")


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=get_settings().auth_session_days * 24 * 60 * 60,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, response: Response) -> AuthResponse:
    user, token = get_auth_store().register(payload.full_name, payload.email, payload.password)
    _set_session_cookie(response, request, token)
    return AuthResponse(user=AuthUser(**user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> AuthResponse:
    user, token = get_auth_store().login(payload.email, payload.password)
    _set_session_cookie(response, request, token)
    return AuthResponse(user=AuthUser(**user))


@router.get("/me", response_model=AuthResponse)
def current_user(request: Request) -> AuthResponse:
    user = get_auth_store().get_user_for_token(request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise AppServiceError("Sign in to continue.", code="authentication_required", status_code=401)
    return AuthResponse(user=AuthUser(**user))


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, str]:
    get_auth_store().delete_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
    )
    return {"status": "ok"}
