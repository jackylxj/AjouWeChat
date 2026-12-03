<template>
  <!-- 登录 / 注册界面 -->
  <div v-if="!currentUser" class="auth-wrap">
    <div class="auth-card">
      <h2>AjouWeChate</h2>
      <div class="auth-tabs">
        <button class="auth-tab" :class="{ active: loginMode === 'password' }" @click="switchLoginMode('password')">
          密码登录
        </button>
        <button class="auth-tab" :class="{ active: loginMode === 'qr' }" @click="switchLoginMode('qr')">
          扫码登录
        </button>
      </div>
      <input
        v-model="serverUrl"
        placeholder="服务端地址 (如 http://172.20.10.6:8000 或公网地址)"
        @change="loginMode === 'qr' ? startQrLogin() : null"
      />

      <template v-if="loginMode === 'password'">
        <input v-model="authForm.username" placeholder="账号 (唯一用户名)" />
        <input v-model="authForm.password" type="password" placeholder="密码" @keyup.enter="submitAuth" />
        <input v-if="isRegister" v-model="authForm.nickname" placeholder="昵称 (选填)" />
        <label class="row" style="font-size:13px;color:#555;cursor:pointer;user-select:none">
          <input v-model="rememberMe" type="checkbox" style="flex:0;width:15px;height:15px" />
          <span>记住我（30天内免登录）</span>
        </label>
        <div v-if="authError" class="auth-err">{{ authError }}</div>
        <button class="btn-green" @click="submitAuth">{{ isRegister ? '注册并登录' : '登录' }}</button>
        <button class="btn-link" @click="isRegister = !isRegister">
          {{ isRegister ? '已有账号？去登录' : '没有账号？注册新账号' }}
        </button>
      </template>

      <div v-else class="qr-box">
        <div v-if="isLocalhostUrl" class="qr-warn">
          提示：手机扫码需将上方服务端地址改为局域网 IP 或公网隧道地址，修改后点刷新。
        </div>
        <div class="qr-img-wrap">
          <img v-if="qrState.dataUrl" :src="qrState.dataUrl" class="qr-img" />
          <div v-else class="qr-loading">正在生成二维码...</div>
          <div v-if="qrState.status === 'expired' || qrState.status === 'cancelled'" class="qr-overlay">
            <button class="btn-green" @click="startQrLogin">刷新二维码</button>
          </div>
        </div>
        <div class="qr-status" :class="{ scanned: qrState.status === 'scanned' }">
          {{ qrStatusText }}
        </div>
        <label class="row" style="justify-content:center;font-size:13px;color:#555;cursor:pointer;user-select:none">
          <input v-model="rememberMe" type="checkbox" style="flex:0;width:15px;height:15px" />
          <span>记住我（30天内免登录）</span>
        </label>
        <button class="btn-link" @click="startQrLogin">刷新二维码</button>
        <div v-if="authError" class="auth-err">{{ authError }}</div>
      </div>
    </div>
  </div>

  <!-- 仿微信 PC 三栏主界面 -->
  <div v-else class="wechat-shell">
    <!-- 左侧深色导航栏 -->
    <aside class="nav-rail">
      <UserAvatar
        :avatar="currentUser.avatar"
        :name="currentUser.nickname"
        :size="38"
        :clickable="true"
        :title="`${currentUser.nickname} (@${currentUser.username}, ID:${currentUser.id}) · 点击查看资料或更换头像`"
        @click="openProfile(currentUser.id)"
      />
      <button class="nav-btn" :class="{ active: activeTab === 'chat' }" title="聊天" @click="activeTab = 'chat'">
        聊天
      </button>
      <button class="nav-btn" :class="{ active: activeTab === 'contacts' }" title="通讯录" @click="openContactsTab">
        通讯
        <span v-if="friendRequests.length" class="badge" style="position:absolute;top:-2px;right:-4px">
          {{ friendRequests.length }}
        </span>
      </button>
      <button
        class="nav-btn"
        :class="{ active: activeTab === 'moments' }"
        title="朋友圈"
        @click="momentsFilterUser = null; activeTab = 'moments'"
      >
        圈子
      </button>

      <div class="nav-bottom">
        <div
          class="status-dot"
          :class="{ online: wsStatus === 'connected' }"
          :title="wsStatus === 'connected' ? 'WebSocket 已连接 (心跳保活)' : '连接断开，重连中'"
        ></div>
        <button class="nav-btn" title="关于 AjouWeChat" @click="showAbout = true">关于</button>
        <button class="nav-btn" title="退出登录" @click="logout">退出</button>
      </div>
    </aside>

    <!-- 中间会话/通讯录列表 -->
    <section v-if="activeTab !== 'moments'" class="mid-pane">
      <div class="mid-top">
        <input v-model="filterText" placeholder="搜索会话 / 好友" />
        <button class="btn-ghost" title="加好友" @click="showAddFriend = true">+友</button>
        <button class="btn-ghost" title="建群聊" @click="showCreateGroup = true">+群</button>
      </div>

      <!-- 聊天会话列表 -->
      <div v-if="activeTab === 'chat'" class="mid-list">
        <div v-if="!filteredConversations.length" class="empty-tip">暂无会话，点上方 +友 添加好友</div>
        <div
          v-for="c in filteredConversations"
          :key="`${c.target_type}_${c.target_id}`"
          class="conv-item"
          :class="{ active: isSelected(c.target_type, c.target_id) }"
          @click="selectConversation(c.target_type, c.target_id, c.name)"
        >
          <GroupAvatar
            v-if="c.target_type === 'group'"
            :members="c.member_avatars"
            :fallback="c.name"
          />
          <UserAvatar
            v-else
            :avatar="c.avatar"
            :name="c.name"
            :clickable="true"
            title="点击查看好友资料"
            @click.stop="openProfile(c.target_id)"
          />
          <div class="conv-meta">
            <div class="conv-name-row">
              <span class="conv-name">{{ c.name }}</span>
              <span v-if="isInCallWith(c.target_type, c.target_id)" class="calling-tag">通话中</span>
            </div>
            <div v-if="isInCallWith(c.target_type, c.target_id)" class="conv-preview calling-preview">
              {{ liveCall.mediaType === 'video' ? '📹 正在视频通话中' : '📞 正在语音通话中' }}
              {{ liveCall.durationText }}
            </div>
            <div v-else class="conv-preview">{{ c.last_message || (c.target_type === 'group' ? '[群聊]' : '[好友]') }}</div>
          </div>
          <span v-if="c.unread_count > 0" class="badge">{{ c.unread_count }}</span>
        </div>
      </div>

      <!-- 通讯录列表 -->
      <div v-else class="mid-list">
        <div v-if="friendRequests.length">
          <div class="list-section">新的朋友 ({{ friendRequests.length }})</div>
          <div v-for="r in friendRequests" :key="r.id" class="conv-item" style="justify-content:space-between">
            <div>
              <div class="conv-name">{{ r.from_user.nickname }} (@{{ r.from_user.username }})</div>
              <div class="conv-preview">{{ r.message || '请求加为好友' }}</div>
            </div>
            <div class="row">
              <button class="btn-green" style="padding:4px 8px;font-size:12px" @click="acceptReq(r.id)">同意</button>
              <button class="btn-ghost" style="padding:4px 8px;font-size:12px" @click="rejectReq(r.id)">拒绝</button>
            </div>
          </div>
        </div>

        <div class="list-section">群聊 ({{ groups.length }})</div>
        <div
          v-for="g in groups"
          :key="`g_${g.id}`"
          class="conv-item"
          @click="selectConversation('group', g.id, g.name); activeTab = 'chat'"
        >
          <GroupAvatar :members="g.member_avatars" :fallback="g.name" />
          <div class="conv-meta">
            <div class="conv-name">{{ g.name }}</div>
            <div class="conv-preview">{{ g.member_count }} / {{ g.max_members }} 人</div>
          </div>
        </div>

        <div class="list-section">好友 ({{ friends.length }})</div>
        <div
          v-for="f in friends"
          :key="`f_${f.id}`"
          class="conv-item"
          @click="selectConversation('private', f.id, f.display_name || f.nickname); activeTab = 'chat'"
        >
          <UserAvatar
            :avatar="f.avatar"
            :name="f.display_name || f.nickname"
            :clickable="true"
            title="点击查看好友资料"
            @click.stop="openProfile(f.id)"
          />
          <div class="conv-meta">
            <div class="conv-name">{{ f.display_name || f.nickname }}</div>
            <div class="conv-preview">
              {{ f.remark ? `昵称:${f.nickname} · ` : '' }}@{{ f.username }} · {{ f.online ? '在线' : '离线' }}
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 右侧主内容区 -->
    <main class="right-pane">
      <MomentsView
        v-if="activeTab === 'moments'"
        ref="momentsRef"
        :filter-user="momentsFilterUser"
        :current-user="currentUser"
        @clear-filter="momentsFilterUser = null"
        @open-profile="openProfile"
      />

      <template v-else-if="activeConv">
        <div class="chat-header">
          <h3>
            {{ activeConv.name }}
            <span v-if="activeConv.target_type === 'group'" style="font-size:12px;color:#888;font-weight:400">
              (群聊)
            </span>
          </h3>
          <div class="chat-header-actions">
            <button
              v-if="liveCall.active && liveCall.minimized"
              class="btn-green"
              @click="callModalRef?.restoreModal()"
            >
              返回通话 {{ liveCall.durationText }}
            </button>
            <button class="btn-ghost" @click="startCall('audio')">
              {{ activeConv.target_type === 'group' ? '群语音 (Mesh)' : '语音通话' }}
            </button>
            <button class="btn-ghost" @click="startCall('video')">
              {{ activeConv.target_type === 'group' ? '群视频 (Mesh)' : '视频通话' }}
            </button>
            <button
              v-if="activeConv.target_type === 'group'"
              class="btn-ghost"
              title="群聊设置（拉人/踢人/改群名）"
              @click="showGroupSettings = true"
            >
              ···
            </button>
          </div>
        </div>

        <div ref="msgListRef" class="chat-messages" @click="closeMsgMenu">
          <template v-for="m in activeMessages" :key="m.id">
            <div v-if="m.recalled" class="msg-recalled">
              {{ m.sender_id === currentUser.id ? '你撤回了一条消息' : `"${m.sender_nickname}" 撤回了一条消息` }}
            </div>
            <div
              v-else
              class="msg-row"
              :class="{ mine: m.sender_id === currentUser.id }"
              @contextmenu.prevent="openMsgMenu($event, m)"
            >
              <UserAvatar
                :avatar="m.sender_avatar"
                :name="m.sender_nickname || '?'"
                :size="34"
                :clickable="true"
                title="点击查看资料"
                @click="openProfile(m.sender_id)"
              />
              <div>
                <div v-if="activeConv.target_type === 'group' && m.sender_id !== currentUser.id" class="msg-sender">
                  {{ m.sender_nickname }}
                </div>
                <div class="msg-bubble" :class="{ 'call-bubble': m.msg_type === 'call', 'file-bubble': m.msg_type === 'file' }">
                  <img v-if="m.msg_type === 'image'" :src="chatClient.resolveUrl(m.content)" class="msg-img" />
                  <a
                    v-else-if="m.msg_type === 'file'"
                    :href="chatClient.resolveUrl(parseFileMsg(m.content).url)"
                    :download="parseFileMsg(m.content).name"
                    target="_blank"
                    class="file-card"
                  >
                    <span class="file-icon">📄</span>
                    <div class="file-meta">
                      <div class="file-name">{{ parseFileMsg(m.content).name }}</div>
                      <div class="file-size">{{ parseFileMsg(m.content).size || '点击下载文件' }}</div>
                    </div>
                  </a>
                  <span v-else>{{ m.content }}</span>
                </div>
              </div>
            </div>
          </template>
        </div>

        <div class="chat-composer" style="position:relative">
          <div v-if="showEmojiPicker" class="emoji-popover" @click.stop>
            <button
              v-for="e in EMOJIS"
              :key="e"
              class="emoji-btn"
              @click="insertEmoji(e)"
            >
              {{ e }}
            </button>
          </div>
          <div class="composer-tools">
            <button class="btn-ghost" @click.stop="showEmojiPicker = !showEmojiPicker">😊 表情</button>
            <label class="btn-ghost" style="cursor:pointer">
              🖼️ 图片
              <input type="file" accept="image/*" style="display:none" @change="sendImage" />
            </label>
            <label class="btn-ghost" style="cursor:pointer">
              📎 文件
              <input type="file" style="display:none" @change="sendFile" />
            </label>
            <span style="font-size:11px;color:#999">Enter 发送，支持 Ctrl+V 粘贴图片</span>
          </div>
          <div v-if="pastedImages.length" class="pasted-strip">
            <div v-for="(item, idx) in pastedImages" :key="item.previewUrl" class="pasted-item">
              <img :src="item.previewUrl" class="pasted-thumb" />
              <button class="pasted-remove" title="移除" @click="removePastedImage(idx)">×</button>
            </div>
          </div>
          <textarea
            v-model="draftMsg"
            rows="3"
            placeholder="输入消息，或直接 Ctrl+V 粘贴截图/图片..."
            @paste="onPasteComposer"
            @keydown.enter.exact.prevent="sendText"
          ></textarea>
          <div class="composer-send">
            <button class="btn-green" @click="sendText">发送</button>
          </div>
        </div>
      </template>

      <div v-else class="empty-pane">
        <h3>WeChatLite 桌面客户端</h3>
        <div>我的账号：<b>{{ currentUser.username }}</b> · ID：<b>{{ currentUser.id }}</b></div>
        <div>点击左侧会话开始聊天，或点 +友 搜账号 / UDP 局域网发现好友</div>
      </div>
    </main>

    <!-- 添加好友弹窗（搜账号/ID + 扩展 UDP 局域网发现） -->
    <div v-if="showAddFriend" class="modal-mask" @click.self="showAddFriend = false">
      <div class="dialog-box">
        <h4>添加好友</h4>
        <div class="row">
          <input v-model="searchKeyword" placeholder="输入对方账号 / ID / 昵称" @keyup.enter="doSearchUsers" />
          <button class="btn-green" @click="doSearchUsers">搜索</button>
        </div>
        <div v-for="u in searchResults" :key="u.id" class="user-result">
          <div><b>{{ u.nickname }}</b> (@{{ u.username }}, ID:{{ u.id }})</div>
          <button v-if="!u.is_friend" class="btn-green" @click="requestFriend(u.id)">加好友</button>
          <span v-else style="font-size:12px;color:#888">已是好友</span>
        </div>

        <hr style="border:none;border-top:1px solid #eee" />
        <div class="row" style="justify-content:space-between">
          <span style="font-size:13px;font-weight:600">扩展：UDP 局域网发现附近同学 (Week 6)</span>
          <button class="btn-ghost" @click="scanLanPeers">广播扫描</button>
        </div>
        <div v-if="!lanPeers.length" style="font-size:12px;color:#999">
          {{ hasElectron ? '点击“广播扫描”发送 UDP 37020 局域网探测包' : '请在 Electron 桌面端中使用本地 UDP 广播功能' }}
        </div>
        <div v-for="p in lanPeers" :key="p.user_id" class="user-result">
          <div><b>{{ p.nickname }}</b> (@{{ p.username }}) · {{ p.ip }}</div>
          <button class="btn-green" @click="requestFriend(p.user_id)">加好友</button>
        </div>

        <div class="row" style="justify-content:flex-end">
          <button class="btn-ghost" @click="showAddFriend = false">关闭</button>
        </div>
      </div>
    </div>

    <!-- 创建群聊弹窗（免填群名，默认按备注/昵称拼接） -->
    <div v-if="showCreateGroup" class="modal-mask" @click.self="showCreateGroup = false">
      <div class="dialog-box">
        <h4>发起群聊</h4>
        <div style="font-size:12px;color:#666">选择要邀请的好友（群名默认由成员备注拼接，建群后可在群设置修改）：</div>
        <label v-for="f in friends" :key="f.id" class="row" style="font-size:13px">
          <input v-model="selectedGroupMemberIds" type="checkbox" :value="f.id" style="flex:0" />
          <span>{{ f.display_name || f.nickname }} (@{{ f.username }})</span>
        </label>
        <div class="row" style="justify-content:flex-end">
          <button class="btn-ghost" @click="showCreateGroup = false">取消</button>
          <button class="btn-green" @click="createGroup">创建</button>
        </div>
      </div>
    </div>

    <!-- 好友资料名片弹窗（仿微信点击头像查看资料与朋友圈） -->
    <div v-if="profileUser" class="modal-mask" @click.self="profileUser = null">
      <div class="profile-card">
        <div class="profile-top">
          <UserAvatar
            :avatar="profileUser.avatar"
            :name="profileUser.display_name || profileUser.nickname"
            :size="56"
          />
          <div class="profile-info">
            <div class="profile-name">
              <span>{{ profileUser.display_name || profileUser.nickname }}</span>
              <span class="online-pill" :class="{ on: profileUser.online }">
                {{ profileUser.online ? '在线' : '离线' }}
              </span>
            </div>
            <div v-if="profileUser.remark" class="profile-sub">昵称：{{ profileUser.nickname }}</div>
            <div class="profile-sub">账号：@{{ profileUser.username }} · ID：{{ profileUser.id }}</div>
            <div class="profile-sub">注册日期：{{ profileUser.created_at }}</div>
          </div>
        </div>

        <div v-if="profileUser.is_self" class="row" style="justify-content:space-between">
          <span style="font-size:13px;color:#555">个人头像</span>
          <label class="btn-green" style="cursor:pointer">
            更换头像
            <input type="file" accept="image/*" style="display:none" @change="changeMyAvatar" />
          </label>
        </div>

        <div v-if="profileUser.is_friend && !profileUser.is_self" class="row">
          <span style="font-size:13px;color:#555;white-space:nowrap">备注名</span>
          <input
            v-model="remarkDraft"
            placeholder="设置好友备注名 (留空则恢复昵称)"
            @keyup.enter="saveRemark"
          />
          <button class="btn-ghost" @click="saveRemark">保存</button>
        </div>

        <div
          v-if="profileUser.is_friend"
          class="profile-moments-row"
          @click="openUserMoments(profileUser)"
        >
          <div>
            <div style="font-size:14px;font-weight:500">朋友圈</div>
            <div style="font-size:12px;color:#888">共 {{ profileUser.moment_count }} 条动态 · 点击查看</div>
          </div>
          <div class="profile-thumbs">
            <img
              v-for="img in profileUser.recent_images"
              :key="img"
              :src="chatClient.resolveUrl(img)"
              class="profile-thumb"
            />
            <span style="color:#999;font-size:16px">›</span>
          </div>
        </div>

        <div class="profile-actions">
          <button class="btn-ghost" @click="profileUser = null">关闭</button>
          <template v-if="!profileUser.is_self">
            <button v-if="profileUser.is_friend" class="btn-green" @click="chatWithProfileUser">发消息</button>
            <button v-else class="btn-green" @click="requestFriend(profileUser.id)">加好友</button>
          </template>
        </div>
      </div>
    </div>

    <!-- 右键消息菜单（复制 / 2分钟内撤回） -->
    <div
      v-if="msgMenu.visible"
      class="context-menu"
      :style="{ left: `${msgMenu.x}px`, top: `${msgMenu.y}px` }"
    >
      <div v-if="msgMenu.msg?.msg_type === 'text'" class="context-item" @click="copyMenuMsg">复制</div>
      <div v-if="msgMenu.canRecall" class="context-item danger" @click="recallMenuMsg">撤回</div>
    </div>

    <!-- 关于弹窗（小组组员信息） -->
    <div v-if="showAbout" class="modal-mask" @click.self="showAbout = false">
      <div class="profile-card" style="width:380px">
        <div class="profile-top">
          <div class="profile-avatar">A</div>
          <div class="profile-info">
            <div class="profile-name">AjouWeChat</div>
            <div class="profile-sub">网络编程课程期末项目</div>
            <div class="profile-sub">Electron + Vue 3 · Django + Channels + MySQL</div>
          </div>
        </div>
        <div style="background:#f7f7f7;border-radius:8px;padding:12px 14px;display:flex;flex-direction:column;gap:8px">
          <div style="font-size:13px;font-weight:600;color:#333">小组成员</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;font-size:13px;color:#222">
            <div>• LI XIUJIE</div>
            <div>• JIN YUXUAN</div>
            <div>• XIN YICHEN</div>
            <div>• LIU HANCHANG</div>
          </div>
        </div>
        <div class="profile-actions">
          <button class="btn-green" @click="showAbout = false">关闭</button>
        </div>
      </div>
    </div>

    <GroupSettingsDrawer
      :visible="showGroupSettings && activeConv?.target_type === 'group'"
      :group-id="activeConv?.target_type === 'group' ? activeConv.target_id : null"
      :current-user="currentUser"
      :friends="friends"
      @close="showGroupSettings = false"
      @updated="onGroupUpdated"
      @left="onGroupLeft"
      @open-profile="openProfile"
    />

    <CallModal
      ref="callModalRef"
      :current-user="currentUser"
      @call-state-change="onCallStateChange"
      @call-ended="onCallEnded"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import QRCode from 'qrcode'
