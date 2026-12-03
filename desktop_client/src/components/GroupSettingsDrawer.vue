<template>
  <div v-if="visible && group" class="drawer-mask" @click.self="$emit('close')">
    <div class="group-drawer">
      <div class="drawer-head">
        <span>群聊信息 ({{ group.members?.length || 0 }})</span>
        <button class="btn-ghost" @click="$emit('close')">关闭</button>
      </div>

      <input v-model="memberSearch" class="drawer-search" placeholder="搜索群成员" />

      <div class="member-grid">
        <div v-for="m in filteredMembers" :key="m.id" class="member-cell">
          <div style="position:relative">
            <UserAvatar
              :avatar="m.avatar"
              :name="m.display_name || m.nickname"
              :size="42"
              :clickable="true"
              @click="$emit('open-profile', m.id)"
            />
            <button
              v-if="kickMode && isOwner && m.id !== currentUser?.id"
              class="kick-badge"
              title="移出群聊"
              @click.stop="kickMember(m)"
            >
              ×
            </button>
          </div>
          <div class="member-label" :title="m.display_name || m.nickname">
            {{ m.display_name || m.nickname }}
          </div>
        </div>

        <!-- + 添加成员 -->
        <div class="member-cell" @click="showInviteBox = !showInviteBox">
          <div class="member-action-box">+</div>
          <div class="member-label">添加</div>
        </div>

        <!-- - 踢人 (仅群主可见) -->
        <div v-if="isOwner" class="member-cell" @click="kickMode = !kickMode">
          <div class="member-action-box" :class="{ active: kickMode }">-</div>
          <div class="member-label">{{ kickMode ? '完成' : '移出' }}</div>
        </div>
      </div>

      <!-- 邀请好友入群子面板 -->
      <div v-if="showInviteBox" class="drawer-subbox">
        <div class="drawer-label">选择要邀请的好友</div>
        <div v-if="!invitableFriends.length" class="drawer-hint">所有好友都已在群内</div>
        <label v-for="f in invitableFriends" :key="f.id" class="row" style="font-size:13px">
          <input v-model="inviteSelected" type="checkbox" :value="f.id" style="flex:0" />
          <span>{{ f.display_name || f.nickname }}</span>
        </label>
        <div v-if="invitableFriends.length" class="row" style="justify-content:flex-end;margin-top:6px">
          <button class="btn-ghost" @click="showInviteBox = false">取消</button>
          <button class="btn-green" @click="confirmInvite">确定拉人</button>
        </div>
      </div>

      <div class="drawer-section">
        <div class="drawer-label">群聊名称</div>
        <div class="row">
          <input v-model="nameDraft" placeholder="设置群聊名称" @keyup.enter="saveGroupInfo" />
          <button class="btn-ghost" @click="saveGroupInfo">保存</button>
        </div>
      </div>

      <div class="drawer-section">
        <div class="drawer-label">群公告</div>
        <textarea v-model="announcementDraft" rows="3" placeholder="群主未设置公告..."></textarea>
        <div class="row" style="justify-content:flex-end;margin-top:6px">
          <button class="btn-ghost" @click="saveGroupInfo">保存公告</button>
        </div>
      </div>

      <div class="drawer-footer">
        <button class="btn-leave-group" @click="leaveGroup">退出群聊</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { chatClient } from '../api/chatClient'
import UserAvatar from './UserAvatar.vue'

const props = defineProps({
  visible: Boolean,
  groupId: Number,
  currentUser: Object,
  friends: { type: Array, default: () => [] }
})
const emit = defineEmits(['close', 'updated', 'left', 'open-profile'])

const group = ref(null)
const memberSearch = ref('')
const nameDraft = ref('')
const announcementDraft = ref('')
const showInviteBox = ref(false)
const inviteSelected = ref([])
const kickMode = ref(false)

const isOwner = computed(() => group.value && props.currentUser && group.value.owner_id === props.currentUser.id)

const filteredMembers = computed(() => {
  const members = group.value?.members || []
  const kw = memberSearch.value.trim().toLowerCase()
  if (!kw) return members
  return members.filter((m) => (m.display_name || m.nickname || '').toLowerCase().includes(kw))
})

const invitableFriends = computed(() => {
  const existingIds = new Set((group.value?.members || []).map((m) => m.id))
  return (props.friends || []).filter((f) => !existingIds.has(f.id))
})

async function loadDetail() {
  if (!props.groupId) return
  const res = await chatClient.getGroupDetail(props.groupId)
  group.value = res.group
  nameDraft.value = res.group.name || ''
  announcementDraft.value = res.group.announcement || ''
}

watch(
  () => [props.visible, props.groupId],
  ([vis, gid]) => {
    if (vis && gid) {
      showInviteBox.value = false
      inviteSelected.value = []
      kickMode.value = false
      loadDetail()
    }
  }
)

async function saveGroupInfo() {
  if (!props.groupId) return
  const res = await chatClient.updateGroup(props.groupId, {
    name: nameDraft.value,
    announcement: announcementDraft.value
  })
  if (group.value) {
    group.value.name = res.name
    group.value.announcement = res.announcement
  }
  emit('updated', { groupId: props.groupId, name: res.name })
}

async function confirmInvite() {
  if (!inviteSelected.value.length || !props.groupId) return
  await chatClient.inviteGroupMembers(props.groupId, inviteSelected.value)
  inviteSelected.value = []
  showInviteBox.value = false
  await loadDetail()
  emit('updated', { groupId: props.groupId, name: group.value?.name })
}

async function kickMember(member) {
  if (!confirm(`确定将 "${member.display_name || member.nickname}" 移出群聊吗？`)) return
  await chatClient.kickGroupMember(props.groupId, member.id)
  await loadDetail()
  emit('updated', { groupId: props.groupId, name: group.value?.name })
}

async function leaveGroup() {
  if (!confirm('确定退出该群聊吗？')) return
  await chatClient.leaveGroup(props.groupId)
  emit('left', props.groupId)
  emit('close')
}
</script>
