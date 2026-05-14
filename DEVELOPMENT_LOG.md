# 江铃秦川知识分享系统 — 开发日志与技术文档

> **开发者**: 刘光宇  
> **接手时间**: 2026-05-08  
> **文档生成日期**: 2026-05-14  
> **项目代号**: demo4  
> **原项目**: 原文件/ 目录

---

## 一、项目概览

### 1.1 原项目功能（接手前）

原项目是一个基于 FastAPI + Vue3 的 PPT 协作平台，具备以下基础功能：

| 模块 | 说明 |
|------|------|
| 用户认证 | JWT 登录/注册，`admin` / `user` 两种角色 |
| 文档管理 | CRUD + Fabric.js 编辑器 + PPT 导出 |
| PPT 导入 | `ppt_importer` 解析 PPTX → Fabric.js JSON |
| 幻灯片转换 | `slide_converter` PPTX/PDF → 图片+文本 |
| 评论系统 | 文档级/页面级评论 |
| 部门管理 | 基础 Department 模型（存在但未完全启用） |
| 前端页面 | Login, Documents, Editor, Viewer, Users |

### 1.2 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.x + FastAPI + SQLAlchemy + MySQL |
| 前端 | Vue 3 + Vite + Element Plus + Fabric.js |
| 实时通信 | WebSocket（新增） |
| 文档引擎 | OnlyOffice Document Server（新增，Docker） |
| 缓存 | Redis |
| 认证 | JWT (Bearer Token) |

---

## 二、功能开发记录

### 模块 1: OnlyOffice 集成（2026-05-08）

**目标**: 替代旧版 ppt_importer（Fabric.js 模式），解决 131 页 PPT 导入后 126 页内容缺失问题。

#### 新增文件

| 文件 | 说明 |
|------|------|
| `docker-compose.yml` | OnlyOffice DS 容器编排（含 JWT 密钥） |
| `backend/app/services/onlyoffice_service.py` | 核心服务：编辑器配置、JWT 签名、回调处理、文件管理 |
| `backend/app/api/documents/onlyoffice_endpoint.py` | API 端点：V3 导入、配置获取、文件下载、保存回调 |
| `frontend/src/components/OnlyOfficeEditor.vue` | Vue 组件：动态加载 OnlyOffice JS API |

#### 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/config.py` | 新增 `ONLYOFFICE_*` 配置项（URL、JWT 密钥、文档路径） |
| `backend/app/api/documents/__init__.py` | 注册 OnlyOffice 子路由 |
| `backend/requirements.txt` | 新增 `PyJWT>=2.8.0` |
| `frontend/src/api/documents.js` | 新增 `importPptxV3()`、`getOnlyOfficeConfig()` |
| `frontend/src/views/Viewer.vue` | V3 格式检测 → OnlyOffice 全屏渲染 |
| `frontend/src/views/Editor.vue` | V3 格式检测 → OnlyOffice 编辑模式 |

#### 三种编辑模式

| 模式 | 权限 | 适用角色 |
|------|------|----------|
| `edit` | 完整编辑 + 保存回调 | 管理员 |
| `view` | 纯只读 | 访客 |
| `comment` | 查看 + 评论 | 普通用户 |

---

### 模块 2: PPT 导入质量修复（2026-05-08）

**问题**: QOS1.0 定稿 PPT 131 页中 126 页内容缺失，33% 文本丢失。

**根因**:
1. AUTO_SHAPE 中 rect/oval 类型的内部文字被忽略
2. 无 runs 段落的文字被跳过
3. `group_parser.py` 返回值类型不兼容

**修复文件**:

| 文件 | 修复内容 |
|------|----------|
| `backend/app/services/ppt_importer/_main.py` | AUTO_SHAPE 分支额外检查 text_frame |
| `backend/app/services/ppt_importer/text_parser.py` | 增加 else 分支处理无 runs 段落 |
| `backend/app/services/ppt_importer/group_parser.py` | `_dispatch_child` 改为返回列表 |

**结果**: 匹配率从 67% 提升到 100%（1130/1130 文本零缺失）

---

### 模块 3: 评论系统增强 + WebSocket 实时推送（2026-05-08 ~ 05-09）

#### 新增评论类型

