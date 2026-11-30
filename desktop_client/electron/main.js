const { app, BrowserWindow, ipcMain, session } = require('electron')
const path = require('path')
const dgram = require('dgram')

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
