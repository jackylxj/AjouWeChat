const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('electronAPI', {
  registerUdp: (identity) => ipcRenderer.invoke('udp:register', identity),
  scanLanPeers: () => ipcRenderer.invoke('udp:scan'),
  onLanPeerFound: (cb) => {
    const listener = (_evt, peer) => cb(peer)
    ipcRenderer.on('udp:peer', listener)
    return () => ipcRenderer.removeListener('udp:peer', listener)
  },
  openNewWindow: () => ipcRenderer.invoke('window:new')
})
