from fastapi import APIRouter, Depends, HTTPException, status

from dependencies.auth import get_current_user
from schemas.auth_schemas import LoginRequest, TokenResponse, UserResponse
from services.auth_service import create_access_token, verify_credentials

router = APIRouter(tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest):
    if not verify_credentials(body.username, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(body.username)
    return TokenResponse(access_token=token, username=body.username)


@router.get("/me", response_model=UserResponse)
async def me(username: str = Depends(get_current_user)):
    return UserResponse(username=username)
