const activity=new Map();
function updateActivity(n,message){
    if(!message)return;
    activity.delete(n.id);activity.set(n.id,{title:n.title,text:message,time:new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})});
    const panel=document.getElementById('activity');panel.replaceChildren();
    for(const entry of [...activity.values()].reverse().slice(0,12)){
        const card=el('div','activityItem');card.append(el('small','',entry.time),el('strong','',entry.title),el('p','',entry.text));panel.append(card)
    }
}
const posterCache=new Map();
function poster(file){
    if(!posterCache.has(file))posterCache.set(file,api('poster',{file}).catch(e=>{posterCache.delete(file);throw e}));
    return posterCache.get(file)
}
function clipViewer(n,c){
    const media=asset(c.a),box=el('div','clipViewer'),img=el('img');img.alt=media.name;box.append(img);
    poster(media.file).then(url=>img.src=url).catch(e=>{img.alt=e.message});
    const play=btn('▶',async()=>{
        try{
            if(media.type==='image'){const dlg=el('dialog','stillPreview'),large=el('img');large.src=await api('engineMedia',{file:media.file});dlg.append(large,btn('关闭',()=>dlg.close()));dlg.onclose=()=>dlg.remove();document.body.append(dlg);dlg.showModal();return}
            const v=el('video');v.controls=true;v.playsInline=true;v.muted=n.previewMuted!==false;v.src=await api('engineMedia',{file:media.file});
            box.replaceChildren(v);await v.play()
        }catch(e){updateActivity(n,e.message)}
    },'clipPlay');play.title='播放镜头';box.append(play);return box
}
function clipAudioSwitch(n,b){
    const bar=el('div','previewBar');
    bar.append(btn(n.previewMuted===false?'声音：开':'声音：关',e=>{
        n.previewMuted=n.previewMuted===false;save();
        e.currentTarget.textContent=n.previewMuted?'声音：关':'声音：开';
        document.getElementById(n.id).querySelectorAll('video').forEach(v=>v.muted=n.previewMuted)
    }));b.append(bar);
}
async function canvasFileDrop(files,e){
    const [x,y]=coord(e.clientX,e.clientY);
    let dy=0;
    for(const file of files){
        if(file.type.startsWith('audio/')||/\.(mp3|wav|aiff?|m4a|flac|ogg|opus|aac|amr)$/i.test(file.name)){
            const n=newNode('voice',x,y+dy);dy+=75;await acceptVoice(n,file)
        }else{
            const n=g.nodes.find(v=>v.kind==='bin')||newNode('bin',x,y);
            await work(n,()=>receive(n,[file]))
        }
    }
}

const cutRunners=new Map();
async function buildBeatPlan(n){
    if(!n.audioTracks?.length)throw Error('先把音乐选段拖入剪辑条');
    if(n.audioTracks.length!==1)throw Error('请保留一段主音乐用于节拍剪辑');
    const plan=await api('beatPlan',{track:n.audioTracks[0],files:n.clips.map(c=>asset(c.a).file)});
    n.planning={question:'音乐时长 '+plan.musicSeconds.toFixed(2)+' 秒，检测到 '+plan.beatCount+' 个节拍。素材不足时按顺序复用。',plans:[plan]};n.selected=0;save();paint(n)
}
function appendAudioTracks(n,b){
    if(n.audioTracks?.length)b.append(btn('按音乐节拍与时长编排',()=>work(n,()=>buildBeatPlan(n)),'accent'));

    for(const [i,t] of (n.audioTracks||[]).entries()){
        const card=el('div','asset');card.append(el('small','','音乐 '+(i+1)),enginePlayer(t.file));
        for(const [k,label] of [['start','源音频起点（秒）'],['seconds','使用时长（秒）'],['offset','本组进入时间（秒）']])card.append(el('label','',label),field(t,k,'0'));
        card.append(btn('移除本段',()=>{n.audioTracks.splice(i,1);save();paint(n)}));b.append(card)
    }
}
function appendDirector(n,b){
    const mode=el('select');for(const text of ['引导协作','智能推导脚本','全局执行'])mode.add(new Option(text,text));mode.value=n.mode||'引导协作';mode.onchange=()=>{n.mode=mode.value;save()};b.append(mode,el('small','','脚本与总体意见可直接输入下方对话，推导时会读取画布的镜头、音频选段、口播与参考。'))
}
function canvasSignature(){
    return JSON.stringify({nodes:g.nodes.map(n=>({id:n.id,kind:n.kind,clips:n.clips,comment:n.comment,file:n.file,cues:n.cues,assets:n.assets,cards:n.cards,focus:n.focus,selectedMix:n.selectedMix,track:n.track,audioTracks:n.audioTracks,offset:n.offset,grade:n.grade})),edges:g.edges})
}
async function startEditing(){
    if(activeProject?.graphSignature&&activeProject.graphSignature!==canvasSignature()){
        if(!await planCurrentCanvas())return;
    }
    await renderProject()
}
function syncProjectToCanvas(project){
    for(const group of project.groups){
        const n=node(group.nodeId);if(!n)continue;
        n.planning={plans:[{title:group.title,shots:structuredClone(group.shots)}],question:'与右侧完整成片同步的实际工程'};n.selected=0;n.projectTracks=structuredClone(group.tracks||[]);n.grade='使用工程调色';n.previewFile=group.previewFile;n.status='整片已完成';paint(n)
    }
    save()
}

