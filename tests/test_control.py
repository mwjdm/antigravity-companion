from support import Case
from unittest.mock import patch
import control
class Control(Case):
 def test_unknown_action_cannot_invoke_commands(self):
  with patch.object(control.sys,'argv',['control','arbitrary-shell']),patch.object(control,'proxy') as proxy:
   with self.assertRaises(ValueError):control.main()
   proxy.assert_not_called()
 def test_status_is_local_and_contains_versions(self):
  with patch.object(control,'ROOT',self.root),patch.object(control.u,'version',return_value='2.41.0'),patch.object(control.u,'load_state',return_value={}),patch.object(control.u,'LOG',self.root/'missing'):
   s=control.status();self.assertEqual(s['installed'],'2.41.0');self.assertFalse(s['pending'])
 def test_disabled_updater_cannot_be_started_from_old_panel(self):
  import runtime
  value=runtime.config();value['features']['updates']=False;runtime.save_config(value)
  with patch.object(control.sys,'argv',['control','update_official']),patch.object(control,'proxy') as proxy:
   with self.assertRaisesRegex(RuntimeError,'官方更新'):control.main()
   proxy.assert_not_called()
