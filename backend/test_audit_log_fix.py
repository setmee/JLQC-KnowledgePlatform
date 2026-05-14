"""
测试审计日志修复：验证 _log_document_operation 中
operation_target="document" 而非 document.title
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from unittest.mock import MagicMock, patch
from app.models.operation_log import OperationLog


def test_log_document_operation_target():
    """测试 _log_document_operation 的 operation_target 是否正确"""
    from app.api.documents.onlyoffice_endpoint import _log_document_operation

    # Mock 对象
    mock_db = MagicMock()
    mock_user = MagicMock()
    mock_user.id = 1
    mock_user.department_id = 1
    
    mock_document = MagicMock()
    mock_document.id = 42
    mock_document.title = "测试PPT文档标题"

    # 调用函数
    _log_document_operation(
        db=mock_db,
        user=mock_user,
        operation_type="document_import",
        document=mock_document,
        department_code="TEST",
        details="导入slide文件「test.pptx」→「测试PPT文档标题」"
    )

    # 验证 db.add 被调用
    assert mock_db.add.called, "db.add() 应该被调用"
    
    # 获取添加的 log 对象
    log_obj = mock_db.add.call_args[0][0]
    
    print("=" * 60)
    print("测试结果：")
    print(f"  operation_type  = {log_obj.operation_type}")
    print(f"  operation_target = {log_obj.operation_target}")
    print(f"  target_id       = {log_obj.target_id}")
    print(f"  details         = {log_obj.details}")
    print("=" * 60)
    
    # 断言：operation_target 应该是 "document"，不是文档标题
    assert log_obj.operation_target == "document", \
        f"❌ 失败！operation_target 应为 'document'，实际为 '{log_obj.operation_target}'"
    
    # 断言：details 中应包含 target_title
    assert "target_title" in log_obj.details, \
        f"❌ 失败！details 中应包含 target_title 字段"
    
    assert log_obj.details["target_title"] == "测试PPT文档标题", \
        f"❌ 失败！target_title 应为文档标题，实际为 '{log_obj.details['target_title']}'"
    
    print("✅ 所有断言通过！")
    print(f"  ✅ operation_target = 'document'（正确：目标类型）")
    print(f"  ✅ details.target_title = '测试PPT文档标题'（正确：目标标题）")
    print()
    print("修复前后对比：")
    print(f"  修复前：operation_target = '测试PPT文档标题'（BUG：标题错放到目标类型）")
    print(f"  修复后：operation_target = 'document'（正确：与其他操作一致）")


def test_compare_with_crud():
    """对比 crud.py 中 _log_document_action 的行为"""
    import inspect
    from app.api.documents.crud import _log_document_action
    
    # 读取源码确认 crud.py 中也是 operation_target="document"
    source = inspect.getsource(_log_document_action)
    
    print()
    print("=" * 60)
    print("对比 crud.py 中的 _log_document_action：")
    
    # 检查是否包含 operation_target="document"
    if 'operation_target="document"' in source or "operation_target='document'" in source:
        print("  ✅ crud.py 中 operation_target='document' — 一致")
    else:
        print("  ⚠️  crud.py 中 operation_target 的值需要确认")
        # 打印相关行
        for line in source.split('\n'):
            if 'operation_target' in line:
                print(f"     {line.strip()}")


if __name__ == "__main__":
    test_log_document_operation_target()
    test_compare_with_crud()