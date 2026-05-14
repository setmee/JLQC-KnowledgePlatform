import { ref } from 'vue'

export function usePageLinks(getCanvas, pages) {
  const showPageLinkDialog = ref(false)
  const linkTargetPage = ref(null)

  function createPageLink(targetPageIndex) {
    linkTargetPage.value = targetPageIndex
    showPageLinkDialog.value = false
  }

  function openPageLinkDialog() {
    showPageLinkDialog.value = true
  }

  function handlePageLinkClick(obj) {
    if (obj?.pageLinkTarget !== undefined && linkTargetPage.value !== null) {
      return linkTargetPage.value
    }
    return null
  }

  return { showPageLinkDialog, linkTargetPage, createPageLink, openPageLinkDialog, handlePageLinkClick }
}