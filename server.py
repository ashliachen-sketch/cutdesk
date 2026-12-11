from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import html
import json,subprocess as sp,tempfile,uuid,os,re,secrets,shutil
from render import render
import narration
from canvas import operate,store_upload
from music_engine import MusicEngine, JOBS
import hashlib,hmac,mimetypes
from urllib.parse import urlsplit,parse_qs
BASE=Path(__file__).resolve().parent
DATA=Path(os.getenv('CUTDESK_DATA_DIR',str(Path.home()/'Library/Application Support/剪辑工作台'))).expanduser().resolve()
DATA.mkdir(parents=True,exist_ok=True)
KEY=secrets.token_hex(32)
PORT=int(os.getenv('CUTDESK_PORT','18743'))
folders={}
cut_progress={}
import threading
project_start_lock=threading.Lock()
V={'.mov','.mp4','.m4v','.mkv','.jpg','.jpeg','.png','.webp'}
A={'.mp3','.wav','.m4a','.aac','.flac'}
def ai(prompt,images=()):
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'answer'
        cmd=['codex','exec','--ephemeral','--skip-git-repo-check','-c','project_doc_max_bytes=0','-s','read-only','-C',tmp,'-o',str(out)]
        for im in images: cmd+=['-i',str(im)]
        from urllib.request import getproxies
        env=os.environ.copy()
        for scheme,addr in getproxies().items():
            if scheme in ('http','https'): env.setdefault(scheme.upper()+'_PROXY',addr)
        r=sp.run(cmd+['-'],env=env,input=prompt,text=True,capture_output=True,timeout=480)
        if r.returncode: raise ValueError('AI 调用失败。'+r.stderr[-450:])
        return out.read_text()
