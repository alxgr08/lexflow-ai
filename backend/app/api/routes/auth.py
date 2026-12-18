from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import ActivityResult, User, UserRole
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services.activity import Action, log_activity

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Precomputed hash so failed logins take similar time whether the email exists or not.
_DUMMY_HASH = hash_password("timing-equalizer-0")


def _token_for(user: User) -> TokenResponse:
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))


def _authenticate(db: DbSession, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid or not user.is_active:
        log_activity(
            db,
            user_id=user.id if user else None,
            action=Action.LOGIN,
            result=ActivityResult.FAILURE,
        )
        raise AppError(status.HTTP_401_UNAUTHORIZED, "invalid_credentials", "Correo o contraseña incorrectos")
    log_activity(db, user_id=user.id, action=Action.LOGIN)
    return user


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: DbSession) -> TokenResponse:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise AppError(status.HTTP_409_CONFLICT, "email_taken", "Ya existe una cuenta con ese correo")
    user = User(name=data.name, email=email, password_hash=hash_password(data.password), role=UserRole.USER)
    db.add(user)
    db.flush()
    log_activity(db, user_id=user.id, action=Action.REGISTER, resource_type="user", resource_id=user.id)
    return _token_for(user)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSession) -> TokenResponse:
    return _token_for(_authenticate(db, data.email, data.password))


@router.post("/token", response_model=TokenResponse, include_in_schema=True)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> TokenResponse:
    """OAuth2 password flow used by the Swagger UI "Authorize" button (username = email)."""
    return _token_for(_authenticate(db, form.username, form.password))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
