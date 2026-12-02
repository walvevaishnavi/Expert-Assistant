from fastapi import APIRouter, Depends, Response, status

from app.core.config import settings
from app.core.security import create_access_token
from app.dependencies import get_current_user
from app.schemas.auth import UserRegister, UserLogin, UserOut
from app.services.auth_service import (
    register_user,
    authenticate_user,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


def set_auth_cookie(response: Response, user_id: str):
    token = create_access_token(user_id)

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED
)
async def register(payload: UserRegister, response: Response):
    user = await register_user(payload)
    set_auth_cookie(response, user["id"])
    return user


@router.post("/login", response_model=UserOut)
async def login(payload: UserLogin, response: Response):
    user = await authenticate_user(payload)
    set_auth_cookie(response, user["id"])
    return user


@router.get("/me", response_model=UserOut)
async def me(current_user: dict = Depends(get_current_user)):
    return current_user


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
    )

    return {"message": "Logged out successfully"}