<template>
  <div v-if="callState.active" class="modal-mask">
    <div class="call-modal">
      <div class="call-header">
        <span>
          {{ callState.callMode === 'mesh' ? '群通话 (Mesh WebRTC)' : '1v1 通话 (P2P WebRTC)' }}
          · {{ callState.mediaType === 'video' ? '视频' : '语音' }}
        </span>
        <span class="call-status">{{ statusLabel }}</span>
      </div>

      <div class="call-videos">
        <div class="video-tile">
          <video ref="localVideoRef" autoplay playsinline muted class="video-el"></video>
          <div class="video-tag">我 ({{ currentUser?.nickname }})</div>
        </div>
        <div v-for="peer in remoteStreams" :key="peer.userId" class="video-tile">
          <video
            :ref="(el) => bindRemoteVideo(el, peer.stream)"
            autoplay
            playsinline
            class="video-el"
          ></video>
          <div class="video-tag">对方 #{{ peer.userId }}</div>
        </div>
      </div>

      <div v-if="callState.status === 'ringing'" class="call-actions">
        <button class="btn-green" @click="acceptCall">接听</button>
        <button class="btn-danger" @click="rejectCall">拒绝</button>
      </div>
      <div v-else class="call-actions">
        <button class="btn-ghost" @click="toggleMute">{{ muted ? '取消静音' : '静音' }}</button>
        <button class="btn-danger" @click="hangup">挂断</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { chatClient } from '../api/chatClient'

const props = defineProps({
  currentUser: Object
})

const localVideoRef = ref(null)
const muted = ref(false)
const remoteStreams = ref([])
let localStream = null
const pcs = new Map()

const callState = reactive({
  active: false,
  status: 'idle', // idle | calling | ringing | connected
  roomId: '',
  callMode: '1v1', // 1v1 | mesh
  mediaType: 'audio', // audio | video
  peerId: null,
  peerName: ''
})

const statusLabel = computed(() => {
  if (callState.status === 'calling') return `正在呼叫 ${callState.peerName || ''}...`
  if (callState.status === 'ringing') return `${callState.peerName || '对方'} 来电...`
  if (callState.status === 'connected') return '通话中 (UDP/RTP)'
  return ''
})

function bindRemoteVideo(el, stream) {
  if (el && stream && el.srcObject !== stream) {
    el.srcObject = stream
  }
}

async function ensureLocalMedia(mediaType) {
  if (localStream) return localStream
  try {
    localStream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: mediaType === 'video'
    })
  } catch {
    // Fallback if camera/mic not present during classroom demo
    localStream = new MediaStream()
  }
  if (localVideoRef.value) {
    localVideoRef.value.srcObject = localStream
  }
  return localStream
}

watch(localVideoRef, (el) => {
  if (el && localStream) el.srcObject = localStream
})

function createPeerConnection(remoteUserId) {
  if (pcs.has(remoteUserId)) return pcs.get(remoteUserId)
  const pc = new RTCPeerConnection({
    iceServers: [{ urls: 'stun:stun.l.google.com:19302' }]
  })
  if (localStream) {
    localStream.getTracks().forEach((track) => pc.addTrack(track, localStream))
  }
  pc.onicecandidate = (e) => {
    if (e.candidate) {
      chatClient.sendRtcSignal({
        room_id: callState.roomId,
        call_mode: callState.callMode,
        media_type: callState.mediaType,
        action: 'ice',
        target_user_id: remoteUserId,
        data: e.candidate
      })
    }
  }
  pc.ontrack = (e) => {
    const stream = e.streams[0]
    if (!remoteStreams.value.some((p) => p.userId === remoteUserId)) {
      remoteStreams.value.push({ userId: remoteUserId, stream })
    }
  }
  pcs.set(remoteUserId, pc)
  return pc
}

async function startOutgoingCall({ targetType, targetId, targetName, mediaType }) {
  callState.active = true
  callState.mediaType = mediaType
  callState.peerName = targetName
  await ensureLocalMedia(mediaType)

  if (targetType === 'group') {
    callState.callMode = 'mesh'
    callState.roomId = `group_${targetId}`
    callState.status = 'connected'
    chatClient.sendRtcSignal({
      room_id: callState.roomId,
      call_mode: 'mesh',
      media_type: mediaType,
      action: 'join_room'
    })
  } else {
    callState.callMode = '1v1'
    callState.roomId = `call_${Math.min(props.currentUser.id, targetId)}_${Math.max(props.currentUser.id, targetId)}`
    callState.peerId = targetId
    callState.status = 'calling'
    chatClient.sendRtcSignal({
      room_id: callState.roomId,
      call_mode: '1v1',
      media_type: mediaType,
      action: 'invite',
      target_user_id: targetId
    })
  }
}

