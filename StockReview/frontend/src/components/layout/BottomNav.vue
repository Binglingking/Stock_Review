<template>
  <nav class="bottom-nav glass">
    <router-link
      v-for="item in navItems"
      :key="item.path"
      :to="item.path"
      class="nav-item"
      :class="{ active: $route.path === item.path }"
    >
      <div class="nav-icon-wrapper">
        <el-icon :size="22"><component :is="item.icon" /></el-icon>
      </div>
      <span class="nav-label">{{ item.label }}</span>
    </router-link>
  </nav>
</template>

<script setup>
import { HomeFilled, List, Wallet, Notebook, Aim } from '@element-plus/icons-vue'

const navItems = [
  { path: '/workbench', label: '工作台', icon: HomeFilled },
  { path: '/pool', label: '股票池', icon: List },
  { path: '/holding', label: '持仓', icon: Wallet },
  { path: '/strategy', label: '策略', icon: Aim },
  { path: '/review', label: '复盘', icon: Notebook },
]
</script>

<style scoped>
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  display: flex;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-top: 1px solid rgba(226, 232, 240, 0.8);
  padding: 6px 8px;
  padding-bottom: max(6px, env(safe-area-inset-bottom));
  z-index: 1000;
}

.nav-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  text-decoration: none;
  color: var(--text-muted);
  font-size: 10px;
  padding: 6px 4px;
  border-radius: var(--radius);
  transition: var(--transition);
  position: relative;
}

.nav-item:active {
  transform: scale(0.95);
}

.nav-icon-wrapper {
  width: 40px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 14px;
  transition: var(--transition);
}

.nav-item.active {
  color: var(--primary);
}

.nav-item.active .nav-icon-wrapper {
  background: var(--primary-lighter);
}

.nav-label {
  font-weight: 500;
  letter-spacing: 0.3px;
}

@media (max-width: 360px) {
  .nav-item {
    font-size: 9px;
    padding: 4px 2px;
  }

  .nav-icon-wrapper {
    width: 36px;
    height: 24px;
  }
}
</style>
