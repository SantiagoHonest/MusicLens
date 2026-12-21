import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'library', component: () => import('./pages/LibraryPage.vue') },
    { path: '/song/:id', name: 'song', component: () => import('./pages/WorkspacePage.vue'), props: true },
    { path: '/exercises', name: 'exercises', component: () => import('./pages/ExercisesPage.vue') },
    { path: '/manual', name: 'manual', component: () => import('./pages/ManualPage.vue') },
    { path: '/settings', name: 'settings', component: () => import('./pages/SettingsPage.vue') },
  ],
})
