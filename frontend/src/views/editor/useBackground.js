/**
 * useBackground - 页面背景设置 composable
 */
import { ref } from 'vue'

export function useBackground(getCanvas, getPageContext) {
  const showBackgroundDialog = ref(false)
  const bgColorPick = ref('#ffffff')
  const bgTab = ref('image')
  const bgUploading = ref(false)
  const bgPageRange = ref('current')
  const bgPageNumbers = ref([])

  function openBackgroundDialog() {
    showBackgroundDialog.value = true
  }

  function applyBackgroundColor(color) {
    const canvas = getCanvas()
    if (!canvas) return
    const ctx = getPageContext()
    if (ctx && ctx.pages && ctx.pages.value) {
      const page = ctx.pages.value[ctx.currentPageIndex.value]
      if (page) page.backgroundColor = color
    }
    canvas.backgroundColor = color
    canvas.renderAll()
  }

  function clearBackground() {
    const canvas = getCanvas()
    if (!canvas) return
    canvas.backgroundColor = '#ffffff'
    canvas.renderAll()
  }

  function handleBgImageSelect(e) {
    const file = e.target?.files?.[0]
    if (!file) return
    bgUploading.value = true
    const reader = new FileReader()
    reader.onload = (ev) => {
      const canvas = getCanvas()
      if (canvas) {
        fabric.Image.fromURL(ev.target.result, (img) => {
          canvas.setBackgroundImage(img, canvas.renderAll.bind(canvas), {
            scaleX: canvas.width / img.width,
            scaleY: canvas.height / img.height
          })
          bgUploading.value = false
        })
      }
    }
    reader.readAsDataURL(file)
  }

  function applyPageNumbers() {
    // 页码应用逻辑 - stub
    console.log('[useBackground] applyPageNumbers called')
  }

  function clearPageNumbers() {
    console.log('[useBackground] clearPageNumbers called')
  }

  return {
    showBackgroundDialog, bgColorPick, bgTab, bgUploading,
    bgPageRange, bgPageNumbers,
    openBackgroundDialog, applyBackgroundColor, clearBackground, handleBgImageSelect,
    applyPageNumbers, clearPageNumbers
  }
}