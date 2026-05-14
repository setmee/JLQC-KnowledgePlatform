/**
 * useShortcuts - 键盘快捷键处理
 */
import { fabric } from 'fabric'

export function useShortcuts(getCanvas) {
  function handleKeyDown(e) {
    const canvas = getCanvas()
    if (!canvas) return

    // Delete / Backspace 删除选中对象
    if ((e.key === 'Delete' || e.key === 'Backspace') && !e.target.closest('input, textarea, [contenteditable]')) {
      const active = canvas.getActiveObjects()
      if (active && active.length > 0) {
        active.forEach(obj => canvas.remove(obj))
        canvas.discardActiveObject()
        canvas.renderAll()
      }
    }

    // Ctrl+A 全选
    if ((e.ctrlKey || e.metaKey) && e.key === 'a' && !e.target.closest('input, textarea, [contenteditable]')) {
      e.preventDefault()
      canvas.discardActiveObject()
      const sel = new fabric.ActiveSelection(canvas.getObjects(), { canvas })
      canvas.setActiveObject(sel)
      canvas.requestRenderAll()
    }

    // Ctrl+Z 撤销（基础占位）
    // Ctrl+C / Ctrl+V 复制粘贴（基础占位）
  }

  return { handleKeyDown }
}