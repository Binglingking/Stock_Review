import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAppStore = defineStore('app', () => {
  const loading = ref(false)
  const syncStatus = ref({ last_sync_date: null, active_stocks: 0 })

  return { loading, syncStatus }
})
