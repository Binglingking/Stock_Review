<template>
  <div class="app-layout">
    <header class="app-header glass">
      <div class="header-content">
        <div class="header-left">
          <div class="logo">
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
              <rect width="28" height="28" rx="8" fill="url(#logo-gradient)"/>
              <path d="M8 18L12 10L16 14L20 8" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <circle cx="20" cy="8" r="2" fill="white"/>
              <defs>
                <linearGradient id="logo-gradient" x1="0" y1="0" x2="28" y2="28">
                  <stop stop-color="#1E40AF"/>
                  <stop offset="1" stop-color="#3B82F6"/>
                </linearGradient>
              </defs>
            </svg>
            <span class="logo-text">StockReview</span>
          </div>
        </div>
        <div class="header-right">
          <el-button circle size="small" @click="$router.push('/settings')">
            <el-icon><Setting /></el-icon>
          </el-button>
        </div>
      </div>
    </header>
    <main class="app-main">
      <slot />
    </main>
    <BottomNav />
  </div>
</template>

<script setup>
import { Setting } from '@element-plus/icons-vue'
import BottomNav from './BottomNav.vue'
</script>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.app-header {
  position: sticky;
  top: 0;
  z-index: 100;
  border-bottom: 1px solid var(--card-border);
  padding: 0 16px;
}

.header-content {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 56px;
}

.header-left {
  display: flex;
  align-items: center;
}

.logo {
  display: flex;
  align-items: center;
  gap: 10px;
}

.logo-text {
  font-size: 18px;
  font-weight: 700;
  background: var(--primary-gradient);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.app-main {
  flex: 1;
  padding: 20px 16px;
  padding-bottom: 80px;
  max-width: 1200px;
  margin: 0 auto;
  width: 100%;
}

@media (max-width: 768px) {
  .header-content {
    height: 50px;
  }

  .logo-text {
    font-size: 16px;
  }

  .app-main {
    padding: 12px;
    padding-bottom: 72px;
  }
}
</style>
