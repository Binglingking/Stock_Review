import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/workbench' },
  { path: '/workbench', name: 'Workbench', component: () => import('../views/Workbench.vue') },
  { path: '/dashboard', name: 'Dashboard', component: () => import('../views/Dashboard.vue') },
  { path: '/pool', name: 'StockPool', component: () => import('../views/StockPool.vue') },
  { path: '/holding', name: 'Holding', component: () => import('../views/Holding.vue') },
  { path: '/review', name: 'ReviewNote', component: () => import('../views/ReviewNote.vue') },
  { path: '/strategy', name: 'Strategy', component: () => import('../views/Strategy.vue') },
  { path: '/import', name: 'ImportStatement', component: () => import('../views/ImportStatement.vue') },
  { path: '/intraday', name: 'Intraday', component: () => import('../views/Intraday.vue') },
  { path: '/assistant', name: 'AIAssistant', component: () => import('../views/AIAssistant.vue') },
  { path: '/screening', name: 'Screening', component: () => import('../views/Screening.vue') },
  { path: '/settings', name: 'Settings', component: () => import('../views/Settings.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