| 类型 | API 端点 | 说明 |
|------|----------|------|
| 文档级 | `POST /comments/{doc_id}` | 对整个文档评论 |
| 页面级 | `POST /comments/{doc_id}/page-comment` | 对某页评论 |
| 划词评论 | `POST /comments/{doc_id}/selection` | 选中文本后评论 |
| 对象评论 | `POST /comments/{doc_id}/object` | 选中画布对象后评论 |

#### 新增文件

| 文件 | 说明 |
|------|------|
| `frontend/src/components/CommentPanel.vue` | 评论面板组件（含 WebSocket 实时推送） |
| `frontend/src/components/SlideViewer.vue` | V2 格式查看器（图片+文本叠加） |
| `frontend/src/api/comments.js` | 评论 API 封装 |
| `backend/app/core/ws_manager.py` | WebSocket 连接管理器（按文档分组） |

---

### 模块 4: 编辑锁机制（2026-05-09）

**目标**: 防止多人同时编辑同一文档。

#### 数据库变更

| 字段 | 类型 | 说明 |
|------|------|------|
| `documents.locked_by` | Integer FK | 锁持有者用户 ID |
| `documents.locked_at` | DateTime | 加锁时间 |
| `documents.lock_session_id` | String(100) | 会话 ID（区分同用户不同标签页） |

#### 新增 API

| 端点 | 说明 |
|------|------|
| `POST /documents/{id}/lock` | 获取编辑锁 |
| `DELETE /documents/{id}/lock` | 释放编辑锁 |

#### 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/models/document.py` | 新增 locked_by, locked_at, lock_session_id |
| `backend/app/api/documents/crud.py` | lock/unlock 端点 |
| `frontend/src/views/Editor.vue` | 进入自动获取锁、离开自动释放、手动解锁按钮 |
| `frontend/src/views/Documents.vue` | 显示"编辑中/空闲"状态标签 |
| `backend/migrate_add_edit_lock.py` | 迁移脚本 |
| `backend/migrate_add_lock_session.py` | 迁移脚本（添加 session_id） |

---

### 模块 5: 超级管理员体系（2026-05-09）

**目标**: 三级角色权限控制。

#### 角色层级

| 角色 | 值 | 权限 |
|------|------|------|
| `SUPER_ADMIN` | `super_admin` | 最高权限：强制清除密码、管理所有管理员 |
| `ADMIN` | `admin` | 文档管理、用户管理 |
| `USER` | `user` | 查看文档、评论 |

#### 模型变更

```python
# 原文件: UserRole 只有 ADMIN / USER
# 当前:
class UserRole(str, enum.Enum):
    SUPER_ADMIN = "super_admin"  # 新增
    ADMIN = "admin"
    USER = "user"
```

- `role` Enum 改用 `values_callable=lambda e: [x.value for x in e]` 确保存储字符串值

#### 新增文件

| 文件 | 说明 |
|------|------|
| `backend/inject_superadmin.py` | 超级管理员注入脚本 |
| `backend/fix_role_enum.py` | 枚举值修复脚本 |
| `backend/app/core/deps.py` | 新增 `get_current_super_admin_user` 依赖 |

---

### 模块 6: 文档加密系统（2026-05-09 ~ 05-11）

**目标**: 管理员可为文档设置独立的查看密码和编辑密码。

#### 数据库变更

| 字段 | 类型 | 说明 |
|------|------|------|
| `documents.view_password` | String(255) | 查看密码（bcrypt 哈希） |
| `documents.edit_password` | String(255) | 编辑密码（bcrypt 哈希） |
| `documents.password_set_by` | Integer FK | 密码设置者 ID |
| `documents.password_set_at` | DateTime | 密码设置时间 |

#### 新增 API

| 端点 | 说明 |
|------|------|
| `POST /documents/{id}/set-password` | 设置/修改/清除密码 |
| `POST /documents/{id}/verify-password` | 验证密码（type: view/edit） |

#### 密码逻辑

- 查看密码：普通用户查看时需验证，管理员免验证
- 编辑密码：非超级管理员编辑时需验证，超级管理员免验证
- 清除密码：仅超级管理员可直接清除，普通管理员需输入旧密码
- Session 级别验证：验证通过后在 session 中标记，无需重复输入

#### 新增文件

| 文件 | 说明 |
|------|------|
| `frontend/src/components/PasswordDialog.vue` | 密码管理对话框（双卡片独立设计） |
| `backend/migrate_add_password.py` | 迁移脚本 |
| `backend/migrate_password_v2.py` | 迁移脚本（添加 setter 信息字段） |

