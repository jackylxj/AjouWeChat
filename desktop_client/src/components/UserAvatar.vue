<template>
  <div
    class="avatar-box"
    :class="{ 'clickable-avatar': clickable }"
    :style="{ width: `${size}px`, height: `${size}px`, fontSize: `${Math.round(size * 0.4)}px` }"
  >
    <img v-if="avatar" :src="chatClient.resolveUrl(avatar)" class="avatar-img" />
    <span v-else>{{ (name || '?').slice(0, 1).toUpperCase() }}</span>
  </div>
</template>

<script setup>
import { chatClient } from '../api/chatClient'

defineProps({
  avatar: { type: String, default: '' },
  name: { type: String, default: '?' },
  size: { type: Number, default: 38 },
  clickable: { type: Boolean, default: false }
})
</script>
