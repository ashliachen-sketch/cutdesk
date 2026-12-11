"""Versioned drafts and timestamped feedback on executable projects."""
import copy,json,math,uuid
from pathlib import Path
from project_engine import write,validate
from project_audit import audit_project

def locate(project,time):
    clock=0
    for gi,group in enumerate(project['groups']):
        for si,shot in enumerate(group['shots']):
            end=clock+float(shot['seconds'])
            if clock<=time<end:return dict(group=gi,shot=si,start=clock,end=end,file=shot['file'],sourceStart=float(shot.get('start',0)),sourceSpeed=float(shot.get('speed',1)))
            clock=end
    raise ValueError('注释时间超出成片范围')

def save_draft(data,base,project):
    validate(data,project)
    current=json.loads((data/'当前项目状态.json').read_text())
    if current['id']!=base:raise ValueError('成片已有新版本，请刷新后继续修改')
    write(data/'剪辑草稿.json',dict(base=base,project=project))
    return True

def add_note(data,base,time,text,kind):
    if not math.isfinite(time) or time<0:raise ValueError('注释时间无效')
    if not text.strip() and kind=='comment':raise ValueError('请填写修改意见')
    state=json.loads((data/'当前项目状态.json').read_text())
    if state['id']!=base:raise ValueError('请在当前成片上添加注释')
    if state['state']!='complete':raise ValueError('请等待当前成片完成后添加注释')
    selected=locate(state['project'],time)
    note=dict(id=uuid.uuid4().hex,version=base,time=time,text=text[:4000],kind=kind,target=selected,status='pending')
    path=data/'剪辑注释.json';notes=json.loads(path.read_text()) if path.exists() else [];notes.append(note);write(path,notes);return note

def trim_tracks(tracks,cut_start,cut_end):
    result=[];delta=cut_end-cut_start
    for track in tracks:
        offset=float(track.get('offset',0));length=float(track.get('seconds',track.get('duration',0)))
        for a,b,shift in [(offset,min(offset+length,cut_start),0),(max(offset,cut_end),offset+length,delta)]:
            if b<=a:continue
            item=copy.deepcopy(track);item.update(start=float(track.get('start',0))+a-offset,seconds=b-a,duration=b-a,offset=a-shift)
            item['cues']=[dict(c,start=max(0,float(c['start'])-(a-offset)),end=min(b-offset,float(c['end']))-(a-offset)) for c in track.get('cues',[]) if float(c['end'])>a-offset and float(c['start'])<b-offset]
            result.append(item)
    return result

def apply_notes(data,project,notes,revise):
    result=copy.deepcopy(project);requests=[]
    # Apply deletions backwards so original timecodes remain meaningful.
    for note in sorted(notes,key=lambda n:n['time'],reverse=True):
        if note['kind'] in ('comment','replace'):
            requests.append(note);continue
        target=locate(result,float(note['time']));group=result['groups'][target['group']];shot=group['shots'][target['shot']]
        if note['kind']=='delete':
            if len(group['shots'])==1:raise ValueError('请通过修改意见重排最后一个镜头，避免生成空剪辑组')
            before=sum(float(s['seconds']) for s in group['shots'][:target['shot']]);duration=float(shot['seconds']);group['shots'].pop(target['shot']);constraints=result.get('constraints',{})
            if shot.get('label') in constraints.get('appOrder',[]):constraints['appOrder'].remove(shot['label'])
            remaining_files={s['file'] for g in result['groups'] for s in g['shots']}
            constraints['requiredScans']=[f for f in constraints.get('requiredScans',[]) if f in remaining_files]
            group['tracks']=trim_tracks(group.get('tracks',[]),before,before+duration)
            if result.get('musicLift',0)>target['start']:result['musicLift']=max(target['start'],float(result['musicLift'])-duration)
        elif note['kind']=='subtitle':
            result.setdefault('constraints',{})['subtitlePosition']='lowerQuarter'
            for g in result['groups']:
                for s in g['shots']:s['position']='lowerQuarter'
        elif note['kind']=='grade':
            for g in result['groups']:
                for s in g['shots']:
                    if s.get('grade')!='原色' or not s.get('label'):s['grade']='参考柔和暖调'
        else:requests.append(note)
    if requests:result=revise(result,'按以下成片时间点的注释修改实际镜头；replace 类型只换画面、保留口播时间：'+json.dumps(requests,ensure_ascii=False))
    validate(data,result);review=audit_project(data/'画布素材',result)
    if not review['passed']:raise ValueError('修改后的工程未通过审查：'+str([c for c in review['checks'] if not c['passed']]))
    result['appliedAnnotationIds']=list(dict.fromkeys(result.get('appliedAnnotationIds',[])+[n['id'] for n in notes]));return result

def mapped_note_time(project,note):
    target=note.get('target',{});source=target.get('sourceStart',0)+max(0,note['time']-target.get('start',note['time']))*float(target.get('sourceSpeed',1));clock=0
    for group in project['groups']:
        for shot in group['shots']:
            start=float(shot.get('start',0));speed=float(shot.get('speed',1));seconds=float(shot['seconds'])
            if shot['file']==target.get('file') and start<=source<start+seconds*speed:return clock+(source-start)/speed
            clock+=seconds
    return None
