import axios from "axios"

const api = axios.create({ baseURL: "/api", timeout: 30000 })
api.interceptors.request.use(config => {
  const token = localStorage.getItem("access_token")
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
api.interceptors.response.use(
  res => res.data,
  error => {
    const msg = error.response?.data?.message || error.response?.data?.detail || error.message || '请求失败'
    return Promise.reject(error)
  }
)

export const adminApi = {
  // 仪表盘
  getDashboard: () => api.get("/admin/dashboard"),

  // 部门管理
  getDepartments: () => api.get("/admin/departments"),
  createDepartment: (data) => api.post("/admin/departments", data),
  updateDepartment: (id, data) => api.put(`/admin/departments/${id}`, data),
  deleteDepartment: (id) => api.delete(`/admin/departments/${id}`),

  // 用户管理
  getUsers: (params) => api.get("/admin/users", { params }),
  createUser: (data) => api.post("/admin/users", data),
  updateUser: (id, data) => api.put(`/admin/users/${id}`, data),
  deleteUser: (id) => api.delete(`/admin/users/${id}`),
  changeRole: (id, data) => api.put(`/admin/users/${id}/role`, data),
  resetPassword: (id, data) => api.put(`/admin/users/${id}/reset-password`, data),
  toggleActive: (id) => api.put(`/admin/users/${id}/toggle-active`),

  // 审计日志
  getAuditLogs: (params) => api.get("/admin/audit-logs", { params }),
  exportAuditLogs: (params) => api.get("/admin/audit-logs/export", { params, responseType: "blob" }),
  getOperationTypes: () => api.get("/admin/audit-logs/operation-types"),

  // 部门简略列表
  getAllDepartments: () => api.get("/admin/all-departments"),
}