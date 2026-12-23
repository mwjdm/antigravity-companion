from support import Case
from unittest.mock import patch
import json
import runtime
import worker
import capsule

class Worker(Case):
    def test_plugin_maintenance_only_updates_plugin(self):
        with patch.object(capsule,'plugin_update') as update:worker.maintenance('http://127.0.0.1:7890');update.assert_called_once()
    def test_gemini_and_chatgpt_never_start_plugin_jobs(self):
        value=runtime.config();value['features']['proxy']=False;runtime.save_config(value)
        with patch.object(worker,'endpoint',return_value=''),patch.object(worker.subprocess,'Popen') as start:
            worker.prepare('Gemini','started');worker.prepare('ChatGPT','started');start.assert_not_called()
    def test_native_update_preference_is_restored_after_quit(self):
        import app_support
        path=self.root/'Library/Application Support/Antigravity/app_storage.json';path.parent.mkdir(parents=True);path.write_text(json.dumps({'autoCheckForUpdates':'false','untouched':'value'}))
        marker=runtime.ROOT/'restore-official-updates.json';marker.write_text('{}')
        with patch.object(app_support,'running',return_value=False),patch.object(worker.Path,'home',return_value=self.root):worker.restore_official_updates()
        result=json.loads(path.read_text());self.assertEqual(result['autoCheckForUpdates'],'true');self.assertEqual(result['untouched'],'value');self.assertFalse(marker.exists())
    def test_proxy_endpoint_works_with_system_proxy_off(self):
        import proxy_session
        from subprocess import CompletedProcess
        with patch.object(worker.subprocess,'check_output',return_value='HTTPEnable : 0\n'),patch.object(proxy_session,'core_socket',return_value='/sock'),patch.object(proxy_session,'api',return_value={'mixed-port':7890}),patch.object(worker.subprocess,'run',return_value=CompletedProcess([],0)):
            self.assertEqual(worker.endpoint(),'http://127.0.0.1:7890')
