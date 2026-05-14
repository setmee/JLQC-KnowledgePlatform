from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.models import get_db
from app.models.user import User
from app.core.deps import get_current_user
from app.schemas.user import UserLogin, UserResponse, TokenResponse, RefreshTokenRequest
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login", response_model=ApiResponse[TokenResponse], status_code=status.HTTP_200_OK)
async def login(
    user_login: UserLogin,
    db: Session = Depends(get_db)
):
    """用户登录"""
    # 验证用户
    user = await AuthService.authenticate_user(db, user_login.username, user_login.password)
    
    # 创建token
    tokens = await AuthService.create_tokens(user)
    
    return ApiResponse(data=tokens, message="登录成功")


@router.post("/refresh", response_model=ApiResponse[TokenResponse], status_code=status.HTTP_200_OK)
async def refresh_token(
    refresh_request: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """刷新访问令牌"""
    tokens = await AuthService.refresh_token(db, refresh_request.refresh_token)
    
    return ApiResponse(data=tokens, message="令牌刷新成功")


@router.post("/logout", response_model=ApiResponse[None], status_code=status.HTTP_200_OK)
async def logout(
    current_user: User = Depends(get_current_user)
):
    """用户登出"""
    await AuthService.logout(current_user)
    
    return ApiResponse(message="登出成功")


@router.get("/me", response_model=ApiResponse[UserResponse], status_code=status.HTTP_200_OK)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """获取当前用户信息"""
    return ApiResponse(data=current_user, message="获取用户信息成功")