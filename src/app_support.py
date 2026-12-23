"""Read-only application identity and process helpers."""
import plistlib
import subprocess
from runtime import app_path


def version(name='antigravity'):
    path=app_path(name)/'Contents/Info.plist'
    return plistlib.loads(path.read_bytes()).get('CFBundleShortVersionString','') if path.exists() else ''


def pids(name='antigravity'):
    executable={'antigravity':'Antigravity','gemini':'Gemini','chatgpt':'ChatGPT'}[name]
    target=str(app_path(name)/'Contents/MacOS'/executable)
    output=subprocess.check_output(['/bin/ps','-axo','pid=,comm='],text=True,errors='replace')
    return [int(line.split(None,1)[0]) for line in output.splitlines() if line.strip().endswith(target)]


def running(name='antigravity'):
    return bool(pids(name))


def google_signed():
    requirement='anchor apple generic and identifier "com.google.antigravity" and certificate leaf[subject.OU] = "EQHXZ8M8AV"'
    result=subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict','-R='+requirement,str(app_path())],capture_output=True,timeout=60)
    return result.returncode==0
