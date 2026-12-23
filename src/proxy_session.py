#!/usr/bin/python3
"""Share a temporary Clash overlay across Gemini, Antigravity and ChatGPT."""
import datetime, hashlib, json, os, pathlib, re, signal, subprocess, sys, time, uuid, fcntl
from runtime import ROOT, LOG, config, enabled, app_path
BASE=ROOT
STATE=BASE/'tun-session.json'
APP_EXECUTABLES=tuple(str(app_path(k)/'Contents/MacOS'/n) for k,n in [('gemini','Gemini'),('antigravity','Antigravity'),('chatgpt','ChatGPT')])
CONFIG=pathlib.Path(config()['paths']['clash_config']).expanduser()
# Mihomo permits config reloads only within its existing work directory.
SESSION=CONFIG.parent/'antigravity-companion-session.yaml'
def log(s):
 with LOG.open('a') as f:f.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {s}\n')
def core_socket():
 configured=config().get('control_socket')
 if configured:
  if not pathlib.Path(configured).exists():raise RuntimeError('配置的 Mihomo Unix socket 不存在')
  return configured
 s=subprocess.check_output(['/bin/ps','-axo','comm=,args='],text=True,errors='replace')
 for line in s.splitlines():
  if 'mihomo' in line.lower():
   m=re.search(r'-ext-ctl-unix\s+(\S+)',line)
   if m and pathlib.Path(m[1]).exists():return m[1]
 raise RuntimeError('没有找到正在运行的 Clash 内核。请先打开 Clash Party。')
def api(sock,patch=None,path=None,route='/configs'):
 args=['/usr/bin/curl','--unix-socket',sock,'--max-time','8','--fail-with-body','-sS','http://localhost'+route+('?force=true' if path else '')]
 data={'path':str(path)} if path else patch
 if data is not None:args+=['-X','PUT' if path else 'PATCH','-H','Content-Type: application/json','--data-binary',json.dumps(data)]
 p=subprocess.run(args,capture_output=True,text=True,errors='replace')
 if p.returncode:
  try:reason=json.loads(p.stdout).get('message') or p.stdout
  except (ValueError,AttributeError):reason=p.stdout or p.stderr
  raise RuntimeError('Clash API: '+reason[:500])
 return json.loads(p.stdout) if p.stdout.strip() else {}
def gemini_pids():
 s=subprocess.check_output(['/bin/ps','-axo','pid=,comm='],text=True,errors='replace')
 return [int(x.split(None,1)[0]) for x in s.splitlines() if any(x.strip().endswith(p) for p in APP_EXECUTABLES)]
def watcher_alive(pid):
 try:
  s=subprocess.check_output(['/bin/ps','-p',str(pid),'-o','args='],text=True,errors='replace',stderr=subprocess.DEVNULL)
  return str(pathlib.Path(__file__))+' watch' in s
 except subprocess.CalledProcessError:return False
def restore(st):
 try:
  current=json.loads(STATE.read_text())
  if current.get('id')!=st.get('id'):return
  if core_socket()==st['socket']:
   if hashlib.sha256(CONFIG.read_bytes()).hexdigest()==st['config_hash']:
    api(st['socket'],path=CONFIG)
    api(st['socket'],{'tun':{'enable':st['previous_tun']},'mode':st['previous_mode']})
    log('Gemini, Antigravity and ChatGPT exited; restored original Clash config and TUN state')
   else:log('Clash config changed during Gemini session; preserved newer user config')
 except Exception as e:log('Clash restore failed: '+str(e))
 finally:
  if STATE.exists() and json.loads(STATE.read_text()).get('id')==st.get('id'):STATE.unlink()
def select_group(text, app=None):
 groups=re.findall(r'(?m)^  - name:\s*(.+)$', text[text.find('\nproxy-groups:'):text.find('\nrules:')])
 groups=[g.strip().strip('\"\'') for g in groups]
 settings=config()
 requested=settings.get('app_proxy_groups',{}).get(app) or settings.get('proxy_group','auto')
 if requested!='auto':
  if requested not in groups:raise RuntimeError('代理组不存在：'+requested)
  return requested
 for name in ('PrivacyProxy','PROXY','Proxy','代理选择'):
  if name in groups:return name
 for line in text.splitlines():
  match=re.search(r'(?:MATCH|FINAL),([^,\s]+)',line)
  if match and match[1] in groups:return match[1]
 if len(groups)==1:return groups[0]
 raise RuntimeError('请运行 companion configure --proxy-group 你的代理组名')

