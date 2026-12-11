'use strict';
const $=s=>document.querySelector(s), uid=()=>crypto.randomUUID();
let key=$('meta[name=key]').content;
const kinds={voice:['口播与字幕','VO','#d4ebce'],engine:['音乐混音引擎','MIX','#c3ff30'],ref:['参考板','REF','#bc76ff'],chat:['Codex 对话','AI','#c3ff30'],bin:['素材归类','BIN','#a9afb6'],cut:['剪辑条','CUT','#c3ff30'],music:['Suno 音乐框','SND','#acb0bc']};
const fresh=(kind,x,y,title)=>({id:uid(),kind,x,y,title:title||kinds[kind][0],clips:[],assets:[],cards:[],messages:[],comment:'',focus:'',status:''});
const storageKey='cut-canvas-v2-'+($('meta[name=data-id]')?.content||'default');
function readLocalCanvas(){try{return JSON.parse(localStorage.getItem(storageKey)||($('meta[name=legacy-storage]')?.content==='yes'?localStorage.getItem('cut-canvas-v1'):null)||'null')}catch{return null}}
const hadLocalCanvas=!!readLocalCanvas();
let g=readLocalCanvas()||{nodes:[fresh('ref',25,24),fresh('chat',365,24),fresh('bin',794,24),fresh('cut',365,365),fresh('music',25,375)],edges:[],assets:[],pan:[0,0],scale:0};
let armed,menuPos,drag,topZ=1,canvasReady=false,canvasSaveTimer;
function save(){try{localStorage.setItem(storageKey,JSON.stringify(g))}catch(e){status('浏览器存储空间不足，正在尝试保存到本机备份')};if(canvasReady){clearTimeout(canvasSaveTimer);canvasSaveTimer=setTimeout(()=>api('canvasSave',{graph:g}).catch(e=>status(e.message)),700)}}
function status(s){$('#status').textContent=s}
function node(id){return g.nodes.find(n=>n.id===id)}
function asset(id){return g.assets.find(a=>a.id===id)}
function el(tag,cls,text){let e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function btn(t,fn,cls){let e=el('button',cls,t);e.onclick=fn;return e}
function field(n,k,ph,multi=false){let e=el(multi?'textarea':'input');e.placeholder=ph;e.value=n[k]||'';e.oninput=()=>{n[k]=e.value;save()};return e}
function row(...els){let e=el('div','row');e.append(...els);return e}
async function authorizedFetch(url,options){
    let response;try{response=await fetch(url,options)}catch(e){throw Error('工作台后台未连接，请从桌面重新打开剪辑工作台后重试')}
    if(response.status===403){
        const page=await fetch('/',{cache:'no-store'});
        if(!page.ok)throw Error('工作台连接已断开，请重新打开工作台');
        const doc=new DOMParser().parseFromString(await page.text(),'text/html');
        const next=doc.querySelector('meta[name=key]')?.content;
        if(!next)throw Error('无法恢复连接，请重新打开工作台');
        key=next;options.headers={...options.headers,'X-Key':key};response=await fetch(url,options)
    }
    if(!response.headers.get('content-type')?.includes('application/json'))throw Error('后台连接异常（'+response.status+'），请重新打开工作台');
    return response
}
async function api(op,d={}){let r=await authorizedFetch('/api',{method:'POST',headers:{'X-Key':key,'Content-Type':'application/json'},body:JSON.stringify({...d,op})});let v=await r.json();if(!r.ok)throw Error(v);return v}
async function work(n,fn){if(n.busy)return;n.busy=true;n.status='处理中…';paint(n);try{await fn();n.status='完成'}catch(e){n.status=e.message}finally{n.busy=false;save();paint(n);lines()}}
function link(a,b){if(a===b||!node(a)||!node(b))return;if(!g.edges.some(e=>e.includes(a)&&e.includes(b)))g.edges.push([a,b]);for(const id of [a,b])if(node(id).kind==='cut')paint(node(id));save();lines()}
function peers(n){return g.edges.filter(e=>e.includes(n.id)).map(e=>node(e[0]===n.id?e[1]:e[0])).filter(Boolean)}
function lines(){let svg=$('#lines');svg.replaceChildren();for(let [a,b] of g.edges){let u=node(a),v=node(b);if(!u||!v)continue;let x=u.x+document.getElementById(a).offsetWidth,y=u.y+24,X=v.x,Y=v.y+24;let p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',`M${x} ${y} C${x+90} ${y},${X-90} ${Y},${X} ${Y}`);p.setAttribute('fill','none');p.setAttribute('stroke',kinds[u.kind][2]);p.setAttribute('stroke-width','3');p.style.cursor='pointer';p.ondblclick=()=>{g.edges=g.edges.filter(e=>!(e[0]===a&&e[1]===b));save();lines()};svg.append(p)}}
function coord(x,y){return [(x-g.pan[0])/g.scale,(y-$('#view').getBoundingClientRect().top-g.pan[1])/g.scale]}
function transform(){let [x,y]=g.pan;$('#world').style.transform=`translate(${x}px,${y}px) scale(${g.scale})`;$('#zoom').textContent=Math.round(g.scale*100)+'%'}
function fit(){let minX=Math.min(...g.nodes.map(n=>n.x)),minY=Math.min(...g.nodes.map(n=>n.y));let w=Math.max(...g.nodes.map(n=>n.x+document.getElementById(n.id).offsetWidth))-minX,h=Math.max(...g.nodes.map(n=>n.y+document.getElementById(n.id).offsetHeight))-minY;g.scale=Math.min(1.15,($('#view').clientWidth-38)/w,($('#view').clientHeight-30)/h);g.pan=[19-minX*g.scale,15-minY*g.scale];transform();save()}
function zoom(f){g.scale=Math.min(2,Math.max(.25,g.scale*f));transform();save()}
function dragData(e,obj){e.draggable=true;e.ondragstart=ev=>{ev.stopPropagation();ev.dataTransfer.setData('application/cutdesk',JSON.stringify(obj))}}
function drops(e,fn){e.ondragover=ev=>{ev.preventDefault();ev.stopPropagation();e.classList.add('drop')};e.ondragleave=()=>e.classList.remove('drop');e.ondrop=ev=>{ev.preventDefault();ev.stopPropagation();e.classList.remove('drop');const raw=ev.dataTransfer.getData('application/cutdesk');Promise.resolve(fn(raw?JSON.parse(raw):null,[...ev.dataTransfer.files],ev.dataTransfer.getData('text/plain'),ev)).catch(err=>status(err.message))}}
function zone(text,accept,cb){let z=el('div','zone',text);let input=el('input');input.type='file';input.multiple=true;input.accept=accept;input.hidden=true;z.append(input);z.onclick=e=>{if(e.target!==input)input.click()};input.onchange=()=>cb(null,[...input.files],'');drops(z,cb);return z}
function newNode(kind,x,y,title){let n=fresh(kind,x,y,title);g.nodes.push(n);paint(n);save();return n}
async function upload(file,music=false){let r=await authorizedFetch(music?'/music-upload':'/upload',{method:'POST',headers:{'X-Key':key,'X-Name':encodeURIComponent(file.name)},body:file});let obj=await r.json();if(!r.ok)throw Error(obj);let a={...obj,id:uid(),type:music?'audio':file.type.split('/')[0]||'文件',tags:[],category:music?'音频':'待识别'};g.assets.push(a);save();return a}
async function classify(a){try{const r=await api('classify',a);const category=a.category,manual=a.manualCategory;Object.assign(a,r);if(manual){a.manualCategory=true;a.category=category}}catch(e){a.category='识别失败';a.tags=[e.message]}save();for(let n of g.nodes.filter(n=>n.kind==='bin'))paint(n)}
async function receive(n,files){for(let f of files){let a=await upload(f);n.assets.push(a.id);if(n.kind==='cut')n.planning=null;if(n.kind==='cut')n.clips.push({id:uid(),a:a.id,cards:[]});save();paint(n);if(n.kind==='ref'){n.status='想学这份参考的哪一部分？';paint(n);document.getElementById(n.id).querySelector('textarea')?.focus()}else if(n.kind!=='music')classify(a)}}
function showAsset(a){let d=el('div','asset',a.name);d.append(el('div','chip',[a.category,...(a.tags||[])].join(' · ')));const group=btn('修改分组',()=>{const name=prompt('按你的逻辑给素材分组',a.category||'未分组');if(name?.trim()){a.category=name.trim().slice(0,100);a.manualCategory=true;save();g.nodes.filter(n=>n.kind==='bin').forEach(paint)}});group.onpointerdown=e=>e.stopPropagation();d.append(group);if(a.model)d.append(btn('在访达查看 PLY',()=>api('revealModel',{id:a.id}).catch(e=>status(e.message))));dragData(d,{type:'asset',id:a.id});return d}
function reference(n,b){let add=async(obj,files,url)=>{if(obj?.type==='asset')n.assets.push(obj.id);if(files.length)await receive(n,files);if(/^https?:\/\//.test(url))n.url=url.trim();n.status='想学这份参考的哪一部分？';paint(n);save()};b.append(zone('＋ 拖入参考图片、录屏或链接','image/*,video/*',add),field(n,'url','粘贴参考链接'));let list=el('div','items');for(let id of n.assets)list.append(showAsset(asset(id)));b.append(list,el('label','','你期待学到哪一部分？'),field(n,'focus','比如前 5 秒的大字、留白和转场',true),btn('解读参考',()=>work(n,async()=>{if(!n.assets.length&&!n.url)throw Error('请先添加参考');n.cards=[];let sources=[...n.assets.map(id=>({file:asset(id).file})),...(n.url?[{url:n.url}]:[])];for(let s of sources){let r=await api('reference',{...s,focus:n.focus});if(r.message&&!r.cards?.length)throw Error(r.message);n.cards.push(...r.cards.map(c=>({...c,id:uid()})))}}),'accent'));for(let c of n.cards){let d=el('details','card');d.append(el('summary','',c.kind+' · '+c.title),el('p','',c.detail));for(let v of c.events||[])d.append(el('p','hint',Object.values(v).join(' · ')));dragData(d,{type:'card',card:c});b.append(d)}}
function library(n,b){
    b.append(zone('＋ 拖入素材　/　选择文件','video/*,audio/*,image/*',(_,files)=>receive(n,files)));
    b.append(el('label','','这次想拍成什么样？'),field(n,'idea','例如：想做一段有生活感的散步记录，先帮我看看现有素材适合什么方向',true),
        btn('根据素材给 ref 和剪辑建议',()=>work(n,async()=>{n.advice=await api('materialAdvice',{assets:g.assets,idea:n.idea||''})})),el('small','','会结合已有归类和抽样画面给出参考方向；不会移动原文件。'));
    if(n.advice){
        b.append(el('p','hint',n.advice.summary));
        for(const direction of n.advice.directions){
            const box=el('details');box.append(el('summary','',direction.title));
            for(const [key,label] of [['reason','为什么适合'],['reference','Ref 方向'],['edit','怎么剪'],['music','音乐方向']])box.append(el('p','hint',label+'：'+(direction[key]||'')));
            if(direction.searchTerms?.length)box.append(el('p','hint','参考检索词：'+direction.searchTerms.join(' / ')));
            box.append(btn('采用方向，建立工作流',()=>{
                const edge=Math.max(...g.nodes.map(v=>v.x+(document.getElementById(v.id)?.offsetWidth||400)));
                const cut=newNode('cut',edge+80,n.y,direction.title);
                cut.clips=direction.files.map(file=>g.assets.find(a=>a.file===file)).filter(Boolean).map(a=>({id:uid(),a:a.id,cards:[]}));
                cut.comment=[direction.edit,'参考方向：'+direction.reference,'音乐方向：'+direction.music].join('\n');cut.grade='原色';
                const ref=newNode('ref',cut.x,cut.y+580,direction.title+' · Ref 方向');ref.focus=[direction.reference,'检索词：'+(direction.searchTerms||[]).join(' / ')].join('\n');
                const music=newNode('music',cut.x+650,cut.y,direction.title+' · 音乐需求');music.idea=direction.music||'';music.comment='这是音乐需求，尚未生成或导入音源。';
                link(n.id,cut.id);link(ref.id,cut.id);link(music.id,cut.id);save();paint(cut);paint(ref);paint(music);fit();status('已建立剪辑、ref 方向和音乐需求节点；导入音乐后才会参与剪辑')
            }));b.append(box)
        }
    }
    const list=el('div','items');const groups=Object.groupBy(g.assets,a=>a.category||'待识别');
    for(const [group,items] of Object.entries(groups)){list.append(el('label','',group+'　'+items.length));for(const a of items)list.append(showAsset(a))}b.append(list)
}

function music(n,b){
    b.append(field(n,'idea','写下节奏、情绪或参考歌名',true),
        btn('编写 Suno 提示词',()=>work(n,async()=>{
            n.prompt=await api('music',{musicIdea:[n.idea,n.comment].filter(Boolean).join('；')})
        })));
    if(n.prompt)b.append(el('p','hint',n.prompt));
    const importAudio=(obj,files)=>work(n,async()=>{
        if(obj){
            if(obj.type!=='asset'||asset(obj.id)?.type!=='audio')throw Error('请拖入音频素材，或从访达拖入 MP4 录屏。');
            if(!n.assets.includes(obj.id))n.assets.push(obj.id);
            n.track=obj.id;
        }
        for(const file of files){
            const a=await upload(file,true);
            n.assets.push(a.id);
            n.track=a.id;
            save();
        }
        for(const bin of g.nodes.filter(v=>v.kind==='bin'))paint(bin)
    });
    b.append(el('label','','本地音源'),zone('＋ 上传音频或录屏　MP3 / MP4','.mp3,.mp4,.wav,.aac,.flac,.m4a',importAudio),
        el('div','hint','可从访达拖入。MP4 自动提取为 MP3。'));
    if(n.assets.length){
        const select=el('select');
        for(const id of n.assets)select.add(new Option(asset(id).name,id));
        select.value=n.track||n.assets[0];
        select.onchange=()=>{n.track=select.value;save();paint(n)};
        b.append(select,enginePlayer(asset(n.track||n.assets[0]).file),el('label','','在剪辑中的进入时间（秒）'),field(n,'offset','默认 0 秒'))
    }
    b.append(el('label','','COMMENTS　/　音频使用意见'),
        field(n,'comment','例如：保留 8–16 秒，用在第二组镜头进巷子时。',true))
}
function musicControl(n,copy){
    const label=copy?'复制音乐框':'新增音乐框';
    const control=btn(copy?'⧉':'＋',()=>{
        const next=fresh('music',n.x+38,n.y+46,copy?n.title+' · 副本':'音乐工作框');
        if(copy){
            for(const k of ['idea','prompt','track','offset','comment'])next[k]=n[k];
            next.assets=[...n.assets];
        }
        g.nodes.push(next);paint(next);
        document.getElementById(next.id).style.zIndex=++topZ;
        save();status(label+'完成，可单独连接剪辑条。')
    },'remove');
    control.title=label;control.setAttribute('aria-label',label);
    control.onpointerdown=e=>e.stopPropagation();
    return control
}
function addCard(target,c){target.cards=(target.cards||[]).filter(v=>v.kind!==c.kind);target.cards.push(c)}
function cut(n,b){appendAudioTracks(n,b);let strip=el('div','strip');b.append(el('div','ruler','镜头序列　 /　'+n.clips.length+' 段'));function take(o,i){n.planning=null;if(o?.type==='audioRange'){if(!(o.start>=0&&o.end>o.start))throw Error('请检查音频选段');(n.audioTracks||=[]).push({file:o.file,start:o.start,seconds:o.end-o.start,offset:0});return}if(o?.type==='asset'&&asset(o.id).type==='audio'){(n.audioTracks||=[]).push({file:asset(o.id).file,offset:0});return}if(o?.type==='asset'&&asset(o.id).type!=='audio')n.clips.splice(i,0,{id:uid(),a:o.id,cards:[]});if(o?.type==='clip'){let src=node(o.node),j=src.clips.findIndex(c=>c.id===o.id);if(j<0)return;let [c]=src.clips.splice(j,1);n.clips.splice(src===n&&j<i?i-1:i,0,c);paint(src)}}
for(let [i,c] of n.clips.entries()){let e=el('div','clip');e.append(btn('×',()=>{n.clips.splice(i,1);n.planning=null;save();paint(n)}),el('small','',String(i+1).padStart(2,'0')),el('div','',asset(c.a).name),el('div','chip',c.cards.map(v=>v.title).join(' · ')));e.prepend(clipViewer(n,c));dragData(e,{type:'clip',node:n.id,id:c.id});drops(e,(o)=>{if(o?.type==='card')addCard(c,o.card);else take(o,i);save();paint(n)});strip.append(e)}
if(!n.clips.length)strip.append(el('div','hint','把素材拖到这里，按镜头顺序排列'));drops(strip,async(o,files)=>{if(files.length)await receive(n,files);else if(o?.type==='card')addCard(n,o.card);else take(o,n.clips.length);save();paint(n)});clipAudioSwitch(n,b);b.append(strip,el('div','chip',n.cards.map(c=>c.title).join(' · ')),el('label','','COMMENTS　/　整组剪辑意见'),field(n,'comment','这一组镜头怎么剪？连接的 reference 想参考哪一点？',true));
b.append(btn('生成三套方案',()=>work(n,async()=>{let k=await api('canvasFolder');let refs=peers(n).filter(v=>v.kind==='ref').map(v=>[v.focus,v.cards]);n.planning=await api('plans',{key:k,files:n.clips.map(c=>asset(c.a).file),idea:n.comment||'按剪辑条编排',feedback:JSON.stringify([refs,n.cards,n.clips.map(c=>c.cards)]),nodes:['镜头组','参考意见'],musicIdea:peers(n).filter(v=>v.kind==='music').map(v=>[v.title,v.idea,v.comment].filter(Boolean).join('：')).join('；')});n.selected=null})));if(n.planning){b.append(el('p','hint',n.planning.question));n.planning.plans.forEach((p,i)=>b.append(btn((n.selected===i?'✓ ':'')+p.title,()=>{n.selected=i;save();paint(n)})))}
appendVoiceMatch(n,b);
for(const music of peers(n).filter(v=>v.rhythm?.beats?.length)){
    b.append(btn('按「'+music.title+'」对齐剪辑点',()=>{try{snapPlanToMusic(n,music)}catch(e){status(e.message)}}))
}
let grade=el('select');for(let x of ['确认调色…','原色','暖调','黑白','使用建议卡调色','使用工程调色'])grade.add(new Option(x,x));grade.value=n.grade||'确认调色…';grade.onchange=()=>{n.grade=grade.value;save()};const runCut=preview=>work(n,async()=>{if(!preview&&(!n.grade||n.grade==='确认调色…'))throw Error('请先确认调色');if(!n.clips.length)throw Error('请先添加镜头');if(n.planning&&n.selected==null)throw Error('请选择方案');let ordered=n.clips.map(c=>({file:asset(c.a).file,start:0,seconds:Math.min(4,asset(c.a).meta?.seconds||4)}));let p=n.planning?.plans[n.selected]||{title:n.title,shots:ordered};let shots=p.shots.map((s,i)=>{let c=n.clips.find(c=>asset(c.a).file===s.file);if(!c&&!n.projectTracks)throw Error('镜头组已变化，请重新生成方案');let cards=[...n.cards,...(c?.cards||[])],grade=cards.filter(v=>v.kind==='调色').at(-1)?.grade,cap=cards.filter(v=>v.kind==='字幕').at(-1);return {...s,grade:n.grade==='使用工程调色'?(s.grade||'原色'):n.grade==='使用建议卡调色'?grade||'原色':(!n.grade||n.grade==='确认调色…'?'原色':n.grade),caption:cap?.caption||'',position:cap?.position||s.position,size:cap?.size||s.size}});let tracks=peers(n).filter(v=>v.kind==='music'&&v.assets.length).map(v=>({file:asset(v.track||v.assets[0]).file,offset:Number(v.offset)||0,comment:v.comment||''}));if(n.projectTracks)tracks.push(...n.projectTracks);else tracks.push(...(n.audioTracks||[]),...await editedVoiceTracks(n));if(peers(n).some(v=>v.kind==='voice'&&(!v.file||!v.cues?.length)))throw Error('请先完成口播识别');const data={run:uid(),shots,tracks,comment:n.comment,title:p.title,cards:n.cards};
const timer=setInterval(()=>api('cutProgress',{run:data.run}).then(msg=>{if(n.busy)updateActivity(n,msg)}).catch(()=>{}),800);try{
if(preview){n.status='正在合成整组预览…';updateActivity(n,n.status);n.previewFile=await api('canvasPreview',data);if(document.getElementById('pinned-'+n.id))pinCutPreview(n)}else{n.output=await api('canvasExport',data)}}finally{clearInterval(timer)}
});cutRunners.set(n.id,runCut);b.append(row(grade,btn('▶ 整组预览',()=>runCut(true)),btn('导出剪辑',()=>runCut(false),'accent'),btn('固定到右侧',()=>pinCutPreview(n))));
if(n.previewFile){const v=el('video','groupPreview');v.controls=true;v.playsInline=true;v.muted=n.previewMuted!==false;b.append(v);api('engineMedia',{file:n.previewFile}).then(url=>v.src=url).catch(e=>updateActivity(n,e.message))}
if(n.output)b.append(el('div','hint',n.output))}
function chat(n,b){appendDirector(n,b);let log=el('div','log');for(let m of n.messages)log.append(el('p','',m.role+'　'+m.text));if(!n.messages.length)log.append(el('div','chatintro','想从哪个画面开始？'),el('div','hint','写下想法，或让我新建、连接工作框。'));b.append(log);let input=field(n,'draft','跟 Codex 说，或让它操作节点…');let send=()=>work(n,async()=>{let t=n.draft?.trim();if(t)t='模式：'+(n.mode||'引导协作')+'。'+t;if(!t)return;n.messages.push({role:'我',text:t});n.draft='';let r=await api('chat',{messages:n.messages.slice(-14),nodes:g.nodes.map(v=>({id:v.id,title:v.title,kind:v.kind,comment:v.comment,clips:v.clips.map(c=>asset(c.a).name),audioTracks:v.audioTracks,cues:v.cues,focus:v.focus,cards:v.cards,idea:v.idea,planning:v.planning})),edges:g.edges});for(let a of r.actions||[]){if(a.type==='create'&&['cut','music','ref'].includes(a.kind))newNode(a.kind,n.x+30,n.y+230+(g.nodes.length-5)*65,a.title);if(a.type==='connect')link(a.from,a.to);if(a.type==='reviseProject'){if(!activeProject)throw Error('整片工程尚未加载');activeProject=await api('projectRevise',{base:projectStateMeta?.id,project:activeProject,graph:g,comment:a.text});projectDirty=true;showProject(projectStateMeta,true);status('整片工程已修改，点击开始剪辑渲染新版本')}if(a.type==='startPreview')await startEditing();if(a.type==='comment'&&node(a.id)){node(a.id).comment=a.text;paint(node(a.id))}}n.messages.push({role:'Codex',text:r.reply})});input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)send()};b.append(row(input,btn('发送',send,'accent')));requestAnimationFrame(()=>log.scrollTop=log.scrollHeight)}
function paint(n){if(n.status)updateActivity(n,n.status);let d=document.getElementById(n.id);if(!d){d=el('article','node');d.id=n.id;$('#panels').append(d)}d.replaceChildren();d.dataset.kind=n.kind;d.style.cssText+=`;left:${n.x}px;top:${n.y}px;--color:${kinds[n.kind][2]}`;let bar=el('div','bar');bar.append(el('b','badge',kinds[n.kind][1]),el('strong','',n.title),el('small','','⠿'));if(n.kind==='music')bar.append(musicControl(n,false),musicControl(n,true));if(!['chat','bin'].includes(n.kind)){let close=btn('×',()=>{if(!confirm('移除这个工作框及其连线？'))return;g.nodes=g.nodes.filter(v=>v!==n);g.edges=g.edges.filter(e=>!e.includes(n.id));d.remove();save();lines()},'remove');close.title='移除工作框';close.onpointerdown=e=>e.stopPropagation();bar.append(close)}bar.onpointerdown=e=>start(e,n);d.onpointerdown=()=>d.style.zIndex=++topZ;d.append(bar);for(let side of ['in','out']){let p=btn('',()=>{if(armed&&armed!==n.id){link(armed,n.id);armed=null;status('已连接 · 双击连线断开')}else{armed=n.id;status('点击另一个窗口的端口完成连线')}} ,'port '+side);p.title='连接端口';p.onpointerdown=e=>e.stopPropagation();p.draggable=true;p.ondragstart=e=>e.dataTransfer.setData('application/cutdesk',JSON.stringify({type:'wire',id:n.id}));drops(p,o=>{if(o?.type==='wire')link(o.id,n.id)});d.append(p)}let b=el('div','body');d.append(b);({ref:reference,chat,bin:library,cut,music,engine,voice})[n.kind](n,b);if(n.status)b.append(el('div','state',n.status));if(n.busy)b.querySelectorAll('button').forEach(v=>v.disabled=true);requestAnimationFrame(lines)}
function start(e,n){if(e.button!==0)return;e.preventDefault();drag={n,x:e.clientX,y:e.clientY,origin:n?[n.x,n.y]:[...g.pan]}}
window.onpointermove=e=>{if(!drag)return;let {n,x,y,origin:o}=drag;if(n){n.x=o[0]+(e.clientX-x)/g.scale;n.y=o[1]+(e.clientY-y)/g.scale;let d=document.getElementById(n.id);d.style.left=n.x+'px';d.style.top=n.y+'px';lines()}else{g.pan=[o[0]+e.clientX-x,o[1]+e.clientY-y];transform()}};window.onpointerup=()=>{if(drag)save();drag=null}
$('#view').onpointerdown=e=>{if(!e.target.closest('.node,path'))start(e,null)};$('#view').onwheel=e=>{if(e.target.closest('.items,.log,.strip,textarea')&&!e.ctrlKey)return;e.preventDefault();if(e.ctrlKey)zoom(e.deltaY<0?1.08:.93);else{g.pan[0]-=e.deltaX;g.pan[1]-=e.deltaY;transform();save()}}
function menu(x,y){let m=$('#menu');menuPos=coord(x,y);m.replaceChildren();for(let k of ['voice','engine','music','cut','ref','bin'])m.append(btn('＋ '+kinds[k][0],()=>{newNode(k,...menuPos);m.hidden=true}));m.style.left=Math.min(x,innerWidth-130)+'px';m.style.top=Math.min(y,innerHeight-170)+'px';m.hidden=false}
$('#view').oncontextmenu=e=>{if(e.target.matches('input,textarea'))return;e.preventDefault();menu(e.clientX,e.clientY)};window.onpointerdown=e=>{if(!e.target.closest('menu,#add'))$('#menu').hidden=true};$('#add').onclick=()=>menu(innerWidth*.57,95);$('#fit').onclick=fit;$('#plus').onclick=()=>zoom(1.15);$('#minus').onclick=()=>zoom(1/1.15);
drops($('#view'),async(o,files,text,e)=>{if(o)return;if(files.length)return canvasFileDrop(files,e);let n=newNode('ref',...coord(e.clientX,e.clientY));{n.url=text;n.status='想参考哪一部分？';paint(n);save()}});
if(!g.voiceMigrated){g.nodes.push(fresh('voice',935,365));g.voiceMigrated=true;save()}
if(!g.engineMigrated){const suno=g.nodes.find(v=>v.kind==='music');g.nodes.push(fresh('engine',suno?.x||25,(suno?.y||375)+400));g.engineMigrated=true;save()}
$('#focusMusic').onclick=()=>{
    let n=g.nodes.find(v=>v.kind==='engine');
    if(!n)n=newNode('engine',25,800);
    const panel=document.getElementById(n.id);
    g.scale=Math.min(1,($('#view').clientWidth-40)/panel.offsetWidth,($('#view').clientHeight-30)/panel.offsetHeight);
    g.pan=[($('#view').clientWidth-panel.offsetWidth*g.scale)/2-n.x*g.scale,15-n.y*g.scale];
    transform();save()
};
for(let n of g.nodes){n.busy=false;n.submitting=false;paint(n)}if(!g.scale)fit();else transform();lines()

api('projectAssets').then(items=>{
    const known=new Set(g.assets.map(a=>a.id));
    const added=items.filter(a=>!known.has(a.id));
    if(added.length){g.assets.push(...added);save();g.nodes.filter(n=>n.kind==='bin').forEach(paint)}
}).catch(e=>status(e.message));

api('projectGraph').then(snapshot=>{
    const shared=snapshot?.nodes?.some(n=>g.nodes.some(v=>v.id===n.id));
    if(snapshot?.nodes&&(!hadLocalCanvas||(snapshot.deliveryVersion&&g.deliveryVersion!==snapshot.deliveryVersion&&shared))){
        localStorage.setItem('cut-canvas-before-delivery',JSON.stringify(g));g=snapshot;
        $('#panels').replaceChildren();for(const n of g.nodes){n.busy=false;paint(n)}transform();lines();
        if(activeProject)activeProject.graphSignature=canvasSignature();status('已载入保存的画布')
    }
}).catch(e=>status(e.message)).finally(()=>{canvasReady=true;save()});

async function workPicker(create=false){
    const dialog=el('dialog','workPicker');dialog.append(el('h2','',create?'新建作品':'我的作品'));
    const label=el('label','','作品名称'),input=el('input');input.placeholder='例如：这周的散步';label.append(input);dialog.append(label);
    const hint=el('p','','新作品从没有素材的画布开始，已有作品不会被清空。');hint.setAttribute('role','status');dialog.append(hint);
    const go=async(op,data)=>{try{hint.textContent='正在打开作品…';const result=await api(op,data);clearTimeout(canvasSaveTimer);await api('canvasSave',{graph:g});location.href=result.url}catch(e){hint.textContent=e.message}};
    dialog.append(btn('创建空白作品',()=>go('workspaceNew',{name:input.value}),'accent'));
    try{for(const item of await api('workspaceList'))dialog.append(btn(item.name,()=>go('workspaceOpen',{id:item.id})))}catch(e){hint.textContent=e.message}
    dialog.append(btn('打开土地庙原桌面演示',()=>go('workspaceDemo',{})),btn('取消',()=>dialog.close()));dialog.onclose=()=>dialog.remove();document.body.append(dialog);dialog.showModal();input.focus()
}
$('#newWork').onclick=()=>workPicker(true);$('#switchWork').onclick=()=>workPicker();
