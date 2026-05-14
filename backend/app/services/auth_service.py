from datetime import timedelta
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models.user import User
from app.core.security import verify_password, get_password_hash, create_access_token, create_refresh_token
from app.core.redis import redis_manager
from app.config import settings, REDO_KEY_SCHEMA, REDIS_TTL


class AuthService:
    """认证服务"""
    
    @staticmethod
    async def _check_login_lockout(username: str):
        """检查登录锁定状态"""
        lockout_key = f"login_lockout:{username}"
        attempts = await redis_manager.get(lockout_key)
        if attempts and isinstance(attempts, (int, float)) and int(attempts) >= settings.LOGIN_MAX_ATTEMPTS:
            ttl = redis_manager.redis.ttl(lockout_key)
            minutes_left = max(ttl // 60, 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"登录失败次数过多，账号已锁定，请{minutes_left}分钟后再试"
            )
    
    @staticmethod
    async def _record_login_failure(username: str):
        """记录登录失败"""
        lockout_key = f"login_lockout:{username}"
        count = await redis_manager.incr(lockout_key)
        if count == 1:
            await redis_manager.expire(lockout_key, settings.LOGIN_LOCKOUT_MINUTES * 60)
    
    @staticmethod
    async def _clear_login_lockout(username: str):
        """登录成功后清除锁定记录"""
        lockout_key = f"login_lockout:{username}"
        await redis_manager.delete(lockout_key)
    
    @staticmethod
    async def authenticate_user(db: Session, username: str, password: str) -> User:
        """验证用户登录（含锁定保护）"""
        # 检查是否被锁定
        await AuthService._check_login_lockout(username)
        
        user = db.query(User).filter(User.username == username).first()
        if not user:
            await AuthService._record_login_failure(username)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误"
            )
        
        if not verify_password(password, user.password_hash):
            await AuthService._record_login_failure(username)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误"
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="账号已被禁用"
            )
        
        # 登录成功，清除锁定
        await AuthService._clear_login_lockout(username)
        return user
    
    @staticmethod
    async def create_tokens(user: User) -> dict:
        """创建访问令牌和刷新令牌"""
        access_token = create_access_token(data={"sub": str(user.id)})
        refresh_token = create_refresh_token(data={"sub": str(user.id)})
        
        # 存储会话到Redis
        session_key = REDO_KEY_SCHEMA['session'].format(
            user_id=user.id,
            token_suffix=refresh_token[:20]
        )
        await redis_manager.set(
            session_key,
            {"user_id": user.id},
            ttl=REDIS_TTL['session']
        )
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
    
    @staticmethod
    async def refresh_token(db: Session, refresh_token: str) -> dict:
        """使用刷新令牌获取新的访问令牌"""
        from app.core.security import decode_token
        
        try:
            payload = decode_token(refresh_token)
            user_id = int(payload.get("sub"))
            
            if payload.get("type") != "refresh":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="无效的刷新令牌"
                )
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的刷新令牌"
            )
        
        # 验证会话是否存在
        session_key = REDO_KEY_SCHEMA['session'].format(
            user_id=user_id,
            token_suffix=refresh_token[:20]
        )
        session_exists = await redis_manager.exists(session_key)
        
        if not session_exists:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="刷新令牌已失效，请重新登录"
            )
        
        # 获取用户信息
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在或已被禁用"
            )
        
        # 创建新token
        return await AuthService.create_tokens(user)
    
    @staticmethod
    async def logout(user: User, refresh_token: Optional[str] = None):
        """用户登出"""
        if refresh_token:
            # 删除指定的会话
            session_key = REDO_KEY_SCHEMA['session'].format(
                user_id=user.id,
                token_suffix=refresh_token[:20]
            )
            await redis_manager.delete(session_key)
        else:
            # 删除该用户的所有会话
            pattern = REDO_KEY_SCHEMA['session'].format(
                user_id=user.id,
                token_suffix="*"
            )
            await redis_manager.delete_pattern(pattern)
    
    @staticmethod
    async def create_user(
        db: Session,
        username: str,
        password: str,
        real_name: str,
        email: Optional[str],
        department_id: int,
        role: str = "user",
        created_by: Optional[int] = None
    ) -> User:
        """创建用户"""
        # 检查用户名是否已存在
        existing_user = db.query(User).filter(User.username == username).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已存在"
            )
        
        # 创建用户
        user = User(
            username=username,
            password_hash=get_password_hash(password),
            real_name=real_name,
            email=email,
            role=role,
            department_id=department_id,
            created_by=created_by,
            is_active=True
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        return user