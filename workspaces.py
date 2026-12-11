"""Each work has its own server/data directory; no global mutable project switch."""
import os,json,uuid,socket,subprocess,time,urllib.request,hashlib,fcntl
from pathlib import Path

def workspace_root():
    p=Path(os.getenv('CUTDESK_WORKSPACES',str(Path.home()/'Library/Application Support/剪辑画布作品')));p.mkdir(parents=True,exist_ok=True);return p

def listing():
    result=[]
    for p in workspace_root().glob('*/work.json'):
        d=json.loads(p.read_text());result.append(dict(id=d['id'],name=d['name']))
    return result

def open_work(source,ident=None,name=None):
    root=workspace_root()
    with (root/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if ident is None:
            ident=uuid.uuid4().hex;folder=root/ident;folder.mkdir();meta=dict(id=ident,name=(str(name or '未命名作品').strip() or '未命名作品')[:100]);(folder/'work.json').write_text(json.dumps(meta,ensure_ascii=False))
        else:
            if len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):raise ValueError('作品编号无效')
            folder=root/ident
            if not (folder/'work.json').is_file():raise ValueError('作品不存在')
            meta=json.loads((folder/'work.json').read_text())
        expected=hashlib.sha256(str(folder.resolve()).encode()).hexdigest()[:16]
        port=meta.get('port')
        if port:
            try:
                html=urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=1).read().decode()
                if f'content="{expected}"' in html:return dict(url=f'http://127.0.0.1:{port}/',**meta)
            except OSError:pass
        for port in range(19850,19950):
            with socket.socket() as sock:
                try:sock.bind(('127.0.0.1',port));break
                except OSError:continue
        else:raise ValueError('没有可用端口')
        env={**os.environ,'CUTDESK_DATA_DIR':str(folder.resolve()),'CUTDESK_PORT':str(port),'CUTDESK_WORKSPACES':str(root)}
        common=Path.home()/'Library/Application Support/剪辑工作台'
        for key,sub in [('CUTDESK_MUSIC_PYTHON','music-venv/bin/python'),('CUTDESK_VOICE_PYTHON','voice-venv/bin/python')]:
            if (common/sub).is_file():env.setdefault(key,str(common/sub))
        import sys
        with (folder/'server.log').open('a') as log:
            child=subprocess.Popen([sys.executable,str(source/'server.py')],env=env,cwd=source,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
        for _ in range(60):
            if child.poll() is not None:raise ValueError('作品服务启动失败，请查看 server.log')
            try:
                html=urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=.3).read().decode()
                if f'content="{expected}"' in html:
                    meta['port']=port;(folder/'work.json').write_text(json.dumps(meta,ensure_ascii=False));return dict(url=f'http://127.0.0.1:{port}/',**meta)
            except OSError:pass
            time.sleep(.1)
        raise ValueError('作品启动超时，请重试')