import { chatClient } from './api/chatClient'
import CallModal from './components/CallModal.vue'
import GroupAvatar from './components/GroupAvatar.vue'
import GroupSettingsDrawer from './components/GroupSettingsDrawer.vue'
import MomentsView from './components/MomentsView.vue'
import UserAvatar from './components/UserAvatar.vue'

const EMOJIS = [
  '😀', '😂', '🤣', '😊', '😍', '🥰', '😎', '🤔',
  '😅', '😭', '😡', '😱', '🥳', '😴', '🤗', '🤐',
  '👍', '👎', '👌', '🙏', '👏', '🤝', '💪', '✌️',
  '❤️', '💔', '🔥', '✨', '🎉', '💯', '🚀', '🎁',
  '☕', '🍺', '🍔', '🎂', '🌹', '☀️', '🌙', '⭐'
]

const SESSION_KEY = 'wechat_lite_session_v1'
const THIRTY_DAYS_MS = 30 * 24 * 60 * 60 * 1000

const hasElectron = Boolean(window.electronAPI)
const serverUrl = ref('http://127.0.0.1:8000')
const loginMode = ref('password') // password | qr
const isRegister = ref(false)
const rememberMe = ref(false)
const authError = ref('')
const authForm = reactive({ username: '', password: '', nickname: '' })
const qrState = reactive({ qrId: '', dataUrl: '', status: 'idle' })
let qrPollTimer = null

