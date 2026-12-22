const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('studyWindow', {
  preview: file => ipcRenderer.send('study-window:preview', file),
  setZoom: percent => ipcRenderer.send('study-window:set-zoom', percent),
});
