from fastapi import HTTPException, Request
from app.core.redis import get_redis
from typing import Tuple


class RateLimiter:
    """基于Redis的API限流器"""
    
    def __init__(self, redis_client):
        self.redis = redis_client
    
    async def is_rate_limited(
        self,
        key: str,
        limit: int,
        period: int
    ) -> Tuple[bool, int]:
        """
        检查是否超过频率限制
        返回: (是否被限流, 剩余次数)
        """
        redis_key = f"limit:{key}"
        
        # 获取当前计数
        current = await self.redis.get(redis_key)
        current = int(current) if current else 0
        
        if current >= limit:
            return True, 0
        
        # 增加计数
        pipe = self.redis.redis.pipeline()
        pipe.incr(redis_key)
        pipe.expire(redis_key, period)
        pipe.execute()
        
        return False, limit - (current + 1)
    
    async def check_rate_limit(
        self,
        user_id: int,
        endpoint: str,
        limit: int = 100,
        period: int = 60
    ) -> int:
        """检查API限流"""
        key = f"{user_id}:{endpoint}"
        
        is_limited, remaining = await self.is_rate_limited(key, limit, period)
        
        if is_limited:
            raise HTTPException(
                status_code=429,
                detail=f"请求过于频繁，请稍后再试。限制：{limit}次/{period}秒"
            )
        
        return remaining


# 依赖注入示例
async def check_auth_rate_limit(
    request: Request,
    redis = Depends(get_redis),
    current_user = None  # 从认证依赖获取
):
    """认证相关API限流"""
    from app.config import settings
    from app.core.deps import get_current_user
    
    if current_user is None:
        return None
    
    limiter = RateLimiter(redis)
    await limiter.check_rate_limit(
        user_id=current_user.id,
        endpoint=f"auth:{request.url.path}",
        limit=settings.RATE_LIMIT_AUTH,
        period=60
    )
    return current_user


async def check_api_rate_limit(
    request: Request,
    redis = Depends(get_redis),
    current_user = None  # 从认证依赖获取
):
    """普通API限流"""
    from app.config import settings
    from app.core.deps import get_current_user
    
    if current_user is None:
        return None
    
    limiter = RateLimiter(redis)
    await limiter.check_rate_limit(
        user_id=current_user.id,
        endpoint=f"api:{request.url.path}",
        limit=settings.RATE_LIMIT_API,
        period=60
    )
    return current_user