"""Small ASAR metadata reader, independent of third-party localization."""
import json
import struct
from pathlib import Path

def asar_info(path):
    with Path(path).open('rb') as f:
        prefix = f.read(16)
        if len(prefix) != 16:
            raise ValueError('ASAR 文件不完整')
        _, header_size, _, json_size = struct.unpack('<4I', prefix)
        if not 0 < json_size < header_size < 32 * 1024 * 1024:
            raise ValueError('ASAR 头无效')
        header = json.loads(f.read(json_size))
        entry = header['files']['package.json']
        if entry.get('unpacked') or 'link' in entry or entry['size'] > 1048576:
            raise ValueError('ASAR 包版本元数据无效')
        f.seek(8 + header_size + int(entry['offset']))
        package = json.loads(f.read(entry['size']))
    return package, header, 8 + header_size

