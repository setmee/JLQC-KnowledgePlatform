# 更新日志 - PPT 协作平台

## 2026-05-14 编辑器重构 + 水印功能 + 后端维护工具 + 关联文件查看器

### 新增功能

1. **编辑器 Composable 重构**：
   - 将 `Editor.vue` 拆分为 9 个独立的 Composable 模块，大幅提升可维护性
   - `usePages.js` — 页面管理（增删页、页面排序）
   - `useShapes.js` — 形状工具（矩形、圆形、线条等）
   - `useTextTools.js` — 文本工具（文本框、字体设置）
   - `useTable.js` — 表格工具（插入/编辑表格）
   - `useImageUpload.js` — 图片上传与管理
   - `useBackground.js` — 背景设置（纯色、渐变、图片）
   - `useLinks.js` — 超链接管理
   - `usePageLinks.js` — 页面间链接/跳转
   - `useShortcuts.js` — 键盘快捷键

2. **水印功能（WatermarkOverlay.vue）**：
   - 新增全局水印组件，支持自定义文字水印
   - 支持动态显示当前用户名 + 时间戳
   - 可配置水印密度、颜色、透明度

3. **关联文件查看器（LinkedFileViewer.vue）**：
   - 新增关联文件查看页面，支持从文档中跳转查看关联资源
   - 集成 OnlyOffice 预览

4. **后端维护脚本**（`backend/scripts/` 目录）：
   - `fix_admin.py` — 修复管理员角色数据
   - `check_users.py` — 用户数据完整性检查
   - `fix_theguangyun_dept.py` — 修复部门数据
   - `recreate_theguangyun.py` — 重建部门结构
   - `recreate_superadmin.py` — 重建超级管理员账户

5. **管理仪表盘增强（Dashboard.vue）**：
   - 统计数据展示优化
   - 图表交互改进

### Bug 修复

6. **OnlyOffice 集成修复**：
   - `onlyoffice_service.py` — 编辑器配置生成逻辑修复
   - `onlyoffice_endpoint.py` — API 端点权限校验增强
   - `OnlyOfficeEditor.vue` — 前端组件加载状态优化

7. **文档管理修复**：
   - `Documents.vue` — 文档列表分页和筛选问题修复
   - `crud.py` — 文档 CRUD 操作审计日志完善

8. **审计日志 operation_target 字段修复**：
   - `onlyoffice_endpoint.py` — 修复 `_log_document_operation` 中 `operation_target` 错误地设为文档标题而非 `"document"` 的 bug
   - `crud.py` — 同步确认 `_log_document_action` 中 `operation_target` 值一致性
   - `test_audit_log_fix.py` — **新增**单元测试验证修复正确性

9. **编辑锁超时自动释放**：
   - `crud.py` — 新增 `LOCK_TIMEOUT_SECONDS = 1800`（30 分钟超时），`_is_lock_expired()` 检查锁是否过期
   - 锁定/续锁时自动检测过期锁并允许重新获取，防止浏览器崩溃后锁永不释放
   - 新增 `POST /{doc_id}/release-lock` 端点，支持 `navigator.sendBeacon` 在标签页关闭时释放锁

10. **带锁文档删除密码验证**：
    - 非超级管理员删除被锁定文档时，需验证编辑密码
    - 超级管理员可直接删除带锁文档

11. **文档内容存储优化（数据库→文件系统）**：
    - `crud.py` — 文档 content 不再存入数据库，改为文件系统独立存储
    - 文档列表查询使用 `defer(Document.content)` 避免大 JSON 传输和 sort buffer 溢出
    - 文档删除时自动清理：关联评论、关联文件、图片资源、PDF 资源、OnlyOffice 目录

12. **构建配置更新**：
    - `vite.config.js` — 前端开发代理和构建配置优化
    - `.gitignore` — 忽略规则更新

### 修改文件

