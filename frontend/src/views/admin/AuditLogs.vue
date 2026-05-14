<template>
  <div>
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px">
      <h2 style="margin: 0; font-size: 20px; font-weight: 600">审计日志</h2>
      <el-button @click="handleExport">
        <el-icon><Download /></el-icon> 导出CSV
      </el-button>
    </div>

    <!-- 筛选栏 -->
    <el-card shadow="hover" style="margin-bottom: 16px">
      <el-row :gutter="12">
        <el-col :span="4">
          <el-select v-model="filters.operation_type" placeholder="操作类型" clearable @change="loadLogs" style="width: 100%">
            <el-option v-for="t in operationTypes" :key="t" :label="formatOpType(t)" :value="t" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filters.operation_target" placeholder="操作目标" clearable @change="loadLogs" style="width: 100%">
            <el-option label="文档" value="document" />
            <el-option label="用户" value="user" />
            <el-option label="部门" value="department" />
            <el-option label="评论" value="comment" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filters.department_id" placeholder="选择部门" clearable @change="loadLogs" style="width: 100%">
            <el-option v-for="d in deptOptions" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-col>
        <el-col :span="6">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            @change="handleDateChange"
            style="width: 100%"
          />
        </el-col>
        <el-col :span="3">
          <el-button type="primary" @click="loadLogs">查询</el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 日志表格 -->
    <el-card shadow="hover">
      <el-table :data="logs" stripe v-loading="loading" max-height="600">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="user_name" label="用户" width="80" />
        <el-table-column prop="department_name" label="部门" width="90" />
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-tag :type="getOpTagType(row.operation_type)" size="small">
              {{ formatOpType(row.operation_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="operation_target" label="目标类型" width="80" />
        <el-table-column prop="target_title" label="目标标题" show-overflow-tooltip min-width="150" />
        <el-table-column prop="ip_address" label="IP" width="120" />
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div style="display: flex; justify-content: flex-end; margin-top: 16px">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadLogs"
          @current-change="loadLogs"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download } from '@element-plus/icons-vue'
import { adminApi } from '../../api'

const logs = ref([])
const loading = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

const filters = ref({
  operation_type: '',
  operation_target: '',
  department_id: null,
  start_date: '',
  end_date: '',
})
const dateRange = ref(null)
const deptOptions = ref([])
const operationTypes = ref([])

function formatOpType(t) {
  const map = {
    view: '查看', edit: '编辑', create: '创建', update: '更新', delete: '删除',
    download: '下载', upload: '上传', login: '登录', change_role: '变更角色',
    reset_password: '重置密码', enable_account: '启用', disable_account: '禁用',
    save: '保存', import_doc: '导入',
    document_view: '查看文档', document_create: '创建文档', document_edit: '编辑文档',
    document_delete: '删除文档', document_import: '导入文档',
    document_lock: '锁定文档', document_unlock: '解锁文档',
    document_lock_view: '锁定查看', document_lock_edit: '锁定编辑',
    document_unlock_view: '解锁查看', document_unlock_edit: '解锁编辑',
    document_unlock_all: '清除所有密码',
  }
  return map[t] || t
}

function getOpTagType(t) {
  const map = {
    view: 'info', edit: 'warning', create: 'success', delete: 'danger',
    download: '', upload: 'success', login: 'info', change_role: 'warning',
    reset_password: 'danger', save: 'warning',
    document_view: 'info', document_create: 'success', document_edit: 'warning',
    document_delete: 'danger', document_import: 'success',
    document_lock: 'warning', document_unlock: '',
    document_lock_view: 'warning', document_lock_edit: 'warning',
    document_unlock_view: 'success', document_unlock_edit: 'success',
    document_unlock_all: 'success',
  }
  return map[t] || 'info'
}

function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('zh-CN')
}

function handleDateChange(val) {
  if (val && val.length === 2) {
    filters.value.start_date = val[0]
    filters.value.end_date = val[1]
  } else {
    filters.value.start_date = ''
    filters.value.end_date = ''
  }
  loadLogs()
}

async function loadDepts() {
  try {
    const res = await adminApi.getAllDepartments()
    deptOptions.value = res.data || []
  } catch {}
}

async function loadOpTypes() {
  try {
    const res = await adminApi.getOperationTypes()
    operationTypes.value = res.data || []
  } catch {}
}

async function loadLogs() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filters.value.operation_type) params.operation_type = filters.value.operation_type
    if (filters.value.operation_target) params.operation_target = filters.value.operation_target
    if (filters.value.department_id) params.department_id = filters.value.department_id
    if (filters.value.start_date) params.start_date = filters.value.start_date
    if (filters.value.end_date) params.end_date = filters.value.end_date

    const res = await adminApi.getAuditLogs(params)
    logs.value = res.data || []
    total.value = res.total || 0
  } catch (e) {
    ElMessage.error('加载审计日志失败')
  } finally {
    loading.value = false
  }
}

async function handleExport() {
  try {
    const params = {}
    if (filters.value.operation_type) params.operation_type = filters.value.operation_type
    if (filters.value.operation_target) params.operation_target = filters.value.operation_target
    if (filters.value.department_id) params.department_id = filters.value.department_id
    if (filters.value.start_date) params.start_date = filters.value.start_date
    if (filters.value.end_date) params.end_date = filters.value.end_date

    const res = await adminApi.exportAuditLogs(params)
    const blob = new Blob([res], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `audit_logs_${new Date().toISOString().slice(0,10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e) {
    ElMessage.error('导出失败')
  }
}

onMounted(() => {
  loadDepts()
  loadOpTypes()
  loadLogs()
})
</script>