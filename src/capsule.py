"""Upstream capsule updates and parameter-based launching; never modify an app."""
import fcntl,json,os,shutil,subprocess,tempfile,time
from pathlib import Path
from runtime import ROOT, enabled, app_path, node_path, config
from app_support import pids


def debug_ready():
    """A stale port file is insufficient: confirm the current app owns its listener."""
    path=Path.home()/'Library/Application Support/Antigravity/DevToolsActivePort'
    try:
        port=int(path.read_text().splitlines()[0])
        if not 1<=port<=65535:return False
        result=subprocess.run(['/usr/sbin/lsof','-nP','-a','-iTCP:'+str(port),'-sTCP:LISTEN','-Fp'],capture_output=True,text=True,timeout=5)
        listeners={int(line[1:]) for line in result.stdout.splitlines() if line.startswith('p') and line[1:].isdigit()}
        return bool(listeners.intersection(pids()))
    except (OSError,ValueError,IndexError):return False


def launch():
    if not app_path().is_dir():raise RuntimeError('未找到 Antigravity，请先安装官方 App。')
    if pids() and not debug_ready():
        raise RuntimeError('请保存并用 ⌘Q 退出 Antigravity，再点“启动 Anti（含胶囊）”。官方 App 无需补丁或重签名。')
    subprocess.run(['/usr/bin/open','-a',str(app_path()),'--args','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0'],capture_output=True,check=True,timeout=15)
    return {'message':'已使用官方 App 启动参数打开 Antigravity，底栏胶囊由原插件提供。'}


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
