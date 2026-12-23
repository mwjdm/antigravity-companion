"""App-specific candidate pools, executed entirely by Mihomo URLTest groups."""
import json

APPS=('antigravity','gemini','chatgpt')
PREFIX='AIProxy-Auto-'
INTERVAL=30


def group_name(app):
    if app not in APPS: raise ValueError('未知应用')
    return PREFIX+app


def normalize(value, fixed=None):
    if not isinstance(value,dict) or any(key not in APPS for key in value):
        raise ValueError('自动选择设置格式不正确')
    result={}
    for app,item in value.items():
        if not isinstance(item,dict) or not isinstance(item.get('enabled',False),bool):
            raise ValueError('自动选择设置格式不正确')
        if not item.get('enabled'): continue
        nodes=item.get('nodes')
        if not isinstance(nodes,list) or not 2<=len(nodes)<=256:
            raise ValueError('自动选择需要多选至少 2 个候选节点')
        if any(not isinstance(n,str) or not n or len(n)>500 or any(c in n for c in (',','\n','\r')) for n in nodes):
            raise ValueError('候选节点名称无效')
        nodes=list(dict.fromkeys(nodes))
        if len(nodes)<2: raise ValueError('自动选择需要至少 2 个不同的候选节点')
        if fixed and fixed.get(app): raise ValueError('固定节点与自动选择不能同时启用')
        result[app]={'enabled':True,'nodes':nodes}
    return result


def definition(app, candidates, available, url='https://www.gstatic.com/generate_204', expected=None):
    nodes=[]
    for name in candidates:
        item=available.get(name)
        if item is None: continue  # A subscription may have removed one candidate.
        if isinstance(item.get('all'),list) or item.get('type','').lower() in ('direct','reject','rejectdrop','pass','compatible','dns'):
            raise ValueError('自动候选只允许具体代理节点：'+name)
        nodes.append(name)
    if not nodes: raise ValueError('候选节点均已失效，请重新选择；不会改用列表外节点')
    def latency(name):
        history=available[name].get('history') or []
        delay=history[-1].get('delay',0) if history and isinstance(history[-1],dict) else 0
        return delay if isinstance(delay,int) and delay>0 and available[name].get('alive',True) else float('inf')
    nodes.sort(key=latency)
    result={'name':group_name(app),'type':'url-test','proxies':nodes,'url':url,
            'interval':INTERVAL,'timeout':5000,'lazy':False,'tolerance':0,'max-failed-times':1,'empty-fallback':nodes[0],'hidden':True}
    if expected: result['expected-status']=expected
    return result


def inject(text, definitions):
    if not definitions: return text
    marker='\nproxy-groups:\n'
    if marker not in text: raise ValueError('无法识别代理组配置，未修改原配置')
    if any(('name: '+item['name']) in text or ('name: "'+item['name']+'"') in text or ('name: \''+item['name']+'\'') in text for item in definitions):
        raise ValueError('原配置存在同名 AIProxy 自动组，请先重命名该组')
    return text.replace(marker,marker+''.join('  - '+json.dumps(item,ensure_ascii=False)+'\n' for item in definitions),1)