| 文件 | 改动 |
|------|------|
| `frontend/src/views/editor/usePages.js` | **新增** — 页面管理 Composable |
| `frontend/src/views/editor/useShapes.js` | **新增** — 形状工具 Composable |
| `frontend/src/views/editor/useTextTools.js` | **新增** — 文本工具 Composable |
| `frontend/src/views/editor/useTable.js` | **新增** — 表格工具 Composable |
| `frontend/src/views/editor/useImageUpload.js` | **新增** — 图片上传 Composable |
| `frontend/src/views/editor/useBackground.js` | **新增** — 背景设置 Composable |
| `frontend/src/views/editor/useLinks.js` | **新增** — 超链接管理 Composable |
| `frontend/src/views/editor/usePageLinks.js` | **新增** — 页面间链接 Composable |
| `frontend/src/views/editor/useShortcuts.js` | **新增** — 快捷键 Composable |
| `frontend/src/components/WatermarkOverlay.vue` | **新增** — 水印组件 |
| `frontend/src/views/LinkedFileViewer.vue` | **新增** — 关联文件查看器 |
| `backend/scripts/fix_admin.py` | **新增** — 管理员修复脚本 |
| `backend/scripts/check_users.py` | **新增** — 用户检查脚本 |
| `backend/scripts/fix_theguangyun_dept.py` | **新增** — 部门修复脚本 |
| `backend/scripts/recreate_theguangyun.py` | **新增** — 部门重建脚本 |
| `backend/scripts/recreate_superadmin.py` | **新增** — 超管重建脚本 |
| `frontend/src/components/OnlyOfficeEditor.vue` | OnlyOffice 编辑器组件优化 |
| `frontend/src/views/Documents.vue` | 文档列表修复 |
| `frontend/src/views/admin/Dashboard.vue` | 管理仪表盘增强 |
| `backend/app/services/onlyoffice_service.py` | 编辑器配置逻辑修复 |
| `backend/app/api/documents/onlyoffice_endpoint.py` | API 端点校验增强 |
| `backend/app/api/documents/crud.py` | 审计日志完善 |

---

## 2026-05-13 角色体系修复 + 导航优化 + 部门权限 + 审计日志增强

### Bug 修复

1. **角色显示错误修复**：
   - 超级管理员在用户列表中角色显示为"用户"的问题已修复
   - `Users.vue` 角色判断增加 `super_admin` 分支，正确显示"超级管理员"

2. **导航菜单优化**：
   - 超级管理员导航菜单：管理仪表盘、全局用户、部门管理、审计日志
   - 普通管理员（admin）导航菜单：用户管理（/users），仅管理本部门用户
   - 移除超级管理员冗余的"用户管理"入口

### 新增功能

3. **部门管理员用户创建限制**：
   - admin（部门管理员）只能创建/修改自己部门的用户
   - 前端：部门选择器对 admin 不可编辑，固定为本部门
   - 后端：API 校验管理员只能操作本部门用户

4. **审计日志增强**：
   - 记录文档操作：查看/创建/编辑/上锁/解锁
   - 显示操作人、部门、操作类型、文档名称、操作时间等完整信息
   - 后端 `documents/crud.py` 增加审计日志记录逻辑

### 修改文件

| 文件 | 改动 |
|------|------|
 | `frontend/src/views/Users.vue` | 角色判断增加 `super_admin` 分支；部门选择器对 admin 锁定本部门 |
| `frontend/src/layouts/MainLayout.vue` | 超级管理员/普通管理员导航菜单差异化显示 |
| `frontend/src/views/admin/Users.vue` | admin 用户部门选择器锁定为本部门 |
| `backend/app/api/users.py` | admin 创建/修改用户时限制只能操作本部门 |
| `backend/app/api/admin.py` | 全局用户管理 API 权限校验增强 |
| `backend/app/api/documents/crud.py` | 文档操作审计日志记录（查看/创建/编辑/上锁/解锁） |
| `frontend/src/views/admin/AuditLogs.vue` | 审计日志页面增强，显示部门和完整操作信息 |

---

## 2026-05-09 编辑锁 + 超级管理员 + 评论实时推送

### 新增功能

1. **编辑锁（Edit Lock）**：
   - 管理员进入编辑页面时自动获取编辑锁，防止多人同时编辑
   - 离开编辑页面时自动释放锁
   - 其他用户尝试编辑已锁定文档时显示提示（含锁持有者姓名）
   - 文档列表页显示"编辑中/空闲"状态标签
   - 手动解锁按钮（编辑页面顶部工具栏）

