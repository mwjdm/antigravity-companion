from support import Case
from unittest.mock import patch
import json
import auto_routing as a
import runtime
import proxy_session as p
import desktop as d

class AutoRouting(Case):
    def test_follow_mode_creates_no_automatic_pool(self):
        self.assertEqual(a.normalize({}),{})
        self.assertEqual(a.inject('config',[]),'config')
    def test_auto_cannot_coexist_with_fixed_node(self):
        with self.assertRaisesRegex(ValueError,'不能同时'):a.normalize({'chatgpt':{'enabled':True,'nodes':['A','B']}},{'chatgpt':'A'})
    def test_pool_requires_two_distinct_candidates(self):
        for nodes in ([],['A'],['A','A']):
            with self.assertRaises(ValueError):a.normalize({'chatgpt':{'enabled':True,'nodes':nodes}})
    def test_independent_group_uses_only_candidates_in_latency_order(self):
        available={'A':{'history':[{'delay':90}]},'B':{'history':[{'delay':20}]},'OUTSIDE':{'history':[{'delay':1}]}}
        spec=a.definition('chatgpt',['A','B'],available)
        self.assertEqual(spec['proxies'],['B','A']);self.assertEqual(spec['type'],'url-test')
        self.assertFalse(spec['lazy']);self.assertEqual(spec['tolerance'],0)
        self.assertNotEqual(spec['name'],a.group_name('antigravity'))
    def test_subscription_removal_keeps_surviving_candidate(self):
        self.assertEqual(a.definition('gemini',['A','B'],{'B':{}})['proxies'],['B'])
        with self.assertRaisesRegex(ValueError,'不会改用列表外'):a.definition('gemini',['A','B'],{'OUTSIDE':{}})
    def test_no_group_or_direct_fallback_is_allowed_in_candidates(self):
        for item in ({'all':['X']},{'type':'Direct'},{'type':'Reject'}):
            with self.assertRaises(ValueError):a.definition('chatgpt',['A','B'],{'A':item,'B':{}})
    def test_generated_groups_preserve_unicode_and_reject_collisions(self):
        spec=a.definition('chatgpt',['🇨🇳 台湾','🇯🇵 日本'],{'🇨🇳 台湾':{},'🇯🇵 日本':{}})
        text=a.inject('x: true\nproxy-groups:\n  - name: PROXY\nrules:\n', [spec])
        self.assertIn('🇨🇳 台湾',text);self.assertNotIn('\\ud83c',text)
        with self.assertRaisesRegex(ValueError,'同名'):a.inject('x: true\nproxy-groups:\n  - name: '+spec['name']+'\n',[spec])
    def test_three_app_routes_can_mix_auto_fixed_and_follow(self):
        config=runtime.config();config['app_proxy_auto']={'chatgpt':{'enabled':True,'nodes':['A','B']}};config['app_proxy_nodes']={'gemini':'C'};runtime.save_config(config)
        raw='mode: rule\nsniffer:\n  override-destination: false\ntun:\n  enable: false\nproxy-groups:\n  - name: PROXY\nrules:\n  - MATCH,PROXY\n'
        source=self.root/'base.yaml';session=self.root/'session.yaml';source.write_text(raw)
        with patch.object(p,'CONFIG',source),patch.object(p,'SESSION',session),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value={'proxies':{'A':{},'B':{},'C':{}}}):p.prepare()
        result=session.read_text();self.assertIn('PROCESS-NAME,ChatGPT,'+a.group_name('chatgpt'),result)
        self.assertIn('PROCESS-NAME,Gemini,C',result);self.assertIn('PROCESS-NAME,Antigravity,PROXY',result)
        self.assertEqual(source.read_text(),raw)
    def test_offline_auto_pool_persists_without_touching_core(self):
        with patch.object(d,'catalog',side_effect=RuntimeError('offline')),patch.object(d,'apply_routes') as apply:
            d.save_routes({'groups':{},'nodes':{},'auto':{'chatgpt':{'enabled':True,'nodes':['A','B']}}})
        self.assertEqual(runtime.config()['app_proxy_auto']['chatgpt']['nodes'],['A','B']);apply.assert_not_called()
    def test_auto_pool_must_belong_to_selected_source_group(self):
        value=runtime.config();value['proxy_group']='PROXY';runtime.save_config(value)
        with patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['A','B']}}}):
            with self.assertRaisesRegex(ValueError,'候选节点不在'):d.save_routes({'auto':{'chatgpt':{'enabled':True,'nodes':['A','OUTSIDE']}}})
    def test_follow_mode_save_removes_automatic_pool(self):
        value=runtime.config();value['proxy_group']='PROXY';value['app_proxy_auto']={'chatgpt':{'enabled':True,'nodes':['A','B']}};runtime.save_config(value)
        with patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['A','B']}}}),patch.object(d,'apply_routes') as apply:
            d.save_routes({'groups':{},'nodes':{},'auto':{}})
        self.assertEqual(runtime.config()['app_proxy_auto'],{});apply.assert_called_once()
    def test_empty_fallback_is_also_a_candidate(self):
        spec=a.definition('antigravity',['A','B'],{'A':{},'B':{}})
        self.assertIn(spec['empty-fallback'],spec['proxies'])

    def test_background_watcher_recovers_a_restarted_core(self):
        state=self.root/'state.json';item={'id':'old','socket':'/old','watcher':42};state.write_text(json.dumps(item))
        with patch.object(p,'STATE',state),patch.object(p,'gemini_pids',return_value=[42]),patch.object(p,'core_socket',return_value='/new'),patch.object(p,'ensure') as ensure,patch.object(p,'restore') as restore:
            p.watch()
        ensure.assert_called_once();restore.assert_called_once_with(item)
