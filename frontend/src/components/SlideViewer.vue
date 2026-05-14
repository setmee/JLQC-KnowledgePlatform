<template>
  <div class="slide-viewer" ref="viewerRef">
    <div class="slide-page-container" ref="pageContainer"
         :style="{ width: displayWidth + 'px', height: displayHeight + 'px' }">
      <img :src="currentPageData.image" class="slide-image" draggable="false" />
      <div class="highlights-layer">
        <div v-for="(hl, idx) in pageHighlights" :key="idx" class="highlight-rect"
             :style="{ left: (hl.x/baseWidth*displayWidth)+'px', top: (hl.y/baseHeight*displayHeight)+'px', width: (hl.w/baseWidth*displayWidth)+'px', height: (hl.h/baseHeight*displayHeight)+'px', backgroundColor: hl.color||'rgba(255,213,79,0.35)' }"
             @click="onHighlightClick(hl)"></div>
      </div>
      <div class="text-overlay" @mouseup="onTextSelect" @contextmenu.prevent="onContextMenu">
        <span v-for="(text, idx) in currentPageData.texts" :key="idx" class="text-block"
              :style="{ left:(text.x/baseWidth*displayWidth)+'px', top:(text.y/baseHeight*displayHeight)+'px', width:(text.w/baseWidth*displayWidth)+'px', height:(text.h/baseHeight*displayHeight)+'px', fontSize:(text.h/baseHeight*displayHeight*0.85)+'px', lineHeight:(text.h/baseHeight*displayHeight)+'px' }">{{ text.text }}</span>
      </div>
    </div>
    <div v-if="selectionToolbar.visible" class="selection-toolbar" :style="{ left:selectionToolbar.x+'px', top:selectionToolbar.y+'px' }">
      <el-button size="small" type="primary" @click="onCommentSelection">评论</el-button>
      <el-button v-if="authStore.isAdmin" size="small" @click="onInsertLink">插入链接</el-button>
      <el-button v-if="authStore.isAdmin" size="small" @click="onAttachFile">导入文档</el-button>
    </div>
    <div v-if="contextMenu.visible" class="context-menu" :style="{ left:contextMenu.x+'px', top:contextMenu.y+'px' }">
      <div class="context-menu-item" @click="onCommentSelection">评论选中内容</div>
      <div v-if="authStore.isAdmin" class="context-menu-item" @click="onInsertLink">插入超链接</div>
      <div v-if="authStore.isAdmin" class="context-menu-item" @click="onAttachFile">导入外部文档</div>
    </div>
    <el-dialog v-model="showCommentDialog" title="评论" width="440px" append-to-body>
      <div v-if="selectionInfo.text" class="selected-text-preview">
        <div class="preview-text">"{{ selectionInfo.text }}"</div>
      </div>
      <el-input v-model="commentContent" type="textarea" :rows="3" placeholder="请输入评论..." maxlength="1000" show-word-limit />
      <template #footer>
        <el-button @click="showCommentDialog=false">取消</el-button>
        <el-button type="primary" @click="submitComment" :loading="submitting">发表</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="showLinkDialog" title="插入超链接" width="440px" append-to-body>
      <el-input v-model="linkForm.url" placeholder="https://..." />
      <template #footer>
        <el-button @click="showLinkDialog=false">取消</el-button>
        <el-button type="primary" @click="submitLink">确认</el-button>
      </template>
    </el-dialog>
    <div v-if="showPageComments" class="page-comments-sidebar">
      <div class="sidebar-header">
        <span>第{{ pageIndex+1 }}页评论</span>
        <el-button size="small" text @click="showPageComments=false">X</el-button>
      </div>
      <div class="sidebar-body">
        <div v-for="c in pageCommentsList" :key="c.id" class="comment-item">
          <div class="comment-header"><span class="comment-user">{{ c.user_name }}</span><span class="comment-time">{{ formatTime(c.created_at) }}</span></div>
          <div v-if="c.selection_data&&c.selection_data.selected_text" class="comment-selection">"{{ c.selection_data.selected_text }}"</div>
          <div class="comment-content">{{ c.content }}</div>
        </div>
        <div v-if="!pageCommentsList.length" class="no-comments">暂无评论</div>
      </div>
      <div class="sidebar-footer">
        <el-input v-model="quickComment" placeholder="添加评论..." size="small" @keyup.enter="submitQuickComment">
          <template #append><el-button @click="submitQuickComment" :loading="submitting">发送</el-button></template>
        </el-input>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { commentApi } from '../api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const props = defineProps({
  pageData: { type: Object, required: true },
  pageIndex: { type: Number, default: 0 },
  docId: { type: [Number, String], required: true },
  scale: { type: Number, default: 1 }
})
const emit = defineEmits(['insert-link'])
const authStore = useAuthStore()
const viewerRef = ref(null)
const pageContainer = ref(null)
const baseWidth = computed(() => props.pageData.width || 1920)
const baseHeight = computed(() => props.pageData.height || 1080)
const displayWidth = computed(() => Math.round(baseWidth.value * props.scale))
const displayHeight = computed(() => Math.round(baseHeight.value * props.scale))
const currentPageData = computed(() => props.pageData || { texts: [] })
const selectionToolbar = ref({ visible: false, x: 0, y: 0 })
const contextMenu = ref({ visible: false, x: 0, y: 0 })
const selectionInfo = ref({ text: '', rect: null })