const isLocalhostUrl = computed(() => /127\.0\.0\.1|localhost/i.test(serverUrl.value))
const qrStatusText = computed(() => {
  if (qrState.status === 'scanned') return '✓ 已扫码，请在手机上点击「确认登录」'
  if (qrState.status === 'expired') return '二维码已过期，请点击刷新'
  if (qrState.status === 'cancelled') return '已在手机端取消登录'
  return '请使用手机相机或微信扫描二维码'
})

const currentUser = ref(null)
const wsStatus = ref('disconnected')
const activeTab = ref('chat')
const filterText = ref('')

const conversations = ref([])
const friends = ref([])
const friendRequests = ref([])
const groups = ref([])
const activeConv = ref(null)
const activeMessages = ref([])
const draftMsg = ref('')
const pastedImages = ref([])
const msgListRef = ref(null)
const seenMsgIds = new Set()

const showAddFriend = ref(false)
const searchKeyword = ref('')
const searchResults = ref([])
const lanPeers = ref([])

const showCreateGroup = ref(false)
const selectedGroupMemberIds = ref([])
const showAbout = ref(false)
const showGroupSettings = ref(false)

const callModalRef = ref(null)
const profileUser = ref(null)
const remarkDraft = ref('')
const momentsFilterUser = ref(null)
const showEmojiPicker = ref(false)
const msgMenu = reactive({ visible: false, x: 0, y: 0, msg: null, canRecall: false })
const liveCall = reactive({
  active: false,
  minimized: false,
  status: 'idle',
  targetType: '',
  targetId: null,
  mediaType: 'audio',
  durationText: ''
})