2. **超级管理员角色（SUPER_ADMIN）**：
   - 新增 `SUPER_ADMIN` 角色，高于普通 `ADMIN`
   - 只有超级管理员才能强制清除文档密码（普通管理员需输入旧密码）
   - 注入脚本：`python backend/inject_superadmin.py`

3. **评论 WebSocket 实时推送**：
   - 后端 `ws_manager.py`：按文档分组的 WebSocket 连接管理器
   - 端点：`ws://host/ws/comments/{doc_id}`
   - 创建评论时自动广播到所有订阅该文档的客户端
   - 前端 `CommentPanel.vue` 自动连接、心跳保活、断线重连

### 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/models/user.py` | 新增 `SUPER_ADMIN` 角色枚举 |
| `backend/app/models/document.py` | 新增 `locked_by`、`locked_at` 字段 |
| `backend/app/core/deps.py` | 新增 `get_current_super_admin_user` 依赖 |
| `backend/app/core/ws_manager.py` | **新增** WebSocket 连接管理器 |
| `backend/app/api/documents/crud.py` | 新增 lock/unlock 端点；密码清除限制 super_admin |
| `backend/app/api/comments.py` | 创建评论时 WebSocket 广播 |
| `backend/app/main.py` | 新增 WebSocket 端点 |
| `backend/migrate_add_edit_lock.py` | **新增** 数据库迁移（枚举值改大写 + 编辑锁字段） |
| `backend/inject_superadmin.py` | **新增** 超级管理员注入脚本 |
| `frontend/src/views/Editor.vue` | 编辑锁获取/释放逻辑 + 解锁按钮 |
| `frontend/src/views/Documents.vue` | 新增"状态"列显示锁状态 |
| `frontend/src/components/CommentPanel.vue` | WebSocket 实时推送集成 |

### 部署步骤
```bash
cd backend
python migrate_add_edit_lock.py   # 数据库迁移
python inject_superadmin.py       # 注入超级管理员
```

---

## 2026-05-09 主页 + 创建人显示 + 文档加密功能

### 新增功能

1. **主页（Home.vue）**：全新首页，展示 JLQC Logo、快捷入口、近期文档列表
2. **创建人字段修复**：文档列表/查看/编辑页面正确显示创建人姓名（之前显示"未知"）
3. **文档加密功能**：
   - 管理员可为文档设置「查看密码」和「编辑密码」
   - 普通用户查看加密文档时需输入密码（session 级别验证）
   - 管理员不受密码限制
   - 文档列表显示加密图标（🔒）

### 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/models/document.py` | 新增 `view_password`、`edit_password` 字段 |
| `backend/app/schemas/document.py` | 新增密码相关 Schema（计算字段 `has_view_password` / `has_edit_password`） |
| `backend/app/api/documents/crud.py` | 列表返回 `creator_name`；新增 `set-password`、`verify-password` 端点 |
| `backend/migrate_add_password.py` | 数据库迁移脚本（添加密码列） |
| `frontend/src/views/Home.vue` | 新增主页 |
| `frontend/src/views/Documents.vue` | 创建人显示修复 + 加密图标 + 密码设置对话框 |
| `frontend/src/views/Viewer.vue` | 密码拦截页面 |
| `frontend/src/api/documents.js` | 新增 `setPassword`、`verifyPassword` API |
| `frontend/src/router/index.js` | 主页路由（`/` → Home.vue） |
| `frontend/public/JLQC.png` | Logo 图片 |

---

## 2026-05-08 OnlyOffice 集成 — 三种编辑模式（edit / view / comment）

**核心改动：** OnlyOffice 编辑器支持 edit（编辑）、view（纯查看）、comment（查看+评论）三种模式，实现管理员可编辑 PPT、普通用户可查看并添加评论的协作工作流。

### 模式说明
| 模式 | 说明 | 适用角色 |
|------|------|----------|
| `edit` | 完整编辑权限（含保存回调） | 管理员 |
| `view` | 纯查看，不可编辑/评论 | 只读用户 |
| `comment` | 查看模式 + 允许划词/选对象评论 | 普通用户 |

