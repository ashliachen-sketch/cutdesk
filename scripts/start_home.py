"""Durable, detached launcher for the blank workbench home."""
import os,sys,subprocess,urllib.request,time,hashlib
from pathlib import Path
source=Path(__file__).resolve().parents[1]
data=Path.home()/'Library/Application Support/剪辑画布作品/首页';data.mkdir(parents=True,exist_ok=True)
port=19849;url=f'http://127.0.0.1:{port}/';expected=hashlib.sha256(str(data.resolve()).encode()).hexdigest()[:16]
def ready():
    try:return f'content="{expected}"' in urllib.request.urlopen(url,timeout=1).read().decode()
    except OSError:return False
if not ready():
    with (data/'server.log').open('a') as log:
        proc=subprocess.Popen([sys.executable,str(source/'server.py')],cwd=source,env={**os.environ,'CUTDESK_DATA_DIR':str(data),'CUTDESK_PORT':str(port)},stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
    for _ in range(60):
        if ready():break
        if proc.poll() is not None:raise SystemExit('启动失败，请查看 '+str(data/'server.log'))
        time.sleep(.1)
if not ready():raise SystemExit('启动超时，请查看 '+str(data/'server.log'))
subprocess.run(['open',url],check=True)
print('已打开新版：'+url)
