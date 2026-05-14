"""
WebSocket 连接管理器 — 评论实时推送
每个文档维护一组活跃的 WebSocket 连接，评论变更时广播通知。
连接需经过 token 鉴权。
"""
import asyncio
import json
from typing import Dict, Set, Tuple
from fastapi import WebSocket


class ConnectionManager:
    """管理按 document_id 分组的 WebSocket 连接"""

    def __init__(self):
        # doc_id -> set of (WebSocket, user_id)
        self._connections: Dict[int, Set[Tuple[WebSocket, int]]] = {}

    def connect(self, doc_id: int, ws: WebSocket, user_id: int = 0):
        if doc_id not in self._connections:
            self._connections[doc_id] = set()
        self._connections[doc_id].add((ws, user_id))

    def disconnect(self, doc_id: int, ws: WebSocket):
        conns = self._connections.get(doc_id)
        if conns:
            # 找到并移除包含该 ws 的条目
            to_remove = [item for item in conns if item[0] is ws]
            for item in to_remove:
                conns.discard(item)
            if not conns:
                del self._connections[doc_id]

    async def broadcast(self, doc_id: int, message: dict):
        """向指定文档的所有连接广播消息"""
        conns = self._connections.get(doc_id)
        if not conns:
            return
        payload = json.dumps(message, ensure_ascii=False)
        dead = []
        for ws, _ in conns:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append((ws, _))
        for item in dead:
            conns.discard(item)
        if not conns:
            del self._connections[doc_id]

    def online_count(self, doc_id: int) -> int:
        return len(self._connections.get(doc_id, set()))


# 全局单例
ws_manager = ConnectionManager()