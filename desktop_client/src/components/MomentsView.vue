<template>
  <div class="moments-page">
    <div class="moments-header">
      <div class="row">
        <h3>{{ filterUser ? `${filterUser.nickname} 的朋友圈` : '朋友圈' }}</h3>
        <button v-if="filterUser" class="btn-ghost" @click="$emit('clear-filter')">查看全部</button>
      </div>
      <button v-if="!filterUser" class="btn-green" @click="showComposer = !showComposer">
        {{ showComposer ? '收起' : '发动态' }}
      </button>
    </div>

    <div v-if="showComposer" class="moment-composer">
      <textarea v-model="draft" rows="3" placeholder="分享这一刻的想法..."></textarea>
      <div class="composer-bar">
        <input type="file" accept="image/*" @change="onPickImage" />
        <button class="btn-green" @click="publish">发布</button>
      </div>
      <div v-if="draftImages.length" class="draft-imgs">
        <img v-for="img in draftImages" :key="img" :src="chatClient.resolveUrl(img)" class="thumb" />
      </div>
    </div>

    <div class="moments-list">
      <div v-if="!moments.length" class="empty-tip">暂无好友动态，快发一条吧</div>
      <div v-for="m in moments" :key="m.id" class="moment-card">
        <div class="moment-user" style="justify-content:space-between">
          <div class="row">
            <UserAvatar
              :avatar="m.user.avatar"
              :name="m.user.nickname"
              :clickable="true"
              title="查看资料"
              @click="$emit('open-profile', m.user.id)"
            />
            <div>
              <div class="moment-author">{{ m.user.nickname }}</div>
              <div class="moment-time">{{ m.created_at }}</div>
            </div>
          </div>
          <button
            v-if="currentUser && m.user.id === currentUser.id"
            class="btn-link"
            style="color:#fa5151"
            @click="removeMoment(m.id)"
          >
            删除
          </button>
        </div>
        <div class="moment-content">{{ m.content }}</div>
        <div v-if="m.images?.length" class="moment-imgs">
          <img v-for="img in m.images" :key="img" :src="chatClient.resolveUrl(img)" class="moment-img" />
        </div>
        <div class="moment-actions">
          <button class="btn-link" @click="toggleLike(m.id)">赞 ({{ m.likes.length }})</button>
          <span v-if="m.likes.length" class="likes-names">
            {{ m.likes.map((l) => l.nickname).join(', ') }}
          </span>
        </div>
        <div v-if="m.comments.length" class="moment-comments">
          <div v-for="c in m.comments" :key="c.id" class="comment-line">
            <b>{{ c.nickname }}:</b> {{ c.text }}
          </div>
        </div>
        <div class="comment-input-row">
          <input
            v-model="commentDrafts[m.id]"
            placeholder="写评论..."
            @keyup.enter="submitComment(m.id)"
          />
          <button class="btn-ghost" @click="submitComment(m.id)">发送</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { chatClient } from '../api/chatClient'
import UserAvatar from './UserAvatar.vue'

const props = defineProps({
  filterUser: { type: Object, default: null },
  currentUser: { type: Object, default: null }
})
defineEmits(['clear-filter', 'open-profile'])

const moments = ref([])
const showComposer = ref(false)
const draft = ref('')
const draftImages = ref([])
const commentDrafts = reactive({})

async function loadMoments() {
  const res = await chatClient.getMoments(props.filterUser?.id || null)
  moments.value = res.moments || []
}

watch(() => props.filterUser?.id, () => loadMoments())

async function onPickImage(evt) {
  const file = evt.target.files?.[0]
  if (!file) return
  const up = await chatClient.uploadFile(file)
  draftImages.value.push(up.url)
}

async function publish() {
  if (!draft.value.trim() && !draftImages.value.length) return
  await chatClient.createMoment(draft.value, draftImages.value)
  draft.value = ''
  draftImages.value = []
  showComposer.value = false
  await loadMoments()
}

async function toggleLike(id) {
  await chatClient.likeMoment(id)
  await loadMoments()
}

async function submitComment(id) {
  const text = (commentDrafts[id] || '').trim()
  if (!text) return
  await chatClient.commentMoment(id, text)
  commentDrafts[id] = ''
  await loadMoments()
}

async function removeMoment(id) {
  if (!confirm('确定删除这条朋友圈动态吗？')) return
  await chatClient.deleteMoment(id)
  await loadMoments()
}

onMounted(loadMoments)
defineExpose({ loadMoments })
</script>
