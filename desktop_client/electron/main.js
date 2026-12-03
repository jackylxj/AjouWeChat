const { app, BrowserWindow, ipcMain, session, Notification, nativeImage } = require('electron')
const path = require('path')
const dgram = require('dgram')
const os = require('os')

app.setAppUserModelId('edu.ajou.wechat')

function detectRealLanIp() {
  const ifaces = os.networkInterfaces()
  const candidates = []
  for (const [name, addrs] of Object.entries(ifaces)) {
    const lower = name.toLowerCase()
    if (/vmware|vmnet|virtual|vbox|hyper-v|docker|vethernet|tailscale|bluetooth|蓝牙|loopback/.test(lower)) {
      continue
    }
    for (const info of addrs || []) {
      if (info.family !== 'IPv4' || info.internal) continue
      if (info.address.startsWith('169.254.') || info.address.startsWith('100.')) continue
      let score = 10
      if (/wlan|wi-fi|wifi|无线/.test(lower)) score = 100
      else if (/ethernet|以太网|en0|eth0/.test(lower)) score = 80
      if (info.address === '192.168.137.1') score = 20
      candidates.push({ ip: info.address, score })
    }
  }
  candidates.sort((a, b) => b.score - a.score)
  return candidates[0]?.ip || '127.0.0.1'
}

const UDP_PORT = 37020
let udpSocket = null
let currentIdentity = null
const windows = new Set()

function createWindow(extraQuery = '') {
  const win = new BrowserWindow({
    width: 1060,
    height: 700,
    minWidth: 860,
    minHeight: 580,
    title: 'AjouWeChat',
    backgroundColor: '#f5f5f5',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  })

  win.setMenuBarVisibility(false)

  const isDev = !app.isPackaged && process.env.VITE_DEV !== '0'
  if (isDev) {
    win.loadURL(`http://127.0.0.1:5173${extraQuery ? `?${extraQuery}` : ''}`)
  } else {
    win.loadFile(path.join(__dirname, '../dist/index.html'), extraQuery ? { search: extraQuery } : undefined)
  }

  windows.add(win)
  win.on('focus', () => {
    win.flashFrame(false)
  })
  win.on('closed', () => windows.delete(win))
  return win
}

function broadcastToWindows(channel, data) {
  for (const win of windows) {
    if (!win.isDestroyed()) {
      win.webContents.send(channel, data)
    }
  }
}

function ensureUdpSocket() {
  if (udpSocket) return udpSocket
  const sock = dgram.createSocket({ type: 'udp4', reuseAddr: true })
  sock.on('error', (err) => {
    console.error('[UDP Discovery] error:', err.message)
  })
  sock.on('message', (msg, rinfo) => {
    try {
      const data = JSON.parse(msg.toString('utf8'))
      if (data.cmd === 'DISCOVER_WHOAMI' && currentIdentity) {
        if (data.user_id !== currentIdentity.user_id) {
          const reply = Buffer.from(
            JSON.stringify({
              cmd: 'DISCOVER_HERE',
              user_id: currentIdentity.user_id,
              username: currentIdentity.username,
              nickname: currentIdentity.nickname
            })
          )
          sock.send(reply, rinfo.port, rinfo.address)
          broadcastToWindows('udp:peer', { ...data, ip: rinfo.address })
        }
      } else if (data.cmd === 'DISCOVER_HERE') {
        if (!currentIdentity || data.user_id !== currentIdentity.user_id) {
          broadcastToWindows('udp:peer', { ...data, ip: rinfo.address })
        }
      }
    } catch {
      // ignore non-protocol packets
    }
  })
  sock.bind(UDP_PORT, () => {
    try {
      sock.setBroadcast(true)
    } catch (err) {
      console.error('[UDP Discovery] setBroadcast failed:', err.message)
    }
  })
  udpSocket = sock
  return sock
}

app.whenReady().then(() => {
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
    if (permission === 'media' || permission === 'notifications') {
      callback(true)
    } else {
      callback(false)
    }
  })

  ipcMain.handle('udp:register', (_evt, identity) => {
    currentIdentity = identity
    ensureUdpSocket()
    return { ok: true, port: UDP_PORT }
  })

  ipcMain.handle('udp:scan', () => {
    const sock = ensureUdpSocket()
    if (!currentIdentity) return { ok: false }
    const packet = Buffer.from(
      JSON.stringify({
        cmd: 'DISCOVER_WHOAMI',
        user_id: currentIdentity.user_id,
        username: currentIdentity.username,
        nickname: currentIdentity.nickname
      })
    )
    sock.send(packet, UDP_PORT, '255.255.255.255')
    sock.send(packet, UDP_PORT, '127.0.0.1')
    return { ok: true }
  })

  ipcMain.handle('window:new', () => {
    createWindow('new=1')
    return { ok: true }
  })

  ipcMain.handle('net:getLanIp', () => detectRealLanIp())

  ipcMain.handle('notify:message', (evt, { title, body }) => {
    const win = BrowserWindow.fromWebContents(evt.sender)
    if (win && !win.isDestroyed() && !win.isFocused()) {
      win.flashFrame(true)
    }
    if (Notification.isSupported()) {
      const n = new Notification({
        title: title || 'AjouWeChat 新消息',
        body: body || '',
        silent: false
      })
      n.on('click', () => {
        if (win && !win.isDestroyed()) {
          if (win.isMinimized()) win.restore()
          win.show()
          win.focus()
          win.flashFrame(false)
        }
      })
      n.show()
    }
    return { ok: true }
  })

  ipcMain.handle('notify:badge', (evt, { count, dataUrl }) => {
    const win = BrowserWindow.fromWebContents(evt.sender)
    if (!win || win.isDestroyed()) return { ok: false }
    if (count > 0 && dataUrl) {
      const img = nativeImage.createFromDataURL(dataUrl)
      win.setOverlayIcon(img, `${count} 条未读消息`)
      win.setTitle(`(${count > 99 ? '99+' : count}) AjouWeChat`)
    } else {
      win.setOverlayIcon(null, '')
      win.setTitle('AjouWeChat')
    }
    return { ok: true }
  })

  createWindow()
})

app.on('window-all-closed', () => {
  if (udpSocket) {
    try {
      udpSocket.close()
    } catch {}
    udpSocket = null
  }
  if (process.platform !== 'darwin') app.quit()
})