#### 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/models/document.py` | 新增密码相关字段 |
| `backend/app/schemas/document.py` | 新增 `has_view_password`、`has_edit_password` 计算字段 |
| `backend/app/api/documents/crud.py` | set-password、verify-password 端点 |
| `frontend/src/views/Documents.vue` | 加密图标 + 密码管理按钮 |
| `frontend/src/views/Viewer.vue` | 密码拦截页面 |
| `frontend/src/api/documents.js` | 新增 `setPassword`、`verifyPassword` API |

---

### 模块 7: 主页与文件管理（2026-05-09）

#### 新增文件

| 文件 | 说明 |
|------|------|
| `frontend/src/views/Home.vue` | 主页：Logo、快捷入口、近期文档列表 |
| `backend/app/models/linked_file.py` | 关联文件模型 |
| `backend/app/api/documents/import_endpoint.py` | 文件导入端点（PPTX/DOCX/XLSX） |
| `backend/migrate_add_file_type.py` | 文件类型字段迁移 |
| `frontend/src/views/LinkedFileViewer.vue` | 关联文件 OnlyOffice 查看器 |

#### 修改文件

| 文件 | 改动 |
|------|------|
| `frontend/src/router/index.js` | 主页路由 `/` → Home.vue |
| `frontend/src/views/Documents.vue` | 导入按钮、新建文档支持 Word/Excel/PPT |

---

### 模块 8: 管理员后台框架（2026-05-09 ~ 05-11）

**注**: 此模块原始文件名为 `AdminDashboard.vue`、`AdminDepartments.vue`、`AdminUsers.vue`、`AdminAuditLogs.vue`，现已重构到 `frontend/src/views/admin/` 目录下（`Dashboard.vue`、`Departments.vue`、`Users.vue`、`AuditLogs.vue`）。

---

### 模块 9: 角色体系修复 + 导航优化 + 部门权限 + 审计日志增强（2026-05-13）

#### Bug 1: 角色显示错误修复

- **问题**: 超级管理员在用户列表中角色显示为"用户"
- **根因**: `Users.vue` 角色判断只区分 admin 和非 admin
- **修复**: 增加 `super_admin` 分支显示"超级管理员"

#### Bug 2: 导航菜单优化

- **超级管理员**: 管理仪表盘、全局用户、部门管理、审计日志（不显示"用户管理"）
- **普通管理员（admin）**: 用户管理（/users），管理本部门用户

#### 功能 1: 部门管理员用户创建限制

- admin 创建/管理用户时，只能操作自己部门的用户
- 前端：部门选择器对 admin 不可编辑，固定为本部门
- 后端：API 校验管理员只能创建/修改自己部门的用户

#### 功能 2: 审计日志增强

- 记录文档操作：查看/创建/编辑/上锁/解锁
- 显示操作人、部门、操作类型、文档名称、操作时间等

#### 修改文件

| 文件 | 改动 |
|------|------|
| `frontend/src/views/Users.vue` | 角色判断增加 `super_admin` 分支 |
| `frontend/src/layouts/MainLayout.vue` | 超级管理员/普通管理员导航菜单差异化 |
| `frontend/src/views/admin/Users.vue` | admin 部门选择器锁定 |
| `backend/app/api/users.py` | admin 部门限制校验 |
| `backend/app/api/admin.py` | 全局用户管理权限增强 |
| `backend/app/api/documents/crud.py` | 文档操作审计日志记录 |
| `frontend/src/views/admin/AuditLogs.vue` | 审计日志页面增强 |

---

#### 新增文件

| 文件 | 说明 |
|------|------|
| `backend/app/api/admin.py` | 管理员 API（用户管理、部门管理、审计日志、仪表盘） |
| `backend/app/schemas/admin.py` | 管理员相关 Schema |
| `frontend/src/views/AdminDashboard.vue` | 管理员仪表盘 |
| `frontend/src/views/AdminDepartments.vue` | 部门管理页 |
| `frontend/src/views/AdminUsers.vue` | 用户管理页 |
| `frontend/src/views/AdminAuditLogs.vue` | 审计日志页 |
| `frontend/src/api/admin.js` | 管理员 API 封装 |

#### 修改文件