function getSel() {
  const sel = window.getSelection()
  if (!sel || sel.isCollapsed) return null
  const text = sel.toString().trim()
  if (!text) return null
  const range = sel.getRangeAt(0)
  const rect = range.getBoundingClientRect()
  const vr = viewerRef.value ? viewerRef.value.getBoundingClientRect() : null
  const cr = pageContainer.value ? pageContainer.value.getBoundingClientRect() : null
  if (!vr || !cr) return null
  return {
    text,
    rect: { x: rect.left-vr.left, y: rect.top-vr.top, w: rect.width, h: rect.height },
    pageRect: { x: (rect.left-cr.left)/displayWidth.value*baseWidth.value, y: (rect.top-cr.top)/displayHeight.value*baseHeight.value, w: rect.width/displayWidth.value*baseWidth.value, h: rect.height/displayHeight.value*baseHeight.value }
  }
}

function onTextSelect() {
  setTimeout(() => {
    const info = getSel()
    if (!info) { selectionToolbar.value.visible = false; return }
    selectionInfo.value = info
    selectionToolbar.value = { visible: true, x: info.rect.x+info.rect.w/2-80, y: info.rect.y-45 }
    contextMenu.value.visible = false
  }, 10)
}

function onContextMenu(e) {
  const info = getSel()
  if (!info) { contextMenu.value.visible = false; return }
  selectionInfo.value = info
  const vr = viewerRef.value.getBoundingClientRect()
  contextMenu.value = { visible: true, x: e.clientX-vr.left, y: e.clientY-vr.top }
  selectionToolbar.value.visible = false
}

function onDocClick(e) {
  if (!e.target.closest('.selection-toolbar') && !e.target.closest('.context-menu')) {
    selectionToolbar.value.visible = false
    contextMenu.value.visible = false
  }
}

const showCommentDialog = ref(false)
const commentContent = ref('')
const submitting = ref(false)

function onCommentSelection() {
  selectionToolbar.value.visible = false
  contextMenu.value.visible = false
  showCommentDialog.value = true
}

async function submitComment() {
  if (!commentContent.value.trim()) { ElMessage.warning('请输入评论'); return }
  submitting.value = true
  try {
    await commentApi.createSelection(props.docId, {
      content: commentContent.value.trim(),
      page_index: props.pageIndex,
      comment_type: 'selection',
      selection_data: { selected_text: selectionInfo.value.text, rect: selectionInfo.value.pageRect },
      highlights: [{ ...selectionInfo.value.pageRect, color: 'rgba(255,213,79,0.35)' }]
    })
    ElMessage.success('评论成功')
    showCommentDialog.value = false
    commentContent.value = ''
    selectionInfo.value = { text: '', rect: null }
    window.getSelection().removeAllRanges()
    loadHighlights()
    loadPageComments()
  } catch(e) { console.error(e) }
  finally { submitting.value = false }
}

const showLinkDialog = ref(false)
const linkForm = ref({ url: '' })
function onInsertLink() { contextMenu.value.visible=false; selectionToolbar.value.visible=false; linkForm.value.url=''; showLinkDialog.value=true }
function submitLink() {
  if (!linkForm.value.url.trim()) { ElMessage.warning('请输入链接'); return }
  emit('insert-link', { text: selectionInfo.value.text, url: linkForm.value.url.trim(), page_index: props.pageIndex, rect: selectionInfo.value.pageRect })
  showLinkDialog.value = false
  window.getSelection().removeAllRanges()
}

const showFileUpload = ref(false)
const uploading = ref(false)
const uploadFile = ref(null)
function onAttachFile() { contextMenu.value.visible=false; selectionToolbar.value.visible=false; uploadFile.value=null; showFileUpload.value=true }
function onFileChange(f) { uploadFile.value = f }

