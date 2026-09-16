from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.auth.dependencies import get_auth_service, get_current_user, require_roles
from app.api.auth.schema import (
    AccessTokenResponse,
    RegisterRequest,
    RoleUpdateRequest,
    UserResponse,
)
from app.models.user import User
from app.services.auth import (
    AuthenticationError,
    AuthService,
    DuplicateEmailError,
    UserNotFoundError,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    data: RegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Create a viewer account; role elevation is an administrator-only action."""
    try:
        return await service.register(data.email, data.password)
    except (DuplicateEmailError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.post("/token", response_model=AccessTokenResponse)
async def issue_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AccessTokenResponse:
    """Issue a short-lived bearer token for the supplied email/password pair."""
    try:
        user = await service.authenticate(form_data.username, form_data.password)
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    token, expires_at = service.create_access_token(user)
    return AccessTokenResponse(access_token=token, expires_at=expires_at)


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user


@router.put("/users/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: int,
    data: RoleUpdateRequest,
    _: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Allow an administrator to assign viewer, analyst, or admin roles."""
    try:
        return await service.set_role(user_id, data.role)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
