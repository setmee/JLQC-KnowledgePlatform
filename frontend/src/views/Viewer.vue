<template>
  <div class="viewer-container" :class="{ 'immersive': immersive }">
    <!-- 顶部栏（沉浸模式下隐藏） -->
    <div v-show="!immersive" class="viewer-header">
      <div class="header-left">
        <el-button @click="goBack"><el-icon><ArrowLeft /></el-icon> 返回</el-button>
        <h3 class="doc-title">{{ docTitle }}</h3>
        <el-tag type="success" size="small">OnlyOffice 原生渲染</el-tag>
      </div>
      <div class="header-right">
        <el-button @click="enterImmersive">
          <el-icon><FullScreen /></el-icon> 沉浸模式
        </el-button>
      </div>
    </div>

    <!-- 密码拦截 -->
    <div v-if="needPassword && !passwordVerified" class="password-gate">
      <el-card class="password-card">
        <h2>🔒 此文档已加密</h2>
        <p v-if="passwordSetterName" style="color: #909399; margin: 8px 0 4px; font-size: 13px;">
          由 <b>{{ passwordSetterName }}</b><span v-if="passwordSetAt"> 于 {{ formatTime(passwordSetAt) }}</span> 加密
        </p>
        <p style="color: #666; margin: 8px 0 20px;">请输入查看密码</p>
        <el-input v-model="inputPassword" placeholder="请输入查看密码" show-password @keyup.enter="verifyViewPassword" style="margin-bottom: 16px;" />
        <el-button type="primary" style="width: 100%;" :loading="verifying" @click="verifyViewPassword">确认</el-button>
        <el-button style="width: 100%; margin-top: 8px; margin-left: 0;" @click="goBack">返回</el-button>
      </el-card>
    </div>

    <!-- OnlyOffice 编辑器（全屏） -->
    <div v-show="!needPassword || passwordVerified" class="viewer-body">
      <OnlyOfficeEditor
        key="comment"
        :document-id="parseInt(docId)"
        mode="comment"
        @ready="onEditorReady"
      />
    </div>

    <!-- 沉浸模式浮动退出按钮 -->
    <transition name="fade">
      <div v-if="immersive" class="immersive-exit-bar">
        <el-button size="small" type="info" plain @click="exitImmersive">
          <el-icon><Close /></el-icon> 退出沉浸 (Esc)
        </el-button>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { documentApi } from '../api'
import { ElMessage } from 'element-plus'
import OnlyOfficeEditor from '../components/OnlyOfficeEditor.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const docId = route.params.id
const docTitle = ref('')
const immersive = ref(false)
const needPassword = ref(false)
const passwordVerified = ref(false)
const inputPassword = ref('')
const verifying = ref(false)
const passwordSetterName = ref('')
const passwordSetAt = ref('')

function formatTime(t) {
  if (!t) return ''
  return new Date(t).toLocaleString('zh-CN')
}

function goBack() {
  router.push('/documents')
}

function enterImmersive() {
  immersive.value = true
  document.body.style.overflow = 'hidden'
}

function exitImmersive() {
  immersive.value = false
  document.body.style.overflow = ''
}

function handleKeydown(e) {
  if (e.key === 'Escape' && immersive.value) {
    exitImmersive()
  }
}

function onEditorReady(editor) {
  console.log('[Viewer] OnlyOffice 编辑器就绪 (comment 模式)')
}

onMounted(async () => {
  document.addEventListener('keydown', handleKeydown)
  try {
    const res = await documentApi.get(docId)
    docTitle.value = res.data?.title || ''
    document.title = docTitle.value || '文档查看'
    // 检查是否需要查看密码（所有用户均需验证，包括管理员）
    if (res.data?.has_view_password) {
      passwordSetterName.value = res.data?.password_setter_name || ''
      passwordSetAt.value = res.data?.password_set_at || ''
      const key = `doc_view_${docId}`
      if (sessionStorage.getItem(key)) {
        passwordVerified.value = true
      } else {
        needPassword.value = true
      }
    }
  } catch (e) {
    console.error('[Viewer] 加载文档信息失败:', e)
  }
})

async function verifyViewPassword() {
  if (!inputPassword.value) {
    ElMessage.warning('请输入密码')
    return
  }
  verifying.value = true
  try {
    await documentApi.verifyPassword(docId, { password: inputPassword.value, type: 'view' })
    passwordVerified.value = true
    sessionStorage.setItem(`doc_view_${docId}`, '1')
  } catch (e) {
    ElMessage.error('密码错误')
  } finally {
    verifying.value = false
  }
}

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
  document.body.style.overflow = ''
})
</script>

<style scoped>
.viewer-container {
  height: calc(100vh - 100px);
  display: flex;
  flex-direction: column;
  background: #fff;
  border-radius: 4px;
  transition: all 0.3s ease;
}

/* 沉浸模式：占满视口 */
.viewer-container.immersive {
  height: 100vh;
  border-radius: 0;
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 9999;
}

.viewer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-bottom: 1px solid #e8e8e8;
  flex-shrink: 0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.doc-title {
  font-size: 16px;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 400px;
}

.viewer-body {
  flex: 1;
  overflow: hidden;
}

/* 密码拦截 */
.password-gate {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
.password-card {
  width: 380px;
  text-align: center;
}
.password-card h2 {
  margin: 0;
  font-size: 20px;
  color: #303133;
}

/* 沉浸模式退出按钮 */
.immersive-exit-bar {
  position: fixed;
  bottom: 24px;
  right: 24px;
  z-index: 10000;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.immersive-exit-bar:hover {
  opacity: 1;
}

/* 淡入淡出 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>