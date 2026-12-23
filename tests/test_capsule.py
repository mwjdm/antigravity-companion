from support import Case
from unittest.mock import patch,Mock
import capsule

class Capsule(Case):
    def test_launch_passes_arguments_without_modifying_application(self):
        app=self.root/'Antigravity.app';app.mkdir()
        with patch.object(capsule,'app_path',return_value=app),patch.object(capsule,'pids',return_value=[]),patch.object(capsule.subprocess,'run') as run:
            capsule.launch()
        args=run.call_args.args[0]
        self.assertEqual(args[:3],['/usr/bin/open','-a',str(app)])
        self.assertIn('--remote-debugging-port=0',args);self.assertIn('--remote-debugging-address=127.0.0.1',args)
        self.assertEqual(list(app.iterdir()),[])
    def test_running_without_debugging_requires_safe_user_quit(self):
        app=self.root/'Antigravity.app';app.mkdir()
        with patch.object(capsule,'app_path',return_value=app),patch.object(capsule,'pids',return_value=[42]),patch.object(capsule,'debug_ready',return_value=False),patch.object(capsule.subprocess,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'⌘Q'):capsule.launch()
            run.assert_not_called()
    def test_stale_debug_port_cannot_report_ready(self):
        path=self.root/'Library/Application Support/Antigravity/DevToolsActivePort';path.parent.mkdir(parents=True);path.write_text('54321\n/old-id')
        with patch.object(capsule.Path,'home',return_value=self.root),patch.object(capsule,'pids',return_value=[42]),patch.object(capsule.subprocess,'run',return_value=Mock(stdout='p99\n')):
            self.assertFalse(capsule.debug_ready())
    def test_listener_must_belong_to_current_antigravity(self):
        path=self.root/'Library/Application Support/Antigravity/DevToolsActivePort';path.parent.mkdir(parents=True);path.write_text('54321\n/current')
        with patch.object(capsule.Path,'home',return_value=self.root),patch.object(capsule,'pids',return_value=[42]),patch.object(capsule.subprocess,'run',return_value=Mock(stdout='p42\n')):
            self.assertTrue(capsule.debug_ready())
