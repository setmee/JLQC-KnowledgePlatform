<template>
  <div class="comment-panel">
    <!-- 头部 -->
    <div class="panel-header">
      <span class="header-title">
        <el-icon><ChatDotRound /></el-icon>
        评论
        <el-tag size="small" type="info" round>{{ comments.length }}</el-tag>
      </span>
      <span class="header-page">第 {{ pageIndex + 1 }} 页</span>
    </div>

    <!-- 评论列表 -->
    <div class="comment-list" v-loading="loading">
      <div v-if="comments.length === 0" class="empty-tip">
        <el-icon :size="32" color="#ccc"><ChatLineSquare /></el-icon>
        <p>当前页暂无评论</p>
        <p class="sub">选中对象或直接发表评论</p>
      </div>

      <div v-for="comment in comments" :key="comment.id" class="comment-item"
           :class="{ 'comment-highlight': highlightCommentId === comment.id }">
        <!-- 对象评论标识 -->
        <div v-if="comment.comment_type === 'object' && comment.object_snapshot" class="object-badge">
          <!-- 图片缩略图 -->
          <div v-if="comment.object_snapshot.type === 'image' && comment.object_snapshot.src" class="object-thumb">
            <img :src="comment.object_snapshot.src" alt="图片评论" />
          </div>
          <template v-else>
            <el-tag size="small" :type="comment.object_snapshot.type === 'image' ? 'success' : 'primary'" effect="plain">
              <el-icon><Document /></el-icon>
              文本
            </el-tag>
            <span class="object-summary">
              {{ truncateText(comment.object_snapshot.text || '', 20) }}
            </span>
          </template>
        </div>

        <!-- 划词评论标识 -->
        <div v-if="comment.comment_type === 'selection' && comment.selection_data" class="object-badge">
          <el-tag size="small" type="warning" effect="plain">
            <el-icon><Highlight /></el-icon>
            划词
          </el-tag>
          <span class="object-summary">
            {{ truncateText(comment.selection_data.selected_text || '', 20) }}
          </span>
        </div>

        <!-- 评论主体 -->
        <div class="comment-body">
          <div class="comment-meta">
            <el-avatar :size="28" style="background: #e0e0e0; flex-shrink: 0; font-size: 12px">
              {{ (comment.user_name || '匿')[0] }}
            </el-avatar>
            <span class="comment-user">{{ comment.user_name }}</span>
            <span class="comment-time">{{ formatTime(comment.created_at) }}</span>
            <el-tag v-if="comment.is_pinned" type="warning" size="small">置顶</el-tag>
          </div>
          <div class="comment-content">{{ comment.content }}</div>
          <div class="comment-actions">
            <el-button link size="small" @click="openReply(comment)">
              <el-icon><ChatDotRound /></el-icon> 回复
            </el-button>
            <el-button v-if="authStore.isAdmin" link size="small" @click="togglePin(comment)">
              {{ comment.is_pinned ? '取消置顶' : '置顶' }}
            </el-button>
            <el-button v-if="canDelete(comment)" link size="small" style="color: #f56c6c" @click="delComment(comment)">
              删除
            </el-button>
          </div>

          <!-- 回复输入 -->
          <div v-if="replyingTo === comment.id" class="reply-input">
            <el-input v-model="replyContent" size="small" :placeholder="`回复 ${comment.user_name}...`" maxlength="500" />
            <div class="reply-btns">
              <el-button size="small" @click="replyingTo = null">取消</el-button>
              <el-button type="primary" size="small" @click="submitReply(comment)">回复</el-button>
            </div>
          </div>

          <!-- 子评论 -->
          <div v-if="comment.replies && comment.replies.length" class="replies">
            <div v-for="reply in comment.replies" :key="reply.id" class="reply-item">
              <div class="reply-meta">
                <span class="reply-user">{{ reply.user_name }}</span>
                <span v-if="reply.reply_to_name" class="reply-to">回复 {{ reply.reply_to_name }}</span>
                <span class="reply-time">{{ formatTime(reply.created_at) }}</span>
              </div>
              <div class="reply-content">{{ reply.content }}</div>
              <div class="reply-actions">
                <el-button link size="small" @click="openReply(comment, reply)">回复</el-button>
                <el-button v-if="canDelete(reply)" link size="small" style="color: #f56c6c" @click="delComment(reply)">删除</el-button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 底部输入区 -->
    <div class="comment-input-area">
      <!-- 选中对象提示 -->
      <div v-if="selectedObject" class="selected-object-tip">
        <div class="tip-content">
          <div v-if="selectedObject.type === 'image' && selectedObject.src" class="tip-thumb">
            <img :src="selectedObject.src" alt="缩略图" />
          </div>
          <el-tag size="small" closable @close="$emit('clear-selection')">
            <el-icon v-if="selectedObject.type === 'image'"><Picture /></el-icon>
            <el-icon v-else><Document /></el-icon>
            {{ selectedObject.type === 'image' ? '图片对象' : truncateText(selectedObject.selectedText || selectedObject.text || '文本对象', 15) }}
          </el-tag>
        </div>
      </div>
      <el-input
        v-model="newComment"
        type="textarea"
        :rows="2"
        :placeholder="selectedObject ? `对选中的${selectedObject.type === 'image' ? '图片' : '文本'}发表评论...` : '写下你的评论...'"
        maxlength="500"
        show-word-limit
      />
      <el-button
        type="primary"
        size="small"
        :disabled="!newComment.trim()"
        @click="submitComment"
        style="margin-top: 8px; width: 100%"
      >
        发表评论
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useAuthStore } from '../stores/auth'
import { commentApi } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps({
  documentId: { type: [Number, String], required: true },
  pageIndex: { type: Number, default: 0 },
  selectedObject: { type: Object, default: null },
  highlightCommentId: { type: Number, default: null },
})
const emit = defineEmits(['clear-selection', 'comment-added'])