const filteredConversations = computed(() => {
  const kw = filterText.value.trim().toLowerCase()
  if (!kw) return conversations.value
  return conversations.value.filter((c) => c.name.toLowerCase().includes(kw))
})

function isSelected(type, id) {
  return activeConv.value && activeConv.value.target_type === type && activeConv.value.target_id === id
}

async function enterMainApp(user) {
  currentUser.value = user
  if (window.electronAPI) {
    await window.electronAPI.registerUdp({
      user_id: user.id,
      username: user.username,
      nickname: user.nickname
    })
  }
  await refreshAll()
}

function stopQrPolling() {
  if (qrPollTimer) {
    clearInterval(qrPollTimer)
    qrPollTimer = null
  }
}

function switchLoginMode(mode) {
  loginMode.value = mode
  authError.value = ''
  if (mode === 'qr') {
    startQrLogin()
  } else {
    stopQrPolling()
  }
}

async function startQrLogin() {
  stopQrPolling()
  authError.value = ''
  qrState.qrId = ''
  qrState.dataUrl = ''
  qrState.status = 'pending'
  chatClient.setServerUrl(serverUrl.value)
  try {
    const res = await chatClient.createQrLogin(rememberMe.value)
    qrState.qrId = res.qr_id
    const mobileUrl = `${chatClient.baseUrl}/api/auth/qr/mobile/${res.qr_id}`
    qrState.dataUrl = await QRCode.toDataURL(mobileUrl, { width: 196, margin: 1 })
    qrPollTimer = setInterval(async () => {
      try {
        const st = await chatClient.getQrStatus(qrState.qrId)
        qrState.status = st.status
        if (st.status === 'confirmed' && st.token && st.user) {
          stopQrPolling()
          chatClient.applyAuth(st.user, st.token)
          if (rememberMe.value) {
            localStorage.setItem(
              SESSION_KEY,
              JSON.stringify({
                serverUrl: serverUrl.value,
                token: st.token,
                expiresAt: Date.now() + THIRTY_DAYS_MS
              })
            )
          } else {
            localStorage.removeItem(SESSION_KEY)
          }
          await enterMainApp(st.user)
        } else if (st.status === 'expired' || st.status === 'cancelled') {
          stopQrPolling()
        }
      } catch {
        // transient network error; keep polling
      }
    }, 1200)
  } catch (err) {
    authError.value = `无法生成二维码：${err.message}`
  }
}

