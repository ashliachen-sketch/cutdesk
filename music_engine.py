"""Background audio workstation jobs. All edits create new media."""
import concurrent.futures
import json
import hashlib
import math
import os
import re
import shutil
import subprocess as sp
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib import request, parse

POOL=concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(4,int(os.getenv("CUTDESK_MUSIC_WORKERS","2")))))
LOCK=threading.Lock()
JOBS={}
TRANSITIONS=('Crossfade','EQ Blend','Bass Swap','Filter Fade')


def bounded(value, low, high):
    number=float(value)
    if not math.isfinite(number): raise ValueError('时间轴数值无效')
    return max(low,min(number,high))


class MusicEngine:
    def __init__(self,data,ai):
        self.root=data/'画布素材'
        self.root.mkdir(exist_ok=True)
        self.cache=data/'音乐分析'
        self.cache.mkdir(exist_ok=True)
        self.python=os.environ.get('CUTDESK_MUSIC_PYTHON',str(data/'music-venv/bin/python'))
        self.ai=ai

    def path(self,name):
        p=(self.root/name).resolve()
        if p.parent!=self.root.resolve() or not p.is_file(): raise ValueError('素材文件不存在')
        return p

    def analyze(self,file):
        p=self.path(file)
        cache=self.cache/(p.name+'.json')
        if cache.exists():return json.loads(cache.read_text())
        r=sp.run([self.python,str(Path(__file__).with_name('music_analysis.py')),p],capture_output=True,text=True)
        if r.returncode: raise ValueError(r.stderr[-600:])
        result=json.loads(r.stdout)
        cache.write_text(json.dumps(result))
        return result

    def last_mix_path(self, files):
        signature=hashlib.sha256(json.dumps(sorted(set(files))).encode()).hexdigest()
        return self.cache/('mix-'+signature+'.json')

    def start(self,d):
        ident=uuid.uuid4().hex
        def update(**fields):
            with LOCK:JOBS[ident]={**JOBS.get(ident,{}),**fields}
        update(state='queued',stage='等待音频工作进程')
        def run():
            try:
                update(state='running')
                result=self.process(d,lambda msg:update(stage=msg))
                update(state='done',stage='完成',result=result)
            except Exception as e:update(state='error',stage=str(e))
        POOL.submit(run)
        return ident

    def separate(self,f,report):
        manifest=self.cache/(f+'.stems')
        if manifest.exists():
            stems=json.loads(manifest.read_text())
            if all((self.root/x).is_file() for x in stems.values()):return stems
        with tempfile.TemporaryDirectory() as td:
            report('Demucs 正在分离四条音轨')
            cmd=[self.python,'-m','demucs','-n','htdemucs','-d','cpu','--shifts','0','--segment','7','-o',td,str(self.path(f))]
            local_models=Path(self.python).parent.parent.parent/'demucs-models'
            if (local_models/'htdemucs.yaml').is_file():
                cmd[3:3]=['--repo',str(local_models)]
            env={**os.environ,'OMP_NUM_THREADS':'4','VECLIB_MAXIMUM_THREADS':'4'}
            with sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,env=env) as proc:
                tail=''
                for line in proc.stdout:
                    tail=(tail+line)[-1000:]
                    pct=re.search(r'(\d{1,3})%\|',line)
                    if pct:report('Demucs 当前音源分离 '+pct[1]+'%')
                if proc.wait():raise ValueError('Demucs 分轨失败：'+tail)
            stems={}
            for role in ['vocals','drums','bass','other']:
                src=next(Path(td).rglob(role+'.wav'))
                dest=self.root/(uuid.uuid4().hex+'.flac')
                convert(['-i',src,'-c:a','flac'],dest)
                stems[role]=dest.name
            manifest.write_text(json.dumps(stems))
            return stems

    def generate(self,d,files,report):
        base=os.environ.get('CUTDESK_ACE_URL','http://127.0.0.1:8001').rstrip('/')
        headers={'Authorization':'Bearer '+os.environ['CUTDESK_ACE_KEY']} if os.environ.get('CUTDESK_ACE_KEY') else {}
        try:request.urlopen(request.Request(base+'/health',headers=headers),timeout=8).close()
        except OSError:raise ValueError('ACE-Step 服务未连接。启动官方 API 服务，或配置 CUTDESK_ACE_URL，再重新生成。')
        kind=d.get('task','cover') if files else 'text2music'
        if kind not in ('cover','repaint','text2music','bridge'):raise ValueError('生成类型无效')
        with tempfile.TemporaryDirectory() as td:
            source=self.path(files[0]) if files else None
            start=bounded(d.get('regionStart',0),0,6000);end=bounded(d.get('regionEnd',10),start+.1,7200)
            if kind=='bridge':
                if len(files)<2:raise ValueError('过渡段需要两首源音频')
                source=Path(td)/'bridge.wav'
                convert(['-sseof','-8','-i',self.path(files[0]),'-t','8','-i',self.path(files[1]),'-filter_complex','[0:a][1:a]acrossfade=d=2[a]','-map','[a]'],source)
                kind='repaint';start,end=4,10
            args=['curl','--silent','--show-error','--fail','--max-time','180',base+'/release_task']
            for k,v in headers.items():args+=['-H',k+': '+v]
            for k,v in dict(task_type=kind,prompt=d.get('brief',''),batch_size=2,audio_duration=bounded(d.get('duration',30),10,600),repainting_start=start,repainting_end=end).items():args+=['--form-string',f'{k}={v}']
            if source:args+=['-F',('reference_audio' if kind=='text2music' else 'src_audio')+'=@'+str(source)]
            body=json.loads(sp.check_output(args))
            task=body.get('data',{}).get('task_id')
            if not task:raise ValueError(str(body.get('error','ACE 未接受任务')))
            for _ in range(900):
                req=request.Request(base+'/query_result',data=json.dumps({'task_id_list':[task]}).encode(),headers={**headers,'Content-Type':'application/json'})
                item=json.load(request.urlopen(req,timeout=30))['data'][0]
                if item['status']==2:raise ValueError(str(item.get('result','ACE 任务失败'))[:500])
                if item['status']==1:break
                report('ACE-Step 排队 / 推理中 · '+task[:8]);time.sleep(3)
            else:raise TimeoutError('ACE 任务等待超时')
            outputs=[]
            for row in json.loads(item['result']):
                url=parse.urljoin(base+'/',row['file'])
                if parse.urlsplit(url).netloc!=parse.urlsplit(base).netloc:raise ValueError('ACE 返回了其他主机的文件地址')
                raw=Path(td)/'candidate'
                with request.urlopen(request.Request(url,headers=headers),timeout=180) as resp,raw.open('wb') as out:shutil.copyfileobj(resp,out)
                dest=self.root/(uuid.uuid4().hex+'.mp3')
                convert(['-i',raw,'-vn','-c:a','libmp3lame','-q:a','2'],dest)
                outputs.append(dest.name)
            if not outputs:raise ValueError('ACE 没有返回候选')
            return outputs

    def process(self,d,report):
        files=list(dict.fromkeys(d.get('files',[])))
        for f in files:self.path(f)
        mode=d['mode']
        if mode=='render':
            return self.render(d['timeline'],report)
        steps=[mode]
        if mode=='smart':
            report('Codex 正在规划插件与素材顺序')
            answer=self.ai('为音乐混音编排步骤。严格返回 JSON {steps:数组,order:文件名数组,duration:数字,transition:字符串,reason:中文,task:字符串}。steps 可包含 split（Demucs人声伴奏混搭）、generate（ACE风格转换或生成）、dj（节拍衔接），按需要组合。task可为cover/repaint/bridge/text2music。transition可为Crossfade/EQ Blend/Bass Swap/Filter Fade。'+json.dumps([d.get('brief'),d.get('names'),files],ensure_ascii=False))
            plan=json.loads(answer[answer.index('{'):answer.rindex('}')+1])
            steps=plan['steps']
            if not steps or any(s not in ('split','generate','dj') for s in steps):raise ValueError('AI 返回的步骤无效，请重新规划')
            if sorted(plan.get('order',[]))==sorted(files):files=plan['order']
            d={**d,**{k:plan[k] for k in ('duration','transition','task') if k in plan and (k!='duration' or not d.get('explicitDuration'))}}
        else:plan={'steps':steps}
        result=dict(plan=plan,candidates=[],stems={},analysis={})
        for index,step in enumerate(steps):
            if step=='generate':
                outputs=self.generate(d,files,report);result['candidates']+=outputs;files=[outputs[0]]
            elif step not in ('split','dj'):raise ValueError('未知处理模式')
            if not files:raise ValueError('请先添加音源')
            analyses={}
            for i,f in enumerate(files):
                report(f'分析音频 {i+1}/{len(files)}')
                analyses[f]=self.analyze(f)
            result['analysis'].update(analyses)
            if step=='split':
                rows=[]
                target=analyses[files[min(1,len(files)-1)]]
                for i,f in enumerate(files):
                    report(f'分轨 {i+1}/{len(files)}')
                    stems=self.separate(f,report);result['stems'][f]=stems
                    for role,stem in stems.items():
                        gain=1 if len(files)==1 or (i==0 and role=='vocals') or (i==1 and role!='vocals') else 0
                        r=track(stem,analyses[f],target,role,gain,0)
                        if analyses[f]['rhythmic'] and analyses[f]['beats']:
                            r['start']=analyses[f]['beats'][0]
                        rows.append(r)
            elif step=='generate':
                a=analyses[files[0]]
                rows=[track(files[0],a,a,'remix',1,0)]
            else:
                rows=dj_order(files,analyses,d)
            if mode=='smart' and step!='generate':
                report('根据文字要求细化音轨入点、出点和进入时间')
                instructions='用自然语言要求修改音乐时间轴。返回 JSON {edits:[{index:轨道索引，从0开始,start:源起点秒,end:源出点秒,at:时间轴进入秒,gain:音量}]}。仅填写需要修改的字段，没有明确调整则返回空数组。已自动对拍的部分保留。'
                raw=self.ai(instructions+json.dumps([d.get('brief'),d.get('names'),rows],ensure_ascii=False))
                edits=json.loads(raw[raw.index('{'):raw.rindex('}')+1]).get('edits',[])
                for edit in edits:
                    i=int(edit['index'])
                    if not 0<=i<len(rows):continue
                    r=rows[i]
                    for field in ('start','end','at','gain'):
                        if field in edit:r[field]=bounded(edit[field],0,4 if field=='gain' else 86400)
                    if r['end']<=r['start']:raise ValueError('规划的出点早于入点，请重新编排')
            if step=='dj' or (mode=='smart' and index==len(steps)-1 and step=='split'):
                requested=bounded(d.get('duration',60),1,3600)
                rows=fit_mix(rows,requested,lambda file:self.analyze(file)['duration'])
            result['timeline']=rows
            if index<len(steps)-1:
                intermediate=self.render(rows,report)
                files=[intermediate['file']]
                result['candidates']+=files
        if mode in ('dj','smart') and steps[-1]!='generate':
            final=self.render(rows,report)
            if steps[-1] in ('dj','split') and abs(final['analysis'][final['file']]['duration']-requested)>0.5:
                raise ValueError('导出音频与目标时长不符，请检查音源或修改入点。')
            result.update(file=final['file'],transitions=final['transitions'])
            result['analysis'].update(final['analysis'])
        if result.get('file') and d.get('files'):
            manifest=self.last_mix_path(d['files'])
            with tempfile.NamedTemporaryFile(mode='w',dir=self.cache,delete=False) as tmp:
                json.dump({'file':result['file'],'duration':result['analysis'][result['file']]['duration']},tmp)
            Path(tmp.name).replace(manifest)
        return result

    def render(self,rows,report):
        if not rows:raise ValueError('时间轴为空')
        args=[];filters=[];names=[]
        for i,row in enumerate(rows):
            args+=['-i',self.path(row['file'])]
            start=bounded(row['start'],0,86400);end=bounded(row['end'],start+.01,86401)
            speed=bounded(row.get('speed',1),.5,2);pitch=2**(bounded(row.get('pitch',0),-12,12)/12)
            where=bounded(row.get('at',0),0,86400);length=(end-start)/speed
            fade=bounded(row.get('fade',0),0,length);out=bounded(row.get('out',0),0,length)
            chain=[f'atrim=start={start}:end={end}','asetpts=PTS-STARTPTS','aresample=44100','aformat=channel_layouts=stereo',f'asetrate={round(44100*pitch)}','aresample=44100',f'atempo={math.sqrt(speed/pitch)},atempo={math.sqrt(speed/pitch)}',f'volume={bounded(row.get("gain",1),0,4)}']
            style=row.get('transition','Crossfade')
            if fade and style in TRANSITIONS[1:]:
                effect={'EQ Blend':'equalizer=f=900:t=o:w=2:g=-7','Bass Swap':'highpass=f=200','Filter Fade':'lowpass=f=1200'}[style]
                chain.append(effect+f":enable='lt(t,{fade/2})'")
            if i+1<len(rows) and out and rows[i+1].get('transition')=='Bass Swap':
                chain.append(f"highpass=f=200:enable='gte(t,{length-out/2})'")
            if fade:chain.append(f'afade=t=in:d={fade}')
            if out:chain.append(f'afade=t=out:st={length-out}:d={out}')
            chain.append(f'adelay={round(where*1000)}:all=1')
            filters.append(f'[{i}:a]'+','.join(chain)+f'[m{i}]');names.append(f'[m{i}]')
        filters.append(''.join(names)+f'amix=inputs={len(rows)}:duration=longest:normalize=0,alimiter=limit=0.94[a]')
        dest=self.root/(uuid.uuid4().hex+'.mp3')
        report(f'FFmpeg 混合 {len(rows)} 条音轨')
        with tempfile.TemporaryFile(mode='w+t') as errors:
            command=['ffmpeg','-nostdin','-v','error','-progress','pipe:1','-y',*args,'-filter_complex',';'.join(filters),'-map','[a]','-q:a','2',dest]
            with sp.Popen(command,stdout=sp.PIPE,stderr=errors,text=True) as proc:
                for line in proc.stdout:
                    if line.startswith('out_time_us='):
                        raw=line.split('=',1)[1].strip()
                        if raw.isdigit():report(f'已编码 {int(raw)/1e6:.1f} 秒')
                if proc.wait():
                    dest.unlink(missing_ok=True)
                    errors.seek(0)
                    raise ValueError(errors.read()[-800:])
        report('提取成品节拍与转场点')
        info=self.analyze(dest.name)
        return dict(file=dest.name,analysis={dest.name:info},transitions=sorted(set(float(r['at']) for r in rows)))