| 文件 | 改动 |
|------|------|
| `frontend/src/layouts/MainLayout.vue` | 根据角色动态显示管理菜单 |
| `frontend/src/router/index.js` | 新增管理员路由 + 角色守卫 |
| `frontend/src/stores/auth.js` | 新增 `isAdmin`、`isSuperAdmin` 计算属性 |

---

### 模块 10: 编辑器 Composable 重构 + 水印 + 维护工具（2026-05-14）

#### 编辑器 Composable 拆分

将 `Editor.vue` 拆分为 9 个独立 Composable 模块，大幅提升可维护性：

| Composable | 文件 | 功能 |
|------------|------|------|
| `usePages` | `usePages.js` | 页面管理（增删页、页面排序） |
| `useShapes` | `useShapes.js` | 形状工具（矩形、圆形、线条等） |
| `useTextTools` | `useTextTools.js` | 文本工具（文本框、字体设置） |
| `useTable` | `useTable.js` | 表格工具（插入/编辑表格） |
| `useImageUpload` | `useImageUpload.js` | 图片上传与管理 |
| `useBackground` | `useBackground.js` | 背景设置（纯色、渐变、图片） |
| `useLinks` | `useLinks.js` | 超链接管理 |
| `usePageLinks` | `usePageLinks.js` | 页面间链接/跳转 |
| `useShortcuts` | `useShortcuts.js` | 键盘快捷键 |

#### 水印组件（WatermarkOverlay.vue）

- 全局水印覆盖层，支持自定义文字
- 动态显示当前用户名 + 时间戳
- 可配置水印密度、颜色、透明度

#### 关联文件查看器（LinkedFileViewer.vue）

- 从文档跳转查看关联资源
- 集成 OnlyOffice 预览

#### 后端维护脚本（backend/scripts/）

| 脚本 | 说明 |
|------|------|
| `fix_admin.py` | 修复管理员角色数据 |
| `check_users.py` | 用户数据完整性检查 |
| `fix_theguangyun_dept.py` | 修复部门数据 |
| `recreate_theguangyun.py` | 重建部门结构 |
| `recreate_superadmin.py` | 重建超级管理员账户 |

#### 其他修复

- `OnlyOfficeEditor.vue` — 前端组件加载状态优化
- `onlyoffice_service.py` — 编辑器配置生成逻辑修复
- `onlyoffice_endpoint.py` — API 端点权限校验增强
- `Documents.vue` — 文档列表分页和筛选问题修复
- `crud.py` — 文档 CRUD 操作审计日志完善
- `Dashboard.vue` — 管理仪表盘统计数据展示优化

#### 审计日志 operation_target 字段 Bug 修复

- **问题**: `onlyoffice_endpoint.py` 中 `_log_document_operation` 函数的 `operation_target` 字段错误地设为文档标题（如 `"测试PPT文档标题"`），而非目标类型 `"document"`
- **影响**: 审计日志中操作目标类型不一致，导致日志查询和统计异常
- **修复**: `operation_target` 统一设为 `"document"`，文档标题移至 `details.target_title`
- **同步确认**: `crud.py` 中 `_log_document_action` 的 `operation_target` 值已确认为 `"document"`，保持一致

#### 新增测试文件

| 文件 | 说明 |
|------|------|
| `backend/test_audit_log_fix.py` | 审计日志修复单元测试：验证 `operation_target` 字段正确性 + 与 `crud.py` 一致性对比 |

#### 构建配置更新

| 文件 | 改动 |
|------|------|
| `frontend/vite.config.js` | 前端开发代理和构建配置优化 |
| `.gitignore` | 忽略规则更新 |

---

### 模块 9.5: QOS 质量审计工具（2026-05-08 ~ 05-11，与模块 1-8 并行开发）

#### 新增测试脚本（`test/qos_audit/` 目录，20+ 脚本）

| 脚本 | 说明 |
|------|------|
| `extract_pptx_groundtruth.py` | 从 PPTX 提取基准文本 |
| `run_conversion_test.py/v2/v3.py` | V1/V2/V3 转换质量测试 |
| `generate_report.py/v2.py` | 质量报告生成 |
| `content_loss_analysis.py` | 内容丢失分析 |
| `generate_visual_compare.py/v3.py` | 可视化对比生成 |
| `show_summary.py/show_comparison.py` | 结果展示 |
| `analyze_quality.py/analyze_web_data.py` | 质量分析 |
| `check_gt.py/check_gt_structure.py` | 基准数据校验 |
| `check_web_data.py/check_web_structure.py` | Web 数据校验 |
| `diagnose_ppt_importer.py` | 导入器诊断 |
| `verify_fix.py` | 修复验证 |

