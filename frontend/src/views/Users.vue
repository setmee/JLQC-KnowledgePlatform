<template>
  <div class="page-container">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px">
      <h3 style="font-size: 18px; font-weight: 600">用户管理</h3>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon> 新建用户
      </el-button>
    </div>

    <el-table :data="users" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="130" />
      <el-table-column prop="real_name" label="姓名" width="100" />
      <el-table-column prop="email" label="邮箱" min-width="180" />
      <el-table-column prop="department_name" label="所属部门" width="100">
        <template #default="{ row }">
          <span>{{ row.department_name || '未知' }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="role" label="角色" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.role === 'super_admin'" type="danger" size="small">超级管理员</el-tag>
          <el-tag v-else-if="row.role === 'admin'" type="warning" size="small">管理员</el-tag>
          <el-tag v-else type="info" size="small">用户</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag v-if="row.is_muted" type="warning" size="small">禁言</el-tag>
          <el-tag v-else-if="row.is_active" type="success" size="small">正常</el-tag>
          <el-tag v-else type="danger" size="small">禁用</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" min-width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="280" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openEditDialog(row)">编辑</el-button>
          <el-button size="small" @click="resetPassword(row)">重置密码</el-button>
          <el-button size="small" :type="row.is_muted ? 'success' : 'warning'" @click="toggleMute(row)">
            {{ row.is_muted ? '解禁' : '禁言' }}
          </el-button>
          <el-button size="small" type="danger" @click="deleteUser(row)" :disabled="row.role === 'admin'">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div style="display: flex; justify-content: flex-end; margin-top: 20px">
      <el-pagination v-model:current-page="page" :total="total" :page-size="20" layout="total, prev, pager, next" @current-change="loadUsers" />
    </div>

    <!-- 创建/编辑用户对话框 -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑用户' : '新建用户'" width="480px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" :disabled="isEdit" placeholder="登录用户名" />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input v-model="form.password" type="password" placeholder="登录密码" show-password />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" placeholder="真实姓名" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="邮箱（选填）" />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="部门" prop="department_id">
          <el-select v-model="form.department_id" placeholder="选择部门" :disabled="!isSuperAdmin" style="width: 100%">
            <el-option v-for="d in deptOptions" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
          <span v-if="!isSuperAdmin && form.department_id" style="font-size: 12px; color: #999; margin-top: 4px">
            部门管理员只能创建本部门用户
          </span>
        </el-form-item>
        <el-form-item v-if="!isEdit" label="角色" prop="role">
          <el-select v-model="form.role" style="width: 100%">
            <el-option label="普通用户" value="user" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { userApi, commentApi, adminApi } from '../api'
import { useAuthStore } from '../stores/auth'
import { ElMessage, ElMessageBox } from 'element-plus'

const authStore = useAuthStore()
const isSuperAdmin = computed(() => authStore.isSuperAdmin)
const userInfo = computed(() => authStore.userInfo)

const loading = ref(false)
const users = ref([])
const page = ref(1)
const total = ref(0)
const deptOptions = ref([])

const showDialog = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const submitting = ref(false)
const formRef = ref(null)

const form = reactive({ username: '', password: '', real_name: '', email: '', department_id: null, role: 'user' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  department_id: [{ required: true, message: '请选择部门', trigger: 'change' }],
}

onMounted(() => {
  loadUsers()
  loadDepartments()
})

async function loadDepartments() {
  try {
    const res = await adminApi.listDepartments()
    deptOptions.value = res.data || res || []
  } catch (e) { console.error('加载部门失败', e) }
}

async function loadUsers() {
  loading.value = true
  try {
    const res = await userApi.list({ page: page.value, page_size: 20 })
    users.value = res.data || []
    total.value = res.total || 0
  } catch (e) { console.error(e) }
  finally { loading.value = false }
}

function formatTime(t) {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

function openCreateDialog() {
  isEdit.value = false
  editId.value = null
  // 部门管理员自动绑定本部门，超级管理员需手动选择
  const defaultDeptId = isSuperAdmin.value ? null : (userInfo.value?.department_id || null)
  Object.assign(form, { username: '', password: '888888', real_name: '', email: '', department_id: defaultDeptId, role: 'user' })
  showDialog.value = true
}

function openEditDialog(row) {
  isEdit.value = true
  editId.value = row.id
  Object.assign(form, { username: row.username, password: '', real_name: row.real_name, email: row.email || '' })
  showDialog.value = true
}

async function handleSubmit() {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const email = form.email && form.email.trim() ? form.email.trim() : null
    if (isEdit.value) {
      await userApi.update(editId.value, { real_name: form.real_name, email })
    } else {
      await userApi.create({ ...form, email })
    }
    ElMessage.success(isEdit.value ? '更新成功' : '创建成功')
    showDialog.value = false
    loadUsers()
  } catch (e) { console.error(e) }
  finally { submitting.value = false }
}

async function resetPassword(row) {
  try {
    await ElMessageBox.prompt('请输入新密码', '重置密码', { inputValue: '' })
      .then(async ({ value }) => {
        await userApi.resetPassword(row.id, { new_password: value })
        ElMessage.success('密码重置成功')
      })
  } catch (e) { /* cancelled */ }
}

async function toggleMute(row) {
  try {
    if (row.is_muted) {
      await commentApi.adminUnmuteUser(row.id)
      ElMessage.success('已解除禁言')
    } else {
      await ElMessageBox.confirm(`确定禁言用户"${row.real_name}"？`, '确认')
      await commentApi.adminMuteUser(row.id)
      ElMessage.success('已禁言')
    }
    loadUsers()
  } catch (e) { /* cancelled */ }
}

async function deleteUser(row) {
  try {
    await ElMessageBox.confirm(`确定删除用户"${row.real_name}"？`, '确认删除', { type: 'warning' })
    await userApi.delete(row.id)
    ElMessage.success('删除成功')
    loadUsers()
  } catch (e) { /* cancelled */ }
}
</script>