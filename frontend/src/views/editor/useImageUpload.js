import { fabric } from 'fabric'

export function useImageUpload(getCanvas) {

  function handleImageUpload(e) {
    const canvas = getCanvas()
    if (!canvas || !e?.target?.files?.[0]) return

    const file = e.target.files[0]
    const reader = new FileReader()
    reader.onload = function (evt) {
      fabric.Image.fromURL(evt.target.result, function (img) {
        const maxW = 600
        const maxH = 400
        const scale = Math.min(maxW / img.width, maxH / img.height, 1)
        img.scale(scale)
        img.set({ left: 100, top: 100 })
        canvas.add(img)
        canvas.renderAll()
      })
    }
    reader.readAsDataURL(file)
    e.target.value = ''
  }

  return { handleImageUpload }
}