def action(d):
    op=d['op']
    if op=='diagnostics':
        from diagnostics import inspect
        return inspect(DATA)
    if op=='projectVersions':
        from project_engine import versions
        return versions(DATA)
    if op=='projectRestore':
        from project_engine import restore
        with project_start_lock:return restore(DATA,d['id'])
    if op=='workspaceList':
        from workspaces import listing
        return listing()
    if op in ('workspaceNew','workspaceOpen'):
        from workspaces import open_work
        return open_work(BASE,d.get('id') if op=='workspaceOpen' else None,d.get('name'))
    if op=='workspaceDemo':
        sp.Popen(['open',str(Path.home()/'Applications/剪辑工作台.app')]);return dict(url='http://127.0.0.1:18743/')
    if op=='materialAdvice':
        from material_advice import suggest
        return suggest(DATA,d.get('assets',[]),d.get('idea',''),ai)
    if op in {'reference','classify','chat'}: return operate(d,DATA,ai)
    if op=='cutProgress':return cut_progress.get(d.get('run'),'正在准备…')
    if op=='poster':
        root=DATA/'画布素材';src=MusicEngine(DATA,ai).path(d['file'])
        target=root/('cover-'+src.stem+'.jpg')
        if not target.is_file():
            with tempfile.TemporaryDirectory(dir=root) as td:
                img=Path(td)/'cover.jpg'
                sp.run(['ffmpeg','-loglevel','error','-i',src,'-frames:v','1','-vf','scale=320:-2',img],check=True)
                img.replace(target)
        return action({'op':'engineMedia','file':target.name})
    if op in ('canvasExport','canvasPreview'):
        root=DATA/'画布素材'
        def progress(message):
            if d.get('run'):cut_progress[d['run']]=message
        for item in d['shots']+d['tracks']:
            f=(root/item['file']).resolve()
            if f.parent!=root.resolve() or not f.is_file():raise ValueError('请重新导入素材')
        if op=='canvasPreview':
            signature=hashlib.sha256(json.dumps([d['shots'],d['tracks']],sort_keys=True).encode()).hexdigest()
            output=root/('preview-'+signature+'.mp4')
            if not output.exists():
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    movie=Path(tmp)/'preview.mp4'
                    render(root,d['shots'],'原色',movie,tracks=d['tracks'],progress=progress);movie.replace(output)
            return output.name
        dest=Path(sp.check_output(['osascript','-e','POSIX path of (choose folder with prompt "选择成片存放位置")']).decode().strip())
        output=dest/('画布剪辑-'+uuid.uuid4().hex[:8]+'.mp4')
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            result=Path(tmp)/'output.mp4'
            render(root,d['shots'],'原色',result,tracks=d['tracks'],progress=progress)
            result.rename(output)
        with (DATA/'工作流.md').open('a') as log: log.write('\n## '+d['title']+'\n'+d['comment']+'\n'+json.dumps(d,ensure_ascii=False)+'\n')
        return str(output)
    if op in ('projectAssets','revealModel'):
        catalog=DATA/'画布素材清单.json'
        items=json.loads(catalog.read_text()) if catalog.exists() else []
        if op=='projectAssets':return [{k:v for k,v in item.items() if k!='modelPath'} for item in items]
        item=next((v for v in items if v['id']==d['id'] and v.get('modelPath')),None)
        if not item:raise ValueError('原模型未登记')
        sp.run(['open','-R',item['modelPath']],check=True);return True
    if op=='projectGraph':
        path=DATA/'当前画布备份.json'
        return json.loads(path.read_text()) if path.exists() else None
    if op=='canvasSave':
        from project_engine import write
        graph=d['graph']
        if not isinstance(graph.get('nodes'),list) or not isinstance(graph.get('assets'),list):raise ValueError('画布数据无效')
        with project_start_lock:write(DATA/'当前画布备份.json',graph)
        return True
    if op=='projectState':
        path=DATA/'当前项目状态.json'
        if not path.exists():return None
        state=json.loads(path.read_text())
        if state['state']=='running' and state.get('pid'):
            try:os.kill(state['pid'],0)
            except ProcessLookupError:
                state.update(state='error',message='渲染进程已退出，工程已保留，可重新渲染。')
                from project_engine import write
                write(path,state)
        draft=DATA/'剪辑草稿.json'
        if draft.exists():
            saved=json.loads(draft.read_text())
            if saved['base']==state['id']:state['draft']=saved['project']
        notes=DATA/'剪辑注释.json'
        state['annotations']=json.loads(notes.read_text()) if notes.exists() else []
        from project_editing import mapped_note_time
        for note in state['annotations']:note['mappedTime']=note['time'] if note['version']==state['id'] else mapped_note_time(state['project'],note)
        return state
    if op=='projectStart':
        from project_engine import start
        with project_start_lock:return start(DATA,d['project'])
    if op=='projectDraft':
        from project_editing import save_draft
        return save_draft(DATA,d['base'],d['project'])
    if op=='projectNote':
        from project_editing import add_note
        with project_start_lock:return add_note(DATA,d['base'],float(d['time']),d.get('text',''),d.get('kind','comment'))
    if op=='projectApplyNotes':
        from project_editing import apply_notes,save_draft
        from project_planner import revise,merge_graph
        path=DATA/'剪辑注释.json';notes=json.loads(path.read_text()) if path.exists() else []
        selected=[n for n in notes if n['id'] not in d['project'].get('appliedAnnotationIds',[])]
        if not selected:raise ValueError('没有待处理的注释')
        from project_editing import mapped_note_time
        for index,note in enumerate(selected):
            if note['version']!=d['base'] and note['kind'] not in ('comment','replace'):
                mapped=mapped_note_time(d['project'],note)
                if mapped is None:raise ValueError('旧版批注对应画面已更换，请重新定位该删除操作')
                selected[index]=dict(note,time=mapped)
        result=apply_notes(DATA,merge_graph(d['project'],d.get('graph')),selected,lambda p,c:revise(DATA,p,c,ai))
        from feedback import execution_signature
        if execution_signature(d['project'])==execution_signature(result):raise ValueError('批注没有改变实际镜头、字幕或音轨，未生成新版；请补充具体修改内容')
        save_draft(DATA,d['base'],result);return result
    if op in ('projectRevise','projectReedit'):
        from feedback import revise_feedback
        result=revise_feedback(DATA,d['base'],d['project'],d.get('graph'),d['comment'],ai)
        if op=='projectRevise':return result
        from project_engine import start
        with project_start_lock:
            current=json.loads((DATA/'当前项目状态.json').read_text())
            if current['id']!=d['base']:raise ValueError('成片已有新版本，修改草稿已保留，请刷新后重试')
            return start(DATA,result)
    if op=='projectPlan':
        from project_planner import from_graph
        return from_graph(DATA,d['graph'],ai)
    if op=='beatPlan':
        engine=MusicEngine(DATA,ai);track=d['track'];info=engine.analyze(track['file'])
        start=max(0,float(track.get('start',0)));length=float(track.get('seconds') or (info['duration']-start))
        if length<=0 or start+length>info['duration']+.1:raise ValueError('音乐选段超出音频长度')
        if float(track.get('offset',0))!=0:raise ValueError('按音乐剪辑请把音乐进入时间设为 0 秒')
        sources=[]
        for file in d['files']:
            src=engine.path(file)
            duration=length if src.suffix.lower() in {'.jpg','.jpeg','.png','.webp'} else float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
            if duration>.05:sources.append((file,duration))
        if not sources:raise ValueError('请先导入画面素材')
        beats=[float(t)-start for t in info.get('beats',[]) if start<float(t)<start+length]
        cuts=[0.0];last=0
        for t in beats:
            if t-last>=1.5:cuts.append(t);last=t
        cuts.append(length);shots=[]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            remaining=b-a;j=i
            while remaining>.00001:
                file,duration=sources[j%len(sources)];seconds=min(remaining,duration)
                shots.append(dict(file=file,start=0,seconds=seconds));remaining-=seconds;j+=1
        return dict(title='音乐节拍版',shots=shots,musicSeconds=length,beatCount=len(beats))
    if op=='audioWave':
        import array
        src=MusicEngine(DATA,ai).path(d['file'])
        duration=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
        raw=sp.check_output(['ffmpeg','-v','error','-i',src,'-vn','-ac','1','-ar','200','-f','s16le','-'])
        samples=array.array('h',raw);step=max(1,len(samples)//240)
        peaks=[max((abs(v)/32768 for v in samples[i:i+step]),default=0) for i in range(0,len(samples),step)]
        return dict(duration=duration,peaks=peaks)
    if op=='audioSlice':
        src=MusicEngine(DATA,ai).path(d['file']);start=float(d['start']);end=float(d['end'])
        duration=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
        if not 0<=start<end<=duration+.05:raise ValueError('请检查截取起止时间')
        target=DATA/'画布素材'/('segment-'+uuid.uuid4().hex+'.mp3')
        sp.run(['ffmpeg','-v','error','-ss',str(start),'-i',src,'-t',str(end-start),'-vn','-c:a','libmp3lame','-q:a','2',target],check=True)
        return dict(file=target.name,duration=end-start)
    if op=='voicePrepare':
        from audio_processing import prepare
        return prepare(DATA,d['file'],d.get('cues',[]),float(d.get('speed',1.04)))
    if op=='voiceTranscript':return narration.transcribe(DATA,MusicEngine(DATA,ai).path(d['file']))
    if op=='voiceMatch':return narration.match(DATA,d['files'],d['tracks'],ai)
    if op=='lastMix':
        manifest=MusicEngine(DATA,ai).last_mix_path(d['files'])
        return json.loads(manifest.read_text()) if manifest.exists() else None
    if op=='engineStart':
        (DATA/'画布素材').mkdir(exist_ok=True)
        return MusicEngine(DATA,ai).start(d)
    if op=='engineStatus':
        if d['id'] not in JOBS:raise ValueError('后台任务已结束或服务已重启，请重新提交。')
        return JOBS[d['id']]
    if op=='engineMedia':
        f=MusicEngine(DATA,ai).path(d['file']).name
        sig=hmac.new(KEY.encode(),f.encode(),hashlib.sha256).hexdigest()
        return '/audio/'+f+'?s='+sig
    if op=='canvasFolder':
        p=DATA/'画布素材'; p.mkdir(exist_ok=True);k=secrets.token_hex(12);folders[k]=p;return k
    if op=='folder':
        folder=sp.check_output(['osascript','-e','POSIX path of (choose folder with prompt "选择本次剪辑素材文件夹")']).decode().strip()
        p=Path(folder); k=secrets.token_hex(12); folders[k]=p
        return dict(key=k,folder=folder,files=sorted(str(f.relative_to(p)) for f in p.rglob('*') if f.is_file() and not f.is_symlink() and f.suffix.lower() in V|A|{'.cube'}))
    if op=='history': return (DATA/'工作流.md').read_text()[-12000:] if (DATA/'工作流.md').exists() else ''
    root=folders.get(d.get('key'))
    if op=='quick':
        shots=[]
        for name in d['files']:
            f=(root/name).resolve()
            if not f.is_relative_to(root) or f.suffix.lower() not in V: raise ValueError('素材无效')
            duration=sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip()
            sec=4 if duration in ('','N/A') else float(duration)
            shots.append(dict(file=name,start=0,seconds=min(4,sec)))
        mid=(len(shots)+1)//2
        cross=[s for i in range(mid) for s in (shots[i:i+1]+shots[mid+i:mid+i+1])]
        versions=[('顺序观察','按文件名顺序，每个镜头最多四秒',shots),('前后交叉','把前后两组素材交错排列',cross),('快速倒叙','从最后一张往前，每个镜头最多两秒',[dict(s,seconds=min(2,s['seconds'])) for s in reversed(shots)])]
        return dict(script='规则粗剪',observations='已读取所选素材时长。',question='希望强调哪一段？写下反馈后可让 AI 重新编排。',plans=[dict(title=t,reason=r,shots=v) for t,r,v in versions])
    if op=='plans':
        context=action({'op':'history'})[-4000:]
        with tempfile.TemporaryDirectory() as tmp:
            imgs=[]; files=[]
            for name in d['files']:
                f=(root/name).resolve()
                if not f.is_relative_to(root) or f.suffix.lower() not in V: raise ValueError('素材无效')
                im=Path(tmp)/f'{len(files)}.jpg'
                dur=sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip()
                t=float(dur) if dur not in ('N/A','') else 4
                sp.run(['ffmpeg','-loglevel','error','-ss',str(0 if f.suffix.lower() in {'.png','.jpeg','.jpg','.webp'} else min(.5,t/3)),'-i',f,'-frames:v','1','-vf','scale=320:-2','-y',im],check=True)
                if im.exists(): imgs.append(im)
                files.append([name,t])
            prompt='你是剪辑师。按用户排列的节点顺序思考。图片依次是素材代表帧。写中文，主动询问取舍。严格返回 JSON 对象，字段 script(口播及剪辑脚本), observations(字符串，逐项说明可见内容和不确定处), question(一个追问), plans(三个不同方案，其中一个交叉剪辑，每项有 title,reason,shots 数组，每个镜头含 file,start,seconds，严格取自给定素材及合法时长，照片可用3秒；无素材则空数组)。以下为用户数据：'+json.dumps([d['idea'],d['nodes'],files,d['feedback'],d['musicIdea'],context],ensure_ascii=False)
            result=ai(prompt,imgs)
            return json.loads(result[result.index('{'):result.rindex('}')+1])
    if op=='music': return ai('写一段可直接用于 Suno 的音乐提示词，含节奏和段落变化。用户想法：'+d['musicIdea'])
    if op=='render':
        if root is None: raise ValueError('请重新选择素材文件夹')
        plan=d['plan']; shots=plan['shots']; grade=d['grade']
        lut=grade[4:] if grade.startswith('LUT:') else None
        if not shots or (grade not in ('原色','暖调','黑白') and not (lut and Path(lut).suffix.lower()=='.cube')): raise ValueError('请确认镜头和调色')
        music=d.get('track') or None
        names=[s['file'] for s in shots]+([music] if music else [])+([lut] if lut else [])
        for n in names:
            if not (root/n).resolve().is_relative_to(root) or not (root/n).is_file(): raise ValueError('素材不存在')
        token=uuid.uuid4().hex
        out=root/f'剪辑-{token[:8]}.mp4'
        host=d.get('host','').strip()
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            temp=Path(tmp)/'result.mp4'
            if host:
                if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9@._-]*',host): raise ValueError('SSH 别名格式错误')
                remote='cutdesk-'+token
                def ssh(cmd): sp.run(['ssh','-oBatchMode=yes',host,cmd],check=True)
                ssh('mkdir -m 700 '+remote)
                try:
                    mapping={}
                    for i,n in enumerate(dict.fromkeys(names)):
                        target='asset'+str(i)+(root/n).suffix.lower()
                        sp.run(['scp','-q','-oBatchMode=yes',root/n,host+':'+remote+'/'+target],check=True)
                        mapping[n]=target
                    job=Path(tmp)/'job.json'
                    job.write_text(json.dumps(dict(shots=[dict(s,file=mapping[s['file']]) for s in shots],grade='LUT:'+mapping[lut] if lut else grade,music=mapping.get(music))))
                    sp.run(['scp','-q','-oBatchMode=yes',*[BASE/n for n in ('render.py','video_enhancement.py','color_pipeline.py')],job,host+':'+remote+'/'],check=True)
                    ssh('cd '+remote+' && python3 render.py job.json')
                    sp.run(['scp','-q','-oBatchMode=yes',host+':'+remote+'/result.mp4',temp],check=True)
                finally: ssh('rm -rf '+remote)
            else: render(root,shots,grade,temp,root/music if music else None)
            temp.rename(out)
        with (DATA/'工作流.md').open('a') as log: log.write('\n## '+out.stem+'\n'+d['idea']+'\n\n'+' → '.join(d['nodes'])+'\n\n'+plan['title']+' · '+grade+'\n'+d['feedback']+'\n'+json.dumps(shots,ensure_ascii=False)+'\n')
        return str(out)
    raise ValueError('未知操作')
