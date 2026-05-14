import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import router from './router'
import App from './App.vue'
import './styles/main.css'

// 全局修复 fabric.js textBaseline 兼容性问题
// fabric 内部使用了 'alphabetical'（拼写错误），标准值为 'alphabetic'
// 通过 hook Canvas context 的 setter，在赋值时自动修正，从根源消除警告
const _origTBDesc = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, 'textBaseline')
if (_origTBDesc && _origTBDesc.set) {
  Object.defineProperty(CanvasRenderingContext2D.prototype, 'textBaseline', {
    get: _origTBDesc.get,
    set(value) { _origTBDesc.set.call(this, value === 'alphabetical' ? 'alphabetic' : value) },
    configurable: true
  })
}

const app = createApp(App)

// 注册所有Element Plus图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { size: 'default', locale: undefined })

app.mount('#app')