function pinCutPreview(n){
    const target=document.getElementById('pinnedPreviews');
    let card=document.getElementById('pinned-'+n.id);
    if(!card){card=el('section','pinnedCut');card.id='pinned-'+n.id;target.append(card)}
    card.replaceChildren();
    card.append(el('strong','',n.title),btn('返回工作框',()=>{document.getElementById(n.id).scrollIntoView({block:'center',inline:'center'})}),btn('收起',()=>card.remove()));
    if(n.previewFile){const player=el('video');player.controls=true;player.playsInline=true;player.muted=n.previewMuted!==false;card.append(player);api('engineMedia',{file:n.previewFile}).then(url=>player.src=url).catch(e=>card.append(el('p','',e.message)))}
    else card.append(el('p','','尚无预览，点击开始剪辑生成。'));
    card.append(el('label','','本组调整意见'),field(n,'comment','写下需要调整的镜头、节奏或字幕',true),btn('重新生成本组预览',()=>cutRunners.get(n.id)?.(true)))
}
function executionIssues(cuts){
    const issues=[];
    for(const n of cuts){
        if(n.planning&&n.selected==null)issues.push(n.title+'尚未选择剪辑方案');
        if(n.grade==null||n.grade==='确认调色…')issues.push(n.title+'尚未确认调色');
        if(peers(n).some(v=>v.kind==='voice'&&(!v.file||!v.cues?.length)))issues.push(n.title+'的口播尚未识别完成');
    }
    return issues
}

