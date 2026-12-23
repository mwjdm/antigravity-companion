"""Offline-capable native app bridge. Only sanitized routing metadata leaves here."""
import fcntl
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import quote, urlencode, urlsplit
from pathlib import Path
from auto_routing import normalize as normalize_auto, group_name as auto_group_name, PREFIX as AUTO_PREFIX
from runtime import ROOT, config, save_config, app_path, log
import proxy_session as proxy

APPS = ('antigravity', 'gemini', 'chatgpt')
CACHE = ROOT / 'routing-catalog.json'
LABEL = 'io.github.antigravity-companion'


def catalog():
    data = proxy.api(proxy.core_socket(), route='/proxies').get('proxies', {})
    groups = {}
    def leaves(name, seen):
        if name in seen:
            return []
        item = data.get(name, {})
        if isinstance(item.get('all'), list):
            return [leaf for child in item['all'] for leaf in leaves(child, seen | {name})]
        if item and item.get('type', '').lower() not in ('reject', 'rejectdrop', 'pass'):
            return [name]
        return []
    for name, item in data.items():
        if name != 'GLOBAL' and not name.startswith(AUTO_PREFIX) and isinstance(item.get('all'), list):
            groups[name] = {'now': item.get('now', ''), 'nodes': list(dict.fromkeys(leaves(name, set())))}
    measurements={}
    for name,item in data.items():
        if isinstance(item.get('all'),list): continue
        history=item.get('history') or []
        if history and isinstance(history[-1],dict):
            last=history[-1]; delay=last.get('delay')
            if isinstance(delay,int) and not isinstance(delay,bool):
                measurements[name]={'delay':max(0,delay),'failed':delay<=0,'tested_at':str(last.get('time',''))}
    auto_current={app: data.get(auto_group_name(app),{}).get('now','') for app in APPS}
    result = {'groups': groups, 'measurements': measurements, 'auto_current':auto_current}
    tmp = CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(result, ensure_ascii=False)); tmp.chmod(0o600); tmp.replace(CACHE)
    return result


def measure_nodes(request):
    names=request.get('nodes',[])
    group=request.get('group','')
    if not isinstance(names,list) or not 1<=len(names)<=12 or any(not isinstance(n,str) for n in names):
        raise ValueError('每批可测试 1 至 12 个节点')
    sock=proxy.core_socket()
    data=proxy.api(sock,route='/proxies').get('proxies',{})
    listing=catalog()['groups']
    if group not in listing: raise ValueError('代理组已失效，请刷新节点列表')
    allowed=set(listing[group]['nodes'])
    if any(name not in allowed for name in names): raise ValueError('所选节点不在当前代理组中')
    # Reuse the group's own health-check URL and the existing Mihomo core.
    url=data.get(group,{}).get('testUrl') or 'https://www.gstatic.com/generate_204'
    if urlsplit(url).scheme not in ('http','https'): url='https://www.gstatic.com/generate_204'
    parameters={'url':url,'timeout':5000}
    expected=data.get(group,{}).get('expectedStatus')
    if expected: parameters['expected']=expected
    def test(name):
        route='/proxies/'+quote(name,safe='')+'/delay?'+urlencode(parameters)
        try:
            delay=proxy.api(sock,route=route).get('delay',0)
            if not isinstance(delay,int) or isinstance(delay,bool): delay=0
        except Exception: delay=0
        return name,{'delay':max(0,delay),'failed':delay<=0,'tested_at':datetime.now(timezone.utc).isoformat()}
    with ThreadPoolExecutor(max_workers=min(6,len(names))) as pool:
        measurements=dict(pool.map(test,dict.fromkeys(names)))
    # Refresh sanitized shared history so the offline page can use recent results.
    try: catalog()
    except Exception: pass
    return {'measurements':measurements}


def observer_running():
    return subprocess.run(['/bin/launchctl', 'print', f'gui/{os.getuid()}/{LABEL}'], capture_output=True, timeout=8).returncode == 0


