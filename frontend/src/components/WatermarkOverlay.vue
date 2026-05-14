<template>
  <div class="watermark-overlay" ref="watermarkRef"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  text: { type: String, default: '' },
  opacity: { type: Number, default: 0.12 }
})

const watermarkRef = ref(null)
let observer = null

function generateWatermark() {
  if (!watermarkRef.value) return
  const text = props.text || '水印'
  const canvas = document.createElement('canvas')
  canvas.width = 340
  canvas.height = 200
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.font = '16px Arial'
  ctx.fillStyle = `rgba(0, 0, 0, ${props.opacity})`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.translate(canvas.width / 2, canvas.height / 2)
  ctx.rotate((-25 * Math.PI) / 180)
  ctx.fillText(text, 0, 0)
  const url = canvas.toDataURL()
  watermarkRef.value.style.backgroundImage = `url(${url})`
  watermarkRef.value.style.backgroundRepeat = 'repeat'
  watermarkRef.value.style.pointerEvents = 'none'
}

onMounted(() => {
  generateWatermark()
  // Re-apply if DOM changes
  observer = new MutationObserver(() => generateWatermark())
  observer.observe(watermarkRef.value, { attributes: true, childList: true })
})

onBeforeUnmount(() => {
  if (observer) observer.disconnect()
})

watch(() => props.text, generateWatermark)
</script>

<style scoped>
.watermark-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  z-index: 9999;
  pointer-events: none;
}
</style>