### 修改文件
| 文件 | 改动 |
|------|------|
| `backend/app/services/onlyoffice_service.py` | `generate_editor_config()` 支持 mode 参数，comment 模式启用评论权限 |
| `backend/app/api/documents/onlyoffice_endpoint.py` | `GET /{id}/onlyoffice-config` 增加 `mode` 查询参数，权限校验 |
| `frontend/src/api/documents.js` | `getOnlyOfficeConfig(docId, mode)` 支持传入模式 |
| `frontend/src/components/OnlyOfficeEditor.vue` | 支持 edit/view/comment 三种模式，显示模式标签 |
| `frontend/src/views/Editor.vue` | V3 文档自动检测 → OnlyOffice edit 模式；V1/V2 保持 fabric.js |
| `frontend/src/views/Viewer.vue` | V3 文档：管理员→edit 模式，普通用户→comment 模式 |

---

## 2026-05-08 OnlyOffice 集成 — PPT 导入 V3 方案

**核心改动：** 引入 OnlyOffice Document Server 作为 PPTX 原生渲染引擎，替代旧版 ppt_importer（Fabric.js 模式），解决 131 页 QOS1.0 定稿 PPT 导入后 126 页内容缺失、33% 文本丢失等问题。

### 新增文件
| 文件 | 说明 |
|------|------|
| `docker-compose.yml` | OnlyOffice Document Server 容器编排（含 JWT 密钥） |
| `backend/app/services/onlyoffice_service.py` | 核心服务（编辑器配置、JWT 签名、回调处理、文件管理） |
| `backend/app/api/documents/onlyoffice_endpoint.py` | API 端点（V3 导入、配置获取、文件下载、保存回调） |
| `frontend/src/components/OnlyOfficeEditor.vue` | Vue 组件（动态加载 OnlyOffice JS API） |

### 修改文件
| 文件 | 改动 |
|------|------|
| `backend/app/config.py` | 新增 `ONLYOFFICE_*` 配置项 |
| `backend/app/api/documents/__init__.py` | 注册 OnlyOffice 路由 |
| `backend/requirements.txt` | 新增 `PyJWT>=2.8.0` |
| `frontend/src/api/documents.js` | 新增 `importPptxV3()`、`getOnlyOfficeConfig()` |
| `frontend/src/views/Viewer.vue` | V3 格式检测 + OnlyOffice 全屏渲染 |
| `frontend/src/views/Editor.vue` | V3 格式检测 + OnlyOffice 编辑模式 |

### 使用步骤
1. `docker compose up -d` 启动 OnlyOffice Document Server
2. 通过 `/api/documents/import-pptx-v3` 导入 PPTX
3. Viewer.vue 自动检测 V3 格式，加载 OnlyOffice 原生编辑器
4. 100% 保留排版、文字、图形、流程图

---

## 2026-05-08 PPT导入质量修复 (ppt_importer)

### 问题
QOS1.0定稿PPT通过旧版 ppt_importer 导入后，126/131页有内容缺失：
- 33%文本丢失（1130个文本框只提取了704个）
- 52个group对象内部文字完全丢失
- 流程图坐标错位

### 根因分析
1. **AUTO_SHAPE文字丢失**: `_main.py` 和 `group_parser.py` 中，rect/oval类型的AUTO_SHAPE被当作纯形状处理，其内部文字被完全忽略
2. **无runs段落丢失**: `text_parser.py` 只遍历 `para.runs`，当段落文字直接设置在 `<a:p>` 元素中（无run子元素）时文本被跳过
3. **group_parser返回值类型不兼容**: `_dispatch_child` 返回单个dict，但修复后需要返回列表（形状+文本框），`_flatten_group` 未正确处理

### 修复内容
| 文件 | 修复 |
|------|------|
| `_main.py` | AUTO_SHAPE分支中，rect/oval返回后额外检查text_frame并添加textbox |
| `text_parser.py` | 增加 `else` 分支处理无runs但有 `para.text` 的段落 |
| `group_parser.py` | `_dispatch_child` 改为返回列表，支持形状+文本框多对象；`_flatten_group` 相应适配 |

### 验证结果
- **修复前**: 67% 匹配率（704/1046 顶层文本），group内部文字全部丢失
- **修复后**: 100% 匹配率（1130/1130 含group内部全部文本），零缺失
- 总对象数从约1200提升到2015（增加了rect内的文字对象和group内的文字对象）

