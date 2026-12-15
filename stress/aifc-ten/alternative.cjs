// Spec-derived alternative. Recursive tokenizer, BigInt gcd and minimum-intersection bound.
const readline=require('node:readline'),crypto=require('node:crypto');
function need(b){if(!b)throw Error('reject')}
function str(s){need(s.normalize('NFC')===s);for(const c of s){const a=c.codePointAt(0);need(a<0xd800||a>0xdfff)}return s}
function parse(s){
 let i=0;const ws=()=>{while(i<s.length&&/[ \t\r\n]/.test(s[i]))i++};
 function string(){let start=i++;while(i<s.length){let c=s[i++];if(c==='\\'){i++;continue}if(c==='"')return str(JSON.parse(s.slice(start,i)));}throw Error('string')}
 function val(depth){need(depth<128);ws();const c=s[i];
 if(c==='"')return JSON.stringify(string());
 if(c==='{'){i++;ws();let m=new Map();if(s[i]==='}'){i++;return '{}'}while(true){ws();need(s[i]==='"');const k=string();need(!m.has(k));ws();need(s[i++]===':');m.set(k,val(depth+1));ws();const t=s[i++];if(t==='}')break;need(t===',')}return '{'+[...m.keys()].sort().map(k=>JSON.stringify(k)+':'+m.get(k)).join(',')+'}'}
 if(c==='['){i++;ws();let a=[];if(s[i]===']'){i++;return '[]'}while(true){a.push(val(depth+1));ws();const t=s[i++];if(t===']')break;need(t===',')}return '['+a.join(',')+']'}
 for(const lit of ['null','true','false'])if(s.startsWith(lit,i)){i+=lit.length;return lit}
 const m=/^-?(?:0|[1-9][0-9]*)/.exec(s.slice(i));need(m);i+=m[0].length;let n=BigInt(m[0]);need(n>=-9007199254740991n&&n<=9007199254740991n);return String(n)
 }
 const r=val(0);ws();need(i===s.length);return r
}
function rational(x){const n=x.numerator_dec,d=x.denominator_dec;need(typeof n==='string'&&typeof d==='string'&&/^(0|[1-9][0-9]*)$/.test(n)&&/^[1-9][0-9]*$/.test(d)&&x.canonical_reduced===true);let a=BigInt(n),b=BigInt(d);need(a<=b);while(b!==0n){[a,b]=[b,a%b]}return a===1n}
function quorum(x){const {n,f,q}=x;return [n,f,q].every(Number.isInteger)&&n>=1&&n<=8&&f>=0&&f<n&&q>=1&&q<=n&&Math.max(0,2*q-n)>f}
function transition(x){const a=x.from,b=x.to,t=x.terminal;const next=new Map([[null,'CREATED'],['CREATED','PRE_RETURN_FROZEN'],['PRE_RETURN_FROZEN','QUORUM_CERTIFIED'],['QUORUM_CERTIFIED','TARGET_ARMED'],['TARGET_ARMED','TARGET_OBSERVED'],['TARGET_OBSERVED','VERIFIED'],['VERIFIED','TERMINAL']]);if(b!=='TERMINAL')return t===null&&next.has(a)&&next.get(a)===b;if(a===null||!next.has(a))return false;const abort=['INVALIDATED_EVIDENCE','ABORTED_RECOVERY_FAILURE'];const extra=a==='CREATED'?['ABORTED_PRE_FREEZE']:a==='TARGET_OBSERVED'?['ABORTED_POST_TARGET_PRE_VERIFY']:a==='VERIFIED'?['COMPLETED_HIT','COMPLETED_MISS']:['ABORTED_POST_FREEZE_PRE_TARGET'];return [...abort,...extra].includes(t)}
function solve(r){try{let x=r.input;if(r.kind==='json'){let s=parse(x),b=Buffer.from(s,'utf8');return {ok:true,canonical_hex:b.toString('hex'),stored:s===x,hash:crypto.createHash('sha256').update('AIFC:RAW_EVIDENCE:v1\0').update(b).digest('hex')}}if(r.kind==='rational')return {ok:rational(x)};if(r.kind==='quorum')return {ok:quorum(x)};if(r.kind==='transition')return {ok:transition(x)};throw Error('unknown')}catch(e){return {ok:false}}}
(async()=>{for await(const l of readline.createInterface({input:process.stdin,crlfDelay:Infinity})){let r=JSON.parse(l);console.log(JSON.stringify({id:r.id,result:solve(r)}))}})();
