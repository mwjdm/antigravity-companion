from support import Case
from unittest.mock import patch
import json
import plistlib
import update_check as u
import runtime

class Pending(Case):
    def setUp(self):
        super().setUp()
        self.app = self.root / 'live.app'; self.make(self.app, '2.35.0')
        for item in [patch.object(u, 'ROOT', self.root), patch.object(u, 'STATE', self.root / 'state.json'),
                     patch.object(u, 'log'), patch.object(u, 'run'),
                     patch.object(u, 'version', side_effect=lambda app=None: plistlib.loads(((self.app if app is None else app) / 'Contents/Info.plist').read_bytes())['CFBundleShortVersionString'])]:
            item.start(); self.addCleanup(item.stop)
    def make(self, path, version):
        (path / 'Contents').mkdir(parents=True)
        (path / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString': version}))
    def save(self):
        path = self.root / 'stage.app'; self.make(path, '2.36.0')
        return u.save_prepared(path, '2.36.0', '2.35.0', {'repo': 'trusted'})
    def test_timeout_keeps_prepared_copy(self):
        u.save_state({'remind_after': 9999999999}); item = self.save()
        with patch.object(u, 'dialog', return_value='timeout'):
            self.assertFalse(u.finish_prepared(item, ''))
        self.assertIsNotNone(u.read_prepared()); self.assertNotIn('remind_after', u.load_state())
    def test_early_continue_does_not_install_running_app(self):
        item = self.save()
        with patch.object(u, 'dialog', side_effect=['已退出，继续', '稍后处理']) as prompt, patch.object(u, 'running', return_value=True), patch.object(u.time, 'sleep'):
            self.assertFalse(u.finish_prepared(item, ''))
            self.assertEqual(prompt.call_count, 2)
            self.assertIn('主程序仍在运行', prompt.call_args.args[0])
        self.assertTrue((u.prepared_root() / 'Antigravity.app').exists())
    def test_resume_precedes_network_and_reminders(self):
        self.save(); u.save_state({'remind_after': 9999999999})
        with patch.object(u.sys, 'argv', ['u', '']), patch.object(u, 'finish_prepared', return_value=False) as resume, patch.object(u, 'curl') as network:
            u.main(); resume.assert_called_once(); network.assert_not_called()
    def test_manual_update_discards_obsolete_candidate(self):
        self.save(); (self.app / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString': '2.36.0'}))
        self.assertIsNone(u.read_prepared())
    def test_changed_feature_profile_rejects_old_prepared_patch(self):
        self.save(); value = runtime.config(); value['features']['capsule'] = False; runtime.save_config(value)
        self.assertIsNone(u.read_prepared())
    def test_disabling_updates_while_waiting_pauses_install(self):
        item = self.save()
        def disable(_):
            value = runtime.config(); value['features']['updates'] = False; runtime.save_config(value)
        with patch.object(u, 'dialog', return_value='退出后自动更新'), patch.object(u, 'running', return_value=True), patch.object(u.time, 'sleep', side_effect=disable):
            self.assertFalse(u.finish_prepared(item, ''))
        self.assertTrue((u.prepared_root() / 'Antigravity.app').exists())

    def test_continue_waits_for_asynchronous_quit(self):
        with patch.object(u, 'running', side_effect=[True, True, False]), patch.object(u.time, 'sleep') as sleep, patch.object(u, 'dialog') as prompt:
            self.assertTrue(u.confirm_application_exit('已退出，继续'))
            self.assertEqual(sleep.call_count, 2)
            prompt.assert_not_called()

    def test_still_running_explanation_can_choose_automatic_wait(self):
        with patch.object(u, 'running', side_effect=[True] * 41 + [False]), patch.object(u.time, 'sleep'), patch.object(u, 'dialog', return_value='退出后自动更新') as prompt:
            self.assertTrue(u.confirm_application_exit('已退出，继续'))
            prompt.assert_called_once()
            self.assertIn('退出确认', prompt.call_args.args[0])
