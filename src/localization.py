"""Version-matched localization from three explicitly trusted GitHub repositories."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import plistlib
import shutil
import os
import signal
import struct
import subprocess
import tempfile
import time
import zipfile
from runtime import enabled

SOURCES = (
    ('liominsb/Antigravity-Chinese-Localization', 'master', 'asar'),
    ('qqxpee/antigravity2-cn', 'main', 'engine'),
    ('Silas-02/antigravity-desktop-cn', 'main', 'engine'),
)
PREFERRED = SOURCES[0][0]


from asar import asar_info


def download(u, proxy, output=None, seconds=20):
    # GitHub may reject the current proxy egress. One bounded direct fallback.
    for via in (proxy, '') if proxy else ('',):
        cmd = ['/usr/bin/curl', '-fLsS', '--proto', '=https', '--proto-redir', '=https',
               '--connect-timeout', '5', '--max-time', str(seconds), '--proxy', via,
               '--max-filesize', str(80 * 1024 * 1024)]
        if output:
            cmd += ['-o', str(output)]
        p = subprocess.run(cmd + [u], capture_output=True, timeout=seconds + 5)
        if p.returncode == 0:
            return p.stdout
    raise RuntimeError('GitHub 下载失败: ' + u)


class Localizer:
    def __init__(self, root, node, log):
        self.root, self.node, self.log = Path(root), node, log
        self.cache = self.root / 'localization-cache.noindex'
        self.state_file = self.root / 'localization-state.json'
        self.cache.mkdir(exist_ok=True)

    def state(self):
        try:
            return json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            return {}

    def discover(self, target, proxy):
        def one(source):
            repo, branch, kind = source
            try:
                readme = download(f'https://raw.githubusercontent.com/{repo}/{branch}/README.md', proxy).decode()
                pattern = r'Antigravity\s+v(\d+\.\d+\.\d+)'
                if kind == 'engine':
                    pattern = r'匹配版本[^\n]*?v(\d+\.\d+\.\d+)'
                versions = re.findall(pattern, readme)
                if not versions:
                    raise ValueError('缺少适配版本声明')
                v = versions[0]
                return dict(repo=repo, branch=branch, kind=kind, version=v)
            except Exception as error:
                self.log(f'Localization source unavailable: {repo}: {error}')
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            found = [x for x in pool.map(one, SOURCES) if x]
        # Use a matching cached version even after the source moves to a newer release.
        online = {(x['repo'], x['version']) for x in found}
        for folder in self.cache.iterdir():
            meta = folder / 'metadata.json'
            if folder.name.startswith('.') or not meta.is_file():
                continue
            try:
                c = json.loads(meta.read_text())
                if c['version'] == target and (c['repo'], target) not in online and c['repo'] in {s[0] for s in SOURCES}:
                    found.append(dict(c, cached=True))
            except (OSError, ValueError, KeyError):
                continue
        compatible = [x for x in found if x['version'] == target]
        if not compatible:
            # A source's current README may have moved past the official rollout target.
            # The explicit historical tag is validated again against ASAR metadata on fetch.
            repo = PREFERRED
            tag = 'v' + target
            try:
                readme = download(f'https://raw.githubusercontent.com/{repo}/{tag}/README.md', proxy).decode()
                versions = re.findall(r'Antigravity\s+v(\d+\.\d+\.\d+)', readme)
                if versions and versions[0] == target:
                    compatible.append(dict(repo=repo, branch=tag, kind='asar', version=target))
                    self.log('Historical localization selected: ' + repo + '/' + tag)
            except Exception as error:
                self.log('Historical localization unavailable: ' + target + ': ' + str(error))
        preferred = self.state().get('repo', PREFERRED)
        compatible.sort(key=lambda x: (x['repo'] != preferred, x['repo'] != PREFERRED))
        self.log('Localization sources: ' + json.dumps(found, ensure_ascii=False))
        return compatible

    def key(self, c):
        return c['version'] + '-' + c['repo'].split('/')[0]

    def fetch(self, c, proxy):
        destination = self.cache / self.key(c)
        if c.get('cached'):
            digest = hashlib.sha256()
            for p in sorted(destination.rglob('*')):
                if p.is_file() and p.name != 'metadata.json':
                    digest.update(str(p.relative_to(destination)).encode())
                    digest.update(p.read_bytes())
            if digest.hexdigest() != c['sha256']:
                raise ValueError('缓存汉化摘要不匹配')
            self.log('Using hash-verified matching localization cache: ' + self.key(c))
            return c
        # Always fetch the chosen branch: same application version may gain translations.
        with tempfile.TemporaryDirectory(prefix='.download-', dir=self.cache) as tmp:
            tmp = Path(tmp)
            if c['kind'] == 'asar':
                package = tmp / 'app.asar'
                download(f"https://raw.githubusercontent.com/{c['repo']}/{c['branch']}/app.asar.ready", proxy, package, 60)
                if asar_info(package)[0]['version'] != c['version']:
                    raise ValueError('汉化包内版本与目标不一致，拒绝安装')
            else:
                archive = tmp / 'source.zip'
                download(f"https://codeload.github.com/{c['repo']}/zip/refs/heads/{c['branch']}", proxy, archive, 60)
                with zipfile.ZipFile(archive) as z:
                    total = 0
                    for entry in z.infolist():
                        total += entry.file_size
                        if total > 160 * 1024 * 1024 or entry.filename.startswith('/') or '..' in Path(entry.filename).parts or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                            raise ValueError('汉化 ZIP 路径或大小无效')
                    z.extractall(tmp / 'source')
                source = next((tmp / 'source').iterdir())
                readme = (source / 'README.md').read_text()
                if not re.search(r'匹配版本[^\n]*?v' + re.escape(c['version']) + r'(?![\d.])', readme):
                    raise ValueError('源码适配声明在下载期间发生变化')
                for name in [p.name for p in source.iterdir() if p.name in ('src', 'scripts', 'dicts', 'dicts_tw') or p.suffix == '.js']:
                    p = source / name
                    if p.exists():
                        if p.is_dir(): shutil.copytree(p, tmp / name)
                        else: shutil.copy2(p, tmp / name)
                shutil.rmtree(tmp / 'source')
                archive.unlink()
                if not (tmp / 'localization_engine.js').is_file():
                    raise ValueError('汉化引擎缺失')
            digest = hashlib.sha256()
            for p in sorted(tmp.rglob('*')):
                if p.is_file():
                    digest.update(str(p.relative_to(tmp)).encode())
                    digest.update(p.read_bytes())
            c = dict(c, sha256=digest.hexdigest(), fetched_at=time.time())
            (tmp / 'metadata.json').write_text(json.dumps(c, indent=2))
            # Previous same-version package is ephemeral; one atomic directory swap.
            old = self.cache / '.replaced'
            if old.exists(): shutil.rmtree(old)
            if destination.exists(): destination.rename(old)
            try:
                shutil.copytree(tmp, destination)
            except BaseException:
                if destination.exists(): shutil.rmtree(destination)
                if old.exists(): old.rename(destination)
                raise
            if old.exists(): shutil.rmtree(old)
        self.prune(self.key(c))
        return c

    def prune(self, selected):
        active = self.state().get('cache_key')
        dirs = [p for p in self.cache.iterdir() if p.is_dir() and not p.name.startswith('.') and (p / 'metadata.json').is_file()]
        dirs.sort(key=lambda p: (p.name == selected, p.name == active, p.stat().st_mtime), reverse=True)
        for p in dirs[2:]:
            shutil.rmtree(p)
            self.log('Removed obsolete localization: ' + p.name)

    def prepare(self, target, proxy):
        errors = []
        for c in self.discover(target, proxy):
            try:
                result = self.fetch(c, proxy)
                self.log('Localization selected: ' + json.dumps(result))
                return result
            except Exception as error:
                errors.append(str(error))
                self.log(f"Localization source rejected: {c['repo']}: {error}")
        raise RuntimeError('没有已验证、精确匹配 ' + target + ' 的汉化包' + (': ' + '; '.join(errors) if errors else ''))

    def apply(self, app, c, proxy):
        import os
        app = Path(app)
        package = self.cache / self.key(c)
        resources = app / 'Contents/Resources'
        if c['kind'] == 'asar':
            source = package / 'app.asar'
            info, header, base = asar_info(source)
            original = asar_info(resources / 'app.asar')[0]
            if info['version'] != original['version'] or info['version'] != c['version']:
                raise ValueError('拒绝跨版本覆盖 ASAR')
            # Native modules stay from the official macOS distribution. Check every external file.
            def walk(tree, prefix=Path()):
                for name, entry in tree.get('files', {}).items():
                    relative = prefix / name
                    if relative.is_absolute() or '..' in relative.parts:
                        raise ValueError('ASAR 路径无效')
                    if 'files' in entry:
                        walk(entry, relative)
                    elif entry.get('unpacked'):
                        p = resources / 'app.asar.unpacked' / relative
                        if not p.is_file() or p.stat().st_size != entry['size']:
                            raise ValueError('macOS 原生依赖不匹配: ' + str(relative))
            walk(header)
            # Check patched JS syntax using Node, without executing third-party code.
            with source.open('rb') as f, tempfile.TemporaryDirectory() as tmp:
                def syntax(tree, prefix=''):
                    for name, entry in tree.get('files', {}).items():
                        path = prefix + name
                        if 'files' in entry: syntax(entry, path + '/')
                        elif path.endswith(('.js', '.cjs', '.mjs')) and not path.startswith('node_modules/') and not entry.get('unpacked') and 'offset' in entry:
                            f.seek(base + int(entry['offset']))
                            p = Path(tmp) / ('check.mjs' if path.endswith('.mjs') else 'check.cjs')
                            p.write_bytes(f.read(entry['size']))
                            r = subprocess.run([self.node, '--check', str(p)], capture_output=True, timeout=10)
                            if r.returncode: raise ValueError('汉化 JS 语法错误: ' + path)
                syntax(header)
            if not (resources / 'app.asar.bak').exists():
                shutil.copy2(resources / 'app.asar', resources / 'app.asar.bak')
            shutil.copy2(source, resources / 'app.asar')
        else:
            with tempfile.TemporaryDirectory() as tmp:
                engine = Path(tmp) / 'engine'
                shutil.copytree(package, engine)
                p = engine / 'localization_engine.js'
                code = p.read_text()
                guards = ('if (success && wasAppRunning && canRestartApp) {', 'if (success && wasAppRunning && !noKill) {')
                matches = [g for g in guards if code.count(g) == 1]
                guard = matches[0] if len(matches) == 1 else ''
                if not guard or '--no-kill' not in code or '--install-dir' not in code:
                    raise ValueError('汉化引擎接口变化，停止安装以便检查')
                p.write_text(code.replace(guard, 'if (false) {'))
                env = dict(os.environ, PATH=str(Path(self.node).parent) + os.pathsep + os.environ.get('PATH', '/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'), HTTP_PROXY=proxy, HTTPS_PROXY=proxy, ALL_PROXY=proxy)
                with (self.root / 'localization-engine.log').open('w') as output:
                    command = [self.node, str(p), '--install-dir', str(app), '--brand-title', 'english', '--no-kill']
                    with subprocess.Popen(command, cwd=engine, env=env, stdout=output, stderr=output, start_new_session=True) as process:
                        try:
                            process.wait(timeout=300)
                        except BaseException:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait()
                            raise
                        if process.returncode:
                            raise RuntimeError('汉化引擎失败，见 localization-engine.log')
        if enabled('capsule'):
            from capsule import patch_app
            patch_app(app, self.node)
        # Electron checks the ASAR header hash separately from macOS code signing.
        plist = app / 'Contents/Info.plist'
        data = plistlib.loads(plist.read_bytes())
        integrity = data.get('ElectronAsarIntegrity', {}).get('Resources/app.asar')
        if integrity is not None:
            with (resources / 'app.asar').open('rb') as stream:
                size = struct.unpack('<4I', stream.read(16))[3]
                header_hash = hashlib.sha256(stream.read(size)).hexdigest()
            integrity.update(algorithm='SHA256', hash=header_hash)
            plist.write_bytes(plistlib.dumps(data, sort_keys=False))
        for attribute in ('com.apple.FinderInfo', 'com.apple.ResourceFork'):
            subprocess.run(['/usr/bin/xattr', '-dr', attribute, str(app)], capture_output=True, timeout=15)
        subprocess.run(['/usr/bin/codesign', '--force', '--deep', '--sign', '-', str(app)], capture_output=True, timeout=60, check=True)
        subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], capture_output=True, timeout=60, check=True)

    def commit(self, c):
        state = dict(c, cache_key=self.key(c), installed_at=time.time())
        p = self.state_file.with_suffix('.tmp')
        p.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        p.replace(self.state_file)
        self.prune(self.key(c))
