/**
 * usePages - 多页面管理（缩略图、切换、新增、删除、移动）
 */
import { ref, reactive } from 'vue'
import { fabric } from 'fabric'

const CANVAS_W = 1280
const CANVAS_H = 720

export function usePages(getCanvas) {
  const pages = reactive([])
  const currentPageIndex = ref(0)
  const thumbRefs = {}

  function setThumbRef(el, index) {
    if (el) thumbRefs[index] = el
  }

  function saveCurrentPage() {
    const canvas = getCanvas()
    if (!canvas || !pages[currentPageIndex.value]) return
    pages[currentPageIndex.value].data = canvas.toJSON(['selectable', 'evented', 'tocId', 'pageLinkId', 'isPageNumber'])
  }

  async function loadPage(index) {
    const canvas = getCanvas()
    if (!canvas || !pages[index]) return
    canvas.clear()
    canvas.backgroundColor = '#ffffff'
    if (pages[index].data && pages[index].data.objects && pages[index].data.objects.length > 0) {
      await new Promise(resolve => {
        canvas.loadFromJSON(pages[index].data, () => {
          canvas.renderAll()
          resolve()
        })
      })
    } else {
      canvas.renderAll()
    }
    currentPageIndex.value = index
  }

  async function switchToPage(index) {
    if (index === currentPageIndex.value) return
    saveCurrentPage()
    await loadPage(index)
    updateThumbnail(index)
  }

  async function addPage() {
    saveCurrentPage()
    pages.push({ data: null })
    currentPageIndex.value = pages.length - 1
    await loadPage(currentPageIndex.value)
  }

  async function deletePage() {
    if (pages.length <= 1) return
    pages.splice(currentPageIndex.value, 1)
    const idx = Math.min(currentPageIndex.value, pages.length - 1)
    await loadPage(idx)
  }

  async function movePage(dir) {
    const from = currentPageIndex.value
    const to = from + dir
    if (to < 0 || to >= pages.length) return
    saveCurrentPage()
    const tmp = pages[from]
    pages[from] = pages[to]
    pages[to] = tmp
    currentPageIndex.value = to
    await loadPage(to)
  }

  function updateThumbnail(index) {
    const canvas = getCanvas()
    const thumbEl = thumbRefs[index]
    if (!canvas || !thumbEl) return
    try {
      const ctx = thumbEl.getContext('2d')
      ctx.clearRect(0, 0, 140, 79)
      const dataUrl = canvas.toDataURL({ format: 'png', multiplier: 140 / CANVAS_W })
      const img = new Image()
      img.onload = () => { ctx.drawImage(img, 0, 0, 140, 79) }
      img.src = dataUrl
    } catch (e) { /* tainted canvas */ }
  }

  async function refreshAllThumbnails() {
    const canvas = getCanvas()
    if (!canvas) return
    saveCurrentPage()
    for (let i = 0; i < pages.length; i++) {
      if (i !== currentPageIndex.value) await loadPage(i)
      updateThumbnail(i)
    }
    await loadPage(currentPageIndex.value)
  }

  function refreshPageNumbers() {
    const canvas = getCanvas()
    if (!canvas) return
    canvas.getObjects().filter(o => o.isPageNumber).forEach(o => canvas.remove(o))
    canvas.renderAll()
  }

  return {
    pages, currentPageIndex, setThumbRef,
    saveCurrentPage, loadPage, switchToPage,
    addPage, deletePage, movePage,
    updateThumbnail, refreshAllThumbnails, refreshPageNumbers
  }
}