import { ref } from 'vue'
import { fabric } from 'fabric'

export function useTable(getCanvas) {
  const showTableDialog = ref(false)
  const tableRows = ref(3)
  const tableCols = ref(3)
  const isEditingTable = ref(false)

  function insertTable() {
    const canvas = getCanvas()
    if (!canvas) return
    const rows = tableRows.value, cols = tableCols.value
    const cellW = 100, cellH = 32, totalW = cols * cellW, totalH = rows * cellH
    const group = []
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const rect = new fabric.Rect({ left: c * cellW, top: r * cellH, width: cellW, height: cellH, fill: 'transparent', stroke: '#333', strokeWidth: 1 })
        group.push(rect)
      }
    }
    const tableGroup = new fabric.Group(group, { left: 100, top: 100 })
    canvas.add(tableGroup)
    canvas.renderAll()
    showTableDialog.value = false
  }

  function handleTableDblClick() {}
  function exitTableEditing() { isEditingTable.value = false }

  return { showTableDialog, tableRows, tableCols, insertTable, handleTableDblClick, exitTableEditing, isEditingTable }
}