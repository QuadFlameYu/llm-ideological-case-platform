<template>
  <div class="app">
    <NavBar v-if="showNav" />
    <div class="main" :class="{ full: !showNav }">
      <router-view />
    </div>
  </div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import NavBar from '@/components/NavBar.vue'
import { useUserStore } from '@/stores/user'
import { useWorkbenchStore } from '@/stores/workbench'

const route = useRoute()
const userStore = useUserStore()
const workbench = useWorkbenchStore()

const showNav = computed(() => !['/login', '/403', '/404'].includes(route.path))

watch(
  () => [route.path, userStore.token, userStore.role, userStore.restored],
  () => {
    if (userStore.token && userStore.restored) workbench.refresh()
  },
  { immediate: true },
)
</script>

<style scoped>
.main {
  padding-top: 64px;
  min-height: 100vh;
  background: var(--bg-page);
}
.main.full {
  padding-top: 0;
}
</style>
