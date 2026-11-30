<template>
  <div class="group-avatar-grid" :class="gridClass">
    <div
      v-for="(name, idx) in tiles"
      :key="idx"
      class="group-avatar-tile"
      :style="{ background: tileColor(name, idx) }"
    >
      {{ (name || '?').slice(0, 1).toUpperCase() }}
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  members: { type: Array, default: () => [] },
  fallback: { type: String, default: '群' }
})

const PALETTE = ['#07c160', '#4c8bf5', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#10b981', '#6366f1']

const tiles = computed(() => {
  const list = (props.members || []).filter(Boolean).slice(0, 9)
  return list.length ? list : [props.fallback]
})

const gridClass = computed(() => {
  const n = tiles.value.length
  if (n <= 1) return 'grid-1'
  if (n <= 4) return 'grid-2'
  return 'grid-3'
})

function tileColor(name, idx) {
  let code = idx
  for (let i = 0; i < (name || '').length; i++) code += name.charCodeAt(i)
  return PALETTE[code % PALETTE.length]
}
</script>