const authStore = useAuthStore()
const loading = ref(false)
const comments = ref([])
const newComment = ref('')
const replyingTo = ref(null)
const replyContent = ref('')
const replyToName = ref('')

// ─── WebSocket 实时推送 ───
let ws = null
let wsHeartbeat = null

function connectWs() {
  if (ws) return
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/ws/comments/${props.documentId}`)
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data)
      if (msg.type === 'new_comment') {
        // 如果是当前页的评论，加入列表
        const c = msg.comment
        if (c.page_index === props.pageIndex) {
          // 避免重复（自己发的评论已经通过 loadComments 刷新）
          const exists = comments.value.some(x => x.id === c.id)
          if (!exists) {
            comments.value.unshift({ ...c, replies: [] })
          }
        }
      }
    } catch (e) { /* ignore */ }
  }
  ws.onclose = () => {
    ws = null
    clearInterval(wsHeartbeat)
    // 自动重连（5秒后）
    setTimeout(connectWs, 5000)
  }
  // 心跳保活
  wsHeartbeat = setInterval(() => {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send('ping')
  }, 30000)
}

// 监听页码变化，重新加载评论
watch(() => props.pageIndex, () => { loadComments() }, { immediate: true })

onMounted(() => { connectWs() })
onUnmounted(() => {
  if (ws) { ws.close(); ws = null }
  clearInterval(wsHeartbeat)
})

async function loadComments() {
  loading.value = true
  try {
    const res = await commentApi.pageComments(props.documentId, props.pageIndex)
    comments.value = res.data || []
  } catch (e) { console.error(e) }
  finally { loading.value = false }
}

function formatTime(t) {
  if (!t) return ''
  const d = new Date(t)
  const now = new Date()
  const diff = (now - d) / 1000
  if (diff < 60) return '刚刚'
  if (diff < 3600) return Math.floor(diff / 60) + '分钟前'
  if (diff < 86400) return Math.floor(diff / 3600) + '小时前'
  return d.toLocaleDateString('zh-CN')
}

function truncateText(text, max) {
  if (!text) return ''
  return text.length > max ? text.substring(0, max) + '...' : text
}

async function submitComment() {
  if (!newComment.value.trim()) return
  try {
    if (props.selectedObject) {
      // 对象评论
      await commentApi.createObjectComment(props.documentId, {
        content: newComment.value.trim(),
        page_index: props.pageIndex,
        object_index: props.selectedObject.index,
        object_snapshot: {
          type: props.selectedObject.type,
          text: props.selectedObject.selectedText || props.selectedObject.text || '',
          src: props.selectedObject.src || '',
          width: props.selectedObject.width,
          height: props.selectedObject.height,
        }
      })
    } else {
      // 页面评论
      await commentApi.createPageComment(props.documentId, {
        content: newComment.value.trim(),
        page_index: props.pageIndex,
      })
    }
    ElMessage.success('评论成功')
    newComment.value = ''
    emit('clear-selection')
    emit('comment-added')
    loadComments()
  } catch (e) { console.error(e) }
}

function openReply(comment, reply = null) {
  replyingTo.value = comment.id
  replyToName.value = reply ? reply.user_name : comment.user_name
  replyContent.value = ''
}

async function submitReply(comment) {
  if (!replyContent.value.trim()) return
  try {
    await commentApi.create(props.documentId, {
      content: replyContent.value.trim(),
      parent_id: comment.id,
      reply_to_name: replyToName.value
    })
    ElMessage.success('回复成功')
    replyingTo.value = null
    replyContent.value = ''
    loadComments()
  } catch (e) { console.error(e) }
}

function canDelete(comment) {
  return authStore.isAdmin || comment.user_id === authStore.userInfo?.id
}

async function delComment(comment) {
  try {
    await ElMessageBox.confirm('确定删除此评论？', '确认', { type: 'warning' })
    await commentApi.delete(comment.id)
    ElMessage.success('已删除')
    loadComments()
  } catch (e) { /* cancelled */ }
}

async function togglePin(comment) {
  try {
    await commentApi.togglePin(comment.id)
    loadComments()
  } catch (e) { console.error(e) }
}

// 暴露刷新方法
defineExpose({ loadComments })
</script>

<style scoped>
.comment-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
  border-left: 1px solid #e8e8e8;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid #e8e8e8;
  background: #fafafa;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 500;
}

.header-page {
  font-size: 13px;
  color: #999;
}

.comment-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.empty-tip {
  text-align: center;
  padding: 40px 20px;
  color: #bbb;
}
.empty-tip p { margin: 8px 0 0; font-size: 14px; }
.empty-tip .sub { font-size: 12px; color: #ccc; }

.comment-item {
  padding: 10px 16px;
  border-bottom: 1px solid #f0f0f0;
  transition: background 0.2s;
}
.comment-item:hover { background: #fafafa; }
.comment-item.comment-highlight { background: #fff8e6; }

.object-badge {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}
.object-thumb {
  width: 80px;
  height: 56px;
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid #eee;
  flex-shrink: 0;
}
.object-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  background: #fafafa;
}
.object-summary {
  font-size: 12px;
  color: #666;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.comment-body { }

.comment-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}
.comment-user { font-weight: 500; font-size: 13px; }
.comment-time { color: #999; font-size: 12px; }

.comment-content {
  font-size: 14px;
  color: #333;
  line-height: 1.6;
  word-break: break-all;
  margin: 4px 0;
}

.comment-actions {
  display: flex;
  gap: 8px;
}

.reply-input {
  margin-top: 6px;
}
.reply-btns {
  display: flex;
  justify-content: flex-end;
  gap: 4px;
  margin-top: 4px;
}

.replies {
  margin-top: 6px;
  background: #f9f9f9;
  border-radius: 4px;
  padding: 6px 10px;
}

.reply-item {
  padding: 4px 0;
  border-bottom: 1px solid #f0f0f0;
}
.reply-item:last-child { border-bottom: none; }

.reply-meta {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
}
.reply-user { font-weight: 500; }
.reply-to { color: #999; }
.reply-time { color: #bbb; }
.reply-content { font-size: 13px; color: #333; margin: 2px 0; }
.reply-actions { display: flex; gap: 8px; }

.comment-input-area {
  padding: 12px 16px;
  border-top: 1px solid #e8e8e8;
  background: #fafafa;
}

.selected-object-tip {
  margin-bottom: 6px;
}
.tip-content {
  display: flex;
  align-items: center;
  gap: 8px;
}
.tip-thumb {
  width: 48px;
  height: 36px;
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid #eee;
  flex-shrink: 0;
}
.tip-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  background: #fafafa;
}
</style>
