<template>
  <div class="home-page">
    <!-- Banner -->
    <div class="hero-banner">
      <img src="/JLQC.png" alt="JLQC" class="hero-logo" />
      <h1 class="hero-title">秦川知识平台</h1>
      <p class="hero-subtitle">知识管理 · 文档协作 · 安全可控</p>
    </div>

    <!-- 快捷入口 -->
    <div class="quick-actions">
      <el-row :gutter="20">
        <el-col :span="6">
          <div class="action-card" @click="$router.push('/documents')">
            <el-icon :size="40" color="#409EFF"><Folder /></el-icon>
            <h3>文档管理</h3>
            <p>浏览和管理所有文档</p>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="action-card" @click="$router.push('/editor')">
            <el-icon :size="40" color="#67C23A"><EditPen /></el-icon>
            <h3>新建文档</h3>
            <p>创建新的知识文档</p>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="action-card" @click="goToRecent">
            <el-icon :size="40" color="#E6A23C"><Clock /></el-icon>
            <h3>最近更新</h3>
            <p>查看最近编辑的文档</p>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="action-card" v-if="isAdmin" @click="$router.push('/users')">
            <el-icon :size="40" color="#F56C6C"><User /></el-icon>
            <h3>用户管理</h3>
            <p>管理部门用户账号</p>
          </div>
          <div class="action-card" v-else @click="$router.push('/documents')">
            <el-icon :size="40" color="#909399"><Search /></el-icon>
            <h3>搜索文档</h3>
            <p>快速搜索知识库</p>
          </div>
        </el-col>
      </el-row>
    </div>

    <!-- 近期文档 -->
    <div class="recent-section">
      <div class="section-header">
        <h2>📄 近期文档</h2>
        <el-button text type="primary" @click="$router.push('/documents')">查看全部 →</el-button>
      </div>
      <el-table :data="recentDocs" stripe style="width: 100%" v-if="recentDocs.length > 0" @row-click="openDoc">
        <el-table-column prop="title" label="标题" min-width="250" />
        <el-table-column prop="creator_name" label="创建人" width="120">
          <template #default="{ row }">
            {{ row.creator_name || '未知' }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'published' ? 'success' : 'info'" size="small">
              {{ row.status === 'published' ? '已发布' : '草稿' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="加密" width="80" align="center">
          <template #default="{ row }">
            <el-icon v-if="row.has_view_password || row.has_edit_password" color="#E6A23C"><Lock /></el-icon>
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.updated_at) }}
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="暂无文档" />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { documentApi } from '../api'
import { Folder, EditPen, Clock, User, Search, Lock } from '@element-plus/icons-vue'

const router = useRouter()
const authStore = useAuthStore()
const recentDocs = ref([])

const isAdmin = computed(() => authStore.user?.role === 'admin')

function formatDate(dt) {
  if (!dt) return ''
  const d = new Date(dt)
  return d.toLocaleString('zh-CN')
}

function openDoc(row) {
  router.push(`/view/${row.id}`)
}

function goToRecent() {
  router.push('/documents')
}

onMounted(async () => {
  try {
    const res = await documentApi.list({ page: 1, page_size: 5 })
    recentDocs.value = res.data?.data || []
  } catch (e) {
    console.error('加载文档失败:', e)
  }
})
</script>

<style scoped>
.home-page {
  padding: 20px;
  max-width: 1200px;
  margin: 0 auto;
}

.hero-banner {
  text-align: center;
  padding: 48px 20px 36px;
  background: #fff;
  border-radius: 12px;
  color: #303133;
  margin-bottom: 30px;
  border: 1px solid #ebeef5;
}

.hero-logo {
  max-width: 280px;
  max-height: 160px;
  width: auto;
  height: auto;
  object-fit: contain;
  margin-bottom: 16px;
}

.hero-title {
  font-size: 32px;
  margin: 0 0 8px;
  font-weight: 700;
  letter-spacing: 4px;
}

.hero-subtitle {
  font-size: 16px;
  opacity: 0.85;
  margin: 0;
  letter-spacing: 2px;
}

.quick-actions {
  margin-bottom: 30px;
}

.action-card {
  background: #fff;
  border-radius: 10px;
  padding: 28px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
  border: 1px solid #ebeef5;
}

.action-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.12);
}

.action-card h3 {
  margin: 12px 0 6px;
  font-size: 16px;
  color: #303133;
}

.action-card p {
  margin: 0;
  font-size: 13px;
  color: #909399;
}

.recent-section {
  background: #fff;
  border-radius: 10px;
  padding: 24px;
  border: 1px solid #ebeef5;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-header h2 {
  margin: 0;
  font-size: 18px;
  color: #303133;
}
</style>