---

## 版本概述

本次更新为 PPT 协作平台新增了完整的**评论系统**，支持多种评论模式（文档级、页面级、划词、对象评论），并优化了文档查看器的交互体验。

---

## 一、新增功能

### 1. 评论系统（核心功能）

#### 1.1 四种评论类型

| 类型 | 说明 | 适用场景 |
|------|------|----------|
| **文档级评论** (`document`) | 对整个文档发表评论 | 总体意见、建议 |
| **页面级评论** (`page`) | 对某一页发表评论 | 针对特定幻灯片的反馈 |
| **划词评论** (`selection`) | 选中一段文本后评论 | 对具体文字内容的修改建议 |
| **对象评论** (`object`) | 选中画布上的对象（文本框/图片）后评论 | 针对特定元素的评论 |

#### 1.2 评论交互功能

- **回复评论**：支持多级回复，回复时自动继承父评论的页面信息
- **置顶评论**：管理员可将重要评论置顶
- **删除评论**：评论者本人或管理员可删除评论
- **禁言用户**：管理员可禁言/解禁用户
- **实时刷新**：发表评论后自动刷新列表

#### 1.3 V2 格式划词功能

在 V2 格式（图片+文本叠加层）中：
- 用户可直接在文本上**拖选文字**
- 选中后弹出**工具栏**，提供「评论」「插入链接」「导入文档」按钮
- 支持**右键菜单**进行相同操作
- 已评论的文本区域显示**黄色高亮标记**
- 点击高亮区域可查看相关评论
- 侧边栏展示当前页所有评论，支持快捷发送

### 2. 文档查看器增强（V1 Fabric.js 模式）

#### 2.1 文本对象交互

- **点击即编辑**：点击文本对象立即进入编辑模式，光标自动定位到点击位置
- **拖选文本**：在编辑模式下可拖选文字，fabric.js 原生高亮显示选区
- **选区气泡**：选中文字后自动弹出浮动气泡，显示选中文本摘要和「评论」按钮
- **防误修改**：键盘输入被拦截（只允许导航键、Ctrl+A/C），确保原文不被修改

#### 2.2 图片对象交互

- **单击选中**：点击图片显示浮动气泡，含缩略图预览和「评论」按钮
- **双击预览**：双击图片打开全屏预览对话框，支持缩放和旋转

#### 2.3 缩放控制

- **放大/缩小**：以 25% 为步长调整，范围 25%~200%
- **适应窗口**：自动计算最佳缩放比例
- **手动/自动切换**：手动缩放后切换为手动模式，点击「适应」切回自动

#### 2.4 翻页导航

- **上一页/下一页**按钮
- **页码跳转**：输入页码直接跳转
- **页码显示**：顶部显示当前页/总页数

#### 2.5 其他功能

- **PPT 导出**：管理员可导出文档为 PPTX 格式
- **评论面板切换**：通过顶部按钮控制右侧评论面板的显示/隐藏
- **浮动气泡**：使用 `<Teleport>` 渲染到 body，避免被父容器裁切

### 3. V2 格式查看器（SlideViewer 组件）

全新的 `SlideViewer` 组件，用于渲染图片+文本叠加的 V2 格式文档：

- **图片底层渲染**：幻灯片背景图
- **文本叠加层**：透明文字块，允许用户选择文本
- **高亮渲染层**：从服务端加载划词评论的高亮区域
- **选区工具栏**：拖选文字后弹出浮动工具栏
- **右键菜单**：支持评论、插入链接、导入文档
- **页面评论侧边栏**：展示当前页评论列表

---

## 二、后端改动

### 新增文件

| 文件路径 | 说明 |
|----------|------|
| `backend/app/models/comment.py` | Comment 数据模型 |
| `backend/app/schemas/comment.py` | Pydantic 请求/响应 Schema |
| `backend/app/api/comments.py` | 评论 API 路由 |
### Comment 模型字段

```python
# 基础字段
id, document_id, user_id, parent_id, content
reply_to_name, is_deleted, is_pinned
created_at, updated_at

# V2 评论扩展
page_index        # 页码索引（None=文档级）
comment_type      # document / page / selection / object
selection_data    # JSON: {selected_text, rect:{x,y,w,h}}
highlights        # JSON: [{x,y,w,h,color}]

# 对象评论（V1）
object_index      # 对象在页面中的索引
object_snapshot   # JSON: {type, text/src, width, height}
```

