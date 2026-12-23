#!/usr/bin/env python3
"""Installer, feature controls, diagnostics, and clean uninstall."""
import argparse
import fcntl
import json
import os
import plistlib
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from runtime import ROOT, CONFIG_FILE, PROFILES, config, save_config, enabled, app_path, node_path, log

LABEL = 'io.github.antigravity-companion'
AGENT = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
SOURCE = Path(__file__).resolve().parent

def launchctl(*args, check=False):
    return subprocess.run(['/bin/launchctl', *args], capture_output=True, text=True, check=check, timeout=20)


def change_mode(name):
    value = config()
    previous_updates = value['features']['updates']
    value['features'].update(PROFILES[name])
    value['mode'] = name
    save_config(value)
    if previous_updates != value['features']['updates']:
        (ROOT / 'restore-official-updates.json').write_text('{}')
        from worker import restore_official_updates
        restore_official_updates()
    print('模式已切换：' + name)
    if not value['features']['updates']:
        print('第三方软件更新与汉化检查已停止；代理仍可使用。官方更新开关会在 Antigravity 退出后恢复。')
    if name == 'official-chinese':
        print('现有第三方汉化不会被强行覆盖。需要原生界面时，退出后从官网下载干净的 App 替换一次。')


def configure(args):
    value = config()
    for arg, key in [('proxy_group', 'proxy_group'), ('node', 'node'), ('control_socket', 'control_socket')]:
        item = getattr(args, arg, None)
        if item is not None:
            value[key] = str(Path(item).expanduser()) if arg == 'node' else item
    for arg, key in [('clash_config', 'clash_config'), ('proxy_app', 'clash'), ('antigravity', 'antigravity')]:
        item = getattr(args, arg, None)
        if item is not None:
            value['paths'][key] = str(Path(item).expanduser())
    for app in ('chatgpt', 'antigravity', 'gemini'):
        group = getattr(args, app + '_group', None)
        if group is not None:
            value.setdefault('app_proxy_groups', {})[app] = group
    identity = getattr(args, 'sign_identity', None)
    if identity is not None:
        import re
        if not re.fullmatch(r'[0-9A-Fa-f]{40}', identity):raise ValueError('请提供有效代码签名证书的 40 位 SHA1 指纹')
        path = ROOT / 'signing.json'
        path.write_text(json.dumps({'identity': identity}, indent=2));path.chmod(0o600)
    save_config(value)
    return value


