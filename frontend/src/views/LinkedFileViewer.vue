<template>
  <div class="linked-file-viewer" @contextmenu.prevent>
    <!-- 加载中 -->
    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>正在加载文件...</p>
    </div>

    <!-- 错误 -->
    <div v-else-if="error" class="error-state">
      <p class="error-icon">⚠</p>
      <p>{{ error }}</p>
    </div>

    <!-- Office 文件：OnlyOffice 只读查看器（全屏） -->
    <div v-else-if="isOffice" class="oo-fullscreen">
      <div :id="'oo-viewer-' + fileId" class="oo-viewer-div"></div>
      <WatermarkOverlay :text="watermarkText" />
    </div>

    <!-- PDF 内嵌查看（全屏） -->
    <div v-else-if="isPdf" class="pdf-fullscreen" style="position:relative">
      <iframe :src="viewUrl" class="pdf-iframe" />
      <WatermarkOverlay :text="watermarkText" />
    </div>

    <!-- 图片查看（全屏） -->
    <div v-else-if="isImage" class="image-fullscreen" style="position:relative">
      <img :src="viewUrl" :alt="fileName" class="preview-image" @contextmenu.prevent draggable="false" />
      <WatermarkOverlay :text="watermarkText" />
    </div>

    <!-- 不支持预览 -->
    <div v-else class="unsupported-state">
      <p class="unsupported-icon">📄</p>
      <p>该文件类型（{{ fileExt }}）不支持在线预览</p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { documentApi } from '../api'
import WatermarkOverlay from '../components/WatermarkOverlay.vue'

const route = useRoute()

const currentUser = JSON.parse(localStorage.getItem('user') || '{}')
const watermarkText = currentUser.username || ''

const loading = ref(true)
const error = ref('')
const fileName = ref('')
const fileExt = ref('')

const fileId = computed(() => route.params.id)

const viewUrl = computed(() => {
  const token = localStorage.getItem('access_token') || ''
  return `/api/documents/linked-file-view/${fileId.value}?token=${encodeURIComponent(token)}`
})

const OFFICE_EXTS = ['.ppt', '.pptx', '.xls', '.xlsx', '.doc', '.docx']
const IMAGE_EXTS = ['.png', '.jpg', '.jpeg']

const isOffice = computed(() => OFFICE_EXTS.includes(fileExt.value.toLowerCase()))
const isPdf = computed(() => fileExt.value.toLowerCase() === '.pdf')
const isImage = computed(() => IMAGE_EXTS.includes(fileExt.value.toLowerCase()))

async function fetchFileInfo() {
  try {
    loading.value = true
    error.value = ''

    // axios 拦截器已解包 res.data，前端拿到的是 { code, data, message }
    const resp = await documentApi.getLinkedFileInfo(fileId.value)
    const info = resp.data || resp  // resp = { code, data, message }, info = actual file info

    fileName.value = info.filename || '未知文件'
    fileExt.value = (info.file_ext || '').toLowerCase()

    // 设置浏览器标签页标题为文件名
    document.title = fileName.value

    // 关键：先结束 loading，让 Vue 渲染出容器 div
    loading.value = false

    // 如果是 Office 文件，等 DOM 更新后再初始化 OnlyOffice
    if (OFFICE_EXTS.includes(fileExt.value)) {
      await nextTick()  // 等待 Vue 渲染容器 div
      await new Promise(resolve => setTimeout(resolve, 100))  // 额外等待确保 DOM 就绪
      await loadOnlyOfficeViewer()
    }
  } catch (e) {
    console.error('[LinkedFileViewer] 获取文件信息失败:', e)
    error.value = '获取文件信息失败: ' + (e.response?.data?.detail || e.message || '未知错误')
    loading.value = false
  }
}

async function loadOnlyOfficeViewer() {
  try {
    // 获取 OnlyOffice 编辑器配置
    const resp = await documentApi.getLinkedFileOoConfig(fileId.value)
    const ooConfig = resp.data || resp  // resp = { code, data, message }, ooConfig = actual config

    // 加载 OnlyOffice JS API（使用后端返回的服务器地址）
    const serverUrl = ooConfig.onlyoffice_server_url
    if (!serverUrl) {
      error.value = '后端未返回 OnlyOffice 服务器地址，请检查后端 .env 中 ONLYOFFICE_URL 配置'
      return
    }
    console.log('[LinkedFileViewer] OnlyOffice 服务器地址:', serverUrl)
    await loadOnlyOfficeScript(serverUrl)

    const containerId = 'oo-viewer-' + fileId.value
    ooConfig.container = containerId

    // 确保容器元素已存在
    const container = document.getElementById(containerId)
    if (!container) {
      error.value = 'OnlyOffice 容器元素未找到，请刷新重试'
      return
    }

    if (window.DocsAPI) {
      new window.DocsAPI.DocEditor(containerId, ooConfig)
    } else {
      error.value = 'OnlyOffice 编辑器加载失败：DocsAPI 不可用'
    }
  } catch (e) {
    console.error('[LinkedFileViewer] 加载 OnlyOffice 查看器失败:', e)
    error.value = '加载查看器失败: ' + (e.response?.data?.detail || e.message || '未知错误')
  }
}

function loadOnlyOfficeScript(serverUrl) {
  return new Promise((resolve, reject) => {
    if (window.DocsAPI) { resolve(); return }

    const apiJsUrl = `${serverUrl}/web-apps/apps/api/documents/api.js`

    // 检查是否已有 script 标签正在加载
    const existing = document.querySelector(`script[src="${apiJsUrl}"]`)
    if (existing) {
      const check = setInterval(() => {
        if (window.DocsAPI) { clearInterval(check); resolve() }
      }, 100)
      setTimeout(() => { clearInterval(check); reject(new Error('OnlyOffice JS 加载超时')) }, 15000)
      return
    }

    const script = document.createElement('script')
    script.src = apiJsUrl
    script.onload = () => {
      // 等一小段时间确保 DocsAPI 全局变量可用
      setTimeout(() => {
        if (window.DocsAPI) resolve()
        else reject(new Error('DocsAPI 加载后不可用'))
      }, 200)
    }
    script.onerror = () => reject(new Error('OnlyOffice JS 加载失败'))
    document.head.appendChild(script)
  })
}

onMounted(() => {
  fetchFileInfo()
})
</script>

<style scoped>
.linked-file-viewer {
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  background: #f5f5f5;
  user-select: none;
  -webkit-user-select: none;
}

/* OnlyOffice 全屏 */
.oo-fullscreen {
  width: 100%;
  height: 100%;
  position: relative;
}
.oo-viewer-div {
  width: 100%;
  height: 100%;
}

/* PDF 全屏 */
.pdf-fullscreen {
  width: 100%;
  height: 100%;
}
.pdf-iframe {
  width: 100%;
  height: 100%;
  border: none;
}

/* 图片全屏 */
.image-fullscreen {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #e8e8e8;
  overflow: auto;
}
.preview-image {
  max-width: 95%;
  max-height: 95%;
  object-fit: contain;
  border-radius: 4px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.15);
}

/* Loading */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #888;
}
.spinner {
  width: 40px;
  height: 40px;
  border: 3px solid #e0e0e0;
  border-top-color: #1890ff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* Error */
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #ff4d4f;
}
.error-icon { font-size: 48px; margin-bottom: 12px; }

/* Unsupported */
.unsupported-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #888;
}
.unsupported-icon { font-size: 64px; margin-bottom: 16px; }
</style>