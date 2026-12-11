"""A feedback edit must change executable decisions, not just its description."""
import copy,json,time,uuid
from project_editing import save_draft
from project_planner import revise,merge_graph

SHOT_KEYS=('file','start','seconds','speed','mute','crop','grade','grain','caption','size','position','label','labelPosition','layout','enhancement','background')
TRACK_KEYS=('file','role','start','seconds','offset','duration','gain','cues','volumeExpression','fadeOut','normalize')
def execution_signature(project):
    groups=[]
    for group in project.get('groups',[]):
        shots=[]
        has_cues=any(t.get('role')=='voice' and t.get('cues') for t in group.get('tracks',[]))
        for shot in group.get('shots',[]):
            value=dict(start=0,speed=1,mute=False,crop={},grain=False,caption='',label='',labelPosition='topRight',layout=None,enhancement=None,background='0x171513')
            value.update({k:shot[k] for k in SHOT_KEYS if k in shot})
            value['grade']=shot.get('grade',group.get('grade','原色'))
            if not value['caption'] and not has_cues:
                value.pop('position',None);value.pop('size',None)
            shots.append(value)
        groups.append(dict(shots=shots,tracks=[{k:t[k] for k in TRACK_KEYS if k in t} for t in group.get('tracks',[])]))
    # Native structural equality treats 1 and 1.0 as the same executable time.
    return dict(groups=groups,music=project.get('music'),musicLift=project.get('musicLift'),loopMusic=bool(project.get('loopMusic')))

def revise_feedback(data,base,project,graph,comment,ai):
    comment=str(comment).strip()
    if not comment:raise ValueError('请先填写修改意见')
    if len(comment)>12000:raise ValueError('修改意见过长，请控制在 12000 字以内')
    state_path=data/'当前项目状态.json'
    if not state_path.is_file():raise ValueError('请先生成一版成片；初次编排请填写剪辑条意见')
    state=json.loads(state_path.read_text())
    if state['id']!=base:raise ValueError('成片已有新版本，请刷新后再修改；意见已保留')
    if state['state']=='running':raise ValueError('请等待本次渲染完成后再修改')
    source=merge_graph(project,graph)
    result=revise(data,source,comment,ai)
    if execution_signature(source)==execution_signature(result):
        raise ValueError('AI 没有改变实际镜头、字幕或音轨，未开始重新剪辑。修改意见已保留，请写明需要改变的画面或时间点。')
    result['editHistory']=copy.deepcopy(project.get('editHistory',[]))+[dict(id=uuid.uuid4().hex,baseVersion=base,comment=comment,createdAt=time.time())]
    save_draft(data,base,result)
    return result
