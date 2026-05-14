import { ref } from 'vue'
import { fabric } from 'fabric'

export function useShapes(getCanvas) {
  const shapeColor = ref('#4a90d9')

  function addRect() {
    const c = getCanvas(); if (!c) return
    const rect = new fabric.Rect({ left: 100, top: 100, width: 150, height: 100, fill: shapeColor.value, rx: 4, ry: 4 })
    c.add(rect); c.renderAll()
  }

  function addCircle() {
    const c = getCanvas(); if (!c) return
    const circle = new fabric.Circle({ left: 150, top: 150, radius: 50, fill: shapeColor.value })
    c.add(circle); c.renderAll()
  }

  function addTriangle() {
    const c = getCanvas(); if (!c) return
    const tri = new fabric.Triangle({ left: 200, top: 200, width: 100, height: 100, fill: shapeColor.value })
    c.add(tri); c.renderAll()
  }

  function addLine() {
    const c = getCanvas(); if (!c) return
    const line = new fabric.Line([50, 50, 200, 200], { stroke: shapeColor.value, strokeWidth: 2 })
    c.add(line); c.renderAll()
  }

  function addStar() {
    const c = getCanvas(); if (!c) return
    const points = []
    for (let i = 0; i < 5; i++) {
      const outerAngle = (i * 72 - 90) * Math.PI / 180
      const innerAngle = ((i * 72) + 36 - 90) * Math.PI / 180
      points.push({ x: Math.cos(outerAngle) * 50, y: Math.sin(outerAngle) * 50 })
      points.push({ x: Math.cos(innerAngle) * 25, y: Math.sin(innerAngle) * 25 })
    }
    const star = new fabric.Polygon(points, { left: 150, top: 150, fill: shapeColor.value })
    c.add(star); c.renderAll()
  }

  return { shapeColor, addRect, addCircle, addTriangle, addLine, addStar }
}