def status():
    settings = config()
    online = False
    message = ''
    try:
        listing = catalog()
        core = proxy.api(proxy.core_socket())
        online = True
    except Exception:
        core = {}
        message = '代理内核未连接。可以先修改设置，再点“修复自动接管”或打开代理客户端。'
        try: listing = json.loads(CACHE.read_text())
        except (OSError, ValueError): listing = {'groups': {}}
    session = False
    try:
        item = json.loads(proxy.STATE.read_text())
        session = proxy.watcher_alive(item['watcher']) and item['socket'] == proxy.core_socket()
    except Exception: pass
    try:
        from capsule import check_patch
        capsule_ready = check_patch(app_path())
    except Exception: capsule_ready = False
    try:
        plugin = json.loads((Path(settings['paths']['plugin_root']).expanduser() / 'agy-capsule/plugin.json').read_text()).get('version', '')
    except (OSError, ValueError): plugin = ''
    running = set(proxy.gemini_pids())
    # Return app names and status only, never process arguments or server credentials.
    app_status = {}
    for key in APPS:
        path = app_path(key)
        app_status[key] = {'installed': path.exists()}
    default_group=settings.get('proxy_group','auto')
    if default_group == 'auto':
        try: default_group=proxy.select_group(proxy.CONFIG.read_text())
        except Exception: pass
    return {'online': online, 'tun': bool(core.get('tun', {}).get('enable')), 'mode': core.get('mode', ''),
            'session': session, 'observer': observer_running(), 'message': message,
            'groups': listing['groups'], 'measurements': listing.get('measurements',{}), 'default_group': default_group,
            'app_groups': settings.get('app_proxy_groups', {}), 'app_nodes': settings.get('app_proxy_nodes', {}),
            'app_auto':settings.get('app_proxy_auto',{}), 'auto_current':listing.get('auto_current',{}),
            'pending': bool(settings.get('routing_pending')), 'capsule_ready': capsule_ready,
            'plugin': plugin, 'apps': app_status, 'running_count': len(running),
            'proxy_app': settings['paths']['clash'], 'log_path': str(ROOT / 'companion.log')}


