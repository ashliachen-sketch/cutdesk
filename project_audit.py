"""Check executable edit decisions and delivered media before completion."""
import json, math, subprocess as sp
from pathlib import Path

PHOTO={'.jpg','.jpeg','.png','.webp'}
def probe(path):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)],timeout=30))

def audit_project(root,project):
    checks=[];cache={};total=0;files=[];labels=[]
    def check(name,ok,detail=''):
        checks.append(dict(name=name,passed=bool(ok),detail=detail))
    for group in project['groups']:
        duration=sum(float(s['seconds']) for s in group['shots']);total+=duration
        for shot in group['shots']:
            path=(root/shot['file']).resolve();files.append(shot['file'])
            if path not in cache:cache[path]=probe(path)
            meta=cache[path];video=any(v['codec_type']=='video' for v in meta['streams']);check('画面存在可解码视频流',video,shot['file'])
            seconds=float(shot['seconds']);start=float(shot.get('start',0));speed=float(shot.get('speed',1))
            check('镜头时间有效',math.isfinite(seconds) and seconds>0 and math.isfinite(start) and start>=0 and .25<=speed<=4,shot['file'])
            if path.suffix.lower() not in PHOTO:check('源出点未超素材',start+seconds*speed<=float(meta['format']['duration'])+.07,shot['file'])
            if shot.get('label'):labels.append(shot['label'])
        for track in group.get('tracks',[]):
            path=(root/track['file']).resolve()
            if path not in cache:cache[path]=probe(path)
            available=float(cache[path]['format']['duration']);start=float(track.get('start',0));length=float(track.get('seconds',available-start));offset=float(track.get('offset',0))
            check('音轨范围有效',start>=0 and length>0 and start+length<=available+.07 and offset>=0,track['file'])
            if track.get('role')=='voice':
                check('画面覆盖口播',offset+float(track['duration'])<=duration+.07,group['title'])
                check('字幕时间位于口播内',all(0<=float(c['start'])<float(c['end'])<=float(track['duration'])+.07 for c in track.get('cues',[])),group['title'])
    if project.get('music'):
        music=(root/project['music']).resolve()
        safe=music.parent==root.resolve() and music.is_file()
        check('配乐路径有效',safe)
        if safe:
            meta=probe(music)
            check('配乐包含音轨',any(s['codec_type']=='audio' for s in meta['streams']))
            check('配乐不会未经允许重复',project.get('loopMusic') is True or float(meta['format']['duration'])+.07>=total,'音乐不足时请补充音源，或明确设置 loopMusic')
    alignment=project.get('beatAlignment',{})
    beat_grid=alignment.get('beats',[])
    if beat_grid:
        clock=0.0;errors=[]
        for group in project['groups']:
            for shot in group['shots']:
                if clock>0:errors.append(min(abs(clock-float(b)) for b in beat_grid))
                clock+=float(shot['seconds'])
        check('全片镜头切点匹配实际音乐节拍',max(errors,default=0)<=float(alignment.get('tolerance',1/30))+1e-6,f'最大误差 {max(errors,default=0):.4f} 秒')
    constraints=project.get('constraints',{})
    check('总时长符合要求',total<=float(constraints.get('maxDuration',7200))+.07,f'{total:.3f} 秒')
    if constraints.get('lockedMusicFile'):
        check('已保留用户锁定配乐',project.get('music')==constraints['lockedMusicFile'],str(project.get('music')))
        if constraints.get('lockedMusicLift') is not None:check('配乐抬升位置保持原方案',abs(float(project.get('musicLift',0))-float(constraints['lockedMusicLift']))<.001)
    required_voice=constraints.get('requiredVoiceFiles',[])
    if required_voice:
        voice_files={t['file'] for g in project['groups'] for t in g.get('tracks',[]) if t.get('role')=='voice'}
        check('气口精修音轨未回退',set(required_voice).issubset(voice_files))
    unique_sources=set(constraints.get('uniqueSceneSources',[]))
    if unique_sources:
        repeated=[f for f in unique_sources if files.count(f)>1]
        check('场景源素材不重复使用',not repeated,'；'.join(repeated))
    forbidden=set(constraints.get('forbiddenSceneSources',[]))
    if forbidden:check('已删除的场景未重新进入成片',not forbidden.intersection(files),'；'.join(sorted(forbidden.intersection(files))))
    required_selfies=constraints.get('requiredSelfies',[])
    if required_selfies:check('指定自拍各保留一次',all(files.count(f)==1 for f in required_selfies),'；'.join(required_selfies))
    badge_position=constraints.get('badgePosition')
    if badge_position:
        labelled=[s for g in project['groups'] for s in g['shots'] if s.get('label')]
        check('标识位置统一且避开媒体',all(s.get('labelPosition')==badge_position and s.get('layout') in ('appWithCaption','galleryWithHeader') for s in labelled),badge_position)
    required=constraints.get('requiredScans',[])
    if required:check('所需3D素材均已使用',all(f in files for f in required),str(len(required)))
    if constraints.get('forbidTalkingHeadOpening'):check('开场使用3D空间',project['groups'][0]['shots'][0]['file'] in required)
    expected=constraints.get('appOrder',[])
    if expected:check('App流程顺序且无重复', [v for v in labels if v in expected]==expected,str(labels))
    required_gallery=project.get('requiredGalleryFiles',[])
    if required_gallery:check('全部胶片成片进入片尾',set(required_gallery).issubset({s['file'] for s in project['groups'][-1]['shots']}),str(len(required_gallery)))
    position=constraints.get('subtitlePosition')
    if position:check('字幕位置一致',all(s.get('position')==position for g in project['groups'] for s in g['shots'] if s.get('position') is not None),position)
    if constraints.get('requiredGrade'):
        check('指定调色已应用',any(s.get('grade',g.get('grade'))==constraints['requiredGrade'] for g in project['groups'] for s in g['shots']))
    return dict(passed=all(c['passed'] for c in checks),duration=total,checks=checks)

def audit_output(path,expected,max_duration):
    meta=probe(path);actual=float(meta['format']['duration'])
    result=sp.run(['ffmpeg','-v','error','-i',str(path),'-f','null','-'],capture_output=True,text=True,timeout=1800)
    checks=[dict(name='整段音视频解码',passed=result.returncode==0,detail=result.stderr[-500:]),dict(name='音视频轨道齐全',passed=all(any(s['codec_type']==kind for s in meta['streams']) for kind in ['video','audio'])),dict(name='成片时长符合工程',passed=abs(actual-expected)<.3,detail=str(actual)),dict(name='成片未超过时限',passed=actual<=max_duration+.1)]
    return dict(passed=all(c['passed'] for c in checks),duration=actual,checks=checks)