def install(args):
    if sys.platform != 'darwin':
        raise RuntimeError('当前安装器用于 macOS。Windows 适配说明见 docs/windows-handoff.md。')
    if sys.version_info < (3, 9):
        raise RuntimeError('需要 Python 3.9 或更新版本')
    value = configure(args)
    if args.mode:
        value['features'].update(PROFILES[args.mode])
        value['mode'] = args.mode
    value['python'] = sys.executable
    value['installed'] = True
    if value['features']['localization'] or value['features']['capsule'] or value['features']['capsule_updates']:
        node = value.get('node') or shutil.which('node')
        if not node or not Path(node).is_file():
            raise RuntimeError('需要 Node.js 18+，或选择 --mode proxy-only')
        result = subprocess.check_output([node, '-p', 'process.versions.node.split(".")[0]'], text=True, timeout=10)
        if int(result.strip()) < 18:
            raise RuntimeError('需要 Node.js 18 或更新版本')
        value['node'] = node
    save_config(value)
    compiler = shutil.which('swiftc')
    if not compiler:
        raise RuntimeError('需要 Apple Command Line Tools；请先运行 xcode-select --install')
    # Compile before changing any installed observer.
    with tempfile.TemporaryDirectory(prefix='companion-build-') as tmp:
        binary = Path(tmp) / 'observer'
        subprocess.run([compiler, '-O', str(SOURCE / 'observer.swift'), '-o', str(binary)], check=True, timeout=120)
        uid = str(os.getuid())
        old_loaded = launchctl('print', 'gui/' + uid + '/' + LABEL).returncode == 0
        legacy = Path.home() / 'Library/LaunchAgents/com.mwjdm.ai-dock-proxy.plist'
        legacy_label = 'com.mwjdm.ai-dock-proxy'
        legacy_loaded = legacy.exists() and launchctl('print', 'gui/' + uid + '/' + legacy_label).returncode == 0
        if legacy_loaded and args.migrate:
            legacy_update = Path.home() / 'Library/Application Support/Antigravity Proxy Launcher/update.lock'
            if legacy_update.exists():
                with legacy_update.open('a') as lock:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise RuntimeError('旧版仍在处理待安装更新，请完成或暂缓该更新后再迁移。')
        if legacy_loaded and not args.migrate:
            raise RuntimeError('检测到旧版自动代理助手。请加 --migrate 平滑接管，避免两个助手同时运行。')
        if old_loaded:
            launchctl('bootout', 'gui/' + uid + '/' + LABEL)
        if legacy_loaded:
            # Keep the old registration reversible if bootstrapping the new observer fails.
            launchctl('bootout', 'gui/' + uid + '/' + legacy_label, check=True)
            launchctl('disable', 'gui/' + uid + '/' + legacy_label)
        for file in SOURCE.glob('*.py'):
            target = ROOT / file.name
            if file.resolve() != target.resolve():
                temporary = target.with_suffix('.new')
                shutil.copy2(file, temporary)
                temporary.replace(target)
        if (SOURCE / 'observer.swift').resolve() != (ROOT / 'observer.swift').resolve():
            shutil.copy2(SOURCE / 'observer.swift', ROOT / 'observer.swift')
        for asset in ('control.html', 'control_center.cjs', 'control_preload.cjs'):
            if (SOURCE / asset).resolve() != (ROOT / asset).resolve():shutil.copy2(SOURCE / asset, ROOT / asset)
        shutil.copy2(binary, ROOT / 'observer')
        (ROOT / 'observer').chmod(0o755)
        agent = {'Label': LABEL, 'ProgramArguments': [str(ROOT / 'observer')], 'RunAtLoad': True,
                 'KeepAlive': True, 'ThrottleInterval': 10, 'ProcessType': 'Interactive',
                 'StandardOutPath': str(ROOT / 'observer.log'), 'StandardErrorPath': str(ROOT / 'observer.log')}
        AGENT.parent.mkdir(exist_ok=True)
        AGENT.write_bytes(plistlib.dumps(agent))
        launchctl('enable', 'gui/' + uid + '/' + LABEL)
        session_handoff = None
        if legacy_loaded:
            session_handoff = handoff_legacy_session()
        result = launchctl('bootstrap', 'gui/' + uid, str(AGENT))
        if result.returncode:
            if session_handoff:rollback_handoff(session_handoff)
            if legacy_loaded:
                launchctl('enable', 'gui/' + uid + '/' + legacy_label)
                launchctl('bootstrap', 'gui/' + uid, str(legacy))
            raise RuntimeError('后台助手注册失败：' + result.stderr[-300:])
    (ROOT / 'restore-official-updates.json').write_text('{}')
    from worker import restore_official_updates
    restore_official_updates()
    print('Antigravity Companion 已安装。继续点击原来的 App 图标即可。')
    print('数据与日志：' + str(ROOT))


