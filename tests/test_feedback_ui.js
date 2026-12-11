const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function fixture(fail=false,notes=false){
 const storage=new Map(),calls=[],elements=new Map();
 for(const id of ['feedbackProgress','projectFeedbackText','startEditing'])elements.set(id,{disabled:false,textContent:'',focus(){}});
 const old={id:'old',state:'complete',project:{groups:[]},annotations:notes?[{id:'note'}]:[]};
 const ctx={Map,structuredClone,console,localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},clearTimeout(){},setInterval(){},window:{addEventListener(){}},document:{getElementById:id=>elements.get(id),querySelector:()=>({content:'demo'}),querySelectorAll:()=>[...elements.values()]}};
 vm.createContext(ctx);vm.runInContext(fs.readFileSync('studio_ui.js','utf8'),ctx);
 ctx.api=async(op,data)=>{calls.push({op,data});if(op==='projectState')return old;if(op==='projectApplyNotes')return {groups:[],appliedAnnotationIds:['note']};if(op==='projectRevise')return {groups:[{shots:[{seconds:.5}]}]};if(fail)throw Error('No executable change');return {id:'new',state:'running',project:{groups:[]}}};
 ctx.status=message=>ctx.message=message;ctx.showProject=state=>vm.runInContext('projectStateMeta='+JSON.stringify(state),ctx);
 vm.runInContext('activeProject={groups:[]};projectStateMeta='+JSON.stringify(old)+';g={nodes:[],assets:[],edges:[]}',ctx);
 return {ctx,storage,calls,elements};
}
(async()=>{
 let f=fixture();assert.equal(await f.ctx.submitProjectFeedback('shorten first',true),true);assert.deepEqual(f.calls.map(c=>c.op),['projectState','projectReedit']);assert.equal(vm.runInContext('projectStateMeta.id',f.ctx),'new');
 f=fixture();assert.equal(await f.ctx.submitProjectFeedback('shorten first',false),true);assert.deepEqual(f.calls.map(c=>c.op),['projectState','projectRevise']);assert.equal(vm.runInContext('projectDirty',f.ctx),true);
 f=fixture(true);assert.equal(await f.ctx.submitProjectFeedback('keep this request',true),false);assert.equal(vm.runInContext('projectStateMeta.id',f.ctx),'old');assert.ok([...f.storage.values()].includes('keep this request'));assert.match(f.elements.get('feedbackProgress').textContent,/未生成新版/);
 f=fixture(false,true);assert.equal(await f.ctx.submitProjectFeedback('',true),true);assert.deepEqual(f.calls.map(c=>c.op),['projectState','projectApplyNotes','projectStart']);
 console.log('Feedback UI: one-click render, draft-only, failure preservation and notes-only passed');
})().catch(e=>{console.error(e);process.exitCode=1});
