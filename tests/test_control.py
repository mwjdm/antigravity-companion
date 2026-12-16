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
