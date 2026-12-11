'use strict';

function engineRemember(n) {
    n.undo ||= [];
    n.undo.push(structuredClone({timeline:n.timeline||[], selectedMix:n.selectedMix}));
    if(n.undo.length>20)n.undo.shift();
}
function engineFileName(n,f) {
    const source=g.assets.find(a=>a.file===f);
    if(source)return source.name;
    for(const [original,stems] of Object.entries(n.stems||{})){
        for(const [role,file] of Object.entries(stems)){
            if(file===f)return engineFileName(n,original)+' / '+role;
        }
    }
    return '生成音频';
}
async function engineRun(n,mode){
    if(n.job||n.submitting)return;
    n.submitting=true;
    n.status='提交后台任务…';updateActivity(n,n.status);
    paint(n);
    try{
        const files=n.assets.map(id=>asset(id).file);
        const names=Object.fromEntries(n.assets.map(id=>[asset(id).file,asset(id).name]));
        n.job=await api('engineStart',{mode,files,names,brief:[n.brief,n.mixComment].filter(Boolean).join('；修改意见：'),explicitDuration:true,duration:Number(n.duration)||60,
            transition:n.transition||'Crossfade',task:n.task||'cover',regionStart:Number(n.regionStart)||0,
            regionEnd:Number(n.regionEnd)||10,timeline:n.timeline||[]});
        n.submitting=false;save();await enginePoll(n);
    }catch(e){n.submitting=false;n.status=e.message;delete n.job;save();paint(n)}
}
const enginePolling=new Set();
async function enginePoll(n){
    if(enginePolling.has(n.id))return;
    enginePolling.add(n.id);
    try{
        while(n.job){
            const j=await api('engineStatus',{id:n.job});
            n.status=j.stage;updateActivity(n,j.stage);
            const label=document.getElementById(n.id)?.querySelector('.jobstate');
            if(label)label.textContent=n.status;
            if(j.state==='error')throw Error(j.stage);
            if(j.state==='done'){
                const r=j.result;
                engineRemember(n);
                if(r.timeline)n.timeline=r.timeline;
                n.analysis={...n.analysis,...r.analysis};
                n.stems={...n.stems,...r.stems};
                if(r.plan)n.plan=r.plan.steps.join(' → ');
                for(const f of [...(r.candidates||[]),...(r.file?[r.file]:[])]){
                    n.versions||=[];
                    if(!n.versions.includes(f))n.versions.push(f);
                    n.selectedMix=f;
                }
                if(r.file)n.markers={...(n.markers||{}),[r.file]:r.transitions};
                delete n.job;save();paint(n);break
            }
            await new Promise(resolve=>setTimeout(resolve,1200))
        }
    }catch(e){n.status=e.message;delete n.job;save();paint(n)}
    finally{enginePolling.delete(n.id)}
}
function engineSelect(options,value,change){
    const select=el('select');
    for(const [v,label] of options)select.add(new Option(label,v));
    select.value=value;select.onchange=()=>change(select.value);
    return select;
}
function enginePlayer(file,download=false){
    const box=el('div','audioEditor');
    const audio=el('audio');audio.controls=true;audio.preload='none';box.append(audio);
    api('engineMedia',{file}).then(url=>{
        audio.src=url;
        if(download){const a=el('a','','下载 MP3');a.href=url;a.download='工作台混音.mp3';box.append(a)}
    }).catch(e=>box.append(el('small','',e.message)));
    audioEditor(file,audio,box);
    return box;
}
function snapPlanToMusic(n,m){
    if(!n.clips.length)throw Error('先将画面素材放入剪辑条');
    const original=n.planning?.plans[n.selected??0];
    const shots=original?.shots||n.clips.map(c=>({file:asset(c.a).file,start:0,seconds:Math.min(4,asset(c.a).meta?.seconds||4)}));
    const shift=Number(m.offset)||0;
    const marks=m.rhythm.beats.map(v=>v+shift);
    let t=0;
    const aligned=shots.map(s=>{
        const max=Number(s.seconds);
        const available=marks.filter(v=>v>t+.30&&v<=t+max);
        const end=available.length?available.at(-1):t+max;
        const adjusted={...s,seconds:Math.round((end-t)*1000)/1000};t=end;return adjusted
    });
    if(!n.planning)n.planning={question:'选择原方案或节拍版。',plans:[{title:'原顺序',shots}]};
    n.planning.plans.push({title:'按音乐节拍剪辑',shots:aligned});
    n.selected=n.planning.plans.length-1;save();paint(n)
}
const recoveredMixes=new Map();
function engine(n,b){
    const inputKey=n.assets.join('|');
    if(n.assets.length&&!n.job&&recoveredMixes.get(n.id)!==inputKey){
        recoveredMixes.set(n.id,inputKey);
        api('lastMix',{files:n.assets.map(id=>asset(id).file)}).then(r=>{
            if(!r||n.assets.join('|')!==inputKey||n.versions?.includes(r.file)||n.hiddenMixes?.includes(r.file)||n.job)return;
            (n.versions||=[]).push(r.file);n.selectedMix=r.file;
            n.analysis={...n.analysis,[r.file]:{duration:r.duration}};
            save();paint(n)
        }).catch(e=>updateActivity(n,e.message))
    }
    const hint=el('div','jobstate',n.status||'等待音源');
    const importFiles=(_,files)=>work(n,async()=>{
        for(const file of files){const a=await upload(file,true);n.assets.push(a.id);save()}
        g.nodes.filter(v=>v.kind==='bin').forEach(paint)
    });
    const drop=zone('＋ 批量导入 MP3、WAV 或 MP4 录屏','audio/*,.mp4,.mov,.m4v',async(o,files)=>{
        if(!o)return importFiles(null,files);
        if(o.type==='asset'&&asset(o.id).type==='audio'&&!n.assets.includes(o.id)){
            n.assets.push(o.id);save();paint(n)
        }
    });
    b.append(drop);
    const sources=el('div','engsources');
    n.assets.forEach((id,i)=>{
        const a=asset(id),summary=n.analysis?.[a.file];
        const line=el('div','engsource');
        line.append(el('span','',a.name),btn('×',()=>{n.assets.splice(i,1);save();paint(n)}));
        if(summary)line.append(el('small','',summary.bpm+' BPM · '+summary.key+' · '+summary.duration+'s'));
        sources.append(line,enginePlayer(a.file,true))
    });b.append(sources,field(n,'brief','描述风格、要用的片段、目标时长，或指定先分轨再混音。',true));
    const controls=row(el('label','','目标秒数'),field(n,'duration','60'),engineSelect(
        ['Crossfade','EQ Blend','Bass Swap','Filter Fade'].map(x=>[x,x]),n.transition||'Crossfade',v=>{n.transition=v;save()}));
    b.append(controls);
    const actions=el('div','engactions');
    for(const [mode,label] of [['dj','Auto DJ'],['split','Mashup 分轨'],['generate','AI Remix'],['smart','Smart Mix 编排']]){
        const go=btn(label,()=>engineRun(n,mode),mode==='smart'?'accent':'');go.disabled=!!n.job;actions.append(go)
    }
    b.append(actions,hint);
    const opts=el('details');opts.append(el('summary','','ACE-Step 生成设置'));
    opts.append(engineSelect([['cover','参考风格转换'],['text2music','文本 / 参考引导'],['repaint','局部重生成'],['bridge','生成两首间过渡']],n.task||'cover',v=>{n.task=v;save()}),
        row(field(n,'regionStart','重绘起点（秒）'),field(n,'regionEnd','重绘终点（秒）')));
    b.append(opts);
    if(n.plan)b.append(el('small','',n.plan));
    if(n.timeline?.length){
        const editor=el('div','engtimeline');
        editor.append(el('label','','时间轴 · 原曲入点 / 出点、进入时间均以秒计'));
        const table=el('table'),head=el('tr');
        for(const h of ['轨道','入点','出点','进入','倍速','半音','音量','淡入','淡出'])head.append(el('th','',h));
        table.append(head);
        for(const t of n.timeline){
            const tr=el('tr');tr.append(el('td','',engineFileName(n,t.file)));
            for(const k of ['start','end','at','speed','pitch','gain','fade','out']){
                const cell=el('td'),input=el('input');input.type='number';input.step='any';input.value=t[k]||0;
                input.onchange=()=>{engineRemember(n);t[k]=Number(input.value);save()};
                cell.append(input);tr.append(cell)
            }
            table.append(tr)
        }
        editor.append(table);b.append(editor,btn('渲染当前时间轴',()=>engineRun(n,'render'),'accent'))
    }
    if(n.undo?.length)b.append(btn('撤销编辑',()=>{Object.assign(n,n.undo.pop());save();paint(n)}));
    if(n.versions?.length){
        b.append(el('label','','本版修改意见'),field(n,'mixComment','例如：第一段多留八拍，第二段提前进入，总长一分钟。',true),
            btn('按反馈重新生成',()=>engineRun(n,'smart'),'accent'),
            btn('移除当前版本',()=>{
                const f=n.selectedMix||n.versions[0];
                (n.hiddenMixes||=[]).push(f);n.versions=n.versions.filter(v=>v!==f);n.selectedMix=n.versions.at(-1)||null;
                save();paint(n);status('已从候选中移除，已连接到剪辑的音轨仍可使用。')
            }));

        const active=n.selectedMix||n.versions[0];
        b.append(engineSelect(n.versions.map((f,i)=>[f,'混音 '+(i+1)+' · '+(n.analysis?.[f]?.duration?.toFixed(1)||'—')+' 秒']),active,v=>{engineRemember(n);n.selectedMix=v;save();paint(n)}),enginePlayer(active,true),
            btn('送入剪辑画布',()=>{
                let a=g.assets.find(a=>a.file===active);
                if(!a){a={id:uid(),file:active,name:'混音 '+(n.versions.indexOf(active)+1)+'.mp3',type:'audio',category:'混音成品',tags:[]};g.assets.push(a)}
                const m=newNode('music',n.x+40,n.y+70,a.name);
                m.assets=[a.id];m.track=a.id;
                const info=n.analysis?.[active];
                m.rhythm=info?.beats?{beats:info.beats,phrases:info.phrases,transitions:n.markers?.[active]||[]}:null;
                m.comment=info?.phrases?'音乐 '+info.bpm+' BPM；乐句切点（秒）'+info.phrases.slice(0,50).join('、')+'；转场（秒）'+(n.markers?.[active]||[]).join('、'):'AI 生成音乐';
                for(const p of peers(n).filter(p=>p.kind==='cut'))link(m.id,p.id);
                paint(m);save();status('音轨已加入画布，可连接剪辑条。')
            }))
    }
    if(n.job)setTimeout(()=>enginePoll(n),0)
}

