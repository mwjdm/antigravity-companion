"""Deploy bundled runtime locally without network access or a compiler."""
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

source = Path(__file__).resolve().parent
root = Path.home() / 'Library/Application Support/Antigravity Companion'
root.mkdir(parents=True, exist_ok=True)
files = sorted(p for p in source.iterdir() if p.suffix in ('.py', '.cjs', '.html', '.swift') or p.name == 'observer')
digest = hashlib.sha256(b''.join(p.name.encode() + p.read_bytes() for p in files)).hexdigest()
marker = root / 'desktop-build.txt'
try:
    if not marker.exists() or marker.read_text() != digest:
        for path in files:
            target = root / path.name
            if target.resolve() != path.resolve():
                temporary = target.with_suffix(target.suffix + '.desktop-tmp')
                shutil.copy2(path, temporary); temporary.replace(target)
        marker.write_text(digest)
    sys.path.insert(0, str(root))
    from runtime import config, save_config, PROFILES
    fresh = not (root / 'config.json').exists()
    if fresh:
        settings = config()
        settings['features'].update(PROFILES['official-chinese'])
        settings.update(mode='official-chinese', python=sys.executable, installed=True)
        save_config(settings)
    settings=config()
    if not Path(settings.get('python','')).is_file():
        settings['python']=sys.executable;save_config(settings)
    settings=config()
    settings['desktop_app']=str(source.parents[2])
    if not settings.get('node') or not Path(settings['node']).is_file():
        for candidate in ('/opt/homebrew/bin/node','/usr/local/bin/node'):
            if Path(candidate).is_file(): settings['node']=candidate;break
    save_config(settings)
    label = 'io.github.antigravity-companion'
    agent = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
    if not agent.exists():
        legacy = subprocess.run(['/bin/launchctl', 'print', f'gui/{os.getuid()}/com.mwjdm.ai-dock-proxy'], capture_output=True)
        if legacy.returncode == 0:
            raise RuntimeError('检测到旧后台。请先使用项目的 install --migrate 完成迁移，避免重复接管。')
        agent.parent.mkdir(exist_ok=True)
        agent.write_bytes(plistlib.dumps({'Label':label,'ProgramArguments':[str(root/'observer')],
            'RunAtLoad':True,'KeepAlive':True,'ThrottleInterval':10,'ProcessType':'Interactive',
            'StandardOutPath':str(root/'observer.log'),'StandardErrorPath':str(root/'observer.log')}))
        subprocess.run(['/bin/launchctl','enable',f'gui/{os.getuid()}/{label}'],capture_output=True,check=True)
        subprocess.run(['/bin/launchctl','bootstrap',f'gui/{os.getuid()}',str(agent)],capture_output=True,check=True)
    print(json.dumps({'ok':True,'result':{'message':'本机组件已就绪'}}))
except Exception as error:
    print(json.dumps({'ok':False,'error':str(error)},ensure_ascii=False));sys.exit(1)
