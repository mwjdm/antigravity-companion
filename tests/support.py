import atexit
import copy
import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

SANDBOX = tempfile.TemporaryDirectory(prefix='companion-tests-')
atexit.register(SANDBOX.cleanup)
os.environ['ANTIGRAVITY_COMPANION_HOME'] = SANDBOX.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import runtime

class Case(unittest.TestCase):
    def setUp(self):
        runtime.save_config(copy.deepcopy(runtime.DEFAULTS))
        self.temporary = tempfile.TemporaryDirectory(prefix='companion-fixture-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)


def make_asar(path, version='2.35.0'):
    files = {
        'package.json': json.dumps({'version': version, 'main': 'dist/main.js'}).encode(),
        'dist/main.js': b'"use strict";\nconst electron_1 = require("electron");\nelectron_1.app.whenReady().then(() => {});\n',
        'dist/keep.js': b'const untouched = "hello";\n',
        'data.bin': b'\x00\xff\x01\x02',
    }
    header = {'files': {}}
    chunks = []
    offset = 0
    for name, content in files.items():
        tree = header
        parts = name.split('/')
        for part in parts[:-1]:
            tree = tree['files'].setdefault(part, {'files': {}})
        tree['files'][parts[-1]] = {'size': len(content), 'offset': str(offset), 'integrity': {
            'algorithm': 'SHA256', 'hash': hashlib.sha256(content).hexdigest(), 'blockSize': 4194304,
            'blocks': [hashlib.sha256(content).hexdigest()]}}
        offset += len(content)
        chunks.append(content)
    raw = json.dumps(header, separators=(',', ':')).encode()
    padding = (-(4 + len(raw))) % 4
    inner = struct.pack('<II', 4 + len(raw) + padding, len(raw)) + raw + b'\0' * padding
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack('<II', 4, len(inner)) + inner + b''.join(chunks))
    return files