async function submitAuth() {
  authError.value = ''
  chatClient.setServerUrl(serverUrl.value)
  try {
    const res = isRegister.value
      ? await chatClient.register(authForm.username, authForm.password, authForm.nickname, rememberMe.value)
      : await chatClient.login(authForm.username, authForm.password, rememberMe.value)
    if (rememberMe.value) {
      localStorage.setItem(
        SESSION_KEY,
        JSON.stringify({
          serverUrl: serverUrl.value,
          token: res.token,
          expiresAt: Date.now() + THIRTY_DAYS_MS
        })
      )
    } else {
      localStorage.removeItem(SESSION_KEY)
    }
    await enterMainApp(res.user)
  } catch (err) {
    authError.value = err.message
  }
}

function logout() {
  localStorage.removeItem(SESSION_KEY)
  chatClient.logout()
  currentUser.value = null
  activeConv.value = null
  activeMessages.value = []
  if (window.electronAPI?.setBadge) {
    window.electronAPI.setBadge({ count: 0, dataUrl: '' })
  }
}

onMounted(async () => {
  if (window.electronAPI?.getLanIp) {
    try {
      const ip = await window.electronAPI.getLanIp()
      if (ip && ip !== '127.0.0.1') {
        serverUrl.value = `http://${ip}:8000`
      }
    } catch {}
  }

  const params = new URLSearchParams(window.location.search)
  const raw = localStorage.getItem(SESSION_KEY)
  if (!raw) return
  try {
    const saved = JSON.parse(raw)
    if (saved.serverUrl && !/127\.0\.0\.1|localhost/i.test(saved.serverUrl)) {
      serverUrl.value = saved.serverUrl
    }
    if (params.get('new') === '1') return
    if (!saved.token || !saved.expiresAt || Date.now() > saved.expiresAt) {
      localStorage.removeItem(SESSION_KEY)
      return
    }
    rememberMe.value = true
    const res = await chatClient.restoreSession(saved.serverUrl || serverUrl.value, saved.token)
    await enterMainApp(res.user)
  } catch {
    localStorage.removeItem(SESSION_KEY)
  }
})

