"""Discover Antigravity App releases from both official publishing surfaces."""
import concurrent.futures,json,re,time,urllib.parse
from html.parser import HTMLParser
from pathlib import Path
from runtime import ARCH, CHANNEL
DOWNLOAD_PAGE='https://antigravity.google/download'
MANIFEST='https://antigravity-hub-auto-updater-974169037036.us-central1.run.app/manifest/' + CHANNEL

def version_key(v):
 if not re.fullmatch(r'\d+\.\d+\.\d+',v):raise ValueError('无效版本号')
 return tuple(map(int,v.split('.')))

def valid_artifact(url,kind):
 p=urllib.parse.urlsplit(url)
 return (p.scheme=='https' and p.netloc=='storage.googleapis.com' and not p.query and not p.fragment and
         bool(re.fullmatch(r'/antigravity-public/antigravity-hub/\d+\.\d+\.\d+-\d+/' + ARCH + r'/Antigravity\.' + kind,p.path)))

def parse_download_page(html):
 class Links(HTMLParser):
  urls=[]
  def handle_starttag(self,tag,attrs):
   if tag=='a':
    url=dict(attrs).get('href','')
    if valid_artifact(url,'dmg'):self.urls.append(url)
 parser=Links();parser.urls=[];parser.feed(html)
 found=[]
 for url in set(parser.urls):
  version=re.search(r'/antigravity-hub/(\d+\.\d+\.\d+)-',url)[1]
  found.append({'version':version,'url':url,'checksum':None,'format':'dmg','source':'official-download-page'})
 if not found:raise ValueError('官方下载页没有可识别的 当前架构 App 安装包')
 return max(found,key=lambda r:version_key(r['version']))

def discover(current,proxy,curl,parse_manifest,log,cache_file):
 cache_file=Path(cache_file)
 try:cache=json.loads(cache_file.read_text())
 except (OSError,ValueError):cache={}
 def fetch(source):
  url=DOWNLOAD_PAGE if source=='download' else MANIFEST
  try:
   raw=curl(url,proxy).decode()
   if source=='download':release=parse_download_page(raw)
   else:
    v,u,h=parse_manifest(raw);release={'version':v,'url':u,'checksum':h,'format':'zip','source':'official-manifest'}
   release['checked_at']=time.time()
   return source,release,None
  except Exception as e:return source,None,str(e)
 results=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  for source,release,error in pool.map(fetch,('manifest','download')):
   if release:
    cache[source]=release
    log('Official release source '+source+': '+release['version'])
   else:
    log('Official release source '+source+' failed: '+str(error))
    cached=cache.get(source,{})
    if time.time()-cached.get('checked_at',0)<21600:
     release=dict(cached);release['cached']=True
     log('Using recent '+source+' release cache: '+release['version'])
   if release:
    try:
     version_key(release['version'])
     if version_key(release['version'])>version_key(current) and not valid_artifact(release['url'],release['format']):raise ValueError('不可信下载地址')
     results.append(release)
    except (ValueError,KeyError) as e:log('Official release rejected: '+str(e))
 temp=cache_file.with_suffix('.tmp');temp.write_text(json.dumps(cache,indent=2));temp.replace(cache_file)
 if not results:raise RuntimeError('官方更新接口和下载页均不可用，不能确认最新版本')
 chosen=max(results,key=lambda r:(version_key(r['version']),r['format']=='zip'))
 versions={r['source']:r['version'] for r in results}
 if len(set(versions.values()))>1:log('Official publishing surfaces differ: '+json.dumps(versions)+'; selected '+chosen['version'])
 return chosen
