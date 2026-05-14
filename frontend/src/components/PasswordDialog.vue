<template>
  <el-dialog v-model="visible" title="文档权限设置" width="520px" @close="handleClose">
    <div class="password-dialog">
      <p class="doc-title">📄 「{{ docTitle }}」</p>

      <!-- 查看密码区块 -->
      <div class="password-card">
        <div class="card-header">
          <span class="card-title">👁 查看密码</span>
          <el-tag v-if="hasViewPassword" type="success" size="small">已设置</el-tag>
          <el-tag v-else type="info" size="small">未设置</el-tag>
        </div>
        <div v-if="hasViewPassword && setterInfo" class="setter-info">
          由 <b>{{ setterInfo.setterName }}</b>
          <span v-if="setterInfo.setDate"> 于 {{ formatTime(setterInfo.setDate) }}</span> 设置
        </div>

        <!-- 未设置状态 → 直接设置 -->
        <div v-if="!hasViewPassword" class="card-body">
          <el-form label-width="90px" size="default">
            <el-form-item label="查看密码">
              <el-input v-model="viewForm.newPassword" placeholder="输入查看密码" show-password />
            </el-form-item>
            <el-form-item v-if="viewForm.newPassword" label="确认密码">
              <el-input v-model="viewForm.confirmPassword" placeholder="再次输入查看密码" show-password />
            </el-form-item>
          </el-form>
          <el-button
            type="primary" size="small"
            :disabled="!viewForm.newPassword"
            :loading="viewLoading"
            @click="handleSetViewPassword"
          >设置查看密码</el-button>
        </div>

        <!-- 已设置状态 → 需先验证再操作 -->
        <div v-else class="card-body">
          <!-- 验证阶段 -->
          <div v-if="!viewVerified" class="verify-section">
            <el-alert type="warning" :closable="false" style="margin-bottom: 12px;">
              修改或清除查看密码前，请先验证原查看密码
            </el-alert>
            <el-form label-width="90px" size="default">
              <el-form-item label="原查看密码">
                <el-input v-model="viewForm.oldPassword" placeholder="输入原查看密码" show-password />
              </el-form-item>
            </el-form>
            <el-button type="primary" size="small" :loading="viewLoading" @click="handleVerifyViewPassword">
              验证身份
            </el-button>
          </div>

          <!-- 已验证 → 可修改或清除 -->
          <div v-else class="edit-section">
            <el-alert type="success" :closable="false" style="margin-bottom: 12px;">
              ✓ 身份验证通过
            </el-alert>
            <el-form label-width="90px" size="default">
              <el-form-item label="新查看密码">
                <el-input v-model="viewForm.newPassword" placeholder="输入新查看密码" show-password />
              </el-form-item>
              <el-form-item v-if="viewForm.newPassword" label="确认密码">
                <el-input v-model="viewForm.confirmPassword" placeholder="再次输入新查看密码" show-password />
              </el-form-item>
            </el-form>
            <div class="btn-row">
              <el-button type="primary" size="small" :disabled="!viewForm.newPassword" :loading="viewLoading" @click="handleSetViewPassword">
                修改查看密码
              </el-button>
              <el-button v-if="isSuperAdmin" type="danger" size="small" plain @click="handleClearViewPassword">
                清除查看密码
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 编辑密码区块 -->
      <div class="password-card">
        <div class="card-header">
          <span class="card-title">✏️ 编辑密码</span>
          <el-tag v-if="hasEditPassword" type="success" size="small">已设置</el-tag>
          <el-tag v-else type="info" size="small">未设置</el-tag>
        </div>
        <div v-if="hasEditPassword && setterInfo" class="setter-info">
          由 <b>{{ setterInfo.setterName }}</b>
          <span v-if="setterInfo.setDate"> 于 {{ formatTime(setterInfo.setDate) }}</span> 设置
        </div>

        <!-- 未设置状态 -->
        <div v-if="!hasEditPassword" class="card-body">
          <el-form label-width="90px" size="default">
            <el-form-item label="编辑密码">
              <el-input v-model="editForm.newPassword" placeholder="输入编辑密码" show-password />
            </el-form-item>
            <el-form-item v-if="editForm.newPassword" label="确认密码">
              <el-input v-model="editForm.confirmPassword" placeholder="再次输入编辑密码" show-password />
            </el-form-item>
          </el-form>
          <el-button
            type="primary" size="small"
            :disabled="!editForm.newPassword"
            :loading="editLoading"
            @click="handleSetEditPassword"
          >设置编辑密码</el-button>
        </div>

        <!-- 已设置状态 -->
        <div v-else class="card-body">
          <div v-if="!editVerified" class="verify-section">
            <el-alert type="warning" :closable="false" style="margin-bottom: 12px;">
              修改或清除编辑密码前，请先验证原编辑密码
            </el-alert>
            <el-form label-width="90px" size="default">
              <el-form-item label="原编辑密码">
                <el-input v-model="editForm.oldPassword" placeholder="输入原编辑密码" show-password />
              </el-form-item>
            </el-form>
            <el-button type="primary" size="small" :loading="editLoading" @click="handleVerifyEditPassword">
              验证身份
            </el-button>
          </div>

          <div v-else class="edit-section">
            <el-alert type="success" :closable="false" style="margin-bottom: 12px;">
              ✓ 身份验证通过
            </el-alert>
            <el-form label-width="90px" size="default">
              <el-form-item label="新编辑密码">
                <el-input v-model="editForm.newPassword" placeholder="输入新编辑密码" show-password />
              </el-form-item>
              <el-form-item v-if="editForm.newPassword" label="确认密码">
                <el-input v-model="editForm.confirmPassword" placeholder="再次输入新编辑密码" show-password />
              </el-form-item>
            </el-form>
            <div class="btn-row">
              <el-button type="primary" size="small" :disabled="!editForm.newPassword" :loading="editLoading" @click="handleSetEditPassword">
                修改编辑密码
              </el-button>
              <el-button v-if="isSuperAdmin" type="danger" size="small" plain @click="handleClearEditPassword">
                清除编辑密码
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="handleClose">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { documentApi } from '../api'