def convert(args,dest):
    r=sp.run(['ffmpeg','-nostdin','-v','error','-y',*args,dest],capture_output=True,text=True)
    if r.returncode:
        dest.unlink(missing_ok=True)
        raise ValueError(r.stderr[-800:])


def track(f,a,target,role,gain,at):
    pitch=(target['tonic']-a['tonic']+6)%12-6 if role in ('vocals','bass','other') else 0
    return dict(file=f,role=role,start=0,end=a['duration'],at=at,speed=round(bounded(target['bpm']/a['bpm'],.75,1.33),5),pitch=pitch,gain=gain,fade=0,out=0,transition='Crossfade')


def dj_order(files,info,d):
    remaining=list(files);ordered=[remaining.pop(0)]
    while remaining:
        prev=info[ordered[-1]]
        def score(f):
            a=info[f];dist=abs(prev['tonic']-a['tonic'])
            return abs(prev['bpm']-a['bpm'])/10+min(dist,12-dist)/3+abs(prev['rms']-a['rms'])*5
        nxt=min(remaining,key=score);remaining.remove(nxt);ordered.append(nxt)
    base=info[ordered[0]];rows=[];cursor=0
    length=bounded(d.get('duration',60),1,3600)
    bar=240/base['bpm']
    for i,f in enumerate(ordered):
        a=info[f];r=track(f,a,base,'mix',min(2,.13/max(.025,a['rms'])),0)
        start=a['beats'][0] if a['beats'] and a['rhythmic'] else 0
        cross=min(bar,length/len(ordered)/3)
        desired=length/len(ordered)+(cross if i else 0)
        # Prefer a whole-bar cut when the requested length allows several bars.
        span=max(bar,round(desired/bar)*bar) if desired>2*bar else desired
        r['start']=start;r['end']=min(a['duration'],start+span*r['speed'])
        span=(r['end']-start)/r['speed']
        overlap=min(cross,span/2,(cursor-rows[-1]['at'])/2) if rows else 0
        if rows:rows[-1]['out']=overlap
        r.update(at=round(cursor-overlap,4),fade=overlap,transition=d.get('transition','Crossfade'))
        cursor=r['at']+span;rows.append(r)
    return rows

def fit_mix(rows, target, duration):
    """Repeat the arranged phrase when the sources are shorter than the brief."""
    cycle=[]
    for row in rows:
        r=dict(row)
        limit=duration(r['file'])
        r['start']=max(0,float(r['start']))
        r['end']=min(limit,float(r['end']))
        if r['end']-r['start']<.15:
            raise ValueError('选取的音频片段不足 0.15 秒，请调整原曲入点和出点。')
        r['at']=max(0,float(r['at']))
        cycle.append(r)
    if not cycle:raise ValueError('请先添加音频。')
    span=max(r['at']+(r['end']-r['start'])/r['speed'] for r in cycle)
    if span<.25:raise ValueError('音源过短，无法编排混音。')
    result=[]
    shift=0.
    while shift<target-.001:
        for row in cycle:
            r=dict(row);r['at']+=shift
            left=target-r['at']
            if left<.015:continue
            r['end']=min(r['end'],r['start']+left*r['speed'])
            result.append(r)
        shift+=span
        if len(result)>500:raise ValueError('素材过短，请补充音源或缩短目标时长。')
    return result
