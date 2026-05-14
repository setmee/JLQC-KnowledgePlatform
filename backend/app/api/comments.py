from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from app.models import get_db
from app.models.comment import Comment
from app.models.user import User
from app.models.document import Document
from app.core.deps import (
    get_current_user,
    get_current_admin_user,
    get_current_non_muted_user,
)
from app.schemas.comment import CommentCreate, SelectionCommentCreate, PageCommentCreate, ObjectCommentCreate
from app.schemas.common import ApiResponse
from app.core.redis import redis_manager
from app.config import REDO_KEY_SCHEMA
from app.core.ws_manager import ws_manager

router = APIRouter(prefix="/api", tags=["评论管理"])


def comment_to_dict(c: Comment, include_replies=True) -> dict:
    """将Comment ORM对象转为前端需要的字典"""
    result = {
        "id": c.id,
        "document_id": c.document_id,
        "user_id": c.user_id,
        "user_name": c.author.real_name if c.author else "未知",
        "parent_id": c.parent_id,
        "reply_to_name": c.reply_to_name,
        "content": c.content,
        "is_pinned": c.is_pinned,
        "is_deleted": c.is_deleted,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "replies": [],
        # V2 字段
        "page_index": c.page_index,
        "comment_type": c.comment_type or "document",
        "selection_data": c.selection_data,
        "highlights": c.highlights,
        # 对象评论
        "object_index": c.object_index,
        "object_snapshot": c.object_snapshot,
    }
    if include_replies:
        replies = []
        for reply in getattr(c, '_replies', []):
            replies.append(comment_to_dict(reply, include_replies=False))
        result["replies"] = replies
    return result


def check_doc_access(db: Session, doc_id: int, user: User) -> Document:
    """检查文档存在性和用户访问权限"""
    document = db.query(Document).filter(
        Document.id == doc_id,
        Document.department_id == user.department_id
    ).first()
    if not document:
        raise HTTPException(status_code=404, detail="文档不存在")
    return document


# ===== 管理员评论管理（固定路径必须在参数化路径之前）=====

