"""Application event workers. No UI/Dock identity is added to the actual apps."""
import fcntl
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from runtime import ROOT, enabled, config, app_path, log


def endpoint():
    text = subprocess.check_output(['/usr/sbin/scutil', '--proxy'], text=True, timeout=5)
    for name in ('HTTPS', 'HTTP'):
        if not re.search(name + r'Enable : 1\b', text):
            continue
        host = re.search(name + r'Proxy : (\S+)', text)
        port = re.search(name + r'Port : (\d+)', text)
        if host and port and host[1] in ('127.0.0.1', 'localhost'):
            result = subprocess.run(['/usr/bin/nc', '-G', '1', '-z', host[1], port[1]], capture_output=True, timeout=3)
            if result.returncode == 0:
                return 'http://' + host[1] + ':' + port[1]
    # The system-proxy switch may be off while the TUN core remains available.
    try:
        from proxy_session import core_socket, api
        settings = api(core_socket())
        for key in ('mixed-port', 'port'):
            port = settings.get(key)
            if not isinstance(port, int) or not 1 <= port <= 65535:
                continue
            result = subprocess.run(['/usr/bin/nc', '-G', '1', '-z', '127.0.0.1', str(port)], capture_output=True, timeout=3)
            if result.returncode == 0:
                return 'http://127.0.0.1:' + str(port)
    except Exception:
        pass
    return None


def restore_official_updates():
    """Hand update ownership back to the official app once it has safely exited."""
    pending = ROOT / 'restore-official-updates.json'
    if not pending.exists():
        return
    from update_check import running
    if running():
        return
    path = Path.home() / 'Library/Application Support/Antigravity/app_storage.json'
    if path.exists():
        settings = json.loads(path.read_text())
        settings['autoCheckForUpdates'] = 'false' if enabled('updates') else 'true'
        temporary = path.with_suffix('.companion-tmp')
        temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2))
        temporary.replace(path)
    pending.unlink()
    log('Software updates handed back to the official application')


def maintenance(proxy):
    """Capsule is independent of software updates and third-party localization."""
    from capsule import ensure_capsule, plugin_update
    try:
        if enabled('capsule'):
            with (ROOT / 'update.lock').open('a') as update_lock:
                try:
                    fcntl.flock(update_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    log('Capsule patch check deferred while software updater owns installation')
                else:
                    ensure_capsule(proxy, log)
        if enabled('capsule_updates'):
            plugin_update(proxy, log)
    except Exception as error:
        log('Capsule maintenance failed: ' + str(error))


def prepare(name, event):
    if event == 'terminated':
        if name == 'Antigravity':
            restore_official_updates()
        return
    proxy = endpoint()
    if enabled('proxy'):
        if not proxy:
            subprocess.run(['/usr/bin/open', '-a', str(app_path('clash'))], capture_output=True, timeout=10)
            for _ in range(20):
                time.sleep(1)
                proxy = endpoint()
                if proxy:
                    break
        if not proxy:
            raise RuntimeError('请确认代理客户端已启动，并启用本机 HTTP/HTTPS 系统代理。')
        result = subprocess.run([sys.executable, str(Path(__file__).with_name('proxy_session.py')), 'ensure'],
                                capture_output=True, text=True, timeout=40)
        if result.returncode:
            raise RuntimeError(result.stderr[-400:])
        log('Proxy prepared for ' + name)
    if event != 'started' or name != 'Antigravity':
        return
    proxy = proxy or ''
    # Different locks and processes: plugin downloads cannot block software discovery.
    with (ROOT / 'companion.log').open('a') as out:
        if enabled('updates'):
            subprocess.Popen([sys.executable, str(Path(__file__).with_name('update_check.py')), proxy],
                             stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
        if enabled('capsule') or enabled('capsule_updates'):
            subprocess.Popen([sys.executable, str(Path(__file__)), name, 'maintenance', proxy],
                             stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)


def main():
    if sys.argv[2] == 'maintenance':
        with (ROOT / 'maintenance.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            maintenance(sys.argv[3])
        return
    with (ROOT / 'prepare.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            prepare(sys.argv[1], sys.argv[2])
        except Exception as error:
            log('Preparation failed: ' + str(error))
            subprocess.run(['/usr/bin/osascript', '-e',
                            'on run argv\ndisplay alert "Antigravity Companion" message (item 1 of argv)\nend run',
                            str(error)], capture_output=True, timeout=60)

if __name__ == '__main__':
    main()
