"""Sign AI Proxy builds only; keep third-party vendor signatures intact."""
import json,re,subprocess,plistlib
from pathlib import Path
try:
    from runtime import ROOT
except ImportError:
    ROOT = Path(__file__).resolve().parent

def sign(app):
    info=Path(app)/'Contents/Info.plist'
    if not info.exists() or plistlib.loads(info.read_bytes()).get('CFBundleIdentifier')!='io.github.antigravity-companion.desktop':
        raise ValueError('仅签署 AI Proxy 自身；禁止重签 Antigravity 或其他官方应用')
    path = ROOT / 'signing.json'
    options = json.loads(path.read_text()) if path.exists() else {}
    identity = options.get('identity', '-')
    if identity != '-':
        if not re.fullmatch(r'[0-9A-Fa-f]{40}', identity):
            raise ValueError('签名身份必须是钥匙串中证书的 SHA1 指纹')
        available = subprocess.check_output(['/usr/bin/security','find-identity','-v','-p','codesigning'],text=True,timeout=15)
        if identity.lower() not in available.lower():
            raise RuntimeError('已配置的签名证书不可用；停止更新，不回退到临时签名')
    subprocess.run(['/usr/bin/codesign','--force','--deep','--sign',identity,'--timestamp=none',
                    '--preserve-metadata=identifier,entitlements,flags',str(app)],
                   capture_output=True,check=True,timeout=90)
    subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict',str(app)],
                   capture_output=True,check=True,timeout=60)
    if identity != '-':
        details = subprocess.run(['/usr/bin/codesign','-d','-r-',str(app)],capture_output=True,text=True,check=True,timeout=15)
        requirement = details.stdout + details.stderr
        if identity.lower() not in requirement.lower() or 'cdhash' in requirement.lower():
            raise RuntimeError('签名身份未稳定绑定证书，拒绝提交此构建')
