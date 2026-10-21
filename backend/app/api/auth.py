from fastapi import APIRouter, Request, Response

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, MemberUser, OptionalUser, set_session_cookie
from app.core.errors import ConflictError
from app.core.security import AUTH_COOKIE_NAME
from app.schemas.auth import (
    AccessKeyLogin,
    AccessKeyOut,
    GuestSession,
    LoginRequest,
    RegisterRequest,
)
from app.schemas.user import UserOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> UserOut:
    user = auth_service.authenticate(
        db, email=body.email, password=body.password, client_key=_client_key(request)
    )
    set_session_cookie(response, user)
    return UserOut.model_validate(user)


@router.post("/register", status_code=201)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    current: OptionalUser,
) -> UserOut:
    user = auth_service.register(
        db,
        email=body.email,
        full_name=body.full_name,
        password=body.password,
        client_key=_client_key(request),
        guest=current if current is not None and current.is_guest else None,
    )
    set_session_cookie(response, user)
    return UserOut.model_validate(user)


@router.post("/guest", status_code=201)
def start_guest(
    request: Request, response: Response, db: DbSession, current: OptionalUser
) -> GuestSession:
    if current is not None:
        raise ConflictError("Zaten bir oturumunuz var")
    user, access_key = auth_service.create_guest(db, client_key=_client_key(request))
    set_session_cookie(response, user)
    return GuestSession(user=UserOut.model_validate(user), access_key=access_key)


@router.post("/access-key")
def login_with_access_key(
    body: AccessKeyLogin, request: Request, response: Response, db: DbSession
) -> UserOut:
    user = auth_service.authenticate_access_key(
        db, access_key=body.access_key, client_key=_client_key(request)
    )
    set_session_cookie(response, user)
    return UserOut.model_validate(user)


@router.post("/access-key/rotate")
def rotate_access_key(user: MemberUser, db: DbSession) -> AccessKeyOut:
    return AccessKeyOut(access_key=auth_service.rotate_access_key(db, user))


@router.post("/logout", status_code=204)
def logout(_user: CurrentUser, response: Response) -> None:
    response.delete_cookie(
        AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
    )


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
