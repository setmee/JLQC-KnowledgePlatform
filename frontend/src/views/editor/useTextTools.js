import { ref, reactive } from 'vue'

export function useTextTools(getCanvas) {
  const showTextToolbar = ref(false)
  const textStyle = reactive({
    fontFamily: 'Microsoft YaHei', fontSize: 24, fontWeight: 'normal',
    fontStyle: 'normal', underline: false, linethrough: false, fill: '#000000', textAlign: 'left'
  })

  function checkTextSelection() {
    const canvas = getCanvas()
    if (!canvas) return
    const obj = canvas.getActiveObject()
    showTextToolbar.value = !!(obj && (obj.type === 'i-text' || obj.type === 'textbox'))
  }

  function updateTextStyleFromSelection() { checkTextSelection() }

  function applyTextStyle() {
    const canvas = getCanvas()
    if (!canvas) return
    const obj = canvas.getActiveObject()
    if (obj && (obj.type === 'i-text' || obj.type === 'textbox')) {
      obj.set({ fontFamily: textStyle.fontFamily, fontSize: textStyle.fontSize, fontWeight: textStyle.fontWeight, fontStyle: textStyle.fontStyle, underline: textStyle.underline, linethrough: textStyle.linethrough, fill: textStyle.fill, textAlign: textStyle.textAlign })
      canvas.renderAll()
    }
  }

  function toggleBold() { textStyle.fontWeight = textStyle.fontWeight === 'bold' ? 'normal' : 'bold'; applyTextStyle() }
  function toggleItalic() { textStyle.fontStyle = textStyle.fontStyle === 'italic' ? 'normal' : 'italic'; applyTextStyle() }
  function toggleUnderline() { textStyle.underline = !textStyle.underline; applyTextStyle() }
  function toggleLinethrough() { textStyle.linethrough = !textStyle.linethrough; applyTextStyle() }
  function setTextAlign(align) { textStyle.textAlign = align; applyTextStyle() }

  return { showTextToolbar, textStyle, checkTextSelection, updateTextStyleFromSelection, applyTextStyle, toggleBold, toggleItalic, toggleUnderline, toggleLinethrough, setTextAlign }
}