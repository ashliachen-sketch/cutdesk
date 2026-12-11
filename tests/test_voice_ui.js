// Run directly with Node; validates that sentence editing does not re-encode voice.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const context={Map,peers:()=>[{kind:'voice',file:'original.wav',cues:[{start:1,end:2,text:'first'},{start:2,end:3,text:'skip',keep:false},{start:3,end:4,text:'last'}]}],api:()=>{throw Error('No intermediate audio encode allowed')}};
vm.createContext(context);vm.runInContext(fs.readFileSync('voice.js','utf8'),context);
(async()=>{const result=await context.editedVoiceTracks({});assert.equal(result.length,2);assert.equal(result[0].file,'original.wav');assert.equal(result[1].start,3);assert.equal(result[1].offset,1);assert.equal(result[1].seconds,1);console.log('Voice source-range UI regression passed')})().catch(e=>{console.error(e);process.exitCode=1});
