#!/usr/bin/env python3
"""Install, configure and remove the AI Proxy background helper."""
import argparse
import json
import os
import plistlib
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from runtime import ROOT,config,save_config

LABEL='io.github.antigravity-companion'
AGENT=Path.home()/'Library/LaunchAgents'/(LABEL+'.plist')
SOURCE=Path(__file__).resolve().parent
RETIRED=('update_check.py','localization.py','official_releases.py','asar.py','control.py','control.html','control_preload.cjs','control_center.cjs')


def launchctl(*args,check=False):
    return subprocess.run(['/bin/launchctl',*args],capture_output=True,text=True,check=check,timeout=20)


def configure(args):
    value=config()
    for key in ('proxy_group','node','control_socket'):
        item=getattr(args,key,None)
        if item is not None:value[key]=str(Path(item).expanduser()) if key=='node' else item
    for argument,key in [('clash_config','clash_config'),('proxy_app','clash'),('antigravity','antigravity')]:
        item=getattr(args,argument,None)
        if item is not None:value['paths'][key]=str(Path(item).expanduser())
    for app in ('chatgpt','antigravity','gemini'):
        item=getattr(args,app+'_group',None)
        if item is not None:value.setdefault('app_proxy_groups',{})[app]=item
    updates=getattr(args,'capsule_updates',None)
    if updates is not None:value['features']['capsule_updates']=updates
    identity=getattr(args,'sign_identity',None)
    if identity is not None:
        import re
        if not re.fullmatch(r'[0-9A-Fa-f]{40}',identity):raise ValueError('请提供 40 位代码签名证书指纹；此证书仅用于 AI Proxy 自身')
        path=ROOT/'signing.json';path.write_text(json.dumps({'identity':identity}));path.chmod(0o600)
    save_config(value)
    return value


def register_agent():
    AGENT.parent.mkdir(parents=True,exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({'Label':LABEL,'ProgramArguments':[str(ROOT/'observer')],
        'RunAtLoad':True,'KeepAlive':True,'ThrottleInterval':10,'ProcessType':'Interactive',
        'StandardOutPath':str(ROOT/'observer.log'),'StandardErrorPath':str(ROOT/'observer.log')}))


def install(args):
    if sys.platform!='darwin':raise RuntimeError('安装器仅适用于 macOS；Windows 见 docs/windows-handoff.md')
    if sys.version_info<(3,9):raise RuntimeError('需要 Python 3.9+')
    compiler=shutil.which('swiftc')
    if not compiler:raise RuntimeError('从源码安装需要 Apple Command Line Tools')
    with tempfile.TemporaryDirectory(prefix='ai-proxy-install-') as directory:
        binary=Path(directory)/'observer'
        subprocess.run([compiler,'-O','-target',platform.machine()+'-apple-macosx13.0',str(SOURCE/'observer.swift'),'-o',str(binary)],check=True,timeout=120)
        value=configure(args);value.update(python=sys.executable,installed=True);save_config(value)
        domain=f'gui/{os.getuid()}'
        if launchctl('print',domain+'/'+LABEL).returncode==0:launchctl('bootout',domain+'/'+LABEL,check=True)
        for source in SOURCE.glob('*.py'):
            if source.resolve()!=(ROOT/source.name).resolve():shutil.copy2(source,ROOT/source.name)
        shutil.copy2(binary,ROOT/'observer');(ROOT/'observer').chmod(0o755)
        for name in RETIRED:(ROOT/name).unlink(missing_ok=True)
        register_agent();launchctl('enable',domain+'/'+LABEL,check=True)
        launchctl('bootstrap',domain,str(AGENT),check=True)
    print('AI Proxy 后台已安装，随登录自动运行；配置与日志：'+str(ROOT))


def doctor():
    from desktop import status
    from app_support import version
    value=status()
    print('AI Proxy · 自动代理与胶囊启动')
    for key in ('antigravity','gemini','chatgpt'):print(key+': '+(version(key) or '未安装'))
    print(json.dumps({key:value[key] for key in ('online','observer','session','tun','capsule_ready')},ensure_ascii=False))


def uninstall(args):
    value=config();value['installed']=False;save_config(value)
    launchctl('bootout',f'gui/{os.getuid()}/{LABEL}');AGENT.unlink(missing_ok=True)
    from proxy_session import STATE,watcher_alive,restore
    if STATE.exists():
        item=json.loads(STATE.read_text())
        if watcher_alive(item['watcher']):
            try:os.kill(item['watcher'],signal.SIGTERM)
            except ProcessLookupError:pass
        restore(item)
    if args.purge:
        if ROOT!=Path.home()/'Library/Application Support/Antigravity Companion':raise RuntimeError('自定义数据目录保留，请自行管理')
        shutil.rmtree(ROOT)
    print('后台助手已移除；原应用、插件与用户数据保留。')


def main():
    parser=argparse.ArgumentParser(description='AI Proxy · 三款 AI，各自选路')
    commands=parser.add_subparsers(dest='command',required=True)
    for command in ('install','configure'):
        sub=commands.add_parser(command)
        for flag in ('proxy-group','node','control-socket','clash-config','proxy-app','antigravity','sign-identity','chatgpt-group','antigravity-group','gemini-group'):sub.add_argument('--'+flag)
        sub.add_argument('--capsule-updates',action=argparse.BooleanOptionalAction,default=None)
    commands.add_parser('doctor');commands.add_parser('status');commands.add_parser('capsule-launch')
    remove=commands.add_parser('uninstall');remove.add_argument('--purge',action='store_true')
    args=parser.parse_args()
    if args.command=='install':install(args)
    elif args.command=='configure':configure(args)
    elif args.command in ('doctor','status'):doctor()
    elif args.command=='capsule-launch':
        from capsule import launch
        print(launch()['message'])
    elif args.command=='uninstall':uninstall(args)

if __name__=='__main__':
    try:main()
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(1)
