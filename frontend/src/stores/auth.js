import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '../api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(JSON.parse(localStorage.getItem('user_info') || 'null'))
  const token = ref(localStorage.getItem('access_token') || '')

  const isAuthenticated = computed(() => !!token.value)
  const isAdmin = computed(() => user.value?.role === 'admin' || user.value?.role === 'super_admin')
  const isSuperAdmin = computed(() => user.value?.role === 'super_admin')
  const userInfo = computed(() => user.value)

  async function login(username, password) {
    const res = await authApi.login({ username, password })
    token.value = res.data.access_token
    localStorage.setItem('access_token', res.data.access_token)
    localStorage.setItem('refresh_token', res.data.refresh_token)

    // 获取用户信息
    await fetchProfile()
    return res
  }

  async function fetchProfile() {
    const res = await authApi.getProfile()
    user.value = res.data
    localStorage.setItem('user_info', JSON.stringify(res.data))
  }

  function logout() {
    user.value = null
    token.value = ''
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user_info')
  }

  return {
    user,
    token,
    isAuthenticated,
    isAdmin,
    isSuperAdmin,
    userInfo,
    login,
    fetchProfile,
    logout
  }
})