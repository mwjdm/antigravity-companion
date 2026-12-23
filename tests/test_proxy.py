from support import Case
from unittest.mock import patch
import runtime
import proxy_session as p

class Proxy(Case):
    def fixture(self):
        return 'mode: rule\nsniffer:\n  override-destination: false\ntun:\n  enable: false\nproxy-groups:\n  - name: PROXY\nrules:\n  - MATCH,PROXY\n'
    def test_overlay_has_three_apps_and_preserves_original(self):
        original = self.fixture(); source = self.root / 'config.yaml'; session = self.root / 'session.yaml'; source.write_text(original)
        with patch.object(p, 'CONFIG', source), patch.object(p, 'SESSION', session):
            p.prepare()
        self.assertEqual(source.read_text(), original)
        for app in ['Gemini', 'Antigravity', 'ChatGPT']:
            self.assertIn('PROCESS-NAME,' + app + ',PROXY', session.read_text())
        self.assertEqual(session.stat().st_mode & 0o777, 0o600)
    def test_chatgpt_alone_keeps_session_alive(self):
        path = p.APP_EXECUTABLES[-1]
        with patch.object(p.subprocess, 'check_output', return_value='42 ' + path + '\n'):
            self.assertEqual(p.gemini_pids(), [42])
    def test_explicit_group_must_exist(self):
        value = runtime.config(); value['proxy_group'] = 'missing'; runtime.save_config(value)
        with self.assertRaisesRegex(RuntimeError, '代理组不存在'):
            p.select_group(self.fixture())
    def test_proxy_disabled_never_touches_core(self):
        value = runtime.config(); value['features']['proxy'] = False; runtime.save_config(value)
        with patch.object(p, 'core_socket') as socket:
            p.ensure(); socket.assert_not_called()
    def test_user_config_change_is_preserved_on_restore(self):
        state = self.root / 'state'; source = self.root / 'config'; source.write_text('user changed')
        import json
        item = {'id': 'session', 'socket': '/sock', 'config_hash': 'previous'}; state.write_text(json.dumps(item))
        with patch.object(p, 'STATE', state), patch.object(p, 'CONFIG', source), patch.object(p, 'core_socket', return_value='/sock'), patch.object(p, 'api') as api, patch.object(p, 'log'):
            p.restore(item); api.assert_not_called()
        self.assertEqual(source.read_text(), 'user changed')
    def test_each_app_can_use_a_separate_existing_group(self):
        value = runtime.config(); value['app_proxy_groups'] = {'chatgpt': 'GPT', 'antigravity': 'ANTI'}; runtime.save_config(value)
        source = self.root / 'config.yaml'; session = self.root / 'session.yaml'
        original = self.fixture().replace('rules:\n', '  - name: GPT\n  - name: ANTI\nrules:\n'); source.write_text(original)
        with patch.object(p, 'CONFIG', source), patch.object(p, 'SESSION', session):p.prepare()
        text = session.read_text()
        self.assertIn('PROCESS-NAME,ChatGPT,GPT', text)
        self.assertIn('PROCESS-NAME,ChatGPT Helper (Renderer),GPT', text)
        self.assertIn('PROCESS-NAME,Antigravity,ANTI', text)
        self.assertIn('PROCESS-NAME,Gemini,PROXY', text)
        self.assertEqual(source.read_text(), original)
    def test_missing_app_group_does_not_write_overlay(self):
        value = runtime.config(); value['app_proxy_groups'] = {'chatgpt': 'missing'}; runtime.save_config(value)
        source = self.root / 'config.yaml'; session = self.root / 'session.yaml'; source.write_text(self.fixture())
        with patch.object(p, 'CONFIG', source), patch.object(p, 'SESSION', session):
            with self.assertRaisesRegex(RuntimeError, '代理组不存在'):p.prepare()
        self.assertFalse(session.exists())
    def test_fixed_nodes_are_independent_even_with_same_proxy_group(self):
        value=runtime.config();value['app_proxy_nodes']={'chatgpt':'Node A','antigravity':'Node B'};runtime.save_config(value)
        source=self.root/'config.yaml';session=self.root/'session.yaml';source.write_text(self.fixture())
        with patch.object(p,'CONFIG',source),patch.object(p,'SESSION',session),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value={'proxies':{'Node A':{},'Node B':{}}}):p.prepare()
        text=session.read_text();self.assertIn('PROCESS-NAME,ChatGPT,Node A',text);self.assertIn('PROCESS-NAME,Antigravity,Node B',text);self.assertIn('PROCESS-NAME,Gemini,PROXY',text)
    def test_removed_fixed_node_is_not_silently_replaced(self):
        value=runtime.config();value['app_proxy_nodes']={'chatgpt':'Gone'};runtime.save_config(value)
        source=self.root/'config.yaml';session=self.root/'session.yaml';source.write_text(self.fixture())
        with patch.object(p,'CONFIG',source),patch.object(p,'SESSION',session),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value={'proxies':{}}):
            with self.assertRaisesRegex(RuntimeError,'指定节点已失效'):p.prepare()
        self.assertFalse(session.exists())
    def test_invalid_utf8_in_process_output_does_not_break_detection(self):
        import subprocess,sys
        original=subprocess.check_output
        payload=b'9 /unrelated/\xff\xfe\n42 '+self.fixture_path().encode()+b'\n'
        def output(args,**kwargs):
            return original([sys.executable,'-c','import sys;sys.stdout.buffer.write('+repr(payload)+')'],**kwargs)
        with patch.object(p.subprocess,'check_output',side_effect=output):self.assertEqual(p.gemini_pids(),[42])
    def fixture_path(self):return p.APP_EXECUTABLES[-1]
    def test_reload_file_stays_inside_mihomo_work_directory(self):
        self.assertEqual(p.SESSION.parent,p.CONFIG.parent)
    def test_emoji_node_is_written_as_yaml_compatible_unicode(self):
        import json
        node='🇨🇳 台湾 05 家宽'
        value=runtime.config();value['app_proxy_nodes']={'chatgpt':node};runtime.save_config(value)
        source=self.root/'config.yaml';session=self.root/'session.yaml';source.write_text(self.fixture())
        with patch.object(p,'CONFIG',source),patch.object(p,'SESSION',session),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value={'proxies':{node:{}}}):p.prepare()
        text=session.read_text();self.assertIn(node,text);self.assertNotIn('\\ud83c',text)
        rules=[json.loads(line.strip()[2:]) for line in text.splitlines() if line.strip().startswith('- "PROCESS-NAME,')]
        self.assertIn('PROCESS-NAME,ChatGPT,'+node,rules)
    def test_api_error_reports_json_reason_instead_of_generic_curl_error(self):
        import subprocess
        result=subprocess.CompletedProcess([],22,'{"message":"path not allowed"}','curl: HTTP 400')
        with patch.object(p.subprocess,'run',return_value=result):
            with self.assertRaisesRegex(RuntimeError,'path not allowed'):p.api('/sock',path=self.root/'config.yaml')
