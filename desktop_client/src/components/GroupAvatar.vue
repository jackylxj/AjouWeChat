<template>
  <div class="group-avatar-grid" :class="gridClass">
    <div v-for="(m, idx) in tiles" :key="m.id || idx" class="group-avatar-tile">
      <img v-if="m.avatar" :src="chatClient.resolveUrl(m.avatar)" class="avatar-img" />
      <span v-else>{{ (m.nickname || '?').slice(0, 1).toUpperCase() }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { chatClient } from '../api/chatClient'

const props = defineProps({
  members: { type: Array, default: () => [] },
  fallback: { type: String, default: '群' }
})

const tiles = computed(() => {
  const normalized = (props.members || [])
    .filter(Boolean)
    .slice(0, 9)
    .map((item) => (typeof item === 'string' ? { nickname: item, avatar: '' } : item))
  return normalized.length ? normalized : [{ nickname: props.fallback, avatar: '' }]
})

const gridClass = computed(() => {
  const n = tiles.value.length
  if (n <= 1) return 'grid-1'
  if (n <= 4) return 'grid-2'
  return 'grid-3'
})
</script>