class Handler(BaseHTTPRequestHandler):
    def reply(self,b,kind,status=200):
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith('/audio/') and self.headers.get('Host')==f'127.0.0.1:{PORT}':
            parts=urlsplit(self.path); name=parts.path[7:]
            sig=hmac.new(KEY.encode(),name.encode(),hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig,parse_qs(parts.query).get('s',[''])[0]):return self.send_error(403)
            try: p=MusicEngine(DATA,ai).path(name)
            except ValueError:return self.send_error(404)
            size=p.stat().st_size;start=0;end=size-1
            spec=self.headers.get('Range')
            if spec:
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',spec)
                if not m:return self.send_error(416)
                start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
                if start>end:return self.send_error(416)
            self.send_response(206 if spec else 200)
            self.send_header('Accept-Ranges','bytes')
            if spec:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.send_header('Content-Type',mimetypes.guess_type(name)[0] or 'audio/mpeg')
            self.send_header('Content-Length',str(end-start+1));self.end_headers()
            with p.open('rb') as src:
                src.seek(start);remaining=end-start+1
                while remaining:
                    data=src.read(min(65536,remaining))
                    if not data:break
                    self.wfile.write(data);remaining-=len(data)
            return
        if self.headers.get('Host')!=f'127.0.0.1:{PORT}' or self.path not in ('/','/classic','/canvas.js','/music_ui.js','/voice.js','/studio_ui.js','/canvas.css'):return self.send_error(404)
        if self.path in ('/canvas.js','/music_ui.js','/voice.js','/studio_ui.js','/canvas.css'): return self.reply((BASE/self.path[1:]).read_bytes(),'text/javascript' if self.path.endswith('js') else 'text/css')
        self.reply((BASE/('classic.html' if self.path=='/classic' else 'index.html')).read_text().replace('__WORK_NAME__',html.escape(json.loads((DATA/'work.json').read_text()).get('name','作品首页') if (DATA/'work.json').exists() else '作品首页')).replace('__KEY__',KEY).replace('__DATA_ID__',hashlib.sha256(str(DATA).encode()).hexdigest()[:16]).replace('__LEGACY_STORAGE__','yes' if DATA==(Path.home()/'Library/Application Support/剪辑工作台').resolve() else 'no').encode(),'text/html; charset=utf-8')
    def do_POST(self):
        if self.headers.get('Host')!=f'127.0.0.1:{PORT}' or self.path not in ('/api','/upload','/music-upload','/voice-upload') or self.headers.get('X-Key')!=KEY:return self.reply(json.dumps('连接已过期，请重新打开工作台').encode(),'application/json',403)
        try:
            if self.path=='/voice-upload':return self.reply(json.dumps(store_upload(self,DATA,A|{'.webm','.ogg','.aiff','.aif','.mp4'},music=True)).encode(),'application/json')
            if self.path=='/music-upload':return self.reply(json.dumps(store_upload(self,DATA,A|{'.mp4','.mov','.m4v','.webm'},music=True)).encode(),'application/json')
            if self.path=='/upload':return self.reply(json.dumps(store_upload(self,DATA,V|A)).encode(),'application/json')
            r=action(json.loads(self.rfile.read(int(self.headers['Content-Length']))));self.reply(json.dumps(r).encode(),'application/json')
        except Exception as e:self.reply(json.dumps(str(e)).encode(),'application/json',400)
if __name__=='__main__': ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
