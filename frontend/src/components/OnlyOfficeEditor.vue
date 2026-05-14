<template>
  <div class="onlyoffice-container" ref="containerRef">
    <div v-if="!loading && !error" class="mode-badge" :class="mode">
      {{ modeLabel }}
      <span v-if="isDirty" class="dirty-dot" title="有未保存的修改"></span>
    </div>
    <div v-if="loading" class="onlyoffice-loading">
      <el-icon class="is-loading" :size="32"><Loading /></el-icon>
      <p>正在加载 OnlyOffice {{ modeLabel }}...</p>
    </div>
    <div v-if="error" class="onlyoffice-error">
      <el-icon :size="32" color="#f56c6c"><WarningFilled /></el-icon>
      <p>{{ error }}</p>
      <el-button type="primary" size="small" @click="initEditor">重试</el-button>
    </div>
    <div :id="editorId" class="onlyoffice-editor"></div>
    <WatermarkOverlay v-if="watermarkText" :text="watermarkText" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { documentApi } from '../api'
import { ElMessage } from 'element-plus'
import { Loading, WarningFilled } from '@element-plus/icons-vue'

import WatermarkOverlay from './WatermarkOverlay.vue'

const props = defineProps({
  documentId: { type: [Number, String], required: true },
  mode: { type: String, default: 'view', validator: (v) => ['edit', 'view', 'comment'].includes(v) },
  watermarkText: { type: String, default: '' }
})

const emit = defineEmits(['ready', 'error', 'document-saved', 'document-modified'])

const modeLabel = computed(() => {
  const labels = { edit: '编辑模式', view: '查看模式', comment: '查看 & 评论模式' }
  return labels[props.mode] || '查看模式'
})

const containerRef = ref(null)
const loading = ref(true)
const error = ref('')
const editorId = ref(`onlyoffice-editor-${Date.now()}`)
const isDirty = ref(false)
let editorInstance = null
let scriptElement = null

function loadScript(url) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${url}"]`)
    if (existing) { resolve(); return }
    const script = document.createElement('script')
    script.src = url
    script.type = 'text/javascript'
    script.onload = resolve
    script.onerror = () => reject(new Error(`加载 OnlyOffice JS 失败: ${url}`))
    document.head.appendChild(script)
    scriptElement = script
  })
}

async function initEditor() {
  loading.value = true
  error.value = ''
  try {
    const res = await documentApi.getOnlyOfficeConfig(props.documentId, props.mode)
    const config = res.data
    const serverUrl = config.onlyoffice_server_url
    if (!serverUrl) {
      throw new Error('后端未返回 OnlyOffice 服务器地址，请检查后端 .env 中 ONLYOFFICE_URL 配置')
    }
    console.log('[OnlyOffice] 服务器地址:', serverUrl)
    const apiJsUrl = `${serverUrl}/web-apps/apps/api/documents/api.js`
    await loadScript(apiJsUrl)
    await nextTick()
    if (typeof window.DocsAPI === 'undefined') {
      throw new Error('DocsAPI 未加载，请检查 OnlyOffice Document Server 是否运行')
    }
    if (editorInstance) {
      try { editorInstance.destroyEditor() } catch (e) { /* ignore */ }
    }
    config.events = {
      onDocumentStateChange: _onDocumentStateChange,
      onSave: _onSave,
      onError: _onError,
    }
    editorInstance = new window.DocsAPI.DocEditor(editorId.value, config)
    loading.value = false
    emit('ready', editorInstance)
  } catch (err) {
    console.error('[OnlyOffice] 初始化失败:', err)
    error.value = err.message || '初始化失败'
    loading.value = false
    emit('error', err)
    ElMessage.error('OnlyOffice 编辑器加载失败: ' + err.message)
  }
}

function _onDocumentStateChange(event) {
  if (event && event.data) {
    isDirty.value = true
    emit('document-modified')
  } else {
    isDirty.value = false
    emit('document-saved')
  }
}

function _onSave(event) {
  isDirty.value = false
  emit('document-saved')
}

function _onError(event) {
  console.error('[OnlyOffice] 编辑器错误:', event)
  if (event && event.errorDescription) {
    ElMessage.error('OnlyOffice 错误: ' + event.errorDescription)
  }
}

onMounted(async () => { await nextTick(); await initEditor() })

onBeforeUnmount(() => {
  if (editorInstance) {
    try { editorInstance.destroyEditor() } catch (e) { /* ignore */ }
    editorInstance = null
  }
  if (scriptElement && scriptElement.parentNode) {
    scriptElement.parentNode.removeChild(scriptElement)
    scriptElement = null
  }
})

defineExpose({ reinit: initEditor, getEditor: () => editorInstance, isDirty })
</script>

<style scoped>
.onlyoffice-container { width: 100%; height: 100%; position: relative; }
.onlyoffice-editor { width: 100%; height: 100%; }
.onlyoffice-loading { position: absolute; top: 0; left: 0; right: 0; bottom: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; background: #f5f7fa; z-index: 10; gap: 12px; }
.onlyoffice-loading p { color: #666; font-size: 14px; }
.onlyoffice-error { position: absolute; top: 0; left: 0; right: 0; bottom: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; background: #fff; z-index: 10; gap: 12px; }
.onlyoffice-error p { color: #f56c6c; font-size: 14px; max-width: 400px; text-align: center; }
.mode-badge { position: absolute; top: 8px; right: 8px; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 500; z-index: 100; pointer-events: none; opacity: 0.85; display: flex; align-items: center; gap: 6px; }
.mode-badge.edit { background: #e6f7ff; color: #1890ff; border: 1px solid #91d5ff; }
.mode-badge.view { background: #f6ffed; color: #52c41a; border: 1px solid #b7eb8f; }
.mode-badge.comment { background: #fff7e6; color: #fa8c16; border: 1px solid #ffd591; }
.dirty-dot { width: 8px; height: 8px; border-radius: 50%; background: #f56c6c; display: inline-block; animation: pulse 1.5s ease-in-out infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
</style>
