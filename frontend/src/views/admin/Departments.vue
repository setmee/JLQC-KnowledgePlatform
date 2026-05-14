<template>
  <div>
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px">
      <h2 style="margin: 0; font-size: 20px; font-weight: 600">部门管理</h2>
      <el-button type="primary" @click="showCreateDialog">新建部门</el-button>
    </div>

    <el-card shadow="hover">
      <el-table :data="departments" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="部门名称" />
        <el-table-column prop="code" label="部门代码" width="120" />
        <el-table-column prop="admin_prefix" label="管理员前缀" width="120" />
        <el-table-column prop="user_count" label="用户数" width="80" align="center" />
        <el-table-column prop="document_count" label="文档数" width="80" align="center" />
        <el-table-column label="创建时间" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="showEditDialog(row)">编辑</el-button>
            <el-popconfirm :title="`确定删除部门「${row.name}」？`" @confirm="handleDelete(row)">
              <template #reference>
                <el-button link type="danger" size="small">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 创建/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑部门' : '新建部门'" width="450px">
      <el-form :model="form" label-width="90px" :rules="rules" ref="formRef">
        <el-form-item label="部门名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入部门名称" />
        </el-form-item>
        <el-form-item label="部门代码" prop="code">
          <el-input v-model="form.code" placeholder="请输入部门代码（英文）" />
        </el-form-item>
        <el-form-item label="管理员前缀" prop="admin_prefix">
          <el-input v-model="form.admin_prefix" placeholder="可选，如 JLQC" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '../../api'

const departments = ref([])
const loading = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const submitting = ref(false)
const formRef = ref(null)

const form = ref({ name: '', code: '', admin_prefix: '' })
const rules = {
  name: [{ required: true, message: '请输入部门名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入部门代码', trigger: 'blur' }],
}

function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('zh-CN')
}

async function loadDepartments() {
  loading.value = true
  try {
    const res = await adminApi.getDepartments()
    departments.value = res.data || []
  } catch (e) {
    ElMessage.error('加载部门列表失败')
  } finally {
    loading.value = false
  }
}

function showCreateDialog() {
  isEdit.value = false
  editId.value = null
  form.value = { name: '', code: '', admin_prefix: '' }
  dialogVisible.value = true
}

function showEditDialog(row) {
  isEdit.value = true
  editId.value = row.id
  form.value = { name: row.name, code: row.code, admin_prefix: row.admin_prefix || '' }
  dialogVisible.value = true
}

async function handleSubmit() {
  try {
    await formRef.value.validate()
  } catch { return }
  submitting.value = true
  try {
    if (isEdit.value) {
      await adminApi.updateDepartment(editId.value, form.value)
      ElMessage.success('部门更新成功')
    } else {
      await adminApi.createDepartment(form.value)
      ElMessage.success('部门创建成功')
    }
    dialogVisible.value = false
    loadDepartments()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(row) {
  try {
    await adminApi.deleteDepartment(row.id)
    ElMessage.success('部门删除成功')
    loadDepartments()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

onMounted(loadDepartments)
</script>