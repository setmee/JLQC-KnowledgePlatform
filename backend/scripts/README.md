# 数据库迁移与维护脚本

此目录包含项目历史迁移和维护脚本。

> ⚠️ 这些脚本为**一次性执行**工具，已在对应版本部署时运行完毕。
> 仅供参考，**不建议重复执行**（如确需执行请先备份数据库）。

| 脚本 | 用途 | 状态 |
|------|------|------|
| `migrate_add_password.py` | 添加文档编辑/查看密码字段 | ✅ 已执行 |
| `migrate_password_v2.py` | 密码字段迁移 v2 | ✅ 已执行 |
| `migrate_add_edit_lock.py` | 添加文档编辑锁 | ✅ 已执行 |
| `migrate_add_lock_session.py` | 添加锁会话ID | ✅ 已执行 |
| `fix_role_enum.py` | 修复用户角色枚举 | ✅ 已执行 |
| `fix_doc_status_enum.py` | 修复文档状态枚举 | ✅ 已执行 |
| `inject_superadmin.py` | 注入超级管理员账号 | ✅ 已执行 |

## 执行方式

```bash
cd backend
python scripts/<script_name>.py