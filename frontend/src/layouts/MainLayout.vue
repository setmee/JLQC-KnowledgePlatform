<template>
  <el-container style="height: 100vh">
    <!-- 侧边栏 -->
    <el-aside :width="isCollapsed ? '64px' : '200px'" style="background: #fff; border-right: 1px solid #e8e8e8; transition: width 0.3s ease; overflow: hidden">
      <div style="height: 60px; display: flex; align-items: center; justify-content: center; border-bottom: 1px solid #e8e8e8; overflow: hidden; white-space: nowrap">
        <h3 v-if="!isCollapsed" style="font-size: 16px; font-weight: 600; color: #333; transition: opacity 0.2s">知识分享</h3>
        <span v-else style="font-size: 18px; font-weight: 700; color: #409eff">知</span>
      </div>
      <el-menu :default-active="currentRoute" router :collapse="isCollapsed" :collapse-transition="true" style="border: none">
        <el-menu-item index="/">
          <el-icon><HomeFilled /></el-icon>
          <template #title><span>首页</span></template>
        </el-menu-item>
        <el-menu-item index="/documents">
          <el-icon><Document /></el-icon>
          <template #title><span>文档管理</span></template>
        </el-menu-item>
        <!-- 部门管理员专属菜单（admin角色，非super_admin） -->
        <el-menu-item v-if="authStore.isAdmin && !authStore.isSuperAdmin" index="/users">
          <el-icon><User /></el-icon>
          <template #title><span>用户管理</span></template>
        </el-menu-item>
        <!-- 超级管理员专属菜单 -->
        <el-sub-menu v-if="authStore.isSuperAdmin" index="admin-group">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>系统管理</span>
          </template>
          <el-menu-item index="/admin/dashboard">
            <el-icon><DataAnalysis /></el-icon>
            <template #title><span>管理仪表盘</span></template>
          </el-menu-item>
          <el-menu-item index="/admin/departments">
            <el-icon><OfficeBuilding /></el-icon>
            <template #title><span>部门管理</span></template>
          </el-menu-item>
          <el-menu-item index="/admin/users">
            <el-icon><Avatar /></el-icon>
            <template #title><span>全局用户</span></template>
          </el-menu-item>
          <el-menu-item index="/admin/audit-logs">
            <el-icon><List /></el-icon>
            <template #title><span>审计日志</span></template>
          </el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>

    <el-container>
      <!-- 顶部栏 -->
      <el-header style="background: #fff; border-bottom: 1px solid #e8e8e8; display: flex; align-items: center; justify-content: space-between; padding: 0 20px">
        <!-- 左侧折叠按钮 -->
        <div style="display: flex; align-items: center">
          <el-button :icon="isCollapsed ? Expand : Fold" text @click="isCollapsed = !isCollapsed" style="font-size: 18px; color: #333" />
        </div>
        <!-- 右侧用户信息 -->
        <div style="display: flex; align-items: center; gap: 15px">
          <span v-if="authStore.userInfo" style="font-size: 14px; color: #666">
            {{ authStore.userInfo.department_name }} · {{ authStore.userInfo.real_name }}
          </span>
          <el-tag v-if="authStore.isSuperAdmin" type="danger" size="small">超级管理员</el-tag>
          <el-tag v-else-if="authStore.isAdmin" type="warning" size="small">管理员</el-tag>
          <el-tag v-else type="info" size="small">{{ authStore.userInfo?.username || '用户' }}</el-tag>
          <el-button link @click="handleLogout">
            <el-icon><SwitchButton /></el-icon> 退出
          </el-button>
        </div>
      </el-header>

      <!-- 内容区 -->
      <el-main style="background: #f5f5f5; padding: 20px">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import {
  Fold, Expand, HomeFilled, Document, User, Setting,
  DataAnalysis, OfficeBuilding, Avatar, List, SwitchButton
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const isCollapsed = ref(false)

const currentRoute = computed(() => {
  const path = route.path
  if (path.startsWith('/documents') || path.startsWith('/editor') || path.startsWith('/view')) return '/documents'
  if (path.startsWith('/admin/dashboard')) return '/admin/dashboard'
  if (path.startsWith('/admin/departments')) return '/admin/departments'
  if (path.startsWith('/admin/users')) return '/admin/users'
  if (path.startsWith('/admin/audit-logs')) return '/admin/audit-logs'
  if (path.startsWith('/users')) return '/users'
  return path
})

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>