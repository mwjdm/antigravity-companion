"""Local control-panel commands. No server or extra application bundle."""
import sys,json,os,fcntl,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import update_check as u
from runtime import config, enabled
ROOT=u.ROOT

def proxy():
 try:
  import worker
  return worker.endpoint() or ''
 except ImportError:
  sys.path.insert(0,str(Path.home()/'Library/Application Support/AI Dock Proxy'))
  from prepare import endpoint
  return endpoint() or ''

def status():
 latest=[]
 try:
  cache=json.loads((ROOT/'official-release-sources.json').read_text())
  latest=[v for v in cache.values() if isinstance(v,dict) and v.get('version')]
 except (OSError,ValueError):pass
 best=max(latest,key=lambda v:u.version_key(v['version'])) if latest else {}
 try:plugin=json.loads((Path.home()/'.gemini/config/plugins/agy-capsule/plugin.json').read_text()).get('version')
 except (OSError,ValueError):plugin=None
 try:logs=u.LOG.read_text().splitlines()[-24:]
 except OSError:logs=[]
 from capsule import check_patch
 try:patched=check_patch(u.APP)
 except (OSError,KeyError,ValueError):patched=False
 try:
  from proxy_session import STATE, core_socket, api
  connected=bool(api(core_socket()).get('tun',{}).get('enable')) and STATE.exists()
 except Exception:connected=False
 return dict(features=config()['features'], proxy_active=connected, capsule_ready=patched, groups=config().get('app_proxy_groups',{}), installed=u.version(),latest=best.get('version'),checked=best.get('checked_at'),pending=(ROOT/'prepared-update.json').exists(),plugin=plugin,reminder=u.load_state(),logs=logs)

def main():
 action=sys.argv[1]
 if action=='status':print(json.dumps(status(),ensure_ascii=False));return
 allowed={'check','update_official','update_localized','resume','localize','capsule_update'}
 if action not in allowed:raise ValueError('未知操作')
 if action != 'capsule_update' and not enabled('updates'):
  raise RuntimeError('已使用官方更新；Companion 的软件更新和汉化功能已停用。')
 if action == 'capsule_update' and not enabled('capsule_updates'):
  raise RuntimeError('胶囊更新已停用。')
 with (ROOT/'update.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('已有更新任务运行，请完成现有更新窗口后重试。')
  p=proxy()
  if action=='capsule_update':
   from capsule import plugin_update
   plugin_update(p,u.log);return
  if action=='resume':
   item=u.read_prepared()
   if not item:raise RuntimeError('没有待安装版本，请先检查或准备更新。')
   u.finish_prepared(item,p);return
  if action=='localize':u.refresh_localization(u.version(),p);return
  from official_releases import discover
  release=discover(u.version(),p,u.curl,u.parse_manifest,u.log,ROOT/'official-release-sources.json')
  if action=='check':return
  if u.version_key(release['version'])<=u.version_key(u.version()):u.log('Control center: already current');return
  state=u.load_state()
  for key in ('remind_after','remind_version','ignored_version','waiting_localization_target','waiting_localization_at'):state.pop(key,None)
  u.save_state(state)
  u.install(release['version'],release['url'],release['checksum'],p,without_localization=action=='update_official')

if __name__=='__main__':
 try:main()
 except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
