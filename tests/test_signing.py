from support import Case
from unittest.mock import patch,Mock
import json,plistlib
import signing

IDENTITY='A'*40
class Signing(Case):
 def setUp(self):
  super().setUp()
  info=self.root/'App.app/Contents/Info.plist';info.parent.mkdir(parents=True);info.write_bytes(plistlib.dumps({'CFBundleIdentifier':'io.github.antigravity-companion.desktop'}))
  p=patch.object(signing,'ROOT',self.root);p.start();self.addCleanup(p.stop)
 def test_configured_identity_used_and_metadata_preserved(self):
  (self.root/'signing.json').write_text(json.dumps({'identity':IDENTITY}))
  detail=Mock(stdout='designated => identifier "io.github.antigravity-companion.desktop" and certificate leaf = H"'+IDENTITY.lower()+'"',stderr='')
  with patch.object(signing.subprocess,'check_output',return_value=IDENTITY+' local'),patch.object(signing.subprocess,'run',return_value=detail) as run:
   signing.sign(self.root/'App.app')
   args=run.call_args_list[0].args[0];self.assertIn(IDENTITY,args);self.assertIn('--preserve-metadata=identifier,entitlements,flags',args)
 def test_missing_identity_never_falls_back_to_adhoc(self):
  (self.root/'signing.json').write_text(json.dumps({'identity':IDENTITY}))
  with patch.object(signing.subprocess,'check_output',return_value='0 identities'),patch.object(signing.subprocess,'run') as run:
   with self.assertRaisesRegex(RuntimeError,'不回退'):signing.sign(self.root/'App.app')
   run.assert_not_called()
 def test_hash_only_designated_requirement_is_rejected(self):
  (self.root/'signing.json').write_text(json.dumps({'identity':IDENTITY}))
  with patch.object(signing.subprocess,'check_output',return_value=IDENTITY),patch.object(signing.subprocess,'run',return_value=Mock(stdout='designated => cdhash H"123"',stderr='')):
   with self.assertRaisesRegex(RuntimeError,'未稳定'):signing.sign(self.root/'App.app')

 def test_official_antigravity_cannot_be_resigned(self):
  info=self.root/'Antigravity.app/Contents/Info.plist';info.parent.mkdir(parents=True);info.write_bytes(plistlib.dumps({'CFBundleIdentifier':'com.google.antigravity'}))
  with patch.object(signing.subprocess,'run') as run:
   with self.assertRaisesRegex(ValueError,'禁止重签'):signing.sign(info.parents[1])
   run.assert_not_called()
