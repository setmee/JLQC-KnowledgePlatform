import { ref } from 'vue'
import { fabric } from 'fabric'
import { ElMessage } from 'element-plus'

export function useLinks(getCanvas) {
  const showLinkDialog = ref(false)
  const linkDialogTab = ref('url')
  const linkUrlInput = ref('')
  const linkTextInput = ref('')
  const selectedPdfFile = ref(null)
  const pdfFileList = ref([])
  const pdfUploading = ref(false)

  function addLink() {
    showLinkDialog.value = true
    linkDialogTab.value = 'url'
  }

  function resetLinkDialog() {
    linkUrlInput.value = ''
    linkTextInput.value = ''
    selectedPdfFile.value = null
    pdfFileList.value = []
    pdfUploading.value = false
  }

  function handlePdfFileChange(file) {
    selectedPdfFile.value = file
    pdfFileList.value = [file]
  }

  function handlePdfFileRemove() {
    selectedPdfFile.value = null
    pdfFileList.value = []
  }

  function confirmInsertLink() {
    const canvas = getCanvas()
    if (!canvas || !linkUrlInput.value) return

    const text = linkTextInput.value || linkUrlInput.value
    const linkObj = new fabric.Textbox(text, {
      left: 100,
      top: 100,
      fontSize: 16,
      fill: '#409EFF',
      underline: true,
      cursorPointer: true,
      linkUrl: linkUrlInput.value
    })
    canvas.add(linkObj)
    canvas.renderAll()
    showLinkDialog.value = false
    resetLinkDialog()
  }

  async function confirmInsertPdf() {
    // PDF insertion placeholder - requires backend upload support
    ElMessage.info('PDF插入功能开发中')
    showLinkDialog.value = false
    resetLinkDialog()
  }

  return {
    showLinkDialog, linkDialogTab, linkUrlInput, linkTextInput,
    selectedPdfFile, pdfFileList, pdfUploading,
    addLink, resetLinkDialog, handlePdfFileChange, handlePdfFileRemove,
    confirmInsertLink, confirmInsertPdf
  }
}