function makeBadgeDataUrl(count) {
  if (count <= 0) return ''
  const canvas = document.createElement('canvas')
  canvas.width = 32
  canvas.height = 32
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#fa5151'
  ctx.beginPath()
  ctx.arc(16, 16, 15, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = '#ffffff'
  ctx.font = count > 9 ? 'bold 16px sans-serif' : 'bold 20px sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(count > 99 ? '99+' : String(count), 16, 17)
  return canvas.toDataURL('image/png')
}

function updateTaskbarBadge() {
  const unreadMsgs = conversations.value.reduce((acc, c) => acc + (c.unread_count || 0), 0)
  const total = unreadMsgs + friendRequests.value.length
  if (window.electronAPI?.setBadge) {
    window.electronAPI.setBadge({ count: total, dataUrl: makeBadgeDataUrl(total) })
  }
}

function triggerDesktopNotify(title, body) {
  if (window.electronAPI?.notifyMessage) {
    window.electronAPI.notifyMessage({ title, body })
  }
}

async function refreshAll() {
  const [cRes, fRes, rRes, gRes] = await Promise.all([
    chatClient.getConversations(),
    chatClient.getFriends(),
    chatClient.getFriendRequests(),
    chatClient.getGroups()
  ])
  conversations.value = cRes.conversations || []
  friends.value = fRes.friends || []
  friendRequests.value = rRes.requests || []
  groups.value = gRes.groups || []
  updateTaskbarBadge()
}

async function openContactsTab() {
  activeTab.value = 'contacts'
  await refreshAll()
}

async function selectConversation(target_type, target_id, name) {
  activeConv.value = { target_type, target_id, name }
  const res = await chatClient.getMessages(target_type, target_id)
  activeMessages.value = res.messages || []
  await chatClient.markRead(target_type, target_id)
  await refreshAll()
  scrollToBottom()
}

function scrollToBottom() {
  nextTick(() => {
    if (msgListRef.value) msgListRef.value.scrollTop = msgListRef.value.scrollHeight
  })
}

async function sendText() {
  if (!activeConv.value) return
  if (pastedImages.value.length) {
    const items = [...pastedImages.value]
    pastedImages.value = []
    for (const item of items) {
      try {
        const up = await chatClient.uploadFile(item.file)
        chatClient.sendChat(activeConv.value.target_type, activeConv.value.target_id, up.url, 'image')
      } finally {
        URL.revokeObjectURL(item.previewUrl)
      }
    }
  }
  const text = draftMsg.value.trim()
  if (text) {
    chatClient.sendChat(activeConv.value.target_type, activeConv.value.target_id, text, 'text')
    draftMsg.value = ''
  }
}

function onPasteComposer(evt) {
  const items = evt.clipboardData?.items || []
  let foundImage = false
  for (const item of items) {
    if (item.type && item.type.startsWith('image/')) {
      const file = item.getAsFile()
      if (file) {
        foundImage = true
        const ext = (file.type.split('/')[1] || 'png').replace(/[^a-z0-9]/gi, '')
        const namedFile = file.name ? file : new File([file], `paste_${Date.now()}.${ext}`, { type: file.type })
        pastedImages.value.push({ file: namedFile, previewUrl: URL.createObjectURL(namedFile) })
      }
    }
  }
  if (foundImage) {
    evt.preventDefault()
  }
}

function removePastedImage(idx) {
  const [removed] = pastedImages.value.splice(idx, 1)
  if (removed?.previewUrl) URL.revokeObjectURL(removed.previewUrl)
}

async function sendImage(evt) {
  const file = evt.target.files?.[0]
  if (!file || !activeConv.value) return
  const up = await chatClient.uploadFile(file)
  chatClient.sendChat(activeConv.value.target_type, activeConv.value.target_id, up.url, 'image')
  evt.target.value = ''
}

function formatBytes(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

async function sendFile(evt) {
  const file = evt.target.files?.[0]
  if (!file || !activeConv.value) return
  const up = await chatClient.uploadFile(file)
  const payload = JSON.stringify({ url: up.url, name: up.filename || file.name, size: formatBytes(file.size) })
  chatClient.sendChat(activeConv.value.target_type, activeConv.value.target_id, payload, 'file')
  evt.target.value = ''
}

function parseFileMsg(content) {
  try {
    const parsed = JSON.parse(content)
    if (parsed && parsed.url) return parsed
  } catch {}
  return { url: content, name: '下载文件', size: '' }
}

function insertEmoji(emoji) {
  draftMsg.value += emoji
  showEmojiPicker.value = false
}

function isInCallWith(targetType, targetId) {
  return liveCall.active && liveCall.targetType === targetType && liveCall.targetId === targetId
}

function onCallStateChange(state) {
  Object.assign(liveCall, state)
}

function onCallEnded({ targetType, targetId, summary }) {
  if (targetType && targetId && summary) {
    chatClient.sendChat(targetType, targetId, summary, 'call')
  }
}

async function doSearchUsers() {
  if (!searchKeyword.value.trim()) return
  const res = await chatClient.searchUsers(searchKeyword.value.trim())
  searchResults.value = res.users || []
}

async function requestFriend(userId) {
  try {
    await chatClient.sendFriendRequest(userId, `我是 ${currentUser.value.nickname}`)
    alert('好友申请已发送')
  } catch (err) {
    alert(err.message)
  }
}

async function acceptReq(id) {
  await chatClient.acceptFriendRequest(id)
  await refreshAll()
}

async function rejectReq(id) {
  await chatClient.rejectFriendRequest(id)
  await refreshAll()
}

async function createGroup() {
  if (!selectedGroupMemberIds.value.length) {
    alert('请至少选择一位好友发起群聊')
    return
  }
  const res = await chatClient.createGroup('', selectedGroupMemberIds.value)
  selectedGroupMemberIds.value = []
  showCreateGroup.value = false
  await refreshAll()
  selectConversation('group', res.group.id, res.group.name)
  activeTab.value = 'chat'
}

async function changeMyAvatar(evt) {
  const file = evt.target.files?.[0]
  if (!file) return
  try {
    const up = await chatClient.uploadFile(file)
    const res = await chatClient.updateMyAvatar(up.url)
    currentUser.value = res.user
    if (profileUser.value && profileUser.value.is_self) {
      profileUser.value.avatar = res.user.avatar
    }
    await refreshAll()
  } catch (err) {
    alert(err.message)
  } finally {
    evt.target.value = ''
  }
}

async function onGroupUpdated({ groupId, name }) {
  if (activeConv.value && activeConv.value.target_type === 'group' && activeConv.value.target_id === groupId && name) {
    activeConv.value.name = name
  }
  await refreshAll()
}

async function onGroupLeft(groupId) {
  if (activeConv.value && activeConv.value.target_type === 'group' && activeConv.value.target_id === groupId) {
    activeConv.value = null
    activeMessages.value = []
  }
  showGroupSettings.value = false
  await refreshAll()
}

function startCall(mediaType) {
  if (!activeConv.value || !callModalRef.value) return
  callModalRef.value.startOutgoingCall({
    targetType: activeConv.value.target_type,
    targetId: activeConv.value.target_id,
    targetName: activeConv.value.name,
    mediaType
  })
}

async function scanLanPeers() {
  lanPeers.value = []
  if (window.electronAPI) {
    await window.electronAPI.scanLanPeers()
  }
}

function openNewWindow() {
  if (window.electronAPI) window.electronAPI.openNewWindow()
}

async function openProfile(userId) {
  try {
    const res = await chatClient.getUserProfile(userId)
    profileUser.value = res.user
    remarkDraft.value = res.user.remark || ''
  } catch (err) {
    alert(err.message)
  }
}

async function saveRemark() {
  if (!profileUser.value) return
  try {
    const res = await chatClient.updateFriendRemark(profileUser.value.id, remarkDraft.value)
    profileUser.value.remark = res.remark
    profileUser.value.display_name = res.remark || profileUser.value.nickname
    if (
      activeConv.value &&
      activeConv.value.target_type === 'private' &&
      activeConv.value.target_id === profileUser.value.id
    ) {
      activeConv.value.name = profileUser.value.display_name
    }
    await refreshAll()
  } catch (err) {
    alert(err.message)
  }
}

function openUserMoments(user) {
  momentsFilterUser.value = { id: user.id, nickname: user.display_name || user.nickname }
  profileUser.value = null
  activeTab.value = 'moments'
}

function chatWithProfileUser() {
  if (!profileUser.value) return
  const u = profileUser.value
  profileUser.value = null
  activeTab.value = 'chat'
  selectConversation('private', u.id, u.display_name || u.nickname)
}

function appendMessageUnique(msg) {
  if (!msg || !msg.id) return false
  if (activeMessages.value.some((m) => m.id === msg.id)) return false
  activeMessages.value.push(msg)
  return true
}

const offStatus = chatClient.on('ws_status', (s) => (wsStatus.value = s))
const offAck = chatClient.on('ack', async ({ payload }) => {
  const msg = payload?.message
  if (msg && activeConv.value && msg.target_type === activeConv.value.target_type) {
    const match =
      msg.target_type === 'group'
        ? msg.target_id === activeConv.value.target_id
        : msg.target_id === activeConv.value.target_id || msg.sender_id === activeConv.value.target_id
    if (match && appendMessageUnique(msg)) {
      scrollToBottom()
    }
  }
  await refreshAll()
})
const offChat = chatClient.on('chat', async ({ payload }) => {
  const msg = payload?.message
  if (!msg || !msg.id) return
  const isDuplicate = seenMsgIds.has(msg.id)
  seenMsgIds.add(msg.id)

  let isViewingNow = false
  if (activeConv.value && msg.target_type === activeConv.value.target_type) {
    const match =
      msg.target_type === 'group'
        ? msg.target_id === activeConv.value.target_id
        : msg.sender_id === activeConv.value.target_id
    if (match) {
      if (appendMessageUnique(msg)) {
        scrollToBottom()
      }
      if (document.hasFocus() && activeTab.value === 'chat') {
        isViewingNow = true
        await chatClient.markRead(activeConv.value.target_type, activeConv.value.target_id)
      }
    }
  }
  if (!isDuplicate && (!document.hasFocus() || !isViewingNow)) {
    const preview = msg.msg_type === 'image' ? '[图片]' : msg.msg_type === 'file' ? '[文件]' : msg.content
    triggerDesktopNotify(msg.sender_nickname || 'AjouWeChat 新消息', preview)
  }
  await refreshAll()
})
function openMsgMenu(evt, msg) {
  const isMine = msg.sender_id === currentUser.value?.id
  const sentAt = msg.timestamp || new Date(msg.created_at.replace(' ', 'T')).getTime()
  const withinTwoMin = Date.now() - sentAt <= 2 * 60 * 1000
  const canRecall = isMine && !msg.recalled && withinTwoMin
  if (!canRecall && msg.msg_type !== 'text') return
  msgMenu.visible = true
  msgMenu.x = Math.min(evt.clientX, window.innerWidth - 130)
  msgMenu.y = Math.min(evt.clientY, window.innerHeight - 90)
  msgMenu.msg = msg
  msgMenu.canRecall = canRecall
}

function closeMsgMenu() {
  msgMenu.visible = false
  showEmojiPicker.value = false
}

async function copyMenuMsg() {
  if (msgMenu.msg?.content) {
    try {
      await navigator.clipboard.writeText(msgMenu.msg.content)
    } catch {}
  }
  closeMsgMenu()
}

async function recallMenuMsg() {
  const target = msgMenu.msg
  closeMsgMenu()
  if (!target) return
  try {
    await chatClient.recallMessage(target.id)
    target.recalled = true
    target.content = ''
    await refreshAll()
  } catch (err) {
    alert(err.message)
  }
}

const offRecall = chatClient.on('recall', async ({ payload }) => {
  const mid = payload?.message_id
  if (mid) {
    const found = activeMessages.value.find((m) => m.id === mid)
    if (found) {
      found.recalled = true
      found.content = ''
    }
  }
  await refreshAll()
})

const offFriend = chatClient.on('friend_notify', async ({ payload }) => {
  if (payload?.event === 'new_request') {
    triggerDesktopNotify('新的好友申请', `${payload.user?.nickname || '有人'} 请求添加你为好友`)
  } else if (payload?.event === 'accepted') {
    triggerDesktopNotify('好友申请已通过', `${payload.user?.nickname || '对方'} 已同意你的好友申请`)
  }
  await refreshAll()
})

const onWindowFocus = async () => {
  if (currentUser.value && activeConv.value && activeTab.value === 'chat') {
    await chatClient.markRead(activeConv.value.target_type, activeConv.value.target_id)
    await refreshAll()
  }
}
window.addEventListener('focus', onWindowFocus)
window.addEventListener('click', closeMsgMenu)
const offLan = window.electronAPI
  ? window.electronAPI.onLanPeerFound((peer) => {
      if (!lanPeers.value.some((p) => p.user_id === peer.user_id)) {
        lanPeers.value.push(peer)
      }
    })
  : () => {}

onBeforeUnmount(() => {
  stopQrPolling()
  offStatus()
  offAck()
  offChat()
  offRecall()
  offFriend()
  offLan()
  window.removeEventListener('focus', onWindowFocus)
  window.removeEventListener('click', closeMsgMenu)
})
</script>