---

## 三、代码审计报告

### 3.1 已发现的问题

#### 🔴 严重问题（需立即修复）

**1. `PasswordDialog.vue` 和 `Documents.vue` 曾使用未配置的 `@` alias**

- **状态**: ✅ 已修复（改为相对路径 `../api`、`../components/PasswordDialog.vue`）
- **影响**: Vite 无法解析导致 500 错误，整个 Documents 页面无法加载

**2. 后端 `fix_role_enum.py` 和 `fix_doc_status_enum.py` 是一次性脚本**

- **风险**: 如果在新环境中直接运行 `init_db.py` 创建数据库，这些修复脚本的逻辑没有合并进去
- **建议**: 将枚举修复逻辑合并到 `init_db.py` 中

**3. 多个迁移脚本（migrate_*.py）是独立执行的**

- **风险**: 没有统一的迁移框架（如 Alembic），新环境部署时可能遗漏某个迁移
- **建议**: 引入 Alembic 管理数据库迁移，或编写一个统一的 `run_all_migrations.py`

#### 🟡 中等问题（建议修复）

**4. `onlyoffice_service.py` JWT 密钥硬编码在 `docker-compose.yml`**

- **位置**: `docker-compose.yml` 和 `backend/.env`
- **风险**: 密钥泄露
- **建议**: 使用环境变量注入，不硬编码在 compose 文件中

**5. `deps.py` 中 `get_current_super_admin_user` 的角色检查是硬编码字符串**

- **风险**: 如果角色枚举值改变，需要同步修改多处
- **建议**: 使用枚举比较 `user.role == UserRole.SUPER_ADMIN`

**6. WebSocket 连接没有鉴权**

- **位置**: `ws_manager.py`、`main.py`
- **风险**: 任何人都可以连接 WebSocket 端点接收评论推送
- **建议**: 在 WebSocket 连接时验证 token（query parameter 或 first message）

**7. ~~编辑锁没有超时自动释放~~**

- **状态**: ✅ 已修复（`crud.py` 新增 `LOCK_TIMEOUT_SECONDS = 1800`，30 分钟超时自动释放；新增 `POST /{doc_id}/release-lock` 端点支持 `navigator.sendBeacon` 在标签页关闭时释放锁）

**8. `documents.js` 中 API 错误处理使用全局 `ElMessage.error`**

- **位置**: `documents.js` 拦截器
- **风险**: 所有 API 错误都会弹出 Element Plus 提示，包括预期的业务错误
- **建议**: 区分业务错误和网络错误，业务错误由调用方自行处理

#### 🟢 轻微问题（可选优化）

**9. 前端没有使用 Pinia/Vuex 状态管理**

- **现状**: 除了 `auth.js` store，其他状态都在组件内管理
- **建议**: 文档列表、评论数据等可提取到 store 中，减少组件间数据传递

**10. 组件文件较大**

- `Editor.vue`、`Viewer.vue`、`Documents.vue` 行数较多
- **建议**: 继续拆分子组件（如搜索栏、工具栏、密码对话框已经拆分）

**11. API 响应格式不完全统一**

- 有的返回 `{data: {...}}`，有的直接返回对象
- **建议**: 统一 API 响应格式 `{code, message, data}`

### 3.2 安全审计

| 检查项 | 状态 | 说明 |
|--------|------|------|
| SQL 注入 | ✅ 安全 | 使用 SQLAlchemy ORM，参数化查询 |
| XSS | ✅ 安全 | Vue 模板自动转义，Vite 不使用 `v-html` |
| CSRF | ✅ 安全 | 使用 JWT Bearer Token，不依赖 Cookie |
| 密码存储 | ✅ 安全 | 使用 bcrypt 哈希 |
| JWT 密钥 | ⚠️ 注意 | 确认 `SECRET_KEY` 在生产环境中使用强密钥 |
| API 权限 | ⚠️ 注意 | 部分 API 端点缺少角色检查 |
| 文件上传 | ⚠️ 注意 | 需确认文件类型白名单和大小限制 |
| WebSocket | ⚠️ 注意 | WS 端点未鉴权 |

