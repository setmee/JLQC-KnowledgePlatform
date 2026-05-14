<template>
  <div>
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px">
      <h2 style="margin: 0; font-size: 20px; font-weight: 600">全局用户管理</h2>
      <el-button type="primary" @click="showCreateDialog">创建用户</el-button>
    </div>

    <!-- 筛选栏 -->
    <el-card shadow="hover" style="margin-bottom: 16px">
      <el-row :gutter="12">
        <el-col :span="5">
          <el-input v-model="filters.username" placeholder="搜索用户名" clearable @clear="loadUsers" @keyup.enter="loadUsers" />
        </el-col>
        <el-col :span="5">
          <el-select v-model="filters.department_id" placeholder="选择部门" clearable @change="loadUsers" style="width: 100%">
            <el-option v-for="d in deptOptions" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filters.role" placeholder="角色" clearable @change="loadUsers" style="width: 100%">
            <el-option label="超级管理员" value="super_admin" />
            <el-option label="管理员" value="admin" />
            <el-option label="普通用户" value="user" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-select v-model="filters.is_active" placeholder="状态" clearable @change="loadUsers" style="width: 100%">
            <el-option label="正常" :value="true" />
            <el-option label="已禁用" :value="false" />
          </el-select>
        </el-col>
        <el-col :span="3">
          <el-button type="primary" @click="loadUsers">搜索</el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 用户表格 -->
    <el-card shadow="hover">
      <el-table :data="users" stripe v-loading="loading" @sort-change="handleSortChange">
        <el-table-column prop="id" label="ID" width="50" />
        <el-table-column prop="username" label="用户名" width="110" />
        <el-table-column prop="real_name" label="姓名" width="80" />
        <el-table-column prop="email" label="邮箱" width="160" show-overflow-tooltip />
        <el-table-column label="部门" width="100">
          <template #default="{ row }">{{ row.department_name || '未分配' }}</template>
        </el-table-column>
        <el-table-column label="角色" width="110">
          <template #default="{ row }">
            <el-tag :type="getRoleTag(row.role)" size="small">{{ getRoleName(row.role) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="70" align="center">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">{{ row.is_active ? '正常' : '禁用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="150">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <!-- 超级管理员账号不允许操作 -->
            <template v-if="row.role === 'super_admin'">
              <el-tag type="info" size="small">受保护账号</el-tag>
            </template>
            <template v-else>
              <el-button link type="primary" size="small" @click="showEditDialog(row)">编辑</el-button>
              <el-dropdown trigger="click" @command="(cmd) => handleAction(cmd, row)">
                <el-button link type="warning" size="small">更多 ▾</el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="role" :disabled="row.id === myId">
                      变更角色
                    </el-dropdown-item>
                    <el-dropdown-item command="reset_pwd">
                      重置密码
                    </el-dropdown-item>
                    <el-dropdown-item :command="row.is_active ? 'disable' : 'enable'" :disabled="row.id === myId">
                      {{ row.is_active ? '禁用账号' : '启用账号' }}
                    </el-dropdown-item>
                    <el-dropdown-item command="delete" :disabled="row.id === myId" divided>
                      <span style="color: #f56c6c">删除用户</span>
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </template>
          </template>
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
          @size-change="loadUsers"
          @current-change="loadUsers"
        />
      </div>
    </el-card>

    <!-- 创建/编辑用户对话框 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑用户' : '创建用户'" width="500px">
      <el-form :model="form" label-width="90px" :rules="formRules" ref="formRef">
        <el-form-item label="用户名" prop="username" v-if="!isEdit">
          <el-input v-model="form.username" placeholder="登录用户名" />
        </el-form-item>
        <el-form-item label="密码" prop="password" v-if="!isEdit">
          <el-input v-model="form.password" type="password" placeholder="初始密码" show-password />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" placeholder="真实姓名" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="可选" />
        </el-form-item>
        <el-form-item label="部门" prop="department_id">
          <el-select v-model="form.department_id" placeholder="选择部门" style="width: 100%">
            <el-option v-for="d in deptOptions" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="角色" prop="role" v-if="!isEdit">
          <el-select v-model="form.role" style="width: 100%">
            <el-option label="普通用户" value="user" />
            <el-option label="管理员" value="admin" />
            <el-option label="超级管理员" value="super_admin" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 变更角色对话框 -->
    <el-dialog v-model="roleDialogVisible" title="变更角色" width="380px">
      <el-form label-width="70px">
        <el-form-item label="用户">{{ roleTargetUser?.real_name }} ({{ roleTargetUser?.username }})</el-form-item>
        <el-form-item label="当前角色">
          <el-tag :type="getRoleTag(roleTargetUser?.role)" size="small">{{ getRoleName(roleTargetUser?.role) }}</el-tag>
        </el-form-item>
        <el-form-item label="新角色">
          <el-select v-model="newRole" style="width: 100%">
            <el-option label="普通用户" value="user" />
            <el-option label="管理员" value="admin" />
            <el-option label="超级管理员" value="super_admin" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="roleDialogVisible = false">取消</el-button>
        <el-button type="warning" @click="handleRoleChange" :loading="submitting">确认变更</el-button>
      </template>
    </el-dialog>

    <!-- 重置密码对话框 -->
    <el-dialog v-model="pwdDialogVisible" title="重置密码" width="380px">
      <p style="margin: 0 0 12px; color: #666">为用户 <b>{{ pwdTargetUser?.real_name }}</b> 设置新密码：</p>
      <el-input v-model="newPassword" type="password" placeholder="输入新密码" show-password />
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="danger" @click="handleResetPassword" :loading="submitting">确认重置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '../../api'
import { useAuthStore } from '../../stores/auth'

const authStore = useAuthStore()
const myId = computed(() => authStore.userInfo?.id)

const users = ref([])
const loading = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

const filters = ref({ username: '', department_id: null, role: '', is_active: null })
const deptOptions = ref([])

// 创建/编辑
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const submitting = ref(false)
const formRef = ref(null)
const form = ref({ username: '', password: '', real_name: '', email: '', department_id: null, role: 'user' })
const formRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  department_id: [{ required: true, message: '请选择部门', trigger: 'change' }],
}

// 角色变更
const roleDialogVisible = ref(false)
const roleTargetUser = ref(null)
const newRole = ref('')

// 密码重置
const pwdDialogVisible = ref(false)
const pwdTargetUser = ref(null)
const newPassword = ref('')

function getRoleName(r) {
  return { super_admin: '超级管理员', admin: '管理员', user: '普通用户' }[r] || r
}
function getRoleTag(r) {
  return { super_admin: 'danger', admin: 'warning', user: 'info' }[r] || 'info'
}
function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('zh-CN')
}

