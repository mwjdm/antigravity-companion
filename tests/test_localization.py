from support import Case, make_asar
from unittest.mock import patch
import json
import localization as l

class Localization(Case):
    def setUp(self):
        super().setUp()
        self.x = l.Localizer(self.root, 'node', lambda _: None)
    def readme(self, url, *args):
        return '匹配版本 Antigravity v2.35.0'.encode()
    def test_first_use_prefers_liominsb(self):
        with patch.object(l, 'download', self.readme):
            self.assertEqual(self.x.discover('2.35.0', '')[0]['repo'], l.PREFERRED)
    def test_tie_preserves_installed_source(self):
        self.x.state_file.write_text(json.dumps({'repo': l.SOURCES[2][0]}))
        with patch.object(l, 'download', self.readme):
            self.assertEqual(self.x.discover('2.35.0', '')[0]['repo'], l.SOURCES[2][0])
    def test_old_matching_cache_survives_newer_source(self):
        p = self.x.cache / '2.34.0-liominsb'; p.mkdir()
        (p / 'metadata.json').write_text(json.dumps(dict(repo=l.PREFERRED, branch='master', kind='asar', version='2.34.0', fetched_at=0, sha256='expected')))
        with patch.object(l, 'download', self.readme):
            c = self.x.discover('2.34.0', '')[0]
            self.assertTrue(c['cached'])
    def test_historical_tag_when_source_has_advanced(self):
        def get(url, *args):
            return ('匹配版本 Antigravity v2.34.0' if '/v2.34.0/' in url else '匹配版本 Antigravity v2.35.0').encode()
        with patch.object(l, 'download', get):
            self.assertEqual(self.x.discover('2.34.0', '')[0]['branch'], 'v2.34.0')
    def test_cached_digest_is_checked(self):
        c = dict(repo=l.PREFERRED, version='2.34.0', sha256='wrong', cached=True)
        p = self.x.cache / self.x.key(c); p.mkdir(); (p / 'app.asar').write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, '摘要'):
            self.x.fetch(c, '')
    def test_retention_keeps_selected_and_installed_only(self):
        self.x.state_file.write_text(json.dumps({'cache_key': 'v1'}))
        for name in ['v1', 'v2', 'v3', 'v4']:
            p = self.x.cache / name; p.mkdir(); (p / 'metadata.json').write_text('{}')
        self.x.prune('v4')
        self.assertEqual({p.name for p in self.x.cache.iterdir()}, {'v1', 'v4'})
    def test_cross_version_is_rejected_without_changing_app(self):
        app = self.root / 'app'; archive = app / 'Contents/Resources/app.asar'
        make_asar(archive, '2.34.0')
        c = dict(repo=l.PREFERRED, kind='asar', version='2.35.0')
        p = self.x.cache / self.x.key(c); p.mkdir(); make_asar(p / 'app.asar', '2.35.0')
        original = archive.read_bytes()
        with self.assertRaisesRegex(ValueError, '跨版本'):
            self.x.apply(app, c, '')
        self.assertEqual(archive.read_bytes(), original)
