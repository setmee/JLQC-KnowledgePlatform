<template>
  <div class="page-container">
    <!-- 搜索和操作栏 -->
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px">
      <div style="display: flex; gap: 12px; align-items: center">
        <el-input v-model="searchText" placeholder="搜索文档名称" style="width: 250px" clearable @clear="resetSearch" @keyup.enter="doSearch">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-button type="primary" @click="doSearch">搜索</el-button>
        <el-button @click="loadDocs">刷新</el-button>
        <el-button @click="router.push('/')">回到主页</el-button>
      </div>
      <div style="display: flex; gap: 10px">
        <el-button v-if="authStore.isAdmin" type="warning" @click="showImportDialog = true">
          <el-icon><Upload /></el-icon> 导入文件
        </el-button>
        <el-button v-if="authStore.isAdmin" type="success" @click="showCreateDialog = true">
          <el-icon><Plus /></el-icon> 新建文档
        </el-button>
      </div>
    </div>

    <!-- 文档表格 -->
    <el-table :data="documents" v-loading="loading" stripe style="width: 100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="title" label="文档名称" min-width="200" />
      <el-table-column prop="file_type" label="类型" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="fileTypeTag(row.file_type)">
            {{ fileTypeLabel(row.file_type) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="creator_name" label="创建人" width="100">
        <template #default="{ row }">
          {{ row.creator_name || '未知' }}
        </template>
      </el-table-column>
      <el-table-column label="加密" width="70" align="center">
        <template #default="{ row }">
          <el-tooltip v-if="row.has_view_password || row.has_edit_password" content="已设置密码保护" placement="top">
            <el-icon color="#E6A23C"><Lock /></el-icon>
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="170">
        <template #default="{ row }">
          {{ formatTime(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" min-width="160">
        <template #default="{ row }">
          {{ formatTime(row.updated_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="300" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="viewDoc(row)">
            <el-icon><View /></el-icon> 查看
          </el-button>
          <el-button v-if="authStore.isAdmin" size="small" type="primary" @click="editDoc(row)">
            <el-icon><Edit /></el-icon> 编辑
          </el-button>
          <el-button v-if="authStore.isAdmin" size="small" @click="openPasswordDialog(row)">
            <el-icon><Lock /></el-icon> 密码
          </el-button>
          <el-button v-if="authStore.isAdmin" size="small" type="danger" @click="deleteDoc(row)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div style="display: flex; justify-content: flex-end; margin-top: 20px">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @change="loadDocs"
      />
    </div>

    <!-- 导入文件对话框 -->
    <el-dialog v-model="showImportDialog" title="导入 Office 文件" width="500px">
      <el-form label-width="80px">
        <el-form-item label="文档标题">
          <el-input v-model="importTitle" placeholder="请输入文档标题" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="importDescription" type="textarea" placeholder="请输入文档描述（可选）" :rows="2" />
        </el-form-item>
        <el-form-item label="选择文件">
          <el-upload
            :auto-upload="false"
            :limit="1"
            :on-change="onImportFileChange"
            accept=".pptx,.ppt,.docx,.doc,.xlsx,.xls"
            drag
          >
            <el-icon style="font-size: 40px; color: #999"><Upload /></el-icon>
            <div style="margin-top: 10px">将文件拖到此处，或点击上传</div>
            <template #tip>
              <div style="color: #999; font-size: 12px; margin-top: 8px">
                支持 PowerPoint (.pptx/.ppt)、Word (.docx/.doc)、Excel (.xlsx/.xls)
              </div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showImportDialog = false">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="handleImport">确认导入</el-button>
      </template>
    </el-dialog>

    <!-- 新建文档对话框 -->
    <el-dialog v-model="showCreateDialog" title="新建文档" width="450px" @close="createFileType = 'slide'; createTitle = ''">
      <el-form label-width="90px">
        <el-form-item label="文档标题">
          <el-input v-model="createTitle" placeholder="请输入文档标题（可选）" />
        </el-form-item>
        <el-form-item label="文档类型">
          <div style="display: flex; gap: 12px; flex-wrap: wrap;">
            <div
              v-for="ft in fileTypes" :key="ft.value"
              class="file-type-card"
              :class="{ active: createFileType === ft.value }"
              @click="createFileType = ft.value"
            >
              <span style="font-size: 28px">{{ ft.icon }}</span>
              <div style="font-size: 13px; margin-top: 4px; font-weight: 500;">{{ ft.label }}</div>
              <div style="font-size: 11px; color: #999;">{{ ft.ext }}</div>
            </div>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreate">创建并编辑</el-button>
      </template>
    </el-dialog>

    <!-- 密码设置对话框（新版独立组件） -->
    <PasswordDialog
      v-model="showPasswordDialog"
      :doc-data="passwordDoc"
      :is-super-admin="authStore.user?.role === 'super_admin'"
      @changed="loadDocs"
    />

  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { documentApi } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Lock } from '@element-plus/icons-vue'
import PasswordDialog from '../components/PasswordDialog.vue'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(false)
const documents = ref([])
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)
const searchText = ref('')

const showImportDialog = ref(false)
const uploading = ref(false)
const importFile = ref(null)
const importTitle = ref('')
const importDescription = ref('')
// 新建文档
const showCreateDialog = ref(false)
const createTitle = ref('')
const createFileType = ref('slide')
const creating = ref(false)
const fileTypes = [
  { value: 'word', label: 'Word 文档', ext: '.docx', icon: '📄' },
  { value: 'cell', label: 'Excel 表格', ext: '.xlsx', icon: '📊' },
  { value: 'slide', label: 'PPT 演示文稿', ext: '.pptx', icon: '📽️' },
]

onMounted(() => { loadDocs() })

async function loadDocs() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (searchText.value) params.search = searchText.value
    const res = await documentApi.list(params)
    documents.value = res.data || []
    total.value = res.total || 0
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

function doSearch() {
  page.value = 1
  loadDocs()
}

function resetSearch() {
  searchText.value = ''
  page.value = 1
  loadDocs()
}

const fileTypeLabels = { word: 'Word', cell: 'Excel', slide: 'PPT' }
const fileTypeTags = { word: 'success', cell: 'warning', slide: 'danger' }
function fileTypeLabel(ft) { return fileTypeLabels[ft] || 'PPT' }
function fileTypeTag(ft) { return fileTypeTags[ft] || 'info' }

function formatTime(t) {
  if (!t) return '-'
  return new Date(t).toLocaleString('zh-CN')
}

function viewDoc(row) {
  router.push(`/view/${row.id}`)
}

function editDoc(row) {
  router.push(`/editor/${row.id}`)
}

async function createNewDoc() {
  try {
    const res = await documentApi.create({
      title: '未命名文档',
      content: { version: '1.0', objects: [] }
    })
    ElMessage.success('文档创建成功')
    router.push(`/editor/${res.data.id}`)
  } catch (e) {
    console.error(e)
  }
}

async function deleteDoc(row) {
  const isLocked = row.locked_by && row.locked_by_name
  const isSuperAdmin = authStore.user?.role === 'super_admin'
  
  if (isLocked && !isSuperAdmin) {
    if (!row.has_edit_password) {
      ElMessage.warning(`文档正在被 ${row.locked_by_name} 编辑，且未设置编辑密码，无法删除。请联系超级管理员处理。`)
      return
    }
    try {
      const { value: password } = await ElMessageBox.prompt(
        `文档正在被「${row.locked_by_name}」编辑，请输入编辑密码以确认删除`,
        '删除锁定文档',
        { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning', inputType: 'password', inputPlaceholder: '请输入编辑密码' }
      )
      await documentApi.delete(row.id, { edit_password: password })
      ElMessage.success('删除成功')
      loadDocs()
    } catch (e) {
      // 用户取消或 API 错误
    }
    return
  }

  try {
    await ElMessageBox.confirm(`确定删除文档"${row.title}"？`, '确认删除', { type: 'warning' })
    await documentApi.delete(row.id)
    ElMessage.success('删除成功')
    loadDocs()
  } catch (e) { /* cancelled */ }
}

function onImportFileChange(file) {
  importFile.value = file.raw
  if (!importTitle.value) {
    const name = file.name
    const dotIdx = name.lastIndexOf('.')
    importTitle.value = dotIdx > 0 ? name.substring(0, dotIdx) : name
  }
}

async function handleImport() {
  if (!importFile.value) {
    ElMessage.warning('请选择要导入的文件')
    return
  }
  if (!importTitle.value) {
    ElMessage.warning('请输入文档标题')
    return
  }
  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', importFile.value)
    formData.append('title', importTitle.value)
    if (importDescription.value) {
      formData.append('description', importDescription.value)
    }
    await documentApi.importFile(formData)
    ElMessage.success('文件导入成功')
    showImportDialog.value = false
    importFile.value = null
    importTitle.value = ''
    importDescription.value = ''
    loadDocs()
  } catch (e) {
    console.error(e)
    ElMessage.error('导入失败：' + (e.response?.data?.detail || e.message))
  } finally {
    uploading.value = false
  }
}

// ─── 密码管理 ───
const showPasswordDialog = ref(false)
const passwordDoc = ref(null)

async function openPasswordDialog(row) {
  passwordDoc.value = row
  // 获取详细信息（含 password_setter_name）
  try {
    const res = await documentApi.get(row.id)
    if (res.data) {
      passwordDoc.value = { ...row, ...res.data }
    }
  } catch (e) { console.error(e) }
  showPasswordDialog.value = true
}

async function handleCreate() {
  creating.value = true
  try {
    const titleMap = { word: '未命名文档', cell: '未命名表格', slide: '未命名演示文稿' }
    const res = await documentApi.createOnlyOffice({
      title: createTitle.value || titleMap[createFileType.value] || '未命名文档',
      file_type: createFileType.value,
    })
    ElMessage.success('文档创建成功')
    showCreateDialog.value = false
    createTitle.value = ''
    createFileType.value = 'slide'
    router.push(`/editor/${res.data.id}`)
  } catch (e) {
    console.error(e)
    ElMessage.error('创建失败：' + (e.response?.data?.detail || e.message))
  } finally {
    creating.value = false
  }
}
</script>

<style scoped>
.file-type-card {
  width: 110px;
  padding: 14px 8px 10px;
  border: 2px solid #e4e7ed;
  border-radius: 8px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
  user-select: none;
}
.file-type-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.15);
}
.file-type-card.active {
  border-color: #409eff;
  background: #ecf5ff;
}
</style>