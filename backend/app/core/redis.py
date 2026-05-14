import redis
from app.config import settings
import json
from typing import Optional, Any


class RedisManager:
    """Redis缓存管理器"""
    
    def __init__(self):
        self.redis = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        try:
            data = self.redis.get(key)
            return json.loads(data) if data else None
        except Exception:
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """设置缓存"""
        try:
            self.redis.setex(key, ttl or 3600, json.dumps(value, ensure_ascii=False))
        except Exception as e:
            print(f"Redis set error: {e}")
            pass
    
    async def delete(self, *keys: str):
        """删除缓存"""
        try:
            if keys:
                self.redis.delete(*keys)
        except Exception:
            pass
    
    async def delete_pattern(self, pattern: str):
        """按模式删除keys"""
        try:
            keys = self.redis.keys(pattern)
            if keys:
                self.redis.delete(*keys)
        except Exception:
            pass
    
    async def exists(self, key: str) -> bool:
        """检查key是否存在"""
        try:
            return bool(self.redis.exists(key))
        except Exception:
            return False
    
    async def incr(self, key: str) -> int:
        """增加计数"""
        try:
            return self.redis.incr(key)
        except Exception:
            return 0
    
    async def expire(self, key: str, seconds: int):
        """设置过期时间"""
        try:
            self.redis.expire(key, seconds)
        except Exception:
            pass


# 全局Redis实例
redis_manager = RedisManager()


def get_redis():
    """获取Redis实例（依赖注入）"""
    return redis_manager