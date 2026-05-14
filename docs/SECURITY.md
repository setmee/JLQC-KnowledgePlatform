# 安全最佳实践指南

## 已实施的安全措施

### 1. 认证与授权
- **JWT Token 认证**: 所有 API 端点需要有效的 JWT Token
- **角色权限控制**: `super_admin` / `admin` / `user` 三级角色
- **登录失败锁定**: 连续5次失败锁定15分钟（Redis 计数）
- **部门隔离**: 用户只能访问本部门的文档和数据

### 2. API 安全
- **限流中间件**: 认证API 10次/分钟，普通API 120次/分钟
- **安全响应头**: X-Content-Type-Options, X-Frame-Options, CSP 等
- **CORS 白名单**: 仅允许配置的前端域名

### 3. 文件上传安全
- **Magic Bytes 校验**: 验证文件真实类型，防止文件类型伪装
- **扩展名白名单**: 仅允许 `.pdf .ppt .pptx .doc .docx .xls .xlsx` 等
- **文件大小限制**: 文档最大 200MB

### 4. 编辑锁
- **30分钟超时**: 编辑锁超过30分钟未续签自动释放
- **Session 隔离**: 同一用户不同标签页独立锁定

---

## 生产环境部署建议

### 磁盘加密（推荐）
```bash
# Linux (LUKS)
cryptsetup luksFormat /dev/sdX
cryptsetup luksOpen /dev/sdX secure_uploads

# Windows (BitLocker)
# 控制面板 → BitLocker 驱动器加密 → 启用
```

### 环境变量（必须修改）
```env
SECRET_KEY=你的随机密钥-至少32字符
ONLYOFFICE_JWT_SECRET=你的OnlyOffice密钥
DATABASE_URL=mysql+pymysql://user:pass@host:3306/dbname
REDIS_URL=redis://host:6379/0
```

### Nginx 反向代理配置
```nginx
server {
    listen 443 ssl http2;
    
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    # 安全头
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    client_max_body_size 200M;
    
    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}