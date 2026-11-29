from support import Case
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import companion
import runtime

class Install(Case):
    def test_compiler_failure_does_not_unload_existing_agent(self):
        args = SimpleNamespace(mode='proxy-only', migrate=False)
        with patch.object(companion.sys, 'platform', 'darwin'), patch.object(companion.shutil, 'which', return_value='/fake/swiftc'), patch.object(companion.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['swiftc'])), patch.object(companion, 'launchctl') as launch, patch.object(companion, 'AGENT', self.root / 'test.plist'):
            with self.assertRaises(subprocess.CalledProcessError):
                companion.install(args)
            launch.assert_not_called()
            self.assertFalse((self.root / 'test.plist').exists())
    def test_uninstalled_instance_cannot_restart_queued_features(self):
        value = runtime.config(); value['installed'] = False; runtime.save_config(value)
        self.assertFalse(any(runtime.enabled(name) for name in value['features']))
    def test_purge_keeps_files_while_an_installer_owns_the_lock(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import worker, update_check
        marker = self.root / 'keep'; marker.write_text('keep')
        output = StringIO()
        with patch.object(companion, 'ROOT', self.root), patch.object(companion, 'AGENT', self.root / 'agent.plist'), patch.object(companion, 'launchctl'), patch.object(worker, 'restore_official_updates'), patch.object(update_check, 'running', return_value=False), patch.object(companion.fcntl, 'flock', side_effect=BlockingIOError), patch.object(companion.shutil, 'rmtree') as remove, redirect_stdout(output):
            companion.uninstall(SimpleNamespace(purge=True))
            remove.assert_not_called()
        self.assertIn('旧更新任务', output.getvalue())
        self.assertTrue(marker.exists())