def handoff_legacy_session():
    legacy = Path.home() / 'Library/Application Support/Gemini Proxy Launcher'
    state_path = legacy / 'tun-session.json'
    if not state_path.exists():
        return None
    with (legacy / 'tun.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        item = json.loads(state_path.read_text())
        command = subprocess.run(['/bin/ps', '-p', str(item['watcher']), '-o', 'args='], capture_output=True, text=True).stdout
        if str(legacy / 'tun.py') + ' watch' not in command:
            return None
        previous_file = Path(config()['paths']['clash_config']).expanduser().parent / 'gemini-proxy-session.yaml'
        if not previous_file.is_file():
            raise RuntimeError('找不到旧会话配置；请先正常退出三款应用，再迁移。')
        os.kill(item['watcher'], signal.SIGTERM)
        from proxy_session import SESSION
        shutil.copy2(previous_file, SESSION)
        target = ROOT / 'tun-session.json'
        target.write_text(json.dumps(item)); target.chmod(0o600)
        with (ROOT / 'observer.log').open('a') as output:
            watcher = subprocess.Popen([sys.executable, str(ROOT / 'proxy_session.py'), 'watch'],
                                       stdin=subprocess.DEVNULL, stdout=output, stderr=output, start_new_session=True)
        old = dict(item)
        item['watcher'] = watcher.pid
        target.write_text(json.dumps(item))
        state_path.unlink()
        return old


def rollback_handoff(item):
    from proxy_session import watcher_alive
    target = ROOT / 'tun-session.json'
    current = json.loads(target.read_text())
    if watcher_alive(current['watcher']):
        os.kill(current['watcher'], signal.SIGTERM)
    legacy = Path.home() / 'Library/Application Support/Gemini Proxy Launcher'
    watcher = subprocess.Popen([sys.executable, str(legacy / 'tun.py'), 'watch'], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    item['watcher'] = watcher.pid
    (legacy / 'tun-session.json').write_text(json.dumps(item))
    target.unlink(missing_ok=True)


def doctor():
    print('Antigravity Companion 0.1.0')
    print('Data:', ROOT)
    print('Features:', json.dumps(config()['features'], ensure_ascii=False))
    for name in ('antigravity', 'gemini', 'chatgpt'):
        app = app_path(name)
        p = app / 'Contents/Info.plist'
        version = plistlib.loads(p.read_bytes()).get('CFBundleShortVersionString') if p.exists() else 'not installed'
        print(name + ':', version, str(app))
    from worker import endpoint
    try:
        print('System proxy:', endpoint() or 'not available')
    except Exception as error:
        print('System proxy:', str(error))
    print('Observer:', 'running' if launchctl('print', f'gui/{os.getuid()}/{LABEL}').returncode == 0 else 'stopped')
    print('Pending update:', (ROOT / 'prepared-update.json').exists())
    # No complete proxy configuration, connection history, or credentials are printed.


def uninstall(args):
    value = config()
    value['installed'] = False
    save_config(value)
    launchctl('bootout', f'gui/{os.getuid()}/{LABEL}')
    AGENT.unlink(missing_ok=True)
    from proxy_session import STATE, watcher_alive, restore
    if STATE.exists():
        item = json.loads(STATE.read_text())
        if watcher_alive(item['watcher']):
            os.kill(item['watcher'], signal.SIGTERM)
        restore(item)
    # Disable optional modules before a pending installer can commit.
    (ROOT / 'restore-official-updates.json').write_text('{}')
    from worker import restore_official_updates
    restore_official_updates()
    if args.purge:
        from update_check import running
        if running() and (ROOT / 'restore-official-updates.json').exists():
            print('Antigravity 正在运行；配置暂保留。退出后再执行 uninstall --purge 完成清理。')
            return
        # A dialog may still own the installation lock even after modules are disabled.
        with (ROOT / 'update.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print('旧更新任务仍在退出；数据已保留。关闭更新对话后再运行 uninstall --purge。')
                return
        # Only remove this tool's fixed user-local directory.
        if ROOT == Path.home() / 'Library/Application Support/Antigravity Companion':
            shutil.rmtree(ROOT)
        else:
            print('自定义数据目录已保留：' + str(ROOT))
    print('后台助手已移除；App、插件及其用户数据保留。')


def main():
    parser = argparse.ArgumentParser(description='Antigravity Companion · 一个图标，顺手用 AI')
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('install', 'configure'):
        sub = commands.add_parser(command)
        for flag in ('proxy-group', 'node', 'control-socket', 'clash-config', 'proxy-app', 'antigravity'):
            sub.add_argument('--' + flag)
        for app in ('chatgpt', 'antigravity', 'gemini'):
            sub.add_argument('--' + app + '-group', help='单独指定此应用的 Mihomo 代理组')
        sub.add_argument('--sign-identity', help='持久使用钥匙串中的代码签名证书 SHA1 指纹')
        if command == 'install':
            sub.add_argument('--mode', choices=PROFILES, default='official-chinese')
            sub.add_argument('--migrate', action='store_true')
    mode = commands.add_parser('mode')
    mode.add_argument('name', choices=PROFILES)
    commands.add_parser('status')
    commands.add_parser('doctor')
    check = commands.add_parser('check')
    check.add_argument('--only', action='store_true', help='只查询，不安装、不弹窗')
    commands.add_parser('resume')
    sub = commands.add_parser('uninstall')
    sub.add_argument('--purge', action='store_true')
    args = parser.parse_args()
    if args.command == 'install':
        install(args)
    elif args.command == 'configure':
        configure(args)
        print('配置已保存：' + str(CONFIG_FILE))
    elif args.command == 'mode':
        change_mode(args.name)
    elif args.command in ('status', 'doctor'):
        doctor()
    elif args.command in ('check', 'resume'):
        if not enabled('updates'):
            print('当前模式由官方管理软件更新，Companion 不查询软件或汉化。')
            return
        from worker import endpoint
        proxy = endpoint() or ''
        command = [sys.executable, str(SOURCE / 'update_check.py'), proxy]
        if args.command == 'resume':
            command.append('--resume-only')
        elif args.only:
            command.append('--check-only')
        subprocess.run(command, check=True)
    else:
        uninstall(args)

if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
