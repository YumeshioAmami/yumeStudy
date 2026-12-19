const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('studyWindow', {
  setZoom: percent => ipcRenderer.send('study-window:set-zoom', percent),
});