let activeProject=null,projectSignature='',projectPolling=false;
let projectStateMeta=null,projectDirty=false,draftTimer=null,draftSave=Promise.resolve();
function markProjectDirty(){
    projectDirty=true;clearTimeout(draftTimer);
    const hint=document.getElementById('projectDraftStatus');if(hint)hint.textContent='正在保存修改…';
    draftTimer=setTimeout(saveProjectDraft,500)
}
async function saveProjectDraft(){
    if(!activeProject||!projectStateMeta)return;
    const base=projectStateMeta.id,project=structuredClone(activeProject);
    draftSave=api('projectDraft',{base,project});
    try{await draftSave;const hint=document.getElementById('projectDraftStatus');if(hint)hint.textContent='修改已保存，重新渲染后生效'}catch(e){status(e.message)}
}
function projectClock(time){return Math.floor(time/60)+':'+(time%60).toFixed(2).padStart(5,'0')}
function refreshProjectNotes(){
    const list=document.getElementById('projectNotes');if(!list||!projectStateMeta)return;
    const notes=(projectStateMeta.annotations||[]);
    const key=JSON.stringify(notes.map(n=>[n.id,activeProject?.appliedAnnotationIds?.includes(n.id)]));
    if(list.dataset.signature===key)return;list.dataset.signature=key;list.replaceChildren();
    for(const note of notes){
        const item=el('div','projectNote');
        const seek=btn((note.version===projectStateMeta.id?'':'旧版 ')+projectClock(note.mappedTime??note.time),()=>{const player=document.querySelector('#fullProject video');if(player){player.currentTime=note.mappedTime??note.time;player.pause()}});
        seek.disabled=note.version!==projectStateMeta.id&&note.mappedTime==null;
        item.append(seek,el('span','',note.text||({delete:'删除此段画面及声音',subtitle:'字幕移至下方四分之一',grade:'应用参考柔和暖调'}[note.kind]||note.kind)),el('small','',activeProject?.appliedAnnotationIds?.includes(note.id)?'已写入工程':'待修改'));list.append(item)
    }
}
function appendProjectNotes(panel,player){
    const box=el('details','annotationBox'),text=el('textarea'),kind=el('select'),time=el('input');
    box.append(el('summary','','按时间点精确标注（可选）'));
    text.placeholder='如：这段画面换成庙内神像，保留当前口播';time.type='number';time.min=0;time.step=.01;time.value=0;
    for(const [value,label] of [['comment','修改意见'],['replace','换掉画面，保留口播'],['delete','删除本镜头及对应声音'],['subtitle','字幕放在下方四分之一'],['grade','应用参考柔和暖调']])kind.add(new Option(label,value));
    box.append(btn('＋ 标注当前播放位置',()=>{player.pause();time.value=player.currentTime.toFixed(2);text.focus()}),el('label','','成片时间（秒）'),time,kind,text,
        btn('保存注释',async e=>{const button=e.currentTarget;button.disabled=true;try{await api('projectNote',{base:projectStateMeta.id,time:Number(time.value),kind:kind.value,text:text.value});text.value='';await pollProject()}catch(err){status(err.message)}finally{button.disabled=false}}),
        btn('仅将批注写入工程',async e=>{const button=e.currentTarget;button.disabled=true;try{activeProject=await api('projectApplyNotes',{base:projectStateMeta.id,project:activeProject,graph:g});projectDirty=true;showProject(projectStateMeta,true);status('注释已写入工程，点击“重新生成当前工程”')}catch(err){status(err.message)}finally{button.disabled=false}}));
    box.append(btn('按批注重新剪辑',()=>submitProjectFeedback('',true),'accent'));
    box.append(el('small','','删除操作会同时收紧画面和口播时间轴。只换画面请选择“保留口播”。'),el('div','',null));
    const notes=el('div');notes.id='projectNotes';box.append(notes);panel.append(box)
}
function showProject(state,force=false){
    if(!state)return;
    const previous=projectStateMeta;projectStateMeta=state;
    const signature=state.id+'|'+state.state+'|'+state.message;
    if(!force&&signature===projectSignature){refreshProjectNotes();return}
    projectSignature=signature;
    if(state.state==='complete'&&previous?.state==='running')status('新版已完成，右侧播放器已更新；旧版保留在历史版本中');
    if(!previous||previous.id!==state.id){projectDirty=false;activeProject=structuredClone(state.draft||state.project);if(state.state==='complete')syncProjectToCanvas(activeProject);activeProject.graphSignature=canvasSignature()}
    else if(!projectDirty&&state.state==='complete')activeProject=structuredClone(state.draft||state.project);
    const panel=document.getElementById('fullProject');panel.replaceChildren();
    panel.append(el('strong','',state.project.title),el('p','',state.message));
    if(state.state==='running'){document.getElementById('startEditing').disabled=true;return}
    document.getElementById('startEditing').disabled=false;
    if(state.file){
        const player=el('video');player.controls=true;player.playsInline=true;player.preload='metadata';panel.append(player);
        api('engineMedia',{file:state.file}).then(url=>{player.src=url;const a=el('a','','下载完整成片');a.href=url;a.download=(state.project.title||'剪辑成片')+'.mp4';panel.insertBefore(a,player.nextSibling)}).catch(e=>panel.append(el('p','',e.message)));
        appendProjectNotes(panel,player)
    }
    const draftHint=el('small');draftHint.id='projectDraftStatus';draftHint.textContent=state.draft||projectDirty?'修改已保存，重新渲染后生效':'';panel.append(draftHint);
    for(const group of activeProject.groups){
        const detail=el('details');detail.append(el('summary','',group.title));
        for(const shot of group.shots){
            const row=el('div','projectShot');row.append(el('small','',shot.sourceName||g.assets.find(a=>a.file===shot.file)?.name||shot.file));
            if(shot.purpose)row.append(el('p','hint',shot.purpose));
            for(const [key,label] of [['start','源入点'],['seconds','使用时长']]){const input=el('input');input.type='number';input.min=0;input.step=.01;input.value=Number(shot[key]).toFixed(2);input.onchange=()=>{shot[key]=Number(input.value);markProjectDirty()};const l=el('label','',label+'（秒）');l.append(input);row.append(l)}
            const position=el('select');for(const [value,label] of [['lowerQuarter','下方四分之一'],['bottom','底部'],['middle','中间']])position.add(new Option(label,value));position.value=shot.position||'lowerQuarter';position.onchange=()=>{shot.position=position.value;if(activeProject.constraints)activeProject.constraints.subtitlePosition=null;markProjectDirty()};row.append(position);
            detail.append(row)
        }
        for(const track of group.tracks||[]){for(const cue of track.cues||[]){const input=el('input');input.value=cue.text;input.oninput=()=>{cue.text=input.value;markProjectDirty()};detail.append(input)}}
        panel.append(detail)
    }
    const feedback=el('section','projectFeedback');
    const label=el('label','','修改这版成片');label.htmlFor='projectFeedbackText';
    const comment=el('textarea');comment.id='projectFeedbackText';comment.placeholder='例如：0:02 的镜头换成另一张照片，其他画面和配乐保持不变';
    comment.value=readFeedback(state.id);
    comment.oninput=()=>writeFeedback(state.id,comment.value);
    const progress=el('p','feedbackProgress');progress.id='feedbackProgress';progress.setAttribute('role','status');progress.setAttribute('aria-live','polite');
    const primary=btn('按意见重新剪辑',()=>submitProjectFeedback(comment.value,true),'accent');primary.id='reeditProject';
    const draft=btn('仅修改工程，暂不生成',()=>submitProjectFeedback(comment.value,false));draft.id='reviseProjectDraft';
    feedback.append(label,comment,primary,draft,el('small','','会根据意见修改工程并生成新版本；旧版保留在历史版本中。'),progress);panel.insertBefore(feedback,panel.querySelector('.annotationBox'));
    const lastEdit=state.project.editHistory?.at(-1);if(lastEdit){const details=el('details');details.append(el('summary','','最近提交的整片修改意见'),el('p','hint',lastEdit.comment));feedback.append(details)}
    panel.append(
        btn('重新生成当前工程',renderProject),btn('按当前画布重新规划',planCurrentCanvas),btn('历史版本',showVersionHistory));
    const review=state.outputReview||state.review;
    if(review){const detail=el('details');detail.append(el('summary','',review.passed?'自动审查已通过':'审查需要处理'));for(const c of review.checks)detail.append(el('p','hint',(c.passed?'✓ ':'× ')+c.name+(c.detail?' · '+c.detail:'')));panel.append(detail)}
    refreshProjectNotes()
}
async function planCurrentCanvas(){
    const button=document.getElementById('startEditing');button.disabled=true;status('正在读取素材画面、口播和参考，规划整体剪辑…');
    try{activeProject=await api('projectPlan',{graph:g});activeProject.graphSignature=canvasSignature();projectDirty=true;if(projectStateMeta){await saveProjectDraft();showProject(projectStateMeta,true)}status('可执行方案已生成，点击开始剪辑');return true}catch(e){status(e.message);return false}finally{button.disabled=false}
}
let projectExecuting=false;
async function renderProject(){
    if(projectExecuting||feedbackSubmitting)return;
    if(!activeProject){await planCurrentCanvas();if(!activeProject)return}
    projectExecuting=true;document.getElementById('startEditing').disabled=true;
    try{const latest=await api('projectState');const pending=(latest?.annotations||[]).filter(n=>!activeProject.appliedAnnotationIds?.includes(n.id));if(pending.length){status('正在将待处理批注写入剪辑工程…');activeProject=await api('projectApplyNotes',{base:latest.id,project:activeProject,graph:g});projectDirty=true}clearTimeout(draftTimer);if(projectStateMeta)await saveProjectDraft();await draftSave;const state=await api('projectStart',{project:activeProject});projectDirty=false;showProject(state)}catch(e){status(e.message)}finally{projectExecuting=false;if(projectStateMeta?.state!=='running')document.getElementById('startEditing').disabled=false}
}
async function pollProject(){
    if(projectPolling)return;projectPolling=true;
    try{showProject(await api('projectState'));document.getElementById('projectConnection').textContent=''}catch(e){document.getElementById('projectConnection').textContent=e.message}finally{projectPolling=false}
}
setInterval(pollProject,2500);
window.addEventListener('load',pollProject);

