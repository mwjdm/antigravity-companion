#!/usr/bin/env python3
"""Build a native, offline settings app with its background runtime bundled."""
import argparse
import plistlib
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path


def build(output):
    source = Path(__file__).resolve().parent
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='companion-app-') as directory:
        app = Path(directory) / 'AI Proxy.app'
        macos = app / 'Contents/MacOS'; resources = app / 'Contents/Resources'
        backend = resources / 'backend';macos.mkdir(parents=True);backend.mkdir(parents=True)
        target=platform.machine()+'-apple-macosx13.0'
        subprocess.run(['swiftc','-O','-target',target,str(source/'DesktopApp.swift'),'-o',str(macos/'AIProxy')],check=True,timeout=120)
        subprocess.run(['swiftc','-O','-target',target,str(source/'observer.swift'),'-o',str(backend/'observer')],check=True,timeout=120)
        for path in source.iterdir():
            if path.suffix in ('.py','.cjs','.html','.swift'):shutil.copy2(path,backend/path.name)
        iconset = Path(directory)/'AppIcon.iconset';iconset.mkdir()
        original = Path(directory)/'icon.png'
        subprocess.run([str(macos/'AIProxy'),'--write-icon',str(original)],check=True,timeout=15)
        for size in (16,32,128,256,512):
            for scale in (1,2):
                name = f'icon_{size}x{size}'+('@2x' if scale==2 else '')+'.png'
                subprocess.run(['/usr/bin/sips','-z',str(size*scale),str(size*scale),str(original),'--out',str(iconset/name)],check=True,capture_output=True,timeout=10)
        subprocess.run(['/usr/bin/iconutil','-c','icns',str(iconset),'-o',str(resources/'AppIcon.icns')],check=True,timeout=15)
        (app/'Contents/Info.plist').write_bytes(plistlib.dumps({
            'CFBundleName':'AI Proxy','CFBundleDisplayName':'AI Proxy','CFBundleExecutable':'AIProxy',
            'CFBundleIdentifier':'io.github.antigravity-companion.desktop','CFBundlePackageType':'APPL',
            'CFBundleShortVersionString':'0.5.0','CFBundleVersion':'5','CFBundleIconFile':'AppIcon',
            'NSHighResolutionCapable':True,'LSMinimumSystemVersion':'13.0',
            'NSPrincipalClass':'NSApplication','LSApplicationCategoryType':'public.app-category.utilities'}))
        from signing import sign
        sign(app)
        # Stage beside the destination so a failed copy never leaves a half app.
        stage=output.with_name('.AI-Proxy-install.app')
        if stage.exists():shutil.rmtree(stage)
        shutil.copytree(app,stage)
        if output.exists():shutil.rmtree(output)
        stage.rename(output)
    print(str(output))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'build/AI Proxy.app')
    build(parser.parse_args().output)