const props = defineProps({
  modelValue: Boolean,
  docData: Object,
  isSuperAdmin: Boolean
})

const emit = defineEmits(['update:modelValue', 'changed'])

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v)
})

const docTitle = computed(() => props.docData?.title || '')
const hasViewPassword = computed(() => !!props.docData?.has_view_password)
const hasEditPassword = computed(() => !!props.docData?.has_edit_password)

const setterInfo = computed(() => {
  if (!props.docData) return null
  return {
    setterName: props.docData.password_setter_name || '未知',
    setDate: props.docData.password_set_at
  }
})

// ─── 查看密码表单 ───
const viewForm = ref({ oldPassword: '', newPassword: '', confirmPassword: '' })
const viewVerified = ref(false)
const viewLoading = ref(false)

// ─── 编辑密码表单 ───
const editForm = ref({ oldPassword: '', newPassword: '', confirmPassword: '' })
const editVerified = ref(false)
const editLoading = ref(false)

// 重置表单
watch(() => props.modelValue, (v) => {
  if (v) {
    viewForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
    editForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
    viewVerified.value = false
    editVerified.value = false
  }
})

function formatTime(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('zh-CN')
}

// ─── 验证查看密码 ───
async function handleVerifyViewPassword() {
  if (!viewForm.value.oldPassword) {
    ElMessage.warning('请输入原查看密码')
    return
  }
  viewLoading.value = true
  try {
    await documentApi.verifyPassword(props.docData.id, { password: viewForm.value.oldPassword, type: 'view' })
    viewVerified.value = true
    ElMessage.success('验证通过')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '密码验证失败')
  } finally {
    viewLoading.value = false
  }
}

// ─── 验证编辑密码 ───
async function handleVerifyEditPassword() {
  if (!editForm.value.oldPassword) {
    ElMessage.warning('请输入原编辑密码')
    return
  }
  editLoading.value = true
  try {
    await documentApi.verifyPassword(props.docData.id, { password: editForm.value.oldPassword, type: 'edit' })
    editVerified.value = true
    ElMessage.success('验证通过')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '密码验证失败')
  } finally {
    editLoading.value = false
  }
}

// ─── 设置/修改查看密码 ───
async function handleSetViewPassword() {
  if (!viewForm.value.newPassword) {
    ElMessage.warning('请输入新查看密码')
    return
  }
  if (viewForm.value.newPassword !== viewForm.value.confirmPassword) {
    ElMessage.warning('两次输入的查看密码不一致')
    return
  }
  viewLoading.value = true
  try {
    const payload = { view_password: viewForm.value.newPassword }
    if (hasViewPassword.value) {
      payload.old_view_password = viewForm.value.oldPassword
    }
    await documentApi.setPassword(props.docData.id, payload)
    ElMessage.success('查看密码设置成功')
    emit('changed')
    handleClose()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '设置失败')
  } finally {
    viewLoading.value = false
  }
}

// ─── 设置/修改编辑密码 ───
async function handleSetEditPassword() {
  if (!editForm.value.newPassword) {
    ElMessage.warning('请输入新编辑密码')
    return
  }
  if (editForm.value.newPassword !== editForm.value.confirmPassword) {
    ElMessage.warning('两次输入的编辑密码不一致')
    return
  }
  editLoading.value = true
  try {
    const payload = { edit_password: editForm.value.newPassword }
    if (hasEditPassword.value) {
      payload.old_edit_password = editForm.value.oldPassword
    }
    await documentApi.setPassword(props.docData.id, payload)
    ElMessage.success('编辑密码设置成功')
    emit('changed')
    handleClose()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '设置失败')
  } finally {
    editLoading.value = false
  }
}

// ─── 清除查看密码（仅超管）───
async function handleClearViewPassword() {
  try {
    await ElMessageBox.confirm('确定要清除查看密码吗？清除后所有人都可以直接查看此文档。', '清除查看密码', { type: 'warning' })
  } catch { return }
  viewLoading.value = true
  try {
    await documentApi.setPassword(props.docData.id, { clear_view: true })
    ElMessage.success('查看密码已清除')
    emit('changed')
    handleClose()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '清除失败')
  } finally {
    viewLoading.value = false
  }
}

// ─── 清除编辑密码（仅超管）───
async function handleClearEditPassword() {
  try {
    await ElMessageBox.confirm('确定要清除编辑密码吗？清除后所有管理员都可以直接编辑此文档。', '清除编辑密码', { type: 'warning' })
  } catch { return }
  editLoading.value = true
  try {
    await documentApi.setPassword(props.docData.id, { clear_edit: true })
    ElMessage.success('编辑密码已清除')
    emit('changed')
    handleClose()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '清除失败')
  } finally {
    editLoading.value = false
  }
}

function handleClose() {
  visible.value = false
}
</script>

<style scoped>
.password-dialog .doc-title {
  margin: 0 0 16px;
  font-size: 14px;
  color: #606266;
}
.password-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
  background: #fafafa;
}
.password-card:last-child { margin-bottom: 0; }
.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.card-title {
  font-weight: 600;
  font-size: 15px;
}
.setter-info {
  font-size: 12px;
  color: #909399;
  margin-bottom: 12px;
}
.card-body {
  border-top: 1px dashed #dcdfe6;
  padding-top: 12px;
}
.btn-row {
  display: flex;
  gap: 8px;
}
</style>