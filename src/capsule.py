"""Local startup compatibility patch and trusted agy-capsule updates."""
import copy,fcntl,hashlib,json,os,shutil,struct,subprocess,tempfile,time
from pathlib import Path
from runtime import ROOT, enabled, app_path, node_path, config
MARKER='// AI Dock Proxy: capsule CDP v2'
PATCH='''// AI Dock Proxy: capsule CDP v2
require("electron").app.commandLine.appendSwitch("remote-debugging-address", "127.0.0.1");
require("electron").app.commandLine.appendSwitch("remote-debugging-port", "0");
'''
PATCH += '\ntry { require(' + json.dumps(str(ROOT / 'control_center.cjs')) + '); } catch (error) { console.error("Companion panel:", error.message); }\n'


def patch_app(app, node=None):
 if not enabled('capsule'):return False
 node = node or node_path()
 from asar import asar_info
 app=Path(app);p=app/'Contents/Resources/app.asar';package,header,base=asar_info(p)
 main=package.get('main')
 if main not in ('dist/main.js','./dist/main.js'):raise ValueError('未知 Antigravity 主入口，停止胶囊补丁')
 e=header['files']['dist']['files']['main.js']
 raw=p.read_bytes();code=raw[base+int(e['offset']):base+int(e['offset'])+e['size']].decode()
 if MARKER in code:return False
 if 'require("electron")' not in code or '.whenReady()' not in code:raise ValueError('Electron 入口变化，需检查胶囊兼容性')
 text=code.replace('"use strict";', '"use strict";\n'+PATCH,1)
 if text==code:raise ValueError('主入口缺少已知注入点')
 with tempfile.TemporaryDirectory() as tmp:
  script=Path(tmp)/'main.js';script.write_text(text)
  subprocess.run([node,'--check',str(script)],check=True,capture_output=True,timeout=10)
 header=copy.deepcopy(header);chunks=[];offset=0
 def walk(tree,prefix=''):
  nonlocal offset
  for name,entry in tree.get('files',{}).items():
   path=prefix+name
   if 'files' in entry:walk(entry,path+'/')
   elif 'offset' in entry and not entry.get('unpacked'):
    content=text.encode() if path=='dist/main.js' else raw[base+int(entry['offset']):base+int(entry['offset'])+entry['size']]
    if len(content)!=(len(text.encode()) if path=='dist/main.js' else entry['size']):raise ValueError('ASAR 内容不完整')
    entry.update(offset=str(offset),size=len(content));offset+=len(content);chunks.append(content)
    if path=='dist/main.js' and 'integrity' in entry:
     block=entry['integrity'].get('blockSize',4194304)
     entry['integrity']={'algorithm':'SHA256','hash':hashlib.sha256(content).hexdigest(),'blockSize':block,'blocks':[hashlib.sha256(content[i:i+block]).hexdigest() for i in range(0,len(content),block)]}
 walk(header)
 encoded=json.dumps(header,ensure_ascii=False,separators=(',',':')).encode();payload=4+len(encoded);padding=(-payload)%4
 inner=struct.pack('<II',payload+padding,len(encoded))+encoded+b'\0'*padding
 temporary=p.with_suffix('.capsule-stage')
 try:
  temporary.write_bytes(struct.pack('<II',4,len(inner))+inner+b''.join(chunks))
  assert asar_info(temporary)[0]['version']==package['version']
  os.chmod(temporary,p.stat().st_mode);temporary.replace(p)
 finally:
  temporary.unlink(missing_ok=True)
 return True

def check_patch(app):
 from asar import asar_info
 p=Path(app)/'Contents/Resources/app.asar';_,h,base=asar_info(p);e=h['files']['dist']['files']['main.js']
 with p.open('rb') as f:f.seek(base+int(e['offset']));return MARKER.encode() in f.read(e['size'])

