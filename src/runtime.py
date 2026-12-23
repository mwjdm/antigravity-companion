"""User-local configuration shared by independently switchable features."""
import copy
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(os.environ.get('ANTIGRAVITY_COMPANION_HOME', Path.home() / 'Library/Application Support/Antigravity Companion')).expanduser()
ROOT.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = ROOT / 'config.json'
LOG = ROOT / 'companion.log'
DEFAULTS = {
    'features': {'proxy': True, 'capsule_updates': True},
    'paths': {'antigravity': '/Applications/Antigravity.app', 'gemini': '/Applications/Gemini.app',
              'chatgpt': '/Applications/ChatGPT.app', 'clash': '/Applications/Clash Party.app',
              'clash_config': str(Path.home() / 'Library/Application Support/mihomo-party/work/config.yaml'),
              'plugin_root': str(Path.home() / '.gemini/config/plugins')},
    'python': sys.executable,
    'node': shutil.which('node') or '',
    'proxy_group': 'auto',
    'app_proxy_groups': {},
    'app_proxy_nodes': {},
    'app_proxy_auto': {},
    'control_socket': '',
}

def config():
    value = copy.deepcopy(DEFAULTS)
    if CONFIG_FILE.exists():
        saved = json.loads(CONFIG_FILE.read_text())
        for key, item in saved.items():
            if isinstance(item, dict) and isinstance(value.get(key), dict):
                value[key].update(item)
            else:
                value[key] = item
    value['features']={key:value['features'].get(key,True) for key in ('proxy','capsule_updates')}
    value.pop('mode',None)
    return value


def save_config(value):
    temporary = CONFIG_FILE.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(CONFIG_FILE)


def enabled(feature):
    value = config()
    return value.get('installed', True) is not False and value['features'].get(feature, False) is True


def app_path(name='antigravity'):
    return Path(config()['paths'][name]).expanduser()


def node_path():
    node = config().get('node')
    if not node or not Path(node).is_file():
        raise RuntimeError('此功能需要 Node.js。安装后运行 companion configure --node /实际路径/node')
    return node


def log(message):
    import datetime
    with LOG.open('a') as stream:
        stream.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {message}\n')