async function loadDepts() {
  try {
    const res = await adminApi.getAllDepartments()
    deptOptions.value = res.data || []
  } catch {}
}

async function loadUsers() {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
    }
    if (filters.value.username) params.username = filters.value.username
    if (filters.value.department_id) params.department_id = filters.value.department_id
    if (filters.value.role) params.role = filters.value.role
    if (filters.value.is_active !== null && filters.value.is_active !== '') params.is_active = filters.value.is_active

    const res = await adminApi.getUsers(params)
    users.value = res.data || []
    total.value = res.total || 0
  } catch (e) {
    ElMessage.error('加载用户列表失败')
  } finally {
    loading.value = false
  }
}

function showCreateDialog() {
  isEdit.value = false
  editId.value = null
  form.value = { username: '', password: '', real_name: '', email: '', department_id: null, role: 'user' }
  dialogVisible.value = true
}

function showEditDialog(row) {
  isEdit.value = true
  editId.value = row.id
  form.value = {
    real_name: row.real_name,
    email: row.email || '',
    department_id: row.department_id,
  }
  dialogVisible.value = true
}

async function handleSubmit() {
  try { await formRef.value.validate() } catch { return }
  submitting.value = true
  try {
    if (isEdit.value) {
      await adminApi.updateUser(editId.value, {
        real_name: form.value.real_name,
        email: form.value.email,
        department_id: form.value.department_id,
      })
      ElMessage.success('用户信息更新成功')
    } else {
      await adminApi.createUser(form.value)
      ElMessage.success('用户创建成功')
    }
    dialogVisible.value = false
    loadUsers()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

function handleAction(cmd, row) {
  if (cmd === 'role') {
    roleTargetUser.value = row
    newRole.value = row.role
    roleDialogVisible.value = true
  } else if (cmd === 'reset_pwd') {
    pwdTargetUser.value = row
    newPassword.value = ''
    pwdDialogVisible.value = true
  } else if (cmd === 'enable' || cmd === 'disable') {
    handleToggleActive(row)
  } else if (cmd === 'delete') {
    handleDelete(row)
  }
}

async function handleRoleChange() {
  submitting.value = true
  try {
    await adminApi.changeRole(roleTargetUser.value.id, { role: newRole.value })
    ElMessage.success('角色变更成功')
    roleDialogVisible.value = false
    loadUsers()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '角色变更失败')
  } finally {
    submitting.value = false
  }
}

async function handleResetPassword() {
  if (!newPassword.value || newPassword.value.length < 4) {
    ElMessage.warning('密码不能为空且至少4位')
    return
  }
  submitting.value = true
  try {
    await adminApi.resetPassword(pwdTargetUser.value.id, { new_password: newPassword.value })
    ElMessage.success('密码重置成功')
    pwdDialogVisible.value = false
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '密码重置失败')
  } finally {
    submitting.value = false
  }
}

async function handleToggleActive(row) {
  const action = row.is_active ? '禁用' : '启用'
  try {
    await ElMessageBox.confirm(`确定${action}用户「${row.real_name}」的账号？`, '确认操作', { type: 'warning' })
    await adminApi.toggleActive(row.id)
    ElMessage.success(`账号已${action}`)
    loadUsers()
  } catch {}
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定删除用户「${row.real_name}」？此操作不可恢复！`, '确认删除', { type: 'error' })
    await adminApi.deleteUser(row.id)
    ElMessage.success('用户已删除')
    loadUsers()
  } catch {}
}

function handleSortChange() { loadUsers() }

onMounted(() => {
  loadDepts()
  loadUsers()
})
</script>