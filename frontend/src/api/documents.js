import axios from "axios"
import { ElMessage } from "element-plus"

const api = axios.create({ baseURL: "/api", timeout: 30000 })
api.interceptors.request.use(config => {
  const token = localStorage.getItem("access_token")
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
api.interceptors.response.use(
  res => {
    // blob响应（文件下载）直接返回完整axios响应
    if (res.config.responseType === 'blob') return res
    return res.data
  },
  error => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token")
      ElMessage.error("登录信息已过期，请重新登入")
      window.location.href = "/login"
      return Promise.reject(error)
    }
    const msg = error.response?.data?.message || error.response?.data?.detail || error.message || '请求失败'
    ElMessage.error(msg)
    return Promise.reject(error)
  }
)

/** 文档API - CRUD、导入导出、图片上传 */
const documentApi = {
  list: (params) => api.get("/documents", { params }),
  get: (id) => api.get("/documents/" + id),
  create: (data) => api.post("/documents", data),
  update: (id, data) => api.put("/documents/" + id, data),
  delete: (id, data) => api.delete("/documents/" + id, { data }),
  uploadImage: (formData) => api.post("/documents/images/upload", formData),
  uploadPdf: (formData) => api.post("/documents/files/upload-pdf", formData),
  importPptx: (formData) => api.post("/documents/import-pptx", formData),
  /** V3 - OnlyOffice 模式导入 PPTX（100% 还原） */
  importPptxV3: (formData) => api.post("/documents/import-pptx-v3", formData),
  /** 导入 Office 文件（PPTX/DOCX/XLSX，OnlyOffice 模式） */
  importFile: (formData) => api.post("/documents/import-file", formData),
  /** 新建 OnlyOffice 文档（word/cell/slide） */
  createOnlyOffice: (data) => api.post("/documents/create-onlyoffice", data),
  /** 获取 OnlyOffice 编辑器配置（含 JWT）mode: "edit" / "view" / "comment" */
  getOnlyOfficeConfig: (docId, mode = "edit") => api.get(`/documents/${docId}/onlyoffice-config`, { params: { mode } }),
  exportPpt: (id) => api.get("/documents/" + id + "/export", { responseType: "blob" }),
  /** V3 - 版本管理 */
  getVersions: (docId) => api.get(`/documents/${docId}/versions`),
  restoreVersion: (docId, timestamp) => api.post(`/documents/${docId}/restore-version`, { timestamp }),
  forceSave: (docId) => api.post(`/documents/${docId}/force-save`),
  /** 上传链接文档（OnlyOffice 编辑器用） */
  uploadLinkedFile: (file, onProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/documents/upload-linked-file', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress,
    })
  },
  /** 上传支持文档（关联到指定文档） */
  uploadSupportFile: (docId, file, onProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('document_id', docId)
    return api.post('/documents/upload-linked-file', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: onProgress,
    })
  },
  /** 获取文档的支持文档列表 */
  getLinkedFiles: (docId) => api.get(`/documents/${docId}/linked-files`),
  /** 删除支持文档 */
  deleteLinkedFile: (fileId) => api.delete(`/documents/linked-file/${fileId}`),
  /** 获取链接文件信息（查看器页面用） */
  getLinkedFileInfo: (fileId) => api.get(`/documents/linked-file-info/${fileId}`),
  /** 获取链接文件的 OnlyOffice 只读查看配置 */
  getLinkedFileOoConfig: (fileId) => api.get(`/documents/linked-file-oo-config/${fileId}`),
  /** 设置文档密码（管理员） */
  setPassword: (docId, data) => api.post(`/documents/${docId}/set-password`, data),
  /** 验证文档密码 */
  verifyPassword: (docId, data) => api.post(`/documents/${docId}/verify-password`, data),
  /** 获取编辑锁（支持 session_id 区分同用户不同标签页） */
  lockDocument: (docId, sessionId) => api.post(`/documents/${docId}/lock`, { session_id: sessionId }),
  /** 释放编辑锁 */
  unlockDocument: (docId, sessionId) => api.delete(`/documents/${docId}/lock`, { data: { session_id: sessionId } }),
}
export { documentApi }