def apply_routes():
    """Replace a live overlay without replacing its original restoration snapshot."""
    with (ROOT / 'tun.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        sock = proxy.core_socket()
        if not proxy.STATE.exists():
            if proxy.gemini_pids(): proxy.ensure()
            return
        item = json.loads(proxy.STATE.read_text())
        if item['socket'] != sock or not proxy.watcher_alive(item['watcher']):
            proxy.ensure()
            return
        if hashlib.sha256(proxy.CONFIG.read_bytes()).hexdigest() != item['config_hash']:
            raise RuntimeError('代理客户端的配置已变化。请正常退出三款 AI 后重开，再应用新设置。')
        previous_path=proxy.SESSION if proxy.SESSION.exists() else ROOT/'proxy-session.yaml'
        previous = previous_path.read_bytes() if previous_path.exists() else proxy.CONFIG.read_bytes()
        try:
            proxy.prepare()
            proxy.api(sock, path=proxy.SESSION)
            proxy.api(sock, {'mode': 'rule'})
        except Exception:
            proxy.SESSION.write_bytes(previous)
            try: proxy.api(sock, path=proxy.SESSION)
            except Exception: pass
            raise
        log('App routing settings applied; original session restoration snapshot retained')


def save_routes(request):
    old = config()
    value = config()
    for request_key, config_key in [('groups', 'app_proxy_groups'), ('nodes', 'app_proxy_nodes')]:
        incoming = request.get(request_key, {})
        if not isinstance(incoming, dict) or any(key not in APPS for key in incoming):
            raise ValueError('应用分流设置格式不正确')
        if any(not isinstance(v, str) or any(c in v for c in (',', '\n', '\r')) or len(v) > 500 for v in incoming.values()):
            raise ValueError('代理组或节点名称无效')
        value[config_key] = {k: v for k, v in incoming.items() if v}
    value['app_proxy_auto']=normalize_auto(request.get('auto',old.get('app_proxy_auto',{})),value['app_proxy_nodes'])
    changed = any(old.get(k, {}) != value[k] for k in ('app_proxy_groups', 'app_proxy_nodes','app_proxy_auto'))
    try:
        listing = catalog()['groups']
    except Exception:
        value['routing_pending'] = True
        save_config(value)
        return {'message': '设置已保存在本机。代理恢复连接后，点“修复自动接管”即可应用。'}
    for app in APPS:
        group = value['app_proxy_groups'].get(app) or value.get('proxy_group')
        if group == 'auto':
            group = proxy.select_group(proxy.CONFIG.read_text())
        if group not in listing: raise ValueError('代理组不存在：' + str(group))
        node = value['app_proxy_nodes'].get(app)
        if node and node not in listing[group]['nodes']:
            raise ValueError('节点不在所选代理组中：' + node)
        if app in value['app_proxy_auto']:
            candidates=value['app_proxy_auto'][app]['nodes']
            if any(n not in listing[group]['nodes'] for n in candidates):
                raise ValueError('候选节点不在所选代理组中，请刷新并重新选择')
            if any(n.upper() in ('DIRECT','REJECT','REJECT-DROP','COMPATIBLE','PASS') for n in candidates):
                raise ValueError('自动候选只允许具体代理节点')
    value['routing_pending'] = False
    save_config(value)
    try:
        if changed or old.get('routing_pending'): apply_routes()
    except Exception:
        save_config(old)
        raise
    return {'message': ('已保存并应用。自动模式每 30 秒检测候选节点，优先低延迟节点；断线后后续连接在候选内切换。' if value['app_proxy_auto'] else '已保存并应用。固定节点只影响对应 AI，其他软件的节点选择保持不变。') if changed else '设置已保存，当前分流保持不变。'}


def repair():
    from worker import endpoint
    from companion import launchctl, AGENT
    if not endpoint():
        subprocess.run(['/usr/bin/open', '-a', str(app_path('clash'))], check=True, capture_output=True, timeout=10)
        import time
        for _ in range(20):
            if endpoint(): break
            time.sleep(1)
    if not endpoint(): raise RuntimeError('代理客户端尚未就绪。请在客户端检查订阅或节点，再点“修复自动接管”。')
    if not observer_running():
        launchctl('enable', f'gui/{os.getuid()}/{LABEL}', check=True)
        launchctl('bootstrap', f'gui/{os.getuid()}', str(AGENT), check=True)
    with (ROOT / 'tun.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        proxy.ensure()
    apply_routes()
    value = config(); value['routing_pending'] = False; save_config(value)
    return {'message': '自动接管已修复。后台会继续随登录运行，关闭此窗口不影响三款 AI。'}


def main():
    request = json.loads(sys.stdin.read() or '{}')
    action = request.get('action', 'status')
    if action == 'status': result = status()
    elif action == 'delay': result = measure_nodes(request)
    elif action == 'save':
        with (ROOT / 'settings.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX); result = save_routes(request)
    elif action == 'repair': result = repair()
    elif action == 'capsule_repair':
        from capsule import ensure_capsule
        from worker import endpoint
        with (ROOT/'update.lock').open('a') as lock:
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise RuntimeError('已有胶囊维护任务运行，请完成后重试。')
            repaired=ensure_capsule(endpoint() or '', log)
        result={'message':'胶囊启动支持已就绪。' if repaired else '已暂缓胶囊启动修复；保存任务后可再次点击。'}
    elif action == 'capsule_update':
        from capsule import plugin_update
        from worker import endpoint
        address=endpoint()
        if not address: raise RuntimeError('代理尚未连接，请先打开代理客户端或修复自动接管，再更新胶囊。')
        from runtime import LOG
        previous_size=LOG.stat().st_size if LOG.exists() else 0
        plugin_update(address, log)
        if LOG.exists():
            with LOG.open('rb') as stream:
                stream.seek(previous_size); recent=stream.read().decode(errors='replace')
            if 'update skipped; installed plugin retained:' in recent:
                raise RuntimeError('胶囊更新未成功，已保留当前插件。请检查代理连接，详细原因见日志。')
        result = {'message': '胶囊检查已完成，版本与结果见状态和日志。'}
    else: raise ValueError('未知操作')
    print(json.dumps({'ok': True, 'result': result}, ensure_ascii=False))

if __name__ == '__main__':
    try: main()
    except Exception as error:
        log('Desktop action failed: ' + str(error))
        print(json.dumps({'ok': False, 'error': str(error)}, ensure_ascii=False))
        sys.exit(1)
