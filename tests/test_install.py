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