const pageHighlights = ref([])
async function loadHighlights() {
  try {
    const res = await commentApi.getHighlights(props.docId)
    const all = res.data || {}
    pageHighlights.value = (all[props.pageIndex] || []).flatMap(h => (h.highlights||[]).map(hl => ({...hl, comment_id:h.comment_id, selected_text:h.selected_text})))
  } catch(e) { console.error(e) }
}
function onHighlightClick() { showPageComments.value=true; loadPageComments() }

const showPageComments = ref(false)
const pageCommentsList = ref([])
const quickComment = ref('')
async function loadPageComments() {
  try { const res = await commentApi.pageComments(props.docId, props.pageIndex); pageCommentsList.value = res.data||[] }
  catch(e) { console.error(e) }
}
async function submitQuickComment() {
  if (!quickComment.value.trim()) return
  submitting.value = true
  try {
    await commentApi.createPageComment(props.docId, { content: quickComment.value.trim(), page_index: props.pageIndex })
    quickComment.value = ''
    loadPageComments()
    ElMessage.success('评论成功')
  } catch(e) { console.error(e) }
  finally { submitting.value = false }
}
function formatTime(s) {
  if(!s)return ''
  const d=new Date(s), now=new Date(), diff=now-d
  if(diff<60000)return '刚刚'
  if(diff<3600000)return Math.floor(diff/60000)+'分钟前'
  if(diff<86400000)return Math.floor(diff/3600000)+'小时前'
  return d.toLocaleDateString()
}
onMounted(() => { document.addEventListener('click', onDocClick); loadHighlights() })
onBeforeUnmount(() => { document.removeEventListener('click', onDocClick) })
watch(() => props.pageIndex, () => { loadHighlights(); selectionToolbar.value.visible=false; contextMenu.value.visible=false })
</script>

<style scoped>
.slide-viewer{position:relative;user-select:text}
.slide-page-container{position:relative;box-shadow:0 2px 12px rgba(0,0,0,.15);border-radius:4px;overflow:hidden}
.slide-image{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:fill;pointer-events:none;z-index:1}
.highlights-layer{position:absolute;top:0;left:0;width:100%;height:100%;z-index:2;pointer-events:none}
.highlight-rect{position:absolute;border-radius:2px;pointer-events:auto;cursor:pointer;transition:opacity .2s}
.highlight-rect:hover{opacity:.6}
.text-overlay{position:absolute;top:0;left:0;width:100%;height:100%;z-index:3;pointer-events:auto}
.text-block{position:absolute;color:transparent;cursor:text;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;user-select:text;-webkit-user-select:text}
.text-block::selection{background:rgba(59,130,246,.3);color:transparent}
.selection-toolbar{position:absolute;z-index:100;display:flex;gap:4px;padding:4px 8px;background:#fff;border-radius:6px;box-shadow:0 2px 12px rgba(0,0,0,.2)}
.context-menu{position:absolute;z-index:100;background:#fff;border-radius:6px;box-shadow:0 4px 16px rgba(0,0,0,.15);min-width:160px;padding:4px 0}
.context-menu-item{padding:8px 16px;cursor:pointer;font-size:13px;color:#333}
.context-menu-item:hover{background:#f5f5f5}
.selected-text-preview{margin-bottom:12px;padding:8px 12px;background:#fff8e1;border-left:3px solid #ffc107;border-radius:4px}
.page-comments-sidebar{position:absolute;top:0;right:-360px;width:340px;height:100%;background:#fff;border-left:1px solid #e8e8e8;box-shadow:4px 0 12px rgba(0,0,0,.08);z-index:50;display:flex;flex-direction:column}
.sidebar-header{display:flex;align-items:center;justify-content:space-between;padding:12px 16px;border-bottom:1px solid #e8e8e8;font-weight:600;font-size:14px}
.sidebar-body{flex:1;overflow-y:auto;padding:12px}
.comment-item{padding:10px 0;border-bottom:1px solid #f0f0f0}
.comment-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.comment-user{font-weight:600;font-size:13px;color:#333}
.comment-time{font-size:11px;color:#999}
.comment-selection{font-size:12px;color:#e6a700;background:#fff8e1;padding:4px 8px;border-radius:4px;margin-bottom:6px}
.comment-content{font-size:13px;color:#333;line-height:1.5}
.no-comments{text-align:center;padding:40px 0;color:#999;font-size:13px}
.sidebar-footer{padding:12px;border-top:1px solid #e8e8e8}
</style>