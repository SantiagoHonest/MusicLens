import { Dialog, Notify, Quasar } from 'quasar'
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import 'quasar/dist/quasar.css'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import App from './App.vue'
import { i18n } from './i18n'
import { router } from './router'
import './styles/app.scss'

createApp(App)
  .use(Quasar, { plugins: { Notify, Dialog }, config: { notify: { position: 'bottom-right', timeout: 3500 } } })
  .use(createPinia())
  .use(router)
  .use(i18n)
  .mount('#app')
