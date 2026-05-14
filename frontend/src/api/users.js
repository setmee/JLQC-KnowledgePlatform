import axios from "axios"
import { ElMessage } from "element-plus"

const api = axios.create({ baseURL: "/api", timeout: 30000 })
api.interceptors.request.use(config => {
  const token = localStorage.getItem("access_token")
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
api.interceptors.response.use(
  res => res.data,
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

/** 用户管理API */
const userApi = {
  list: (params) => api.get("/users", { params }),
  create: (data) => api.post("/users", data),
  update: (id, data) => api.put("/users/" + id, data),
  delete: (id) => api.delete("/users/" + id),
  resetPassword: (id, data) => api.put("/users/" + id + "/password", data),
}
export { userApi }
