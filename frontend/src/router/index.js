import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/',
    component: () => import('../layouts/MainLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'Home',
        component: () => import('../views/Home.vue'),
        meta: { title: '秦川知识平台' }
      },
      {
        path: 'documents',
        name: 'Documents',
        component: () => import('../views/Documents.vue'),
        meta: { title: '文档管理' }
      },
      {
        path: 'editor/:id?',
        name: 'Editor',
        component: () => import('../views/Editor.vue'),
        meta: { title: '文档编辑' }
      },
      {
        path: 'view/:id',
        name: 'Viewer',
        component: () => import('../views/Viewer.vue'),
        meta: { title: '文档查看' }
      },
      {
        path: 'users',
        name: 'Users',
        component: () => import('../views/Users.vue'),
        meta: { title: '用户管理', requiresAdmin: true }
      },
      // 超级管理员专属路由
      {
        path: 'admin/dashboard',
        name: 'AdminDashboard',
        component: () => import('../views/admin/Dashboard.vue'),
        meta: { title: '管理仪表盘', requiresSuperAdmin: true }
      },
      {
        path: 'admin/departments',
        name: 'AdminDepartments',
        component: () => import('../views/admin/Departments.vue'),
        meta: { title: '部门管理', requiresSuperAdmin: true }
      },
      {
        path: 'admin/users',
        name: 'AdminUsers',
        component: () => import('../views/admin/Users.vue'),
        meta: { title: '全局用户管理', requiresSuperAdmin: true }
      },
      {
        path: 'admin/audit-logs',
        name: 'AdminAuditLogs',
        component: () => import('../views/admin/AuditLogs.vue'),
        meta: { title: '审计日志', requiresSuperAdmin: true }
      }
    ]
  },
  // 独立全屏查看器（无导航栏/侧边栏）
  {
    path: '/linked-file/:id',
    name: 'LinkedFileViewer',
    component: () => import('../views/LinkedFileViewer.vue'),
    meta: { requiresAuth: true, title: '查看链接文件' }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach((to, from, next) => {
  const authStore = useAuthStore()

  if (to.meta.requiresAuth !== false && !authStore.isAuthenticated) {
    next('/login')
  } else if (to.path === '/login' && authStore.isAuthenticated) {
    next('/')
  } else if (to.meta.requiresSuperAdmin && !authStore.isSuperAdmin) {
    next('/')
  } else if (to.meta.requiresAdmin && !authStore.isAdmin) {
    next('/')
  } else {
    next()
  }
})

export default router