### 3.3 性能审计

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 数据库索引 | ✅ | username, id 有索引 |
| N+1 查询 | ⚠️ | 文档列表加载 creator_name 可能触发 N+1 |
| 大文件上传 | ⚠️ | PPTX 导入无分片上传 |
| WebSocket 连接 | ✅ | 按文档分组，断线重连 |
| 前端构建 | ✅ | Vite 开发服务器，生产构建 |

---

## 四、文件变更清单

### 4.1 新增文件（共 50+ 个）

```
demo4/
├── docker-compose.yml                          # OnlyOffice 容器编排
├── DEVELOPMENT_LOG.md                          # 本文档
├── CHANGELOG.md                                # 更新日志
├── backend/
│   ├── inject_superadmin.py                    # 超管注入脚本
│   ├── fix_role_enum.py                        # 角色枚举修复
│   ├── fix_doc_status_enum.py                  # 文档状态枚举修复
│   ├── migrate_add_password.py                 # 密码字段迁移
│   ├── migrate_password_v2.py                  # 密码迁移 V2
│   ├── migrate_add_edit_lock.py                # 编辑锁迁移
│   ├── migrate_add_lock_session.py             # 锁会话迁移
│   ├── migrate_add_file_type.py                # 文件类型迁移
│   ├── scripts/                                # 维护工具脚本
│   │   ├── fix_admin.py                        # 修复管理员角色数据
│   │   ├── check_users.py                      # 用户数据完整性检查
│   │   ├── fix_theguangyun_dept.py             # 修复部门数据
│   │   ├── recreate_theguangyun.py             # 重建部门结构
│   │   └── recreate_superadmin.py              # 重建超级管理员账户
│   └── app/
│       ├── api/
│       │   ├── admin.py                        # 管理员 API
│       │   └── documents/
│       │       ├── onlyoffice_endpoint.py      # OnlyOffice 端点
│       │       └── import_endpoint.py          # 文件导入端点
│       ├── core/
│       │   └── ws_manager.py                   # WebSocket 管理器
│       ├── models/
│       │   └── linked_file.py                  # 关联文件模型
│       ├── schemas/
│       │   └── admin.py                        # 管理员 Schema
│       └── services/
│           └── onlyoffice_service.py           # OnlyOffice 服务
├── frontend/
│   └── src/
│       ├── api/
│       │   └── admin.js                        # 管理员 API 封装
│       ├── components/
│       │   ├── OnlyOfficeEditor.vue            # OnlyOffice 编辑器组件
│       │   ├── SlideViewer.vue                 # V2 格式查看器
│       │   ├── CommentPanel.vue                # 评论面板
│       │   ├── PasswordDialog.vue              # 密码管理对话框
│       │   └── WatermarkOverlay.vue            # 水印覆盖层组件
│       ├── views/
│       │   ├── Home.vue                        # 主页
│       │   ├── LinkedFileViewer.vue            # 关联文件查看器
│       │   ├── admin/                          # 管理员页面（重构后）
│       │   │   ├── Dashboard.vue               # 管理员仪表盘
│       │   │   ├── Departments.vue             # 部门管理
│       │   │   ├── Users.vue                   # 用户管理
│       │   │   └── AuditLogs.vue               # 审计日志
│       │   └── editor/                         # 编辑器 Composables
│       │       ├── usePages.js                 # 页面管理
│       │       ├── useShapes.js                # 形状工具
│       │       ├── useTextTools.js             # 文本工具
│       │       ├── useTable.js                 # 表格工具
│       │       ├── useImageUpload.js           # 图片上传
│       │       ├── useBackground.js            # 背景设置
│       │       ├── useLinks.js                 # 超链接管理
│       │       ├── usePageLinks.js             # 页面间链接
│       │       └── useShortcuts.js             # 键盘快捷键
│       ├── views (legacy, kept for reference)/
│       │   ├── AdminDashboard.vue              # 管理员仪表盘（旧）
│       │   ├── AdminDepartments.vue            # 部门管理（旧）
│       │   ├── AdminUsers.vue                  # 用户管理（旧）
│       │   └── AdminAuditLogs.vue              # 审计日志（旧）
└── test/
    └── qos_audit/                              # QOS 质量审计工具（20+ 脚本）
```

### 4.2 修改文件（对比原文件）

| 文件 | 原文件 → 当前版本 | 主要改动 |
|------|------|----------|
| `backend/app/models/user.py` | 45行 → 46行 | +SUPER_ADMIN 角色, email 改 NOT NULL, Enum 加 values_callable |
| `backend/app/models/document.py` | 42行 → ~90行 | +密码字段 +编辑锁字段 +file_type +关联文件关系 |
| `backend/app/models/__init__.py` | - | +LinkedFile 模型注册 |
| `backend/app/core/deps.py` | - | +get_current_super_admin_user 依赖 |
| `backend/app/api/documents/crud.py` | - | +密码管理 +编辑锁 +导入导出 +file_type 支持 |
| `backend/app/api/documents/__init__.py` | - | +OnlyOffice 路由 +import 路由 |
| `backend/app/api/comments.py` | - | +WebSocket 广播 +划词/对象评论端点 |
| `backend/app/main.py` | - | +WebSocket 端点 +admin 路由 |
| `backend/app/config.py` | - | +ONLYOFFICE_* 配置项 |
| `backend/app/schemas/user.py` | - | +角色字段更新 |
| `backend/app/schemas/document.py` | - | +密码计算字段 +file_type +锁信息 |
| `backend/init_db.py` | - | +新模型初始化 |
| `backend/requirements.txt` | - | +PyJWT |
| `frontend/src/router/index.js` | - | +主页/管理页面路由 +角色守卫 |
| `frontend/src/layouts/MainLayout.vue` | - | +动态管理菜单 |
| `frontend/src/stores/auth.js` | - | +isAdmin/isSuperAdmin 计算属性 |
| `frontend/src/api/index.js` | - | +adminApi 导出 |
| `frontend/src/api/documents.js` | ~50行 → 88行 | +10 个新 API 方法 |
| `frontend/src/views/Viewer.vue` | - | +OnlyOffice 集成 +密码拦截 |
| `frontend/src/views/Editor.vue` | - | +OnlyOffice 集成 +编辑锁 |
| `frontend/src/views/Documents.vue` | - | +加密图标 +密码管理 +导入功能 +file_type |

---

## 五、数据库迁移执行顺序

```bash
# 1. 初始化数据库
python init_db.py

# 2. 修复枚举值（如果从旧数据库升级）
python fix_role_enum.py
python fix_doc_status_enum.py

# 3. 添加密码字段
python migrate_add_password.py
python migrate_password_v2.py

# 4. 添加编辑锁
python migrate_add_edit_lock.py
python migrate_add_lock_session.py

# 5. 添加文件类型
python migrate_add_file_type.py

# 6. 注入超级管理员
python inject_superadmin.py
```

---

## 六、开发时间线

| 日期 | 开发内容 |
|------|----------|
| 2026-05-08 | OnlyOffice 集成（V3 方案）、PPT 导入质量修复、评论系统增强 |
| 2026-05-09 | 编辑锁、超级管理员、主页、文档加密、管理员后台框架 |
| 2026-05-10~11 | 密码系统完善（独立验证、双卡片 UI）、代码修复 |
| 2026-05-13 | 角色体系修复、导航菜单优化、部门权限限制、审计日志增强 |
| 2026-05-14 | 编辑器 Composable 重构（9 模块拆分）、水印组件、维护脚本、多项 Bug 修复 |

---

## 七、待开发功能（下一阶段）

1. ~~**审计日志系统**~~ — ✅ 已完成（模块 9：文档操作审计、审计日志页面）
2. ~~**超级管理员仪表盘**~~ — ✅ 已完成（模块 8/10：Dashboard.vue 统计概览）
3. ~~**部门管理完善**~~ — ✅ 部分完成（部门 CRUD、部门权限限制已实现；多级部门待开发）
4. ~~**用户管理**~~ — ✅ 已完成（模块 9：admin/Users.vue 完整 CRUD、角色分配、部门限制）
5. **安全增强** — ⬜ 部分完成（~~编辑锁超时自动释放~~ ✅ 已完成；WebSocket 鉴权、API 限流待开发）
6. **数据库迁移框架** — ⬜ 待开发（引入 Alembic 统一管理，替代独立迁移脚本）
7. **性能优化** — ⬜ 待开发（文档列表 N+1 查询优化、大文件分片上传）
8. **API 响应格式统一** — ⬜ 待开发（统一 `{code, message, data}` 格式）

---

*文档由刘光宇开发，基于原项目持续迭代。*