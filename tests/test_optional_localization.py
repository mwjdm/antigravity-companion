from support import Case
from unittest.mock import patch, Mock
import update_check as u
import official_releases

class OptionalLocalization(Case):
    def setup_main(self, choice):
        localizer = Mock(); localizer.discover.return_value = []
        patches = [patch.object(u, 'ROOT', self.root), patch.object(u, 'STATE', self.root / 'state.json'),
                   patch.object(u, 'LOCALIZER', localizer), patch.object(u, 'log'),
                   patch.object(u, 'read_prepared', return_value=None), patch.object(u, 'version', return_value='2.35.0'),
                   patch.object(u, 'localization_matches', return_value=True),
                   patch.object(u.sys, 'argv', ['u', '']),
                   patch.object(official_releases, 'discover', return_value={'version':'2.36.0','url':'official','checksum':None}),
                   patch.object(u, 'dialog', return_value=choice)]
        for item in patches:
            item.start(); self.addCleanup(item.stop)
        return localizer
    def test_no_matching_package_offers_explicit_clean_update(self):
        self.setup_main('仍然更新')
        with patch.object(u, 'install', return_value=False) as install:
            u.main()
            install.assert_called_once_with('2.36.0', 'official', None, '', without_localization=True)
    def test_waiting_does_not_install(self):
        self.setup_main('等待汉化')
        with patch.object(u, 'install') as install:
            u.main(); install.assert_not_called()
    def test_ignore_persists_target_version(self):
        self.setup_main('忽略此版本')
        with patch.object(u, 'install') as install:
            u.main(); install.assert_not_called()
        self.assertEqual(u.load_state()['ignored_version'], '2.36.0')
    def test_clean_update_skips_localization_preparation(self):
        with patch.object(u, 'version', return_value='2.35.0'), patch.object(u.LOCALIZER, 'prepare') as prepare, patch.object(u.shutil, 'disk_usage', return_value=Mock(free=0)):
            with self.assertRaisesRegex(RuntimeError, '空间不足'):
                u.install('2.36.0', 'official', None, '', without_localization=True)
            prepare.assert_not_called()
    def test_preparation_failure_requires_user_consent(self):
        with patch.object(u, 'version', return_value='2.35.0'), patch.object(u.LOCALIZER, 'prepare', side_effect=RuntimeError('offline')), patch.object(u, 'log'), patch.object(u, 'dialog', return_value='取消更新'), patch.object(u.shutil, 'disk_usage') as disk:
            self.assertFalse(u.install('2.36.0', 'official', None, ''))
            disk.assert_not_called()