@router.get("/comments/admin/manage", response_model=ApiResponse)
async def admin_list_comments(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """管理员获取评论列表"""
    query = db.query(Comment).filter(Comment.is_deleted.is_(False))

    dept_doc_ids = db.query(Document.id).filter(
        Document.department_id == current_user.department_id
    ).subquery()
    query = query.filter(Comment.document_id.in_(dept_doc_ids))

    total = query.count()
    comments = query.order_by(Comment.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return ApiResponse(data={
        "items": [comment_to_dict(c, include_replies=False) for c in comments],
        "total": total,
        "page": page,
        "page_size": page_size,
    })


@router.put("/comments/admin/mute/{user_id}", response_model=ApiResponse)
async def mute_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """禁言用户"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.is_muted = True
    db.commit()
    return ApiResponse(message="已禁言")


@router.put("/comments/admin/unmute/{user_id}", response_model=ApiResponse)
async def unmute_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """解除禁言"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.is_muted = False
    db.commit()
    return ApiResponse(message="已解除禁言")


# ===== 单条评论操作（固定路径在参数化路径之前）=====

@router.put("/comments/item/{comment_id}/pin", response_model=ApiResponse)
async def toggle_pin_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """置顶/取消置顶评论（仅管理员）"""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")
    comment.is_pinned = not comment.is_pinned
    db.commit()
    return ApiResponse(message="操作成功")


@router.put("/comments/item/{comment_id}", response_model=ApiResponse)
async def update_comment(
    comment_id: int,
    comment_data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新评论内容"""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")
    from app.models.user import UserRole
    admin_roles = {UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value}
    if comment.user_id != current_user.id and current_user.role not in admin_roles:
        raise HTTPException(status_code=403, detail="无权编辑此评论")
    comment.content = comment_data.content
    db.commit()
    db.refresh(comment)
    return ApiResponse(data=comment_to_dict(comment, include_replies=False), message="更新成功")


@router.delete("/comments/item/{comment_id}", response_model=ApiResponse)
async def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除评论"""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")
    from app.models.user import UserRole as _UR
    _admin_roles = {_UR.ADMIN.value, _UR.SUPER_ADMIN.value}
    if comment.user_id != current_user.id and current_user.role not in _admin_roles:
        raise HTTPException(status_code=403, detail="无权删除此评论")
    comment.is_deleted = True
    db.commit()
    return ApiResponse(message="评论删除成功")


# ===== 文档评论（参数化路径放最后）=====

@router.get("/comments/{doc_id}", response_model=ApiResponse)
async def get_comments(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取文档评论列表"""
    check_doc_access(db, doc_id, current_user)

    comments = db.query(Comment).options(
        joinedload(Comment.author)
    ).filter(
        Comment.document_id == doc_id,
        Comment.parent_id.is_(None),
        Comment.is_deleted.is_(False)
    ).order_by(Comment.is_pinned.desc(), Comment.created_at.desc()).all()

    result = []
    for comment in comments:
        replies = db.query(Comment).options(
            joinedload(Comment.author)
        ).filter(
            Comment.parent_id == comment.id,
            Comment.is_deleted.is_(False)
        ).order_by(Comment.created_at.asc()).all()
        comment._replies = replies
        result.append(comment_to_dict(comment))

    return ApiResponse(data=result, message="success")


@router.post("/comments/{doc_id}", response_model=ApiResponse)
async def create_comment(
    doc_id: int,
    comment_data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_non_muted_user),
):
    """创建评论"""
    check_doc_access(db, doc_id, current_user)

    parent_page_index = None
    parent_comment_type = "document"
    if comment_data.parent_id:
        parent = db.query(Comment).filter(
            Comment.id == comment_data.parent_id,
            Comment.document_id == doc_id
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="父评论不存在")
        # 继承父评论的页面信息
        parent_page_index = parent.page_index
        parent_comment_type = parent.comment_type or "document"

    comment = Comment(
        document_id=doc_id,
        user_id=current_user.id,
        parent_id=comment_data.parent_id,
        reply_to_name=comment_data.reply_to_name,
        content=comment_data.content,
        page_index=parent_page_index,
        comment_type=parent_comment_type,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    cache_key = REDO_KEY_SCHEMA['comments'].format(doc_id=doc_id)
    await redis_manager.delete(cache_key)

    # WebSocket 实时推送
    await ws_manager.broadcast(doc_id, {
        "type": "new_comment",
        "comment": comment_to_dict(comment, include_replies=False),
    })

    return ApiResponse(data=comment_to_dict(comment, include_replies=False), message="评论发表成功")


# ===== V2: 页面级/划词评论 =====

@router.get("/comments/{doc_id}/page/{page_index}", response_model=ApiResponse)
async def get_page_comments(
    doc_id: int,
    page_index: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取某页的评论列表（含划词评论）"""
    check_doc_access(db, doc_id, current_user)
    
    comments = db.query(Comment).options(
        joinedload(Comment.author)
    ).filter(
        Comment.document_id == doc_id,
        Comment.page_index == page_index,
        Comment.parent_id.is_(None),
        Comment.is_deleted.is_(False)
    ).order_by(Comment.is_pinned.desc(), Comment.created_at.desc()).all()
    
    result = []
    for comment in comments:
        replies = db.query(Comment).options(
            joinedload(Comment.author)
        ).filter(
            Comment.parent_id == comment.id,
            Comment.is_deleted.is_(False)
        ).order_by(Comment.created_at.asc()).all()
        comment._replies = replies
        result.append(comment_to_dict(comment))
    
    return ApiResponse(data=result, message="success")


@router.post("/comments/{doc_id}/selection", response_model=ApiResponse)
async def create_selection_comment(
    doc_id: int,
    comment_data: SelectionCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_non_muted_user),
):
    """创建划词评论（选中文本后评论）"""
    check_doc_access(db, doc_id, current_user)
    
    comment = Comment(
        document_id=doc_id,
        user_id=current_user.id,
        content=comment_data.content,
        page_index=comment_data.page_index,
        comment_type=comment_data.comment_type,
        selection_data=comment_data.selection_data,
        highlights=comment_data.highlights,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    
    cache_key = REDO_KEY_SCHEMA['comments'].format(doc_id=doc_id)
    await redis_manager.delete(cache_key)
    
    return ApiResponse(data=comment_to_dict(comment, include_replies=False), message="划词评论发表成功")


@router.post("/comments/{doc_id}/page-comment", response_model=ApiResponse)
async def create_page_comment(
    doc_id: int,
    comment_data: PageCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_non_muted_user),
):
    """创建页面级评论"""
    check_doc_access(db, doc_id, current_user)
    
    comment = Comment(
        document_id=doc_id,
        user_id=current_user.id,
        content=comment_data.content,
        page_index=comment_data.page_index,
        comment_type="page",
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    
    cache_key = REDO_KEY_SCHEMA['comments'].format(doc_id=doc_id)
    await redis_manager.delete(cache_key)
    
    return ApiResponse(data=comment_to_dict(comment, include_replies=False), message="页面评论发表成功")


@router.post("/comments/{doc_id}/object", response_model=ApiResponse)
async def create_object_comment(
    doc_id: int,
    comment_data: ObjectCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_non_muted_user),
):
    """创建对象评论（选中文本/图片对象后评论）"""
    check_doc_access(db, doc_id, current_user)
    
    comment = Comment(
        document_id=doc_id,
        user_id=current_user.id,
        content=comment_data.content,
        page_index=comment_data.page_index,
        comment_type="object",
        object_index=comment_data.object_index,
        object_snapshot=comment_data.object_snapshot,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    
    cache_key = REDO_KEY_SCHEMA['comments'].format(doc_id=doc_id)
    await redis_manager.delete(cache_key)
    
    return ApiResponse(data=comment_to_dict(comment, include_replies=False), message="对象评论发表成功")


@router.get("/comments/{doc_id}/highlights", response_model=ApiResponse)
async def get_all_highlights(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取文档所有高亮标记（用于页面渲染）"""
    check_doc_access(db, doc_id, current_user)
    
    comments = db.query(Comment).filter(
        Comment.document_id == doc_id,
        Comment.comment_type == "selection",
        Comment.is_deleted.is_(False),
        Comment.highlights.isnot(None)
    ).all()
    
    # 按页码分组
    result = {}
    for c in comments:
        if c.page_index is not None and c.highlights:
            if c.page_index not in result:
                result[c.page_index] = []
            result[c.page_index].append({
                "comment_id": c.id,
                "selected_text": c.selection_data.get("selected_text", "") if c.selection_data else "",
                "highlights": c.highlights,
                "user_name": c.author.real_name if c.author else "未知",
            })
    
    return ApiResponse(data=result, message="success")
