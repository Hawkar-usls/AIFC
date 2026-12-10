// Alternative subgates: Node crypto, exhaustive active paths, BigInt rational algebra.
const crypto=require('node:crypto'),readline=require('node:readline');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const hex=s=>{if(typeof s!=='string'||s.length%2||!/^[0-9a-f]*$/.test(s))throw Error('hex');return Buffer.from(s,'hex')};
const canon=o=>Buffer.from(JSON.stringify(o,Object.keys(o).sort()),'ascii');
function sig(x){let k=hex(x.key),s=hex(x.signature);if(k.length!==32||s.length!==64)return false;return crypto.verify(null,hex(x.message),crypto.createPublicKey({key:Buffer.concat([hex('302a300506032b6570032100'),k]),format:'der',type:'spki'}),s)}
function graph(x){
 let v=x.nodes,z=new Set(x.z),a=x.a,b=x.b,edges=x.edges;
 if(new Set(v).size!==v.length||a===b||![a,b,...z].every(n=>v.includes(n))||z.has(a)||z.has(b)||x.forbidden.some(n=>z.has(n))||edges.some(([u,w])=>!v.includes(u)||!v.includes(w)))return {ok:false};
 let out=new Map(v.map(n=>[n,new Set()])),adj=new Map(v.map(n=>[n,new Set()]));
 for(let [u,w] of edges){out.get(u).add(w);adj.get(u).add(w);adj.get(w).add(u)}
 let gray=new Set(),done=new Set();
 function acyclic(n){if(gray.has(n))return false;if(done.has(n))return true;gray.add(n);for(let w of out.get(n))if(!acyclic(w))return false;gray.delete(n);done.add(n);return true}
 if(!v.every(acyclic))return {ok:false};
 function reachesZ(n,seen=new Set()){if(z.has(n))return true;if(seen.has(n))return false;seen.add(n);return [...out.get(n)].some(w=>reachesZ(w,seen))}
 function active(path){let n=path.at(-1);if(n===b)return true;for(let w of adj.get(n)){if(path.includes(w))continue;if(path.length>1){let p=path.at(-2),collider=out.get(p).has(n)&&out.get(w).has(n);if(collider?!reachesZ(n):z.has(n))continue}if(active([...path,w]))return true}return false}
 return {ok:true,separated:!active([a])}
}
function ledger(x){let head='0'.repeat(64),seen=new Set();for(let [i,e] of x.events.entries()){if(e.index!==i||e.previous!==head||seen.has(e.id)||e.payload_hash!==sha(hex(e.payload)))return false;seen.add(e.id);head=sha(Buffer.concat([Buffer.from('AIFC-STRESS:EVENT:v1\0'),canon(e)]))}
 let c=x.checkpoint;return x.events.length>0&&head===x.trusted_head&&head===c.head&&c.count===x.events.length&&c.proof.message===canon({count:c.count,head}).toString('hex')&&c.proof.key===x.trusted_key&&sig(c.proof)}
function gcd(a,b){while(b){[a,b]=[b,a%b]}return a<0n?-a:a}
function norm(n,d){if(d<=0n)throw Error('denom');let g=gcd(n,d);return [n/g,d/g]}
const plus=(a,b)=>norm(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),mul=(a,b)=>norm(a[0]*b[0],a[1]*b[1]),gt=(a,b)=>a[0]*b[1]>b[0]*a[1],one=[1n,1n],zero=[0n,1n];
function rational(s){if(!Array.isArray(s)||s.length!==2||!s.every(n=>typeof n==='string'&&/^(0|[1-9][0-9]*)$/.test(n)))throw Error('format');let [n,d]=s.map(BigInt);if(d<=0n||n>d||gcd(n,d)!==1n)throw Error('rational');return [n,d]}
const str=a=>a.map(String);
function entropy(x){let p=rational(x.p);if(!Number.isSafeInteger(x.k)||x.k<1)throw Error('k');let a=mul(p,[BigInt(x.k),1n]);return {ok:true,cap:str(gt(a,one)?one:a),admission:false}}
function eprocess(x){let e=one,peak=one;for(let [a,l,h] of x.steps){a=rational(a);l=rational(l);if(h!==0&&h!==1)throw Error('hit');if(a[0]===0n&&h)return {ok:false,zero_cap_hit:true};let f=plus(one,[-l[0],l[1]]);if(h)f=plus(f,mul(l,[a[1],a[0]]));e=mul(e,f);if(gt(e,peak))peak=e}return {ok:true,e:str(e),peak:str(peak)}}
function solve(r){try{let x=r.input;switch(r.kind){case'ed25519':return {ok:sig(x)};case'dag':return graph(x);case'ledger':return {ok:ledger(x)};case'entropy':return entropy(x);case'eprocess':return eprocess(x);case'chain':{let d=graph(x.dag);const stable=o=>Array.isArray(o)?"["+o.map(stable).join(",")+"]":o!==null&&typeof o==="object"?"{"+Object.keys(o).sort().map(k=>JSON.stringify(k)+":"+stable(o[k])).join(",")+"}":JSON.stringify(o);let bind=Object.fromEntries(["dag","entropy","eprocess"].map(k=>[k,sha(Buffer.from(stable(x[k])))]));return {ok:ledger(x.ledger)&&x.ledger.events.at(-1).payload===canon(bind).toString("hex")&&d.ok&&d.separated&&entropy(x.entropy).ok&&eprocess(x.eprocess).ok,admission:false}}default:throw Error('kind')}}catch(e){return {ok:false}}}
(async()=>{for await(let l of readline.createInterface({input:process.stdin,crlfDelay:Infinity})){let r=JSON.parse(l);console.log(JSON.stringify({id:r.id,result:solve(r)}))}})();
