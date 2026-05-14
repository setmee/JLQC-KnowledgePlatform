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

/** 评论API */
const commentApi = {
  list: (docId) => api.get("/comments/" + docId),
  create: (docId, data) => api.post("/comments/" + docId, data),
  delete: (id) => api.delete("/comments/item/" + id),
  togglePin: (id) => api.put("/comments/item/" + id + "/pin"),
  adminMuteUser: (id) => api.put("/comments/admin/mute/" + id),
  adminUnmuteUser: (id) => api.put("/comments/admin/unmute/" + id),
  // V2: 页面级/划词评论
  pageComments: (docId, pageIndex) => api.get(`/comments/${docId}/page/${pageIndex}`),
  createSelection: (docId, data) => api.post(`/comments/${docId}/selection`, data),
  createPageComment: (docId, data) => api.post(`/comments/${docId}/page-comment`, data),
  createObjectComment: (docId, data) => api.post(`/comments/${docId}/object`, data),
  getHighlights: (docId) => api.get(`/comments/${docId}/highlights`),
}
export { commentApi }