async function acceptCall() {
  await ensureLocalMedia(callState.mediaType)
  callState.status = 'connected'
  chatClient.sendRtcSignal({
    room_id: callState.roomId,
    call_mode: callState.callMode,
    media_type: callState.mediaType,
    action: 'accept',
    target_user_id: callState.peerId
  })
}

function rejectCall() {
  chatClient.sendRtcSignal({
    room_id: callState.roomId,
    call_mode: callState.callMode,
    action: 'reject',
    target_user_id: callState.peerId
  })
  cleanup()
}

function hangup() {
  chatClient.sendRtcSignal({
    room_id: callState.roomId,
    call_mode: callState.callMode,
    action: 'hangup',
    target_user_id: callState.callMode === '1v1' ? callState.peerId : undefined
  })
  cleanup()
}

function toggleMute() {
  muted.value = !muted.value
  if (localStream) {
    localStream.getAudioTracks().forEach((t) => (t.enabled = !muted.value))
  }
}

function cleanup() {
  for (const pc of pcs.values()) pc.close()
  pcs.clear()
  if (localStream) {
    localStream.getTracks().forEach((t) => t.stop())
    localStream = null
  }
  remoteStreams.value = []
  callState.active = false
  callState.status = 'idle'
  callState.roomId = ''
  callState.peerId = null
  muted.value = false
}

const offRtc = chatClient.on('rtc_signal', async ({ payload }) => {
  const { action, from_user_id, from_nickname, room_id, call_mode, media_type, data, peers } = payload
  if (action === 'invite') {
    callState.active = true
    callState.status = 'ringing'
    callState.roomId = room_id
    callState.callMode = call_mode || '1v1'
    callState.mediaType = media_type || 'audio'
    callState.peerId = from_user_id
    callState.peerName = from_nickname || `用户 ${from_user_id}`
  } else if (action === 'accept' && callState.active) {
    callState.status = 'connected'
    const pc = createPeerConnection(from_user_id)
    const offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    chatClient.sendRtcSignal({
      room_id: callState.roomId,
      call_mode: callState.callMode,
      media_type: callState.mediaType,
      action: 'offer',
      target_user_id: from_user_id,
      data: offer
    })
  } else if (action === 'join_room' && Array.isArray(peers)) {
    for (const pid of peers) {
      const pc = createPeerConnection(pid)
      const offer = await pc.createOffer()
      await pc.setLocalDescription(offer)
      chatClient.sendRtcSignal({
        room_id: callState.roomId,
        call_mode: 'mesh',
        media_type: callState.mediaType,
        action: 'offer',
        target_user_id: pid,
        data: offer
      })
    }
  } else if (action === 'offer' && callState.active) {
    await ensureLocalMedia(callState.mediaType)
    const pc = createPeerConnection(from_user_id)
    await pc.setRemoteDescription(new RTCSessionDescription(data))
    const answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)
    chatClient.sendRtcSignal({
      room_id: callState.roomId,
      call_mode: callState.callMode,
      media_type: callState.mediaType,
      action: 'answer',
      target_user_id: from_user_id,
      data: answer
    })
  } else if (action === 'answer' && pcs.has(from_user_id)) {
    await pcs.get(from_user_id).setRemoteDescription(new RTCSessionDescription(data))
  } else if (action === 'ice' && pcs.has(from_user_id)) {
    try {
      await pcs.get(from_user_id).addIceCandidate(new RTCIceCandidate(data))
    } catch {}
  } else if (action === 'reject' || action === 'hangup') {
    if (callState.callMode === '1v1') {
      cleanup()
    } else if (pcs.has(from_user_id)) {
      pcs.get(from_user_id).close()
      pcs.delete(from_user_id)
      remoteStreams.value = remoteStreams.value.filter((p) => p.userId !== from_user_id)
    }
  }
})

onBeforeUnmount(() => {
  offRtc()
  cleanup()
})

defineExpose({ startOutgoingCall })
</script>
