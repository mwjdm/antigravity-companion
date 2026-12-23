from support import Case
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import json
import runtime
import companion
import update_check as u
import worker
import capsule

class Modes(Case):
    def test_official_chinese_skips_software_and_localization_network(self):
        with patch.object(worker, 'restore_official_updates'), redirect_stdout(StringIO()):
            companion.change_mode('official-chinese')
        with patch.object(u, 'curl') as network, patch.object(u.LOCALIZER, 'discover') as discover, patch.object(u, 'read_prepared') as pending:
            u.main(); network.assert_not_called(); discover.assert_not_called(); pending.assert_not_called()
        self.assertTrue(runtime.enabled('proxy')); self.assertTrue(runtime.enabled('capsule_updates'))
    def test_proxy_only_disables_all_optional_maintenance(self):
        with patch.object(worker, 'restore_official_updates'), redirect_stdout(StringIO()):
            companion.change_mode('proxy-only')
        with patch.object(capsule, 'ensure_capsule') as repair, patch.object(capsule, 'plugin_update') as update:
            worker.maintenance(''); repair.assert_not_called(); update.assert_not_called()
        self.assertTrue(runtime.enabled('proxy'))
    def test_plugin_updates_independent_from_official_update_owner(self):
        value = runtime.config(); value['features'].update(updates=False, localization=False, capsule=False, capsule_updates=True); runtime.save_config(value)
        with patch.object(capsule, 'plugin_update') as update:
            worker.maintenance(''); update.assert_called_once()
    def test_gemini_and_chatgpt_do_not_start_update_jobs(self):
        value = runtime.config(); value['features']['proxy'] = False; runtime.save_config(value)
        with patch.object(worker, 'endpoint', return_value=''), patch.object(worker.subprocess, 'Popen') as start:
            worker.prepare('Gemini', 'started'); worker.prepare('ChatGPT', 'started'); start.assert_not_called()
    def test_native_update_ownership_is_restored_after_quit(self):
        value = runtime.config(); value['features']['updates'] = False; runtime.save_config(value)
        path = self.root / 'Library/Application Support/Antigravity/app_storage.json'; path.parent.mkdir(parents=True); path.write_text(json.dumps({'autoCheckForUpdates': 'false', 'untouched': 'value'}))
        marker = runtime.ROOT / 'restore-official-updates.json'; marker.write_text('{}')
        with patch.object(u, 'running', return_value=False), patch.object(worker.Path, 'home', return_value=self.root):
            worker.restore_official_updates()
        restored = json.loads(path.read_text()); self.assertEqual(restored['autoCheckForUpdates'], 'true'); self.assertEqual(restored['untouched'], 'value'); self.assertFalse(marker.exists())
    def test_localization_can_be_physically_removed_in_official_mode(self):
        import shutil, subprocess, sys, os
        source = self.root / 'without-localization'
        original = runtime.Path(__file__).resolve().parents[1] / 'src'
        shutil.copytree(original, source, ignore=shutil.ignore_patterns('localization.py', '__pycache__'))
        data = self.root / 'separate-data'; data.mkdir()
        value = runtime.config(); value['features'].update(updates=False, localization=False)
        (data / 'config.json').write_text(json.dumps(value))
        env = dict(os.environ, ANTIGRAVITY_COMPANION_HOME=str(data), PYTHONPATH=str(source))
        result = subprocess.run([sys.executable, '-c', 'import capsule, update_check; update_check.main()'], env=env,
                                cwd=source, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
    def test_proxy_endpoint_works_with_system_proxy_off(self):
        import proxy_session
        from subprocess import CompletedProcess
        with patch.object(worker.subprocess, 'check_output', return_value='HTTPEnable : 0\n'), patch.object(proxy_session, 'core_socket', return_value='/sock'), patch.object(proxy_session, 'api', return_value={'mixed-port':7890}), patch.object(worker.subprocess, 'run', return_value=CompletedProcess([],0)):
            self.assertEqual(worker.endpoint(), 'http://127.0.0.1:7890')
