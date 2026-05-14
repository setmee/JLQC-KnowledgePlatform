/**
 * useShapes - 形状工具（矩形、圆形、三角形、线条）
 */
import { fabric } from 'fabric'

export function useShapes(getCanvas) {
  let isDrawing = false
  let currentShape = null
  let startPoint = null

  function startDrawShape(type, options = {}) {
    const canvas = getCanvas()
    if (!canvas) return
    canvas.selection = false
    canvas.defaultCursor = 'crosshair'

    const fillColor = options.fill || 'transparent'
    const strokeColor = options.stroke || '#333333'
    const strokeWidth = options.strokeWidth || 2

    canvas.on('mouse:down', (e) => {
      if (isDrawing) return
      isDrawing = true
      const pointer = canvas.getPointer(e.e)
      startPoint = { x: pointer.x, y: pointer.y }

      switch (type) {
        case 'rect':
          currentShape = new fabric.Rect({
            left: startPoint.x, top: startPoint.y,
            width: 0, height: 0,
            fill: fillColor, stroke: strokeColor, strokeWidth,
            selectable: true
          })
          break
        case 'circle':
          currentShape = new fabric.Ellipse({
            left: startPoint.x, top: startPoint.y,
            rx: 0, ry: 0,
            fill: fillColor, stroke: strokeColor, strokeWidth,
            selectable: true
          })
          break
        case 'triangle':
          currentShape = new fabric.Triangle({
            left: startPoint.x, top: startPoint.y,
            width: 0, height: 0,
            fill: fillColor, stroke: strokeColor, strokeWidth,
            selectable: true
          })
          break
        case 'line':
          currentShape = new fabric.Line(
            [startPoint.x, startPoint.y, startPoint.x, startPoint.y],
            { stroke: strokeColor, strokeWidth, selectable: true }
          )
          break
      }
      if (currentShape) canvas.add(currentShape)
    })

    canvas.on('mouse:move', (e) => {
      if (!isDrawing || !currentShape || !startPoint) return
      const pointer = canvas.getPointer(e.e)
      const w = pointer.x - startPoint.x
      const h = pointer.y - startPoint.y

      if (type === 'rect' || type === 'triangle') {
        currentShape.set({
          width: Math.abs(w), height: Math.abs(h),
          left: w < 0 ? pointer.x : startPoint.x,
          top: h < 0 ? pointer.y : startPoint.y
        })
      } else if (type === 'circle') {
        currentShape.set({
          rx: Math.abs(w) / 2, ry: Math.abs(h) / 2,
          left: w < 0 ? pointer.x : startPoint.x,
          top: h < 0 ? pointer.y : startPoint.y
        })
      } else if (type === 'line') {
        currentShape.set({ x2: pointer.x, y2: pointer.y })
      }
      canvas.renderAll()
    })

    canvas.on('mouse:up', () => {
      if (!isDrawing) return
      isDrawing = false
      canvas.selection = true
      canvas.defaultCursor = 'default'
      canvas.setActiveObject(currentShape)
      currentShape = null
      startPoint = null
      // Remove listeners after drawing one shape
      stopDrawShape()
    })
  }

  function stopDrawShape() {
    const canvas = getCanvas()
    if (!canvas) return
    canvas.off('mouse:down')
    canvas.off('mouse:move')
    canvas.off('mouse:up')
    canvas.selection = true
    canvas.defaultCursor = 'default'
    isDrawing = false
    currentShape = null
  }

  return { startDrawShape, stopDrawShape }
}