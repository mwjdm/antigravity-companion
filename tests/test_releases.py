from support import Case
from unittest.mock import patch
import official_releases as d
from runtime import ARCH

BASE = 'https://storage.googleapis.com/antigravity-public/antigravity-hub/'
def page(v='2.35.0', arch=ARCH):
    return '<a href="' + BASE + v + '-123/' + arch + '/Antigravity.dmg">Download</a>'

class Releases(Case):
    def discover(self, manifest='2.34.0', html=None, fail=()):
        def curl(url, proxy):
            source = 'download' if url == d.DOWNLOAD_PAGE else 'manifest'
            if source in fail:
                raise RuntimeError('offline')
            return (page() if html is None else html).encode() if source == 'download' else manifest.encode()
        def parse(text):
            return text, BASE + text + '-123/' + ARCH + '/Antigravity.zip', 'hash'
        return d.discover('2.33.0', '', curl, parse, lambda _: None, self.root / 'cache.json')
    def test_official_site_can_be_newer(self):
        self.assertEqual(self.discover()['version'], '2.35.0')
    def test_newer_manifest_wins(self):
        self.assertEqual(self.discover(manifest='2.36.0')['version'], '2.36.0')
    def test_equal_release_prefers_checksum_manifest(self):
        self.assertEqual(self.discover(manifest='2.35.0')['format'], 'zip')
    def test_site_alone_is_enough(self):
        self.assertEqual(self.discover(fail=('manifest',))['version'], '2.35.0')
    def test_manifest_alone_is_enough(self):
        self.assertEqual(self.discover(fail=('download',))['version'], '2.34.0')
    def test_both_unavailable_is_explicit(self):
        with self.assertRaises(RuntimeError):
            self.discover(fail=('manifest', 'download'))
    def test_wrong_arch_or_origin_is_rejected(self):
        wrong = 'darwin-x64' if ARCH == 'darwin-arm' else 'darwin-arm'
        for html in [page(arch=wrong), page().replace('storage.googleapis.com', 'example.com'), page().replace('antigravity-hub', 'antigravity-ide')]:
            with self.assertRaises(ValueError):
                d.parse_download_page(html)
