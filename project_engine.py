"""Durable full-project rendering using editable source ranges."""
import json, os, subprocess as sp, sys, tempfile, uuid, time
from pathlib import Path
from render import render

def write(path,value):
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2));temp.replace(path)

def validate(data,project):
    root=(data/'画布素材').resolve()
    if not project.get('groups'):raise ValueError('项目没有镜头组')
    for group in project['groups']:
        if not group.get('shots'):raise ValueError('镜头组为空')
        for item in group['shots']+group.get('tracks',[]):
            path=(root/item['file']).resolve()
            if path.parent!=root or not path.is_file():raise ValueError('源素材缺失：'+item['file'])
        for shot in group['shots']:
            if float(shot['seconds'])<=0 or float(shot.get('start',0))<0:raise ValueError('镜头时间无效')
    if project.get('music'):
        path=(root/project['music']).resolve()
        if path.parent!=root or not path.is_file():raise ValueError('配乐缺失')

def versions(data):
    paths=list((data/'项目任务').glob('state-*.json'))
    current=data/'当前项目状态.json'
    if current.exists():paths.append(current)
    result=[]
    for path in paths:
        state=json.loads(path.read_text())
        result.append({k:state.get(k) for k in ('id','state','createdAt','duration','file')})
    return sorted({v['id']:v for v in result}.values(),key=lambda v:v.get('createdAt') or 0,reverse=True)

def restore(data,ident):
    if not isinstance(ident,str) or len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):
        raise ValueError('版本编号无效')
    current=data/'当前项目状态.json'
    state=json.loads(current.read_text()) if current.exists() else None
    if state and state['state']=='running':raise ValueError('请等待渲染结束后恢复版本')
    source=data/'项目任务'/('state-'+ident+'.json')
    if not source.is_file():raise ValueError('没有找到该历史版本')
    selected=json.loads(source.read_text())
    validate(data,selected['project'])
    if selected.get('file') and not (data/'画布素材'/selected['file']).is_file():raise ValueError('历史成片文件已缺失')
    if state:write(data/'项目任务'/('state-'+state['id']+'.json'),state)
    # A draft may not follow another base version silently.
    draft=data/'剪辑草稿.json'
    if draft.exists():
        write(data/'项目任务'/('draft-before-restore-'+uuid.uuid4().hex+'.json'),json.loads(draft.read_text()))
        draft.unlink()
    write(current,selected);write(data/'当前剪辑项目.json',selected['project'])
    return selected

def start(data,project):
    validate(data,project)
    jobs=data/'项目任务';jobs.mkdir(exist_ok=True)
    current=data/'当前项目状态.json'
    if current.exists() and json.loads(current.read_text()).get('state')=='running':raise ValueError('整片正在渲染，请等待当前任务完成')
    from project_audit import audit_project
    review=audit_project(data/'画布素材',project)
    if not review['passed']:raise ValueError('执行前审查未通过：'+'；'.join(c['name']+' '+c.get('detail','') for c in review['checks'] if not c['passed']))
    if current.exists():write(jobs/('state-'+json.loads(current.read_text())['id']+'.json'),json.loads(current.read_text()))
    ident=uuid.uuid4().hex;job=jobs/(ident+'.json');write(job,project)
    status=dict(id=ident,state='running',message='准备整片渲染',project=project,createdAt=time.time(),review=review)
    write(current,status)
    log=(jobs/(ident+'.log')).open('w')
    try:
        child=sp.Popen([sys.executable,str(Path(__file__).resolve()),str(data),str(job)],stdout=log,stderr=log,start_new_session=True)
        # Worker writes its own PID: do not overwrite its more recent progress.
    except Exception as exc:
        status.update(state='error',message='无法启动渲染进程：'+str(exc));write(current,status);raise
    finally:log.close()
    return status

def worker(data,job):
    project=json.loads(job.read_text());validate(data,project);root=data/'画布素材';state=data/'当前项目状态.json';status=json.loads(state.read_text())
    status['pid']=os.getpid();write(state,status)
    awake=None
    if sys.platform=='darwin' and project.get('keepAwake',True):awake=sp.Popen(['/usr/bin/caffeinate','-dimsu','-w',str(os.getpid())],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    def progress(message):status['message']=message;write(state,status)
    try:
        groups=[]
        for i,group in enumerate(project['groups']):
            progress(f'正在剪辑第 {i+1}/{len(project["groups"])} 段 · '+group['title'])
            name=f'project-{job.stem}-{i}.mp4';path=root/name
            render(root,group['shots'],group.get('grade','原色'),path,tracks=group.get('tracks',[]),progress=lambda m:progress(f'第 {i+1} 段 · '+m))
            group['previewFile']=name;groups.append(path)
        progress('正在合成整片、压低配乐并处理结尾淡出')
        output=root/f'project-{job.stem}.mp4';duration=sum(float(s['seconds']) for g in project['groups'] for s in g['shots'])
        with tempfile.TemporaryDirectory(dir=data) as td:
            listing=Path(td)/'list';listing.write_text('\n'.join("file '"+str(path)+"'\nduration "+str(sum(float(s["seconds"]) for s in group["shots"])) for path,group in zip(groups,project["groups"])))
            cmd=['ffmpeg','-v','error','-copyts','-f','concat','-safe','0','-i',str(listing)]
            if project.get('music'):
                lift=float(project.get('musicLift',duration));cmd+=[*(['-stream_loop','-1'] if project.get('loopMusic') is True else []),'-i',str(root/project['music']),'-filter_complex',f"[1:a]volume='if(lt(t,{lift}),0.055,0.24)':eval=frame,afade=t=out:st={max(0,duration-2)}:d=2[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",'-map','0:v','-map','[a]','-c:v','copy','-c:a','aac']
            else:cmd+=['-c','copy']
            sp.run(cmd+['-t',str(duration),'-color_primaries','bt709','-color_trc','iec61966-2-1','-colorspace','bt709','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1:video_full_range_flag=0','-movflags','+faststart',str(output)],check=True)
        actual=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',output]))
        if abs(actual-duration)>1:raise ValueError(f'成片时长校验失败：{actual} / {duration}')
        progress('正在自动审查整段解码、音轨与成片时长')
        from project_audit import audit_output
        review=audit_output(output,duration,float(project.get('constraints',{}).get('maxDuration',7200)))
        if not review['passed']:raise ValueError('成片审查未通过：'+str(review['checks']))
        status['outputReview']=review
        status.update(state='complete',message='整片已完成，可在右侧预览和调整',file=output.name,duration=actual,project=project);write(state,status)
        write(data/'当前剪辑项目.json',project)
    except Exception as e:status.update(state='error',message=str(e));write(state,status);raise
    finally:
        if awake is not None:awake.terminate()

if __name__=='__main__':worker(Path(sys.argv[1]),Path(sys.argv[2]))
