const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('clcNative', {
  hideFromCapture: on => ipcRenderer.send('clc-hide-from-capture', on),
  screenStatus: () => ipcRenderer.invoke('clc-screen-status'),
  openScreenPane: () => ipcRenderer.send('clc-open-screen-pane'),
});