def plugin_update(proxy,log):
 """One bounded check per Antigravity start; never touch the user's source checkout."""
 if not enabled('capsule_updates'):return
 with (ROOT/'capsule-update.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return
  env=dict(os.environ,GIT_TERMINAL_PROMPT='0',HTTP_PROXY=proxy,HTTPS_PROXY=proxy,ALL_PROXY=proxy)
  env['AGY_CAPSULE_PLUGINS_DIR'] = str(Path(config()['paths']['plugin_root']).expanduser())
  repo='https://github.com/Lumidarin/agy-capsule.git'
  def git(args,timeout=40):
   r=subprocess.run(['/usr/bin/git',*args],capture_output=True,text=True,env=env,timeout=timeout,check=True);return r.stdout.strip()
  try:
   sha=git(['ls-remote',repo,'refs/heads/main'],20).split()[0]
   statefile=ROOT/'capsule-plugin-state.json'
   try:state=json.loads(statefile.read_text())
   except (OSError,ValueError):state={}
   destination=Path(config()['paths']['plugin_root']).expanduser()/'agy-capsule'
   if state.get('commit')==sha and (destination/'plugin.json').is_file():
    log('agy-capsule is current: '+sha[:12]);return
   with tempfile.TemporaryDirectory(prefix='.capsule-update-',dir=ROOT) as tmp:
    tmp=Path(tmp);source=tmp/'source'
    git(['clone','--depth','1','--branch','main',repo,str(source)],90)
    actual=git(['-C',str(source),'rev-parse','HEAD'])
    if actual!=sha:raise ValueError('插件发布在下载期间改变，下次启动重查')
    plugin=source/'agy-capsule';manifest=json.loads((plugin/'plugin.json').read_text())
    if manifest.get('name')!='agy-capsule':raise ValueError('插件标识不匹配')
    for f in plugin.rglob('*'):
     if f.is_symlink():raise ValueError('插件包含意外链接')
     if f.suffix=='.mjs':subprocess.run([node_path(),'--check',str(f)],capture_output=True,timeout=10,check=True)
    backup=tmp/'previous'
    if destination.exists():shutil.copytree(destination,backup)
    try:
     if not enabled('capsule_updates'):return
     r=subprocess.run(['/bin/sh',str(source/'update.sh')],env=env,capture_output=True,text=True,timeout=45,check=True)
     if json.loads((destination/'plugin.json').read_text()).get('version')!=manifest.get('version'):raise ValueError('插件安装验证失败')
    except BaseException:
     if backup.exists():
      if destination.exists():shutil.rmtree(destination)
      shutil.copytree(backup,destination)
     raise
    state={'commit':sha,'version':manifest.get('version'),'checked_at':time.time()}
    p=statefile.with_suffix('.tmp');p.write_text(json.dumps(state,indent=2));p.replace(statefile)
    log('agy-capsule auto-updated: '+str(manifest.get('version'))+' / '+sha[:12])
  except Exception as error:log('agy-capsule update skipped; installed plugin retained: '+str(error))

def sign_app(app):
 import plistlib
 app=Path(app);p=app/'Contents/Info.plist';d=plistlib.loads(p.read_bytes())
 archive=app/'Contents/Resources/app.asar'
 with archive.open('rb') as f:
  n=struct.unpack('<4I',f.read(16))[3];h=hashlib.sha256(f.read(n)).hexdigest()
 if 'Resources/app.asar' in d.get('ElectronAsarIntegrity',{}):
  d['ElectronAsarIntegrity']['Resources/app.asar'].update(algorithm='SHA256',hash=h);p.write_bytes(plistlib.dumps(d,sort_keys=False))
 for attr in ['com.apple.FinderInfo','com.apple.ResourceFork']:
  subprocess.run(['/usr/bin/xattr','-dr',attr,str(app)],capture_output=True,timeout=15)
 subprocess.run(['/usr/bin/codesign','--force','--deep','--sign','-',str(app)],capture_output=True,check=True,timeout=60)
 subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict',str(app)],capture_output=True,check=True,timeout=60)

def ensure_capsule(proxy,log):
 """Repair an unpatched app only on an explicit, safe quit confirmation."""
 if not enabled('capsule'):return True
 app=app_path()
 if check_patch(app):return True
 from update_check import run,dialog,running,prune_backups,version
 with tempfile.TemporaryDirectory(prefix='.capsule-repair-',suffix='.noindex',dir=app.parent) as tmp:
  stage=Path(tmp)/'Antigravity.app';original_version=version()
  run(['/usr/bin/ditto',str(app),str(stage)],timeout=90)
  patch_app(stage);sign_app(stage)
  log('Capsule startup patch prepared and signature verified for '+original_version)
  answer=dialog('胶囊启动兼容补丁已准备完成。\n请保存工作，用 ⌘Q 完全退出 Antigravity，然后点“已退出，继续”。\n完成后会用原版图标启动，无需插件快捷方式。',('取消','下次再说','已退出，继续'),seconds=120)
  if answer!='已退出，继续' or running():
   log('Capsule patch install deferred; live app untouched');return False
  if not enabled('capsule'):return False
  if version()!=original_version:raise RuntimeError('应用版本改变，请下次重试')
  backup=ROOT/'previous-app.noindex';backup.mkdir(exist_ok=True)
  old=backup/('Antigravity-'+original_version+'-'+str(time.time_ns())+'.rollback')
  app.rename(old)
  try:
   stage.rename(app)
   env=dict(os.environ,HTTP_PROXY=proxy,HTTPS_PROXY=proxy,ALL_PROXY=proxy)
   run(['/usr/bin/open','-a',str(app)],env=env)
  except BaseException:
   if app.exists():app.rename(Path(tmp)/'failed.app')
   old.rename(app);raise
  prune_backups(old);log('Capsule startup patch installed: '+original_version)
  return True
