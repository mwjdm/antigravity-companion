// Existing Antigravity bootstrap opens the single native settings app.
const {app,Menu,MenuItem,dialog}=require('electron');
const path=require('path'),fs=require('fs'),os=require('os'),{execFile}=require('child_process');
const root=path.join(os.homedir(),'Library/Application Support/Antigravity Companion');
function open(){
  let configured='';try{configured=JSON.parse(fs.readFileSync(path.join(root,'config.json'),'utf8')).desktop_app||''}catch{}
  const candidate=[configured,path.join(os.homedir(),'Applications/AI Proxy.app'),'/Applications/AI Proxy.app'].find(p=>p&&fs.existsSync(p));
  if(!candidate){dialog.showErrorBox('找不到 AI Proxy','请从应用文件夹打开 AI Proxy；项目提供 build_app.py 可重新生成设置 App。');return}
  execFile('/usr/bin/open',[candidate],error=>{if(error)dialog.showErrorBox('无法打开 AI Proxy',error.message)});
}
function installMenu(){const menu=Menu.getApplicationMenu();if(!menu||menu.getMenuItemById('companion-control-center'))return;const submenu=menu.items[0]?.submenu;if(submenu){submenu.append(new MenuItem({type:'separator'}));submenu.append(new MenuItem({id:'companion-control-center',label:'代理与胶囊…',accelerator:'CommandOrControl+Alt+U',click:open}))}}
app.whenReady().then(()=>{installMenu();setTimeout(installMenu,2000);setInterval(installMenu,10000)});
module.exports={open};
