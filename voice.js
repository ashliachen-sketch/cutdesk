const sessions=new Map();
function connectedVoice(n){
    return peers(n).filter(v=>v.kind==='voice'&&!v.disabled&&v.file&&v.cues?.length).map(v=>({
        file:v.file,role:'voice',offset:Math.max(0,Number(v.offset)||0),duration:v.duration,cues:v.cues
    }))
}
async function acceptVoice(n,file){
    if(!file)return;
    await work(n,async()=>{
        const r=await authorizedFetch('/voice-upload',{method:'POST',headers:{'X-Key':key,'X-Name':encodeURIComponent(file.name)},body:file});
        const data=await r.json();if(!r.ok)throw Error(data);
        n.file=data.file;n.name=data.name;n.cues=[];n.duration=0;save();
        n.status='正在本机识别口播…';paint(n);
        Object.assign(n,await api('voiceTranscript',{file:n.file}));
        for(const c of peers(n).filter(v=>v.kind==='cut'))paint(c)
    })
}
async function recordVoice(n){
    const active=sessions.get(n.id);
    if(active){if(active.state==='recording')active.stop();return}
    let stream;
    try{
        stream=await navigator.mediaDevices.getUserMedia({audio:true});
        const mime=['audio/webm;codecs=opus','audio/mp4'].find(v=>MediaRecorder.isTypeSupported(v));
        const rec=new MediaRecorder(stream,mime?{mimeType:mime}:{});
        const parts=[];sessions.set(n.id,rec);
        rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};
        rec.onstop=async()=>{
            stream.getTracks().forEach(t=>t.stop());sessions.delete(n.id);
            const ext=rec.mimeType.includes('mp4')?'m4a':'webm';
            const f=new File(parts,'口播-'+Date.now()+'.'+ext,{type:rec.mimeType});
            await acceptVoice(n,f)
        };
        rec.start(1000);n.status='录音中 · 点击停止后生成字幕';paint(n)
    }catch(e){stream?.getTracks().forEach(t=>t.stop());n.status='无法录音，请检查麦克风权限。'+e.message;paint(n)}
}
function voice(n,b){
    if(n.disabled){b.append(el('small','','归档口播'),btn('恢复工作框',()=>{n.disabled=false;save();paint(n)}));return}
    const recording=sessions.has(n.id);
    drops(b,async(_,files)=>{await Promise.all(files.map(async(f,i)=>{const target=i?newNode('voice',n.x+400*i,n.y):n;await acceptVoice(target,f)}))});
    const rec=btn(recording?'● 停止并识别':'● 开始录音',()=>recordVoice(n),'accent');
    if(!recording)b.append(zone('＋ 上传口播音频','audio/*,.m4a,.mp3,.wav,.webm,.aiff',(_,files)=>acceptVoice(n,files[0])));
    b.append(rec);
    if(!n.file)return;
    if(!n.processing)b.append(btn('降噪并缩短停顿 · 1.04倍',()=>work(n,async()=>{const result=await api('voicePrepare',{file:n.file,cues:n.cues,speed:1.04});n.originalFile=n.file;Object.assign(n,result);n.processing=true})));
    b.append(el('label','',n.name),enginePlayer(n.file),el('label','','口播进入时间（秒）'),field(n,'offset','0'));
    if(!n.cues?.length){b.append(btn('重新识别',()=>work(n,async()=>{Object.assign(n,await api('voiceTranscript',{file:n.file}));peers(n).filter(v=>v.kind==='cut').forEach(paint)})));return}
    b.append(el('small','','勾选保留的语句，取消重复或停顿句。剪辑时音频与字幕一起截取，保留句紧接排列。'));
    const list=el('div','items');n.cues.forEach(c=>{
        const line=el('label','',c.start.toFixed(2)+' – '+c.end.toFixed(2)+' 秒');
        const keep=el('input');keep.type='checkbox';keep.checked=c.keep!==false;keep.style.width='auto';keep.onchange=()=>{c.keep=keep.checked;save()};line.append(keep);
        const input=el('input');input.value=c.text;input.oninput=()=>{c.text=input.value;save()};line.append(input);list.append(line)
    });b.append(list)
}
function appendVoiceMatch(n,b){
    if(!connectedVoice(n).length)return;
    b.append(btn('按口播匹配画面',()=>work(n,async()=>{
        const p=await api('voiceMatch',{files:n.clips.map(c=>asset(c.a).file),tracks:connectedVoice(n)});
        if(!n.planning)n.planning={plans:[],question:'可选择口播版并确认调色。'};
        n.planning.plans.push(p);n.selected=n.planning.plans.length-1
    }),'accent'))
}

async function editedVoiceTracks(n){
    const tracks=[];
    for(const v of peers(n).filter(v=>v.kind==='voice'&&!v.disabled&&v.file&&v.cues?.length)){
        let offset=Math.max(0,Number(v.offset)||0);
        for(const cue of v.cues.filter(c=>c.keep!==false&&c.text.trim())){
            const duration=cue.end-cue.start;if(duration<=0)continue;
            // Trim the original source during the final mix; no intermediate MP3 per sentence.
            tracks.push({file:v.file,start:cue.start,seconds:duration,role:'voice',offset,duration,cues:[{start:0,end:duration,text:cue.text}]});offset+=duration
        }
    }
    return tracks
}