def prepare():
 raw=CONFIG.read_bytes();s=raw.decode()
 # TLS SNI must replace stale local DNS IPs when forwarding through the node.
 start=s.index('\nsniffer:');end=s.find('\n',start+1)
 tail=s[start:];m=re.search(r'\n[^\s#][^\n]*:',tail[1:]);stop=start+1+m.start() if m else len(s)
 block=s[start:stop]
 if '  override-destination: false' in block:block=block.replace('  override-destination: false','  override-destination: true',1)
 elif '  override-destination: true' not in block:raise RuntimeError('无法识别 Clash sniffer 配置。')
 s=s[:start]+block+s[stop:]
 s,n=re.subn(r'(?m)^(tun:\n  enable:) (?:false|true)$',r'\1 true',s,count=1)
 if n!=1:raise RuntimeError('无法识别 Clash TUN 配置。')
 families={
  'chatgpt':['ChatGPT','ChatGPT Helper','ChatGPT Helper (Renderer)','ChatGPT Helper (GPU)','Codex (Aperitif)','Codex (Aperitif Renderer)'],
  'gemini':['Gemini'],
  'antigravity':['Antigravity','Antigravity Helper','Antigravity Helper (Renderer)','Antigravity Helper (GPU)']}
 settings=config();nodes=settings.get('app_proxy_nodes',{})
 from auto_routing import normalize, definition, inject
 automatic=normalize(settings.get('app_proxy_auto',{}),nodes)
 available=api(core_socket(),route='/proxies').get('proxies',{}) if any(nodes.values()) or automatic else {}
 definitions=[]
 targets={}
 for app in families:
  if app in automatic:
   source=available.get(select_group(s,app),{})
   item=definition(app,automatic[app]['nodes'],available,source.get('testUrl') or 'https://www.gstatic.com/generate_204',source.get('expectedStatus'))
   definitions.append(item);target=item['name']
  else:target=nodes.get(app) or select_group(s,app)
  if nodes.get(app) and target not in available:raise RuntimeError('指定节点已失效，请在 Companion 中重新选择：'+target)
  if any(c in target for c in (',','\n','\r')):raise RuntimeError('代理名称包含无法用于分流规则的字符')
  targets[app]=target
 s=inject(s,definitions)
 rules=['PROCESS-NAME,'+name+','+targets[app] for app,names in families.items() for name in names]
 if '\nrules:\n' not in s:raise RuntimeError('无法识别 Clash rules 配置。')
 s=s.replace('\nrules:\n','\nrules:\n'+''.join('  - '+json.dumps(rule,ensure_ascii=False)+'\n' for rule in rules),1)
 SESSION.write_text(s);SESSION.chmod(0o600)
 return hashlib.sha256(raw).hexdigest()
def ensure():
 if not enabled('proxy'):return
 sock=core_socket()
 if STATE.exists():
  st=json.loads(STATE.read_text())
  if watcher_alive(st['watcher']) and st['socket']==sock:
   if not api(sock).get('tun',{}).get('enable'):
    prepare();api(sock,path=SESSION)
   return
  restore(st)
 current=api(sock)
 st={'id':str(uuid.uuid4()),'socket':sock,'previous_tun':bool(current.get('tun',{}).get('enable')),'previous_mode':current.get('mode','rule'),'config_hash':prepare()}
 try:
  api(sock,path=SESSION)
  if not api(sock).get('tun',{}).get('enable'):raise RuntimeError('Clash 未能启用 TUN。')
  p=subprocess.Popen([sys.executable,str(pathlib.Path(__file__)),'watch'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
  st['watcher']=p.pid;STATE.write_text(json.dumps(st));STATE.chmod(0o600)
  log('Applied shared Gemini/Antigravity/ChatGPT TUN and domain resolution overlay')
 except Exception:
  api(sock,path=CONFIG);api(sock,{'tun':{'enable':st['previous_tun']},'mode':st['previous_mode']});raise
def watch():
 for _ in range(20):
  if STATE.exists():break
  time.sleep(.1)
 st=json.loads(STATE.read_text())
 for _ in range(30):
  if gemini_pids():break
  time.sleep(1)
 try:
  last_error=None
  while gemini_pids() and enabled('proxy'):
   # Follow a restarted core, and retire obsolete watchers after session handoff.
   try:
    if not STATE.exists() or json.loads(STATE.read_text()).get('id')!=st['id']:return
    if core_socket()!=st['socket']:
     with (BASE/'tun.lock').open('a') as lock:
      fcntl.flock(lock,fcntl.LOCK_EX);ensure()
     return
    last_error=None
   except Exception as error:
    if str(error)!=last_error:log('Waiting for proxy core: '+str(error));last_error=str(error)
   time.sleep(3)
 finally:
  with (BASE/'tun.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);restore(st)
if __name__=='__main__':
 try:
  if sys.argv[1]=='ensure':
   with (BASE/'tun.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX);ensure()
  else:watch()
 except Exception as e:log(str(e));print(str(e),file=sys.stderr);sys.exit(1)
