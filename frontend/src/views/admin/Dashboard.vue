<template>
  <div class="admin-dashboard">
    <h2 style="margin: 0 0 20px; font-size: 20px; font-weight: 600">系统管理仪表盘</h2>

    <!-- 统计卡片 -->
    <el-row :gutter="16" style="margin-bottom: 20px">
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #409eff">{{ stats.total_users }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">用户总数</div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #67c23a">{{ stats.total_documents }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">文档总数</div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #e6a23c">{{ stats.total_departments }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">部门总数</div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #f56c6c">{{ stats.active_users_today }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">今日活跃</div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #909399">{{ stats.documents_today }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">今日新增文档</div>
        </el-card>
      </el-col>
      <el-col :span="4">
        <el-card shadow="hover" body-style="padding: 20px; text-align: center">
          <div style="font-size: 28px; font-weight: 700; color: #b37feb">{{ stats.operations_today }}</div>
          <div style="font-size: 13px; color: #999; margin-top: 6px">今日操作</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <!-- 最近操作 -->
      <el-col :span="14">
        <el-card shadow="hover">
          <template #header>
            <span style="font-weight: 600">最近操作日志</span>
          </template>
          <el-table :data="recentOperations" stripe size="small" max-height="400">
            <el-table-column prop="user_name" label="用户" width="80" />
            <el-table-column prop="department_name" label="部门" width="100" />
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-tag :type="getOpTagType(row.operation_type)" size="small">
                  {{ formatOpType(row.operation_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="operation_target" label="目标" width="60" />
            <el-table-column prop="target_title" label="标题" show-overflow-tooltip />
            <el-table-column label="时间" width="140">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- 部门统计 -->
      <el-col :span="10">
        <el-card shadow="hover">
          <template #header>
            <span style="font-weight: 600">部门概览</span>
          </template>
          <el-table :data="departmentStats" stripe size="small" max-height="400">
            <el-table-column prop="name" label="部门" />
            <el-table-column prop="user_count" label="用户数" width="80" align="center" />
            <el-table-column prop="document_count" label="文档数" width="80" align="center" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { adminApi } from '../../api'

const stats = ref({})
const recentOperations = ref([])
const departmentStats = ref([])

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth()+1}/${d.getDate()} ${d.getHours().toString().padStart(2,'0')}:${d.getMinutes().toString().padStart(2,'0')}`
}

function formatOpType(t) {
  const map = { view: '查看', edit: '编辑', create: '创建', update: '更新', delete: '删除',
    download: '下载', upload: '上传', login: '登录', change_role: '变更角色',
    reset_password: '重置密码', enable_account: '启用', disable_account: '禁用',
    document_view: '查看文档', document_create: '创建文档', document_edit: '编辑文档',
    document_delete: '删除文档', document_lock: '锁定文档', document_unlock: '解锁文档' }
  return map[t] || t
}

function getOpTagType(t) {
  const map = { view: 'info', edit: 'warning', create: 'success', delete: 'danger',
    download: '', upload: 'success', login: 'info', change_role: 'warning',
    reset_password: 'danger' }
  return map[t] || 'info'
}

async function loadDashboard() {
  try {
    const res = await adminApi.getDashboard()
    const d = res.data
    stats.value = d.stats || {}
    recentOperations.value = d.recent_operations || []
    departmentStats.value = d.department_stats || []
  } catch (e) {
    console.error('加载仪表盘失败', e)
  }
}

onMounted(loadDashboard)
</script>