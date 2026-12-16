const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('companion',{status:()=>ipcRenderer.invoke('companion:status'),action:name=>ipcRenderer.invoke('companion:action',name)});
