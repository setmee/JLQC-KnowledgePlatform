/**
 * useTocTabs.js - 目录页签管理
 *
 * 功能：
 * - 插入/编辑/删除目录页签（TOC Tabs）
 * - 目录以 HTML 覆盖层形式渲染（非 fabric 对象），数据存储在文档顶层
 * - 页码范围管理，防止重叠
 * - 支持横向/纵向布局
 * - 焦点状态计算（查看模式）
 */
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'

// 默认颜色方案
const DEFAULT_FOCUS_COLOR = '#409EFF'
const DEFAULT_NORMAL_COLOR = '#909399'

export function useTocTabs() {
  // 目录数据（文档顶层）
  const tocTabs = ref([])

  // 对话框状态
  const showTocInsertDialog = ref(false)
  const showTocEditDialog = ref(false)
  const showTocSettingDialog = ref(false)

  // 插入对话框数据
  const tocInsertCount = ref(5)
  const tocInsertDirection = ref('horizontal')

  // 编辑对话框数据
  const editingTocId = ref(null)
  const editingItemIndex = ref(null)
  const editForm = ref({
    title: '',
    startPage: 1,
    endPage: 1,
    fontSize: 14,
    focusColor: DEFAULT_FOCUS_COLOR,
    normalColor: DEFAULT_NORMAL_COLOR
  })

  // 设置对话框数据
  const settingTocId = ref(null)
  const settingForm = ref({
    direction: 'horizontal',
    itemCount: 5,
    xPct: 0,
    yPct: 0.9,
    wPct: 1,
    hPct: 0.09
  })

  // ========== 工具方法 ==========

  function generateId() {
    return 'toc_' + Date.now() + '_' + Math.random().toString(36).substring(2, 8)
  }

  /** 均分页码 */
  function distributePages(totalPages, count) {
    const items = []
    const perItem = Math.floor(totalPages / count)
    const remainder = totalPages % count
    let current = 1
    for (let i = 0; i < count; i++) {
      const extra = i < remainder ? 1 : 0
      const end = current + perItem + extra - 1
      items.push({
        title: `目录 ${i + 1}`,
        startPage: current,
        endPage: Math.min(end, totalPages),
        fontSize: 14,
        focusColor: DEFAULT_FOCUS_COLOR,
        normalColor: DEFAULT_NORMAL_COLOR
      })
      current = end + 1
    }
    return items
  }

  /** 计算某个 TOC 项的可用页码范围 */
  function getAvailableRange(tocId, itemIndex, totalPages) {
    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc || !toc.items) return { min: 1, max: totalPages }

    // 收集其他项的占用区间
    const occupied = toc.items
      .filter((_, i) => i !== itemIndex)
      .map(item => ({ start: item.startPage, end: item.endPage }))
      .filter(r => r.start != null && r.end != null)
      .sort((a, b) => a.start - b.start)

    const currentItem = toc.items[itemIndex]
    if (!currentItem) return { min: 1, max: totalPages }

    // 找左边界：比当前项 start 小的最大 end
    let minBound = 1
    for (const r of occupied) {
      if (r.end < currentItem.startPage) {
        minBound = Math.max(minBound, r.end + 1)
      }
    }

    // 找右边界：比当前项 end 大的最小 start
    let maxBound = totalPages
    for (const r of occupied) {
      if (r.start > currentItem.endPage) {
        maxBound = Math.min(maxBound, r.start - 1)
      }
    }

    return { min: minBound, max: maxBound }
  }

  /** 验证页码范围是否合法 */
  function validateRange(tocId, itemIndex, startPage, endPage, totalPages) {
    if (startPage < 1 || endPage > totalPages || startPage > endPage) return false

    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc) return false

    // 检查是否与其他项重叠
    for (let i = 0; i < toc.items.length; i++) {
      if (i === itemIndex) continue
      const item = toc.items[i]
      if (!item.startPage || !item.endPage) continue
      // 重叠检测
      if (startPage <= item.endPage && endPage >= item.startPage) {
        return false
      }
    }
    return true
  }

  // ========== 插入目录 ==========

  function openTocInsertDialog(totalPages) {
    if (totalPages < 2) {
      ElMessage.warning('至少需要2页才能插入目录')
      return
    }
    tocInsertCount.value = Math.min(5, totalPages)
    tocInsertDirection.value = 'horizontal'
    showTocInsertDialog.value = true
  }

  function confirmInsertToc(totalPages) {
    const count = tocInsertCount.value
    if (count < 2) {
      ElMessage.warning('目录数量至少为2')
      return
    }
    if (count > totalPages) {
      ElMessage.warning('目录数量不能超过总页数')
      return
    }

    const direction = tocInsertDirection.value
    const items = distributePages(totalPages, count)

    let position
    if (direction === 'horizontal') {
      position = { xPct: 0, yPct: 0.9, wPct: 1, hPct: 0.09 }
    } else {
      position = { xPct: 0, yPct: 0, wPct: 0.12, hPct: 1 }
    }

    const toc = {
      id: generateId(),
      direction,
      position,
      items
    }

    tocTabs.value.push(toc)
    showTocInsertDialog.value = false
    ElMessage.success(`已插入${count}项目录标签`)
    return toc
  }

  // ========== 编辑单项 ==========

  function openTocEditDialog(tocId, itemIndex) {
    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc || !toc.items[itemIndex]) return

    editingTocId.value = tocId
    editingItemIndex.value = itemIndex
    const item = toc.items[itemIndex]
    editForm.value = {
      title: item.title || '',
      startPage: item.startPage || 1,
      endPage: item.endPage || 1,
      fontSize: item.fontSize || 14,
      focusColor: item.focusColor || DEFAULT_FOCUS_COLOR,
      normalColor: item.normalColor || DEFAULT_NORMAL_COLOR
    }
    showTocEditDialog.value = true
  }

  function confirmEditTocItem(totalPages) {
    const tocId = editingTocId.value
    const itemIndex = editingItemIndex.value
    const { title, startPage, endPage, fontSize, focusColor, normalColor } = editForm.value

    if (!title.trim()) {
      ElMessage.warning('请输入目录标题')
      return false
    }

    if (!validateRange(tocId, itemIndex, startPage, endPage, totalPages)) {
      ElMessage.warning('页码范围与其他目录项重叠，请调整')
      return false
    }

    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc || !toc.items[itemIndex]) return false

    toc.items[itemIndex] = {
      ...toc.items[itemIndex],
      title: title.trim(),
      startPage,
      endPage,
      fontSize,
      focusColor,
      normalColor
    }

    showTocEditDialog.value = false
    ElMessage.success('目录项已更新')
    return true
  }

  // ========== TOC 设置 ==========

  function openTocSettingDialog(tocId, totalPages) {
    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc) return

    settingTocId.value = tocId
    settingForm.value = {
      direction: toc.direction,
      itemCount: toc.items.length,
      xPct: toc.position.xPct,
      yPct: toc.position.yPct,
      wPct: toc.position.wPct,
      hPct: toc.position.hPct
    }
    showTocSettingDialog.value = true
  }

  function confirmTocSetting(totalPages) {
    const tocId = settingTocId.value
    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc) return false

    const { direction, itemCount, xPct, yPct, wPct, hPct } = settingForm.value

    // 方向变更
    toc.direction = direction

    // 位置变更
    toc.position = { xPct, yPct, wPct, hPct }

    // 数量变更
    const oldCount = toc.items.length
    const newCount = itemCount

    if (newCount < oldCount) {
      // 减少项：移除末尾的
      toc.items = toc.items.slice(0, newCount)
    } else if (newCount > oldCount) {
      // 增加项：在最后一项之后追加
      const lastEnd = toc.items.length > 0 ? toc.items[toc.items.length - 1].endPage : 0
      for (let i = oldCount; i < newCount; i++) {
        // 检查还有没有剩余页
        if (lastEnd >= totalPages) {
          ElMessage.warning('没有足够的页码分配给新目录项')
          break
        }
        toc.items.push({
          title: `目录 ${i + 1}`,
          startPage: lastEnd + 1,
          endPage: totalPages,
          fontSize: 14,
          focusColor: DEFAULT_FOCUS_COLOR,
          normalColor: DEFAULT_NORMAL_COLOR
        })
      }
    }

    showTocSettingDialog.value = false
    ElMessage.success('目录设置已更新')
    return true
  }

  // ========== 删除 ==========

  function deleteTocTab(tocId) {
    const idx = tocTabs.value.findIndex(t => t.id === tocId)
    if (idx === -1) return
    tocTabs.value.splice(idx, 1)
    showTocSettingDialog.value = false
    ElMessage.success('目录已删除')
  }

  // ========== 页面增删处理 ==========

  function adjustForPageChange(newTotalPages) {
    for (const toc of tocTabs.value) {
      for (const item of toc.items) {
        if (item.endPage > newTotalPages) {
          item.endPage = newTotalPages
        }
        if (item.startPage > newTotalPages) {
          item.startPage = newTotalPages
        }
        if (item.startPage > item.endPage) {
          // 标记为需要用户修正
          item.startPage = item.endPage
        }
      }
      // 移除空项
      toc.items = toc.items.filter(item => item.startPage <= item.endPage)
    }
  }

  // ========== 焦点状态计算 ==========

  function getFocusItemIndex(tocId, currentPage /* 0-based */) {
    const toc = tocTabs.value.find(t => t.id === tocId)
    if (!toc) return -1
    const page = currentPage + 1 // 转 1-based
    return toc.items.findIndex(item => page >= item.startPage && page <= item.endPage)
  }

  function getItemColor(item, isFocus) {
    return isFocus ? (item.focusColor || DEFAULT_FOCUS_COLOR) : (item.normalColor || DEFAULT_NORMAL_COLOR)
  }

  // ========== 序列化 ==========

  function toJSONObject() {
    return JSON.parse(JSON.stringify(tocTabs.value))
  }

  function fromJSONObject(data) {
    if (Array.isArray(data)) {
      tocTabs.value = data
    } else {
      tocTabs.value = []
    }
  }

  return {
    // 数据
    tocTabs,

    // 对话框状态
    showTocInsertDialog,
    showTocEditDialog,
    showTocSettingDialog,

    // 插入
    tocInsertCount,
    tocInsertDirection,
    openTocInsertDialog,
    confirmInsertToc,

    // 编辑
    editingTocId,
    editingItemIndex,
    editForm,
    openTocEditDialog,
    confirmEditTocItem,

    // 设置
    settingForm,
    openTocSettingDialog,
    confirmTocSetting,
    deleteTocTab,

    // 工具
    getAvailableRange,
    validateRange,
    adjustForPageChange,
    getFocusItemIndex,
    getItemColor,

    // 序列化
    toJSONObject,
    fromJSONObject
  }
}