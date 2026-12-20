// Parser for a local, untrusted presentation record. A digest match does not qualify the contents.
export const maxBytes=8*1024*1024;
const encoder=new TextEncoder();
const ensure=(ok,message)=>{if(!ok)throw Error(message)};
const isObject=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const exact=(x,keys)=>isObject(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
const shape=(x,required,optional)=>isObject(x)&&required.every(k=>Object.hasOwn(x,k))&&Object.keys(x).every(k=>required.includes(k)||optional.includes(k));
const str=(x,n=200)=>typeof x==='string'&&x.length>0&&x.length<=n;
const number=x=>typeof x==='number'&&Number.isFinite(x)&&Math.abs(x)<=1e100;
const list=(a,n,valid)=>Array.isArray(a)&&a.length<=n&&a.every(valid);
const asc=a=>a.every((x,i)=>!i||x>a[i-1]);
const statusRx=/^(VALID(?:_(?:ADVANTAGE|NO_ADVANTAGE|EQUIVALENT|INCONCLUSIVE))?|INVALID(?:_[A-Z0-9_]{1,26})?|UNRESOLVED(?:_[A-Z0-9_]{1,26})?|DEFERRED|ALIAS|MOCK|NOT_EXECUTED)$/;
const scalar=x=>x===null||number(x)||typeof x==='boolean'||str(x,512);
const factMap=x=>isObject(x)&&Object.keys(x).length<=48&&Object.entries(x).every(([k,v])=>str(k,64)&&scalar(v));

export function validate(data) {
  ensure(exact(data,['schema','runs'])&&data.schema==='phipropulsion.preview.v1'&&Array.isArray(data.runs)&&data.runs.length<=64,'Unsupported preview schema or run budget.');
  const seen=new Set();
  let samples=0;
  for(const run of data.runs){
    ensure(exact(run,['run_id','status','geometry','field','spectra','energy','comparison'])&&str(run.run_id,128)&&str(run.status,42)&&statusRx.test(run.status)&&!seen.has(run.run_id),'Missing, unknown or duplicate run identity/status.');
    seen.add(run.run_id);
    const {geometry:g,field:f,spectra:s,energy:e,comparison:c}=run;
    ensure(g===null||(exact(g,['id','centers','reason'])&&str(g.id,64)&&(g.reason===null||str(g.reason,512))&&list(g.centers,2048,xy=>Array.isArray(xy)&&xy.length===2&&xy.every(x=>number(x)&&x>=0&&x<=1))),'Invalid or over-budget geometry data.');
    if(f!==null){
      ensure(shape(f,['unit','width','height','values'],['frames'])&&f.unit==='m'&&[f.width,f.height].every(n=>Number.isInteger(n)&&n>=1&&n<=256),'Invalid field dimensions or units.');
      const n=f.width*f.height;
      const values=x=>list(x,n,number)&&x.length===n;
      ensure(values(f.values),'Invalid field samples.');
      samples+=n;
      if(Object.hasOwn(f,'frames')){
        ensure(list(f.frames,64,k=>exact(k,['time_s','values'])&&number(k.time_s)&&k.time_s>=0&&values(k.values))&&asc(f.frames.map(k=>k.time_s)),'Invalid recorded frames.');
        samples+=n*f.frames.length;
      }
    }
    ensure(s===null||(exact(s,['frequency_hz','magnitude'])&&list(s.frequency_hz,4096,x=>number(x)&&x>=0)&&list(s.magnitude,4096,x=>number(x)&&x>=0)&&s.frequency_hz.length>0&&s.frequency_hz.length===s.magnitude.length&&asc(s.frequency_hz)),'Invalid spectrum or mismatched axes.');
    ensure((e===null||factMap(e))&&(c===null||factMap(c)),'Invalid ledger or comparison witness.');
    ensure(samples<=262144,'Archive field sample budget exceeded.');
  }
  return data;
}

export async function importEnvelope(raw, crypto=globalThis.crypto) {
  ensure(typeof raw==='string'&&raw.length<=maxBytes&&encoder.encode(raw).byteLength<=maxBytes,'Preview file exceeds the byte limit.');
  let e;
  try{e=JSON.parse(raw)}catch{throw Error('Preview envelope is not JSON.')}
  ensure(exact(e,['encoding','payload','sha256'])&&e.encoding==='utf-8'&&typeof e.payload==='string'&&!/[\ud800-\udfff]/u.test(e.payload)&&typeof e.sha256==='string'&&/^[a-f0-9]{64}$/.test(e.sha256),'Invalid UTF-8 preview envelope.');
  ensure(crypto?.subtle,'SHA-256 validation unavailable. Use a supported browser on loopback.');
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(e.payload))),x=>x.toString(16).padStart(2,'0')).join('');
  ensure(hash===e.sha256,'Payload SHA-256 mismatch; nothing displayed.');
  let data;
  try{data=JSON.parse(e.payload)}catch{throw Error('Verified payload is not JSON.')}
  return {digest:hash,data:validate(data)};
}
export function archiveScale(runs) {
  let largest=0;
  for(const {field:f} of runs)if(f)for(const values of [f.values,...(f.frames??[]).map(k=>k.values)])for(const x of values)largest=Math.max(largest,Math.abs(x));
  return largest;
}
export const eligible=status=>status==='VALID'||status.startsWith('VALID_');
