from support import Case
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import companion
import runtime

class Install(Case):
    def test_compiler_failure_does_not_unload_existing_agent(self):
        with patch.object(companion.sys,'platform','darwin'),patch.object(companion.shutil,'which',return_value='/fake/swiftc'),patch.object(companion.subprocess,'run',side_effect=subprocess.CalledProcessError(1,['swiftc'])),patch.object(companion,'launchctl') as launch:
            with self.assertRaises(subprocess.CalledProcessError):companion.install(SimpleNamespace())
            launch.assert_not_called()
    def test_uninstalled_instance_cannot_restart_features(self):
        value=runtime.config();value['installed']=False;runtime.save_config(value)
        self.assertFalse(any(runtime.enabled(name) for name in value['features']))
    def test_legacy_features_cannot_be_reenabled_by_saved_config(self):
        value=runtime.config();value['features'].update(updates=True,localization=True,capsule=True);runtime.save_config(value)
        self.assertEqual(set(runtime.config()['features']),{'proxy','capsule_updates'})
        self.assertFalse(runtime.enabled('updates'));self.assertFalse(runtime.enabled('localization'));self.assertFalse(runtime.enabled('capsule'))
