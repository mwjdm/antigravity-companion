"""Local integration: no subscription, no external network, no live core changes."""
import http.server
import json
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'src'))
from auto_routing import definition,group_name


def run(binary):
    servers=[];alive={'A':True,'B':True,'C':True}
    delays={'A':.01,'B':.07,'C':.15}
    proxies=[];calls={'A':0,'B':0,'C':0}
    for node in ('A','B','C'):
        def factory(name):
            class Handler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    calls[name]+=1
                    if not alive[name]:
                        self.close_connection=True
                        try:self.connection.shutdown(socket.SHUT_RDWR)
                        except OSError:pass
                        return
                    time.sleep(delays[name]);self.send_response(204);self.send_header('Content-Length','0');self.end_headers()
                def do_CONNECT(self):
                    calls[name]+=1;self.close_connection=True
                    if not alive[name]:
                        try:self.connection.shutdown(socket.SHUT_RDWR)
                        except OSError:pass
                        return
                    self.send_response(200);self.end_headers();self.wfile.flush()
                    self.connection.settimeout(2)
                    try:
                        self.rfile.readline()
                        while self.rfile.readline() not in (b'\r\n',b'\n',b''):pass
                        time.sleep(delays[name])
                        self.wfile.write(b'HTTP/1.1 204 No Content\r\nContent-Length: 0\r\nConnection: close\r\n\r\n');self.wfile.flush()
                    except (OSError,TimeoutError):pass
                def log_message(self,*args):pass
            return Handler
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),factory(node));server.daemon_threads=True
        threading.Thread(target=server.serve_forever,daemon=True).start();servers.append(server)
        proxies.append({'name':node,'type':'http','server':'127.0.0.1','port':server.server_port})
    try:
        with tempfile.TemporaryDirectory(prefix='ai-proxy-core-test-') as directory:
            root=pathlib.Path(directory);sock=root/'api.sock';available={n:{} for n in alive}
            pools={'chatgpt':['B','A'],'antigravity':['C','B'],'gemini':['C','A']}
            groups=[definition(app,pool,available,'http://health.invalid/check',204) for app,pool in pools.items()]
            for group in groups:group['interval']=1;group['timeout']=800
            config={'mixed-port':0,'allow-lan':False,'mode':'rule','log-level':'silent','ipv6':False,'dns':{'enable':False},'proxies':proxies,'proxy-groups':groups,'rules':['MATCH,DIRECT']}
            path=root/'config.yaml';path.write_text(json.dumps(config))
            with (root/'core.log').open('w') as log:
                core=subprocess.Popen([binary,'-d',str(root),'-f',str(path),'-ext-ctl-unix',str(sock)],stdout=log,stderr=log)
                try:
                    def now(app):
                        result=subprocess.run(['/usr/bin/curl','-sSf','--max-time','1','--unix-socket',str(sock),'http://localhost/proxies/'+group_name(app)],capture_output=True,text=True)
                        return json.loads(result.stdout).get('now') if result.returncode==0 else None
                    def expect(wanted):
                        deadline=time.monotonic()+12
                        while time.monotonic()<deadline:
                            actual={app:now(app) for app in pools}
                            if actual==wanted:return actual
                            if core.poll() is not None:raise AssertionError('isolated core exited')
                            time.sleep(.15)
                        raise AssertionError('unexpected automatic choices: '+str(actual)+'; probes='+str(calls))
                    print('Initial lowest latency:',expect({'chatgpt':'A','antigravity':'B','gemini':'A'}))
                    alive['A']=False
                    print('Candidate failure, independent failover:',expect({'chatgpt':'B','antigravity':'B','gemini':'C'}))
                    alive['A']=True
                    print('Recovered lowest latency:',expect({'chatgpt':'A','antigravity':'B','gemini':'A'}))
                finally:
                    core.terminate()
                    try:core.wait(timeout=4)
                    except subprocess.TimeoutExpired:core.kill();core.wait()
    finally:
        for server in servers:server.shutdown();server.server_close()

if __name__=='__main__':run(sys.argv[1])
