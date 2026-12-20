import assert from 'node:assert/strict';
import {webcrypto,createHash} from 'node:crypto';
import test from 'node:test';
import {importEnvelope,archiveScale,eligible,validate,maxBytes} from './model.mjs';
const fixture=()=>({schema:'phipropulsion.preview.v1',runs:[{run_id:'fixture-mock',status:'MOCK',geometry:{id:'A1',centers:[[.3,.7]],reason:'Parser fixture only'},field:{width:2,height:2,unit:'m',values:[0,1,-1,0],frames:[{time_s:0,values:[0,1,-1,0]},{time_s:.2,values:[2,0,0,-1]}]},spectra:{frequency_hz:[0,1],magnitude:[0,1]},energy:{E_start_J:1,Q_out_J:null},comparison:null}]});
const seal=data=>{const payload=JSON.stringify(data);return JSON.stringify({encoding:'utf-8',payload,sha256:createHash('sha256').update(payload).digest('hex')})};
test('exact UTF-8 payload including Unicode and numeric frame scale',async()=>{
 const d=fixture();d.runs[0].geometry.reason='ΦP001 mock only';const output=await importEnvelope(seal(d),webcrypto);assert.deepEqual(output.data,d);assert.equal(archiveScale(output.data.runs),2)
});
test('drift, byte budget, missing digest runtime refused',async()=>{
 const e=JSON.parse(seal(fixture()));e.payload=e.payload.replace('fixture-mock','fixture-edited');
 await assert.rejects(importEnvelope(JSON.stringify(e),webcrypto),/mismatch/);
 await assert.rejects(importEnvelope(' '.repeat(maxBytes+1),webcrypto),/byte limit/);
 await assert.rejects(importEnvelope(seal(fixture()),{}),/unavailable/);
});
test('shape, duplicate runs, units, nonfinite values and nonordered samples refused',()=>{
 for(const mutate of [r=>{r.extra=1},r=>{r.geometry.centers=[[.2,2]]},r=>{r.field.unit='N'},r=>{r.field.values[0]=Infinity},r=>{r.field.frames[1].time_s=0},r=>{r.spectra.frequency_hz=[1,0]},r=>{r.comparison={invalid:{nested:true}}},r=>{r.status='unknown'}]){
  const d=fixture();mutate(d.runs[0]);assert.throws(()=>validate(d))
 }
 const d=fixture();d.runs.push(d.runs[0]);assert.throws(()=>validate(d),/duplicate/)
});
test('no-data and unsupported qualification boundaries',()=>{
 const d={schema:'phipropulsion.preview.v1',runs:[{run_id:'deferred',status:'DEFERRED',geometry:null,field:null,spectra:null,energy:null,comparison:null}]};
 assert.equal(archiveScale(validate(d).runs),0);
 for(const status of ['MOCK','INVALID_NUMERICS','UNRESOLVED_RESOLUTION','DEFERRED','ALIAS'])assert.equal(eligible(status),false);
 assert.equal(eligible('VALID_INCONCLUSIVE'),true)
});
