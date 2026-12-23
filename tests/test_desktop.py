from support import Case
from unittest.mock import patch
import hashlib
import json
import desktop as d
import proxy_session as p
import runtime

class Desktop(Case):
    def test_offline_save_is_persistent_without_touching_live_session(self):
        request={'groups':{'chatgpt':'PROXY'},'nodes':{'chatgpt':'Node A'}}
        with patch.object(d,'catalog',side_effect=RuntimeError('offline')),patch.object(d,'apply_routes') as apply:
            result=d.save_routes(request)
        self.assertIn('保存在本机',result['message']);self.assertTrue(runtime.config()['routing_pending'])
        self.assertEqual(runtime.config()['app_proxy_nodes']['chatgpt'],'Node A');apply.assert_not_called()
    def test_rule_injection_characters_are_rejected(self):
        with self.assertRaises(ValueError):d.save_routes({'nodes':{'chatgpt':'a,b'}})
    def test_node_must_belong_to_selected_group(self):
        value=runtime.config();value['proxy_group']='PROXY';runtime.save_config(value)
        with patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['Node A']}}}):
            with self.assertRaisesRegex(ValueError,'节点不在'):d.save_routes({'nodes':{'chatgpt':'Node B'}})
        self.assertEqual(runtime.config()['app_proxy_nodes'],{})
    def test_failed_apply_rolls_back_saved_settings(self):
        value=runtime.config();value['proxy_group']='PROXY';runtime.save_config(value)
        with patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['Node A']}}}),patch.object(d,'apply_routes',side_effect=RuntimeError('reload failed')):
            with self.assertRaisesRegex(RuntimeError,'reload failed'):d.save_routes({'nodes':{'chatgpt':'Node A'}})
        self.assertEqual(runtime.config()['app_proxy_nodes'],{})
    def session(self):
        state=self.root/'state.json';source=self.root/'base.yaml';overlay=self.root/'overlay.yaml'
        source.write_text('base');overlay.write_text('old overlay')
        item={'id':'original','socket':'/sock','watcher':42,'previous_tun':False,'previous_mode':'global','config_hash':hashlib.sha256(b'base').hexdigest()}
        state.write_text(json.dumps(item));return state,source,overlay,item
    def test_live_apply_retains_original_restoration_snapshot(self):
        state,source,overlay,item=self.session()
        def prepare():overlay.write_text('new overlay')
        with patch.object(p,'STATE',state),patch.object(p,'CONFIG',source),patch.object(p,'SESSION',overlay),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'watcher_alive',return_value=True),patch.object(p,'prepare',side_effect=prepare),patch.object(p,'api') as api:
            d.apply_routes()
        self.assertEqual(json.loads(state.read_text()),item);self.assertEqual(overlay.read_text(),'new overlay')
        self.assertEqual(api.call_args_list[-1].args,('/sock',{'mode':'rule'}))
    def test_source_change_cannot_be_overwritten_by_live_apply(self):
        state,source,overlay,item=self.session();source.write_text('new user config')
        with patch.object(p,'STATE',state),patch.object(p,'CONFIG',source),patch.object(p,'SESSION',overlay),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'watcher_alive',return_value=True),patch.object(p,'api') as api:
            with self.assertRaisesRegex(RuntimeError,'配置已变化'):d.apply_routes()
            api.assert_not_called()
        self.assertEqual(overlay.read_text(),'old overlay')
    def test_catalog_cache_only_contains_routing_names(self):
        data={'proxies':{'PROXY':{'type':'Selector','all':['Nested'],'now':'Nested'},'Nested':{'type':'Selector','all':['Node A','PROXY'],'now':'Node A'},'Node A':{'type':'Shadowsocks','server':'private-server.example','password':'do-not-export'}}}
        cache=self.root/'catalog.json'
        with patch.object(d,'CACHE',cache),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value=data):result=d.catalog()
        self.assertEqual(result['groups']['PROXY']['nodes'],['Node A'])
        text=cache.read_text();self.assertNotIn('private-server',text);self.assertNotIn('do-not-export',text)
    def test_migrated_session_can_roll_back_before_new_file_exists(self):
        state,source,overlay,item=self.session();overlay.unlink()
        (self.root/'proxy-session.yaml').write_text('legacy overlay')
        def prepare():overlay.write_text('new overlay')
        with patch.object(d,'ROOT',self.root),patch.object(p,'STATE',state),patch.object(p,'CONFIG',source),patch.object(p,'SESSION',overlay),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'watcher_alive',return_value=True),patch.object(p,'prepare',side_effect=prepare),patch.object(p,'api',side_effect=[RuntimeError('rejected'),{}]):
            with self.assertRaisesRegex(RuntimeError,'rejected'):d.apply_routes()
        self.assertEqual(overlay.read_text(),'legacy overlay');self.assertEqual(json.loads(state.read_text()),item)
    def test_catalog_reuses_sanitized_mihomo_delay_history(self):
        data={'proxies':{'PROXY':{'type':'Selector','all':['A','B'],'now':'A'},'A':{'type':'Shadowsocks','history':[{'delay':87,'time':'2026-12-24T00:00:00Z'}]},'B':{'type':'Shadowsocks','history':[{'delay':0,'time':'2026-12-24T00:01:00Z'}]}}}
        with patch.object(d,'CACHE',self.root/'catalog.json'),patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value=data):result=d.catalog()
        self.assertEqual(result['measurements']['A']['delay'],87);self.assertFalse(result['measurements']['A']['failed']);self.assertTrue(result['measurements']['B']['failed'])
    def test_delay_uses_encoded_node_and_existing_group_test_url(self):
        node='🇨🇳 台湾 05 & 家宽'
        calls=[]
        def api(sock,**kwargs):
            route=kwargs['route'];calls.append(route)
            if route=='/proxies':return {'proxies':{'PROXY':{'testUrl':'https://example.org/204','expectedStatus':'204'}}}
            return {'delay':123}
        with patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',side_effect=api),patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':[node]}}}):result=d.measure_nodes({'group':'PROXY','nodes':[node]})
        from urllib.parse import quote,parse_qs,urlsplit
        route=next(x for x in calls if '/delay?' in x)
        self.assertIn('/proxies/'+quote(node,safe='')+'/delay?',route)
        self.assertEqual(parse_qs(urlsplit(route).query)['url'],['https://example.org/204'])
        self.assertEqual(result['measurements'][node]['delay'],123)
    def test_delay_bounds_batch_and_rejects_non_member(self):
        with self.assertRaises(ValueError):d.measure_nodes({'nodes':['x']*13})
        with patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',return_value={'proxies':{}}),patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['A']}}}):
            with self.assertRaisesRegex(ValueError,'不在当前代理组'):d.measure_nodes({'group':'PROXY','nodes':['B']})
    def test_delay_failure_is_not_reported_as_zero_latency_success(self):
        def api(sock,**kwargs):
            if kwargs['route']=='/proxies':return {'proxies':{}}
            raise RuntimeError('timeout')
        with patch.object(p,'core_socket',return_value='/sock'),patch.object(p,'api',side_effect=api),patch.object(d,'catalog',return_value={'groups':{'PROXY':{'nodes':['A']}}}):result=d.measure_nodes({'group':'PROXY','nodes':['A']})
        self.assertTrue(result['measurements']['A']['failed']);self.assertEqual(result['measurements']['A']['delay'],0)
