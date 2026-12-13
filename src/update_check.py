#!/usr/bin/env python3
"""One bounded check per launcher invocation. No scheduler or resident service."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
import zipfile

from runtime import ROOT, LOG, enabled, app_path, node_path, ARCH, CHANNEL, config

APP = app_path()
from asar import asar_info

if enabled('localization'):
    from localization import Localizer
    LOCALIZER = Localizer(ROOT, config().get('node') or 'node', lambda message: log(message))
else:
    LOCALIZER = None
STATE = ROOT / 'update-state.json'
MANIFEST = 'https://antigravity-hub-auto-updater-974169037036.us-central1.run.app/manifest/' + CHANNEL
NODE = config().get('node') or 'node'


def log(message):
    with LOG.open('a') as stream:
        stream.write(time.strftime('%Y-%m-%d %H:%M:%S ') + message + '\n')


def run(args, timeout=30, **kwargs):
    # Separate process group allows timeout to reap npx/asar grandchildren too.
    with subprocess.Popen(args, start_new_session=True, **kwargs) as process:
        try:
            output, _ = process.communicate(timeout=timeout)
        except BaseException:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode:
            raise RuntimeError(f'{Path(args[0]).name} exited {process.returncode}')
        return output


def dialog(message, buttons=('下次提醒', '忽略此版本', '更新并汉化'), seconds=120):
    # User-controlled strings are argv, never interpolated into AppleScript code.
    script = '''on run argv
set response to display dialog (item 1 of argv) with title "Antigravity 更新" buttons {item 2 of argv, item 3 of argv, item 4 of argv} default button 1 giving up after (item 5 of argv as integer)
if gave up of response then return "timeout"
return button returned of response
end run'''
    try:
        return run(['/usr/bin/osascript', '-e', script, message, *buttons, str(seconds)],
                   timeout=seconds + 5, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return 'timeout'


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(state):
    temporary = STATE.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    temporary.replace(STATE)


def version(app=APP):
    with (app / 'Contents/Info.plist').open('rb') as stream:
        return str(plistlib.load(stream)['CFBundleShortVersionString'])


def version_key(value):
    if not re.fullmatch(r'\d+\.\d+\.\d+', value):
        raise ValueError('Unsupported version format')
    return tuple(map(int, value.split('.')))


def parse_manifest(text):
    def field(name):
        match = re.search(r'^\s*(?:-\s*)?' + name + r':\s*([^\s]+)', text, re.M)
        if not match:
            raise ValueError('Manifest missing ' + name)
        return match.group(1).strip('\"\'')
    target = field('version')
    version_key(target)
    # Official endpoint omits download fields when the caller is already current.
    if version_key(target) <= version_key(version()):
        return target, '', ''
    url, checksum = field('url'), field('sha512')
    parsed = urllib.parse.urlparse(url)
    if (parsed.scheme != 'https' or parsed.netloc != 'storage.googleapis.com'
            or not parsed.path.startswith('/antigravity-public/antigravity-hub/')
            or not parsed.path.endswith('/' + ARCH + '/Antigravity.zip')):
        raise ValueError('Unexpected download source')
    if len(base64.b64decode(checksum, validate=True)) != 64:
        raise ValueError('Invalid SHA512')
    return target, url, checksum


def curl(url, proxy, output=None, seconds=15):
    args = ['/usr/bin/curl', '--fail', '--silent', '--show-error', '--location',
            '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '5',
            '--max-time', str(seconds), '--retry', '0', '--proxy', proxy]
    if output:
        args += ['--output', str(output)]
    else:
        args += ['--max-filesize', '1048576', '-H', 'x-app-version: ' + version()]
    return run(args + [url], timeout=seconds + 5,
               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def running():
    result = subprocess.run(['/usr/bin/pgrep', '-f',
        '^' + re.escape(str(APP / 'Contents/MacOS/Antigravity')) + '( |$)'], stdout=subprocess.DEVNULL)
    return result.returncode == 0


def prune_backups(keep):
    """Only remove launcher-generated backups after a successful replacement."""
    backup = ROOT / 'previous-app.noindex'
    if keep.parent != backup or keep.is_symlink() or not keep.is_dir():
        raise ValueError('Invalid rollback backup to retain')
    for entry in backup.iterdir():
        if entry == keep or entry.is_symlink():
            continue
        if re.fullmatch(r'Antigravity-\d+\.\d+\.\d+-\d+\.rollback', entry.name) and entry.is_dir():
            shutil.rmtree(entry)
            log('Removed obsolete rollback backup: ' + entry.name)
    snapshots = sorted((p for p in backup.iterdir()
                        if re.fullmatch(r'app_storage-\d+\.json', p.name)
                        and p.is_file() and not p.is_symlink()),
                       key=lambda p: int(p.stem.split('-')[-1]), reverse=True)
    for entry in snapshots[1:]:
        entry.unlink()
        log('Removed obsolete configuration snapshot: ' + entry.name)


def install(target, url, checksum, proxy, without_localization=False):
    installed_at_start = version()
    if version_key(target) <= version_key(installed_at_start):
        log('Update skipped: current application is already ' + installed_at_start)
        return False
    if not enabled('updates'):return False
    if (enabled('localization') and not without_localization) or enabled('capsule'):node_path()
    localization = None
    if enabled('localization') and not without_localization:
        try:
            localization = LOCALIZER.prepare(target, proxy)
        except Exception as error:
            log('Matching localization preparation failed: ' + str(error))
            choice = dialog('对应汉化暂时无法下载或未通过验证。\n'
                            '可以稍后重试，或先安装官方原版，等适配后补装汉化。',
                            ('稍后重试', '取消更新', '仍然更新'), seconds=120)
            if choice != '仍然更新':
                return False
            log('User accepted official interface after localization preparation failed')
    if shutil.disk_usage(APP.parent).free < 3 * 1024**3:
        raise RuntimeError('可用磁盘空间不足 3GB')
    # Staging on the destination volume makes rename/rollback atomic per operation.
    with tempfile.TemporaryDirectory(prefix='.ag-update-', suffix='.noindex', dir=APP.parent) as directory:
        stage = Path(directory)
        from official_releases import valid_artifact
        kind = 'zip' if checksum else 'dmg'
        if not valid_artifact(url, kind):
            raise ValueError('拒绝非官方 Apple Silicon 下载地址')
        archive = stage / ('package.' + kind)
        log('Update download started: ' + target)
        curl(url, proxy, archive, seconds=300)
        digest = hashlib.sha512()
        with archive.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        if checksum and base64.b64encode(digest.digest()).decode() != checksum:
            raise RuntimeError('安装包 SHA512 校验失败')
        unpack = stage / 'unpack'
        unpack.mkdir()
        if kind == 'zip':
            with zipfile.ZipFile(archive) as package:
                for name in package.namelist():
                    if name.startswith('/') or '..' in Path(name).parts:
                        raise RuntimeError('安装包路径不安全')
            run(['/usr/bin/ditto', '-xk', str(archive), str(unpack)], timeout=60)
        else:
            # The official download page publishes a DMG, without a SHA512 manifest.
            # Verify its container and the Google-signed app before any patching.
            run(['/usr/bin/hdiutil', 'verify', str(archive)], timeout=60, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            mount = stage / 'mount'
            mount.mkdir()
            attached = False
            try:
                run(['/usr/bin/hdiutil', 'attach', '-readonly', '-nobrowse', '-noautoopen', '-mountpoint', str(mount), str(archive)], timeout=60, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                attached = True
                source = mount / 'Antigravity.app'
                if not source.is_dir() or source.is_symlink():
                    raise RuntimeError('DMG 缺少 Antigravity.app')
                run(['/usr/bin/ditto', '--norsrc', str(source), str(unpack / 'Antigravity.app')], timeout=90)
            finally:
                if attached:
                    run(['/usr/bin/hdiutil', 'detach', str(mount)], timeout=30, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        candidate = unpack / 'Antigravity.app'
        if version(candidate) != target:
            raise RuntimeError('安装包版本不匹配')
        run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(candidate)], timeout=60)
        signature = subprocess.run(['/usr/bin/codesign', '-dv', '--verbose=4', str(candidate)],
                                   capture_output=True, text=True, timeout=10)
        if 'TeamIdentifier=EQHXZ8M8AV' not in signature.stderr:
            raise RuntimeError('安装包不是 Google 签名')
        if localization is not None:
            LOCALIZER.apply(candidate, localization, proxy)
        elif enabled('capsule'):
            from capsule import patch_app, sign_app
            if patch_app(candidate):sign_app(candidate)
        item = save_prepared(candidate, target, installed_at_start, localization)
        archive.unlink(missing_ok=True)
        return finish_prepared(item, proxy)


def prepared_root():
    return ROOT / 'prepared-update.noindex'


def clear_prepared_metadata():
    (ROOT / 'prepared-update.json').unlink(missing_ok=True)


def read_prepared():
    try:
        item = json.loads((ROOT / 'prepared-update.json').read_text())
        candidate = prepared_root() / 'Antigravity.app'
        if version_key(item['target']) <= version_key(version()):
            if candidate.exists(): shutil.rmtree(candidate)
            clear_prepared_metadata()
            return None
        if item['base_version'] != version():
            log('Prepared update base changed; clearing obsolete candidate')
            if candidate.exists(): shutil.rmtree(candidate)
            clear_prepared_metadata()
            return None
        if item.get('features') and item['features'] != {k: enabled(k) for k in ('updates', 'localization', 'capsule')}:
            if candidate.exists():shutil.rmtree(candidate)
            clear_prepared_metadata()
            return None
        if version(candidate) != item['target']:
            raise ValueError('待安装版本不一致')
        run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(candidate)], timeout=60)
        return item
    except FileNotFoundError:
        return None


def save_prepared(candidate, target, base_version, localization):
    destination = prepared_root()
    destination.mkdir(exist_ok=True)
    kept = destination / 'Antigravity.app'
    if kept.exists(): shutil.rmtree(kept)
    # Same-volume move retains the ready application without re-downloading it.
    if candidate.stat().st_dev == destination.stat().st_dev:
        candidate.rename(kept)
    else:
        run(['/usr/bin/ditto', str(candidate), str(kept)], timeout=90)
    item = {'target': target, 'base_version': base_version,
            'localization': localization, 'prepared_at': time.time(),
            'features': {k: enabled(k) for k in ('updates', 'localization', 'capsule')}}
    temporary = ROOT / 'prepared-update.tmp'
    temporary.write_text(json.dumps(item, ensure_ascii=False, indent=2))
    temporary.replace(ROOT / 'prepared-update.json')
    state = load_state()
    state.pop('remind_after', None)
    state.pop('remind_version', None)
    save_state(state)
    log('Update ready and retained: ' + target)
    return item


def confirm_application_exit(answer, can_install=lambda: True):
    """Wait for asynchronous shutdown and explain a still-running app instead of silently returning."""
    while True:
        log('Prepared update confirmation: ' + str(answer))
        if not can_install():
            log('Update paused because feature ownership changed')
            return False
        if answer == '退出后自动更新':
            log('Waiting for user to quit Antigravity; no processes will be killed')
            while running():
                if not can_install():
                    return False
                time.sleep(1)
            log('Antigravity main process has exited; continuing installation')
            return True
        if answer not in ('已退出，继续', '重新检查'):
            log('Update deferred; prepared application retained for resume')
            return False
        # Cmd+Q can begin an asynchronous shutdown. Allow it to finish first.
        for _ in range(40):
            if not can_install():
                return False
            if not running():
                log('Antigravity main process has exited; continuing installation')
                return True
            time.sleep(0.5)
        log('Antigravity main process still running after shutdown grace period')
        answer = dialog('检测到 Antigravity 主程序仍在运行，更新尚未开始。\n'
                        '请使用 ⌘Q，并确认软件自己的“退出确认”窗口；只关闭窗口不会退出。\n'
                        '也可以选“退出后自动更新”，让更新任务等你真正退出后继续。\n'
                        '安装包仍然保留，不会强制结束你的任务。',
                        ('稍后处理', '退出后自动更新', '重新检查'), seconds=300)


def finish_prepared(item, proxy):
    if not enabled('updates'):
        log('Update module disabled; prepared update left untouched')
        return False
    if item.get('features') and item['features'] != {k: enabled(k) for k in ('updates', 'localization', 'capsule')}:
        log('Prepared feature selection changed; prepare a fresh update')
        return False
    target, installed_at_start, localization = item['target'], item['base_version'], item['localization']
    candidate = prepared_root() / 'Antigravity.app'
    env = dict(os.environ, HTTP_PROXY=proxy, HTTPS_PROXY=proxy, ALL_PROXY=proxy, NO_PROXY='localhost,127.0.0.1,::1')
    answer = dialog('新版 ' + target + ' 已下载并完成所选增强功能，文件已保留。\n'
                    '任务还在运行：选“退出后自动更新”，跑完后用 ⌘Q 退出即可。\n'
                    '已经保存并退出：选“已退出，继续”。\n'
                    '稍后处理或弹窗超时都不会删除文件。',
                    ('稍后处理', '退出后自动更新', '已退出，继续'), seconds=300)
    if not confirm_application_exit(answer, lambda: enabled('updates') and (localization is None or enabled('localization'))):
        return False
    if version() != installed_at_start:
        log('Update cancelled: application changed during preparation')
        return False
    if version(candidate) != target:
        raise ValueError('待安装包版本不一致')
    run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(candidate)], timeout=60)
    # .noindex excludes rollback data from Spotlight; .rollback is not an app bundle.
    backup = ROOT / 'previous-app.noindex'
    backup.mkdir(exist_ok=True)
    old = backup / ('Antigravity-' + version() + '-' + str(int(time.time())) + '.rollback')
    config = Path.home() / 'Library/Application Support/Antigravity/app_storage.json'
    config_bytes = config.read_bytes() if config.exists() else None
    moved = False
    try:
        data = json.loads(config_bytes) if config_bytes else {}
        data['autoCheckForUpdates'] = 'false'
        if config_bytes:
            (backup / ('app_storage-' + str(int(time.time())) + '.json')).write_bytes(config_bytes)
        temp_config = config.with_suffix('.launcher-tmp')
        temp_config.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        temp_config.replace(config)
        APP.rename(old)
        moved = True
        candidate.rename(APP)
        run(['/usr/bin/open', '-a', str(APP)], env=env)
    except BaseException:
        if moved:
            if APP.exists():
                APP.rename(prepared_root() / 'failed-app.app')
            old.rename(APP)
        if config_bytes is not None:
            config.write_bytes(config_bytes)
        raise
    clear_prepared_metadata()
    if localization is not None:LOCALIZER.commit(localization)
    log('Update installed: ' + target + '; previous app: ' + str(old))
    try:
        prune_backups(old)
    except Exception as error:
        log('Backup cleanup incomplete; update remains installed: ' + str(error))
    return True


def localization_matches(current):
    if not enabled('localization') or LOCALIZER is None:return True
    """Local version comparison only. A matching installed package needs no network check."""
    installed = LOCALIZER.state()
    if installed.get('version') != current:
        return False
    try:
        return asar_info(APP / 'Contents/Resources/app.asar')[0]['version'] == current
    except (OSError, ValueError, KeyError):
        return False


def refresh_localization(current, proxy, check_only=False):
    if not enabled('localization'):return True
    if localization_matches(current):
        log('Localization version matches installed app ' + current + '; skipping online localization check')
        return [] if check_only else True
    candidates = LOCALIZER.discover(current, proxy)
    if check_only:
        return candidates
    if not candidates:
        log('Localization: no exact match for installed ' + current + '; keeping existing translation')
        return False
    metadata = LOCALIZER.prepare(current, proxy)
    if LOCALIZER.state().get('sha256') == metadata['sha256']:
        log('Localization already current: ' + metadata['repo'])
        return
    answer = dialog('发现适配当前 ' + current + ' 的新汉化包：\n' + metadata['repo'] +
                    '\n将准备临时副本，校验后再请你保存并退出软件。',
                    ('下次再说', '取消', '更新汉化'))
    if answer != '更新汉化':
        return
    try:
        with tempfile.TemporaryDirectory(prefix='.ag-localize-', suffix='.noindex', dir=APP.parent) as tmp:
            candidate = Path(tmp) / 'Antigravity.app'
            run(['/usr/bin/ditto', str(APP), str(candidate)], timeout=90)
            LOCALIZER.apply(candidate, metadata, proxy)
            answer = dialog('新汉化已准备完成。请保存工作并用 ⌘Q 退出 Antigravity，再继续。',
                            ('取消更新', '下次再说', '已退出，继续'), seconds=300)
            if answer != '已退出，继续' or running():
                log('Localization install cancelled or app still running')
                return
            if version() != current:
                raise RuntimeError('准备期间软件版本改变，请重新检查')
            backup = ROOT / 'previous-app.noindex'
            backup.mkdir(exist_ok=True)
            old = backup / ('Antigravity-' + current + '-' + str(time.time_ns()) + '.rollback')
            APP.rename(old)
            try:
                candidate.rename(APP)
                env = dict(os.environ, HTTP_PROXY=proxy, HTTPS_PROXY=proxy, ALL_PROXY=proxy, NO_PROXY='localhost,127.0.0.1,::1')
                run(['/usr/bin/open', '-a', str(APP)], env=env)
            except BaseException:
                if APP.exists(): APP.rename(Path(tmp) / 'failed.app')
                old.rename(APP)
                raise
            LOCALIZER.commit(metadata)
            prune_backups(old)
            log('Localization installed: ' + current + ' / ' + metadata['repo'])
    except Exception as error:
        log('Localization update failed: ' + str(error))
        dialog('汉化更新未完成：' + str(error) + '\n当前软件已保留。', ('知道了', '关闭', '好'), seconds=60)


def main():
    if not enabled('updates'):
        log('Official update ownership enabled; companion software/localization checks skipped')
        return
    proxy = sys.argv[1]
    if proxy and not re.fullmatch(r'http://(?:localhost|127[.]0[.]0[.]1):\d{1,5}', proxy):
        log('Update check skipped: unsupported nonlocal proxy')
        return
    with (ROOT / 'update.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        state = load_state()
        check_only = '--check-only' in sys.argv
        current = version()
        if not check_only:
            pending = read_prepared()
            if pending:
                log('Resuming prepared update without re-downloading: ' + pending['target'])
                finish_prepared(pending, proxy)
                return
            if '--resume-only' in sys.argv:
                print('没有待安装更新；请正常启动 Antigravity 检查新版。')
                return
        target = current
        from official_releases import discover
        try:
            release = discover(current, proxy, curl, parse_manifest, log, ROOT / 'official-release-sources.json')
            if version_key(release['version']) > version_key(current):
                target, url, checksum = release['version'], release['url'], release['checksum']
        except Exception as error:
            log('Official release discovery failed: ' + str(error))
        if check_only:
            matched = target == current and localization_matches(current)
            candidates = [] if matched or not enabled('localization') else LOCALIZER.discover(target, proxy)
            print(json.dumps({'current': current, 'latest': target, 'update_available': target != current,
                              'localization_candidates': candidates,
                              'localization_check_skipped': matched}, ensure_ascii=False))
            return
        log('Software version check: installed=' + current + '; offered=' + target)
        explicit_update = False
        try:
            software_prompt = target != current and state.get('ignored_version') != target and (state.get('remind_version') != target or state.get('remind_after', 0) <= time.time())
            if software_prompt:
                candidates = LOCALIZER.discover(target, proxy) if enabled('localization') else [{'repo': '官方原版界面'}]
                if candidates:
                    log('Update available: ' + current + ' -> ' + target)
                    answer = dialog('发现 Antigravity 新版本：' + current + ' → ' + target +
                        '\n匹配汉化来源：' + candidates[0]['repo'] +
                        '\n将下载官方软件和最新匹配汉化，校验完成后请你退出应用。')
                    if answer == '忽略此版本': state['ignored_version'] = target
                    else:
                        state['remind_after'] = time.time() + 86400
                        state['remind_version'] = target
                    save_state(state)
                    if answer == '更新并汉化':
                        explicit_update = True
                        if install(target, url, checksum, proxy):
                            state.pop('remind_after', None)
                            state.pop('remind_version', None)
                            save_state(state)
                        return
                else:
                    log('No matching localization; offering user a clean software update: ' + target)
                    if state.get('waiting_localization_target') != target or time.time() - state.get('waiting_localization_at', 0) >= 86400:
                        state.update(waiting_localization_target=target, waiting_localization_at=time.time())
                        save_state(state)
                        answer = dialog('已发现 Antigravity 新版本：' + current + ' → ' + target +
                               '\n暂时没有通过验证的对应汉化包。\n'
                               '你可以等待汉化，也可以选择“仍然更新”，先使用官方原版界面。\n'
                               '不会跨版本套用旧汉化；适配包可用后会在启动时提示补装。',
                               ('等待汉化', '忽略此版本', '仍然更新'), seconds=120)
                        if answer == '忽略此版本':
                            state['ignored_version'] = target
                            save_state(state)
                        elif answer == '仍然更新':
                            explicit_update = True
                            log('User chose official software update without matching localization: ' + target)
                            if install(target, url, checksum, proxy, without_localization=True):
                                state.pop('remind_after', None)
                                state.pop('remind_version', None)
                                save_state(state)
                            return
            if not enabled('localization'):
                log('Third-party localization module disabled')
            elif localization_matches(current):
                log('Localization version matches installed app ' + current + '; skipping online localization check')
            else:
                refresh_localization(current, proxy)
        except Exception as error:
            log('Update check/update stopped: ' + str(error))
            if explicit_update:
                dialog('更新未完成：' + str(error) + '\n旧版已保留。详情见 companion.log。',
                       ('知道了', '关闭', '好'), seconds=60)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    main()