async function showVersionHistory(){
    try{
        const versions=await api('projectVersions'),dialog=el('dialog');
        dialog.append(el('h2','','历史版本'));
        for(const version of versions){
            const line=el('p');line.append(el('span','',new Date((version.createdAt||0)*1000).toLocaleString()+' · '+version.state+' '));
            if(version.id===projectStateMeta?.id)line.append(el('b','','当前版本'));
            else if(version.state==='complete')line.append(btn('恢复此版本',async()=>{
                try{const state=await api('projectRestore',{id:version.id});projectDirty=false;showProject(state,true);dialog.close()}catch(e){status(e.message)}
            }));dialog.append(line)
        }
        dialog.append(btn('关闭',()=>dialog.close()));dialog.onclose=()=>dialog.remove();document.body.append(dialog);dialog.showModal()
    }catch(e){status(e.message)}
}

let feedbackSubmitting=false;
function feedbackKey(base){return 'cutdesk-feedback-'+(document.querySelector('meta[name=data-id]')?.content||'default')+'-'+base}
function readFeedback(base){try{return localStorage.getItem(feedbackKey(base))||''}catch{return ''}}
function writeFeedback(base,text){try{localStorage.setItem(feedbackKey(base),text)}catch{status('浏览器无法保存修改意见，请先复制文字备份')}}
async function submitProjectFeedback(text,render=true){
    if(feedbackSubmitting||projectExecuting)return false;
    text=text.trim();const hint=document.getElementById('feedbackProgress');
    const hasNotes=(projectStateMeta?.annotations||[]).some(n=>!activeProject?.appliedAnnotationIds?.includes(n.id));
    if(!text&&!hasNotes){if(hint)hint.textContent='请先填写修改意见，或保存时间点批注';document.getElementById('projectFeedbackText')?.focus();return false}
    if(!activeProject||!projectStateMeta){if(hint)hint.textContent='请先生成或载入一版成片';return false}
    const base=projectStateMeta.id;if(text)writeFeedback(base,text);feedbackSubmitting=true;
    const controls=[...document.querySelectorAll('#fullProject button,#fullProject input,#fullProject textarea,#fullProject select'),document.getElementById('startEditing')];
    const disabled=controls.map(c=>c.disabled);controls.forEach(c=>c.disabled=true);
    const message='正在按意见读取素材并修改剪辑方案…';if(hint)hint.textContent=message;status(message);
    try{
        clearTimeout(draftTimer);await draftSave;
        const latest=await api('projectState');if(latest?.id!==base)throw Error('成片已有新版本，请刷新后再修改；意见已保留');
        const pending=(latest.annotations||[]).some(n=>!activeProject.appliedAnnotationIds?.includes(n.id));
        if(pending)activeProject=await api('projectApplyNotes',{base,project:activeProject,graph:g});
        if(!text&&!pending)throw Error('没有待执行的修改意见或批注');
        const result=text?await api(render?'projectReedit':'projectRevise',{base,project:structuredClone(activeProject),graph:g,comment:text}):(render?await api('projectStart',{project:activeProject}):activeProject);
        if(render){projectDirty=false;showProject(result);status('修改方案已通过检查，正在生成新版；旧版仍可恢复')}
        else{activeProject=result;projectDirty=true;showProject(projectStateMeta,true);status('工程修改已保存，播放器仍为旧成片。点击“重新生成当前工程”后查看新版')}
        return true
    }catch(e){const current=document.getElementById('feedbackProgress');if(current)current.textContent='未生成新版：'+e.message;status('未生成新版：'+e.message);return false}
    finally{feedbackSubmitting=false;controls.forEach((c,i)=>c.disabled=disabled[i]);document.getElementById('startEditing').disabled=projectStateMeta?.state==='running'}
}