### 新增 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/comments/{doc_id}` | 获取文档评论列表 |
| `POST` | `/api/comments/{doc_id}` | 创建评论（含回复） |
| `GET` | `/api/comments/{doc_id}/page/{page_index}` | 获取某页评论列表 |
| `POST` | `/api/comments/{doc_id}/selection` | 创建划词评论 |
| `POST` | `/api/comments/{doc_id}/page-comment` | 创建页面级评论 |
| `POST` | `/api/comments/{doc_id}/object` | 创建对象评论 |
| `GET` | `/api/comments/{doc_id}/highlights` | 获取文档所有高亮标记 |
| `PUT` | `/api/comments/item/{id}/pin` | 置顶/取消置顶 |
| `PUT` | `/api/comments/item/{id}` | 更新评论 |
| `DELETE` | `/api/comments/item/{id}` | 删除评论 |
| `GET` | `/api/comments/admin/manage` | 管理员评论列表 |
| `PUT` | `/api/comments/admin/mute/{user_id}` | 禁言用户 |
| `PUT` | `/api/comments/admin/unmute/{user_id}` | 解除禁言 |

---

## 三、前端改动

### 新增文件

| 文件路径 | 说明 |
|----------|------|
| `frontend/src/components/CommentPanel.vue` | 评论面板组件 |
| `frontend/src/components/SlideViewer.vue` | V2 格式查看器组件 |
| `frontend/src/api/comments.js` | 评论 API 封装 |

### 修改文件

| 文件路径 | 说明 |
|----------|------|
| `frontend/src/views/Viewer.vue` | 文档查看器（重写交互逻辑） |

### Viewer.vue 关键改动

1. **文本划词**：利用 fabric.js 编辑模式 + 程序化 `enterEditing()`，实现一键点击即进入编辑
2. **选区检测**：双重机制（`text:selection:changed` 事件 + `document.mouseup`），用 `text.substring()` 计算选中文本
3. **浮动气泡**：`<Teleport to="body">` + fixed 定位，基于画布坐标转换计算位置
4. **键盘拦截**：阻止文字修改，仅允许导航键和复制操作
5. **图片预览**：双击图片打开 `el-dialog` + `el-image` 全屏预览

---

## 四、技术亮点

### 文本划词实现方案

采用 **fabric.js 原生编辑模式 + 程序化进入** 的方案：

```
用户点击文本 → mouse:down 事件 → enterEditing() → 光标定位
    ↓
用户拖选文字 → fabric.js 原生选区高亮 → hiddenTextarea 同步
    ↓
松开鼠标 → document.mouseup → text.substring(start, end) → 显示气泡
```

**关键设计决策**：

- 使用 `getSelectionStartFromPointer(pointer)` 精确定位光标，替代手动计算字符位置
- 不依赖 `obj.selectedText`（可能因 fabric.js 内部机制返回 undefined），改用 `text.substring()` 计算
- 双重选区检测（canvas 事件 + DOM 事件）确保不遗漏

### 坐标转换

画布使用 CSS `transform: scale()` 缩放，气泡位置需从画布坐标转换为页面坐标：

```javascript
function calcBubblePosition(canvasX, canvasY) {
  const rect = canvasWrapper.getBoundingClientRect()
  const scale = canvasScale.value
  bubblePos = {
    x: rect.left + canvasX * scale,
    y: rect.top + canvasY * scale - 60  // 上移避免遮挡
  }
}
```

---

## 五、文件清单

```
backend/
  app/
    models/
      comment.py          # 新增 - Comment 模型
    schemas/
      comment.py          # 新增 - Pydantic Schema
    api/
      comments.py         # 新增 - 评论 API 路由

frontend/
  src/
    views/
      Viewer.vue          # 修改 - 文档查看器（划词+气泡+缩放+翻页）
    components/
      CommentPanel.vue    # 新增 - 评论面板
      SlideViewer.vue     # 新增 - V2 格式查看器
    api/
      comments.js         # 新增 - 评论 API