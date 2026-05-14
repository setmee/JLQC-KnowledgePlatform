/**
 * API统一导出入口 - 汇总所有分模块API
 */
import { authApi } from "./auth"
import { documentApi } from "./documents"
import { userApi } from "./users"
import { commentApi } from "./comments"
import { adminApi } from "./admin"

export { authApi, documentApi, userApi, commentApi, adminApi }

// 兼容旧代码的默认导出
const api = {
  auth: authApi,
  documents: documentApi,
  users: userApi,
  comments: commentApi,
  admin: adminApi
}
export default api
