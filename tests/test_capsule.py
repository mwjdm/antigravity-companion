from support import Case, make_asar
from unittest.mock import patch
import shutil
import hashlib
import capsule
import runtime
from localization import asar_info


def contents(path):
    _, header, base = asar_info(path)
    raw = path.read_bytes(); result = {}
    def walk(tree, prefix=''):
        for name, entry in tree.get('files', {}).items():
            key = prefix + name
            if 'files' in entry:
                walk(entry, key + '/')
            elif 'offset' in entry:
                result[key] = raw[base + int(entry['offset']):base + int(entry['offset']) + entry['size']]
    walk(header)
    return result, header

class Capsule(Case):
    def test_packed_files_preserved_and_patch_is_idempotent(self):
        if not shutil.which('node'):
            self.skipTest('node not installed')
        app = self.root / 'app'; archive = app / 'Contents/Resources/app.asar'
        before = make_asar(archive)
        self.assertTrue(capsule.patch_app(app, shutil.which('node')))
        after, header = contents(archive)
        self.assertEqual([key for key in before if before[key] != after[key]], ['dist/main.js'])
        entry = header['files']['dist']['files']['main.js']
        self.assertEqual(entry['integrity']['hash'], hashlib.sha256(after['dist/main.js']).hexdigest())
        self.assertIn(b'"127.0.0.1"', after['dist/main.js'])
        data = archive.read_bytes()
        self.assertFalse(capsule.patch_app(app, shutil.which('node')))
        self.assertEqual(archive.read_bytes(), data)
    def test_disabled_capsule_never_modifies_archive(self):
        value = runtime.config(); value['features']['capsule'] = False; runtime.save_config(value)
        with patch.object(capsule, 'check_patch') as check:
            self.assertFalse(capsule.patch_app(self.root / 'not-an-app'))
            self.assertTrue(capsule.ensure_capsule('', lambda _: None))
            check.assert_not_called()
    def test_disabled_plugin_updates_do_not_run_git(self):
        value = runtime.config(); value['features']['capsule_updates'] = False; runtime.save_config(value)
        with patch.object(capsule.subprocess, 'run') as run:
            capsule.plugin_update('', lambda _: None)
            run.assert_not_called()