const audioWaveCache=new Map();
function audioEditor(file,audio,box){
    if(!audioWaveCache.has(file))audioWaveCache.set(file,api('audioWave',{file}).catch(e=>{audioWaveCache.delete(file);throw e}));
    audioWaveCache.get(file).then(data=>{
        const panel=el('div'),wave=el('canvas');wave.width=320;wave.height=64;wave.style.cssText='width:100%;height:64px;cursor:crosshair';
        const ctx=wave.getContext('2d');ctx.fillStyle='#c3ff30';data.peaks.forEach((v,i)=>ctx.fillRect(i*320/data.peaks.length,32-v*30,Math.max(1,320/data.peaks.length),Math.max(1,v*60)));
        wave.onclick=e=>{audio.currentTime=(e.clientX-wave.getBoundingClientRect().left)/wave.clientWidth*data.duration};
        const start=el('input'),end=el('input'),seek=el('input');
        for(const input of [start,end]){input.type='number';input.min=0;input.max=data.duration;input.step=.1}
        start.value=0;end.value=data.duration.toFixed(2);seek.type='range';seek.min=0;seek.max=data.duration;seek.step=.01;
        seek.oninput=()=>audio.currentTime=Number(seek.value);audio.addEventListener('timeupdate',()=>{seek.value=audio.currentTime;if(audio.currentTime>=Number(end.value)&&!audio.paused)audio.pause()});
        const left=el('label','','起点（秒）'),right=el('label','','终点（秒）');left.append(start);right.append(end);
        const handle=el('div','asset','⠿ 拖到剪辑条 · 使用当前选段');handle.draggable=true;handle.ondragstart=e=>{e.stopPropagation();e.dataTransfer.setData('application/cutdesk',JSON.stringify({type:'audioRange',file,start:Number(start.value),end:Number(end.value)}))};
        panel.append(handle,wave,seek,left,right,btn('试听所选片段',()=>{audio.currentTime=Number(start.value);audio.play().catch(e=>status(e.message))}),btn('截取为独立音频框',async()=>{
            try{
                const from=Number(start.value),to=Number(end.value);if(!(from>=0&&to>from&&to<=data.duration+.05))throw Error('请检查起止时间');
                const result=await api('audioSlice',{file,start:from,end:to});
                const a={...result,id:uid(),name:'音频片段 '+from.toFixed(1)+'–'+to.toFixed(1)+' 秒',type:'audio',tags:[],category:'音频'};g.assets.push(a);
                const n=newNode('music',100-g.pan[0]/g.scale,140-g.pan[1]/g.scale,a.name);n.assets=[a.id];n.track=a.id;save();paint(n);
            }catch(e){status(e.message)}
        }));box.append(panel)
    }).catch(e=>box.append(el('small','',e.message)))
}
