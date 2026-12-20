import {archiveScale,eligible,importEnvelope,maxBytes} from './model.mjs';
const q=id=>document.getElementById(id);
const put=(id,value)=>{q(id).textContent=value};
const no=label=>'No '+label+' in the selected artifact.';
let archive=null,raw=null,scale=0,generation=0,timer=null,run=null;
function stop(){if(timer!==null)clearInterval(timer);timer=null;put('play','Play recorded frames')}
function clear(){stop();archive=null;raw=null;run=null;q('views').hidden=true;q('export').disabled=true;q('run').disabled=true;q('run').replaceChildren();}
function ctx(id){const c=q(id),g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);return [c,g]}
function facts(id,data){
 const dl=q(id);dl.replaceChildren();
 if(!data||!Object.keys(data).length){const d=document.createElement('dd');d.textContent=no('recorded values');dl.append(d);return}
 for(const [key,value] of Object.entries(data)){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=key;dd.textContent=value===null?'Not supplied':String(value);dl.append(dt,dd)}
}
function field(){
 const f=run?.field;
 if(!f)return;
 const frames=f.frames??[];
 const frame=frames[Number(q('scrub').value)];
 const vals=frame?.values??f.values;
 const [c,g]=ctx('field');
 const [lo,hi]=[Math.min(...vals),Math.max(...vals)];
 const sz=Math.min(c.width/f.width,c.height/f.height);
 const [dx,dy]=[(c.width-sz*f.width)/2,(c.height-sz*f.height)/2];
 for(let y=0;y<f.height;y++)for(let x=0;x<f.width;x++){
  const weight=scale? vals[y*f.width+x]/scale:0, s=Math.abs(weight);
  const target=weight<0?[32,88,182]:[189,67,38];
  const rgb=[235,238,240].map((v,i)=>Math.round(v+(target[i]-v)*s));
  g.fillStyle='rgb('+rgb.join(',')+')';
  g.fillRect(dx+x*sz,dy+y*sz,Math.ceil(sz),Math.ceil(sz));
 }
 put('field-key','Loaded archive scale: '+(-scale)+' / 0 / +'+scale+' m');
 put('field-note',f.width+' × '+f.height+' cells · '+(frame?'Recorded t = '+frame.time_s+' s':'Snapshot; time not supplied')+' · min '+lo+' m · max '+hi+' m');
 put('field-values',JSON.stringify(vals));
}
function render(){
 stop();run=archive?.data.runs[Number(q('run').value)]??null;q('views').hidden=!run;if(!run)return;
 put('identity',run.run_id+' · '+run.status+' · imported status (not verified here)');
 put('digest','Payload SHA-256: '+archive.digest);
 const {geometry:g,field:f,spectra:s}=run;
 q('geometry').hidden=!g;
 put('geometry-note',g?g.id+' · '+g.centers.length+' normalized centers'+(g.reason?' · '+g.reason:''):no('geometry'));
 put('geometry-values',g?JSON.stringify(g.centers):'Not supplied');
 if(g){const[c,a]=ctx('geometry'),k=Math.min(c.width,c.height)-20,dx=(c.width-k)/2,dy=(c.height-k)/2;a.strokeStyle='#9cb7bb';a.strokeRect(dx,dy,k,k);a.fillStyle='#a5e29a';for(const[x,y]of g.centers){a.beginPath();a.arc(dx+x*k,dy+(1-y)*k,3,0,Math.PI*2);a.fill()}}
 q('field').hidden=!f;q('scrub').value='0';const n=f?.frames?.length??0;
 q('scrub').max=String(Math.max(0,n-1));q('scrub').disabled=n<=1;q('play').disabled=n<=1||matchMedia('(prefers-reduced-motion: reduce)').matches;
 put('field-note',no('field'));put('field-key','');put('field-values','Not supplied');field();
 q('spectra').hidden=!s;put('spectra-values',s?JSON.stringify(Object.entries(s)): 'Not supplied');
 if(s){const[c,a]=ctx('spectra'),left=s.frequency_hz[0],right=s.frequency_hz.at(-1),peak=Math.max(...s.magnitude),p=24;
 a.strokeStyle='#a5e29a';a.fillStyle='#a5e29a';a.beginPath();
 for(let i=0;i<s.magnitude.length;i++){const x=p+(right===left ? .5 :(s.frequency_hz[i]-left)/(right-left))*(c.width-2*p),y=c.height-p-(peak?s.magnitude[i]/peak:0)*(c.height-2*p);i?a.lineTo(x,y):a.moveTo(x,y);a.fillRect(x-1,y-1,3,3)}a.stroke();
 put('spectra-note',left+'–'+right+' Hz · '+s.magnitude.length+' supplied bins · peak magnitude '+peak+' (producer scale)');
 }else put('spectra-note',no('spectrum'));
 facts('energy',run.energy);
 const ok=eligible(run.status);
 put('comparison-note',ok?'Recorded comparison only. No rankings are calculated here.':'Comparison withheld: this run is not labeled valid.');
 facts('comparison',ok?run.comparison:null);
}
q('file').addEventListener('change',async event=>{
 const tick=++generation,input=event.currentTarget,file=input.files?.[0];input.value='';clear();
 if(!file){put('status','No data loaded.');return}
 put('status','Checking local preview…');
 try{
  if(file.size>maxBytes)throw Error('Preview file exceeds the byte limit.');
  const bytes=new Uint8Array(await file.arrayBuffer());
  const original=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
  const candidate=await importEnvelope(original);
  if(tick!==generation)return;
  archive=candidate;raw=bytes;scale=archiveScale(archive.data.runs);
  for(const [i,item]of archive.data.runs.entries()){const option=document.createElement('option');option.value=String(i);option.textContent=item.run_id+' · '+item.status;q('run').append(option)}
  q('run').disabled=!archive.data.runs.length;q('export').disabled=false;
  put('status','Payload checksum matched. '+archive.data.runs.length+' recorded runs. Scientific status is not certified.');render();
 }catch(e){if(tick===generation){clear();put('status','Preview refused: '+e.message)}}
});
q('run').addEventListener('change',render);q('scrub').addEventListener('input',()=>{stop();field()});
q('play').addEventListener('click',()=>{if(timer!==null){stop();return}let target=q('scrub');if(q('play').disabled)return;
 if(target.value===target.max){target.value='0';field()}put('play','Pause recorded frames');timer=setInterval(()=>{target.value=String(Number(target.value)+1);field();if(target.value===target.max)stop()},250)});
q('export').addEventListener('click',()=>{if(!raw)return;const url=URL.createObjectURL(new Blob([raw],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='phipropulsion-preview.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
