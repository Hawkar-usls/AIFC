"""SNAP! external-source pilot, deliberately NOT an AIFC grade promotion."""
import datetime as dt
import hashlib, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path
from py_ecc.bls.hash_to_curve import hash_to_G1
from py_ecc.bls.point_compression import decompress_G1, decompress_G2
from py_ecc.optimized_bls12_381 import G2, pairing, multiply, curve_order, is_inf, neg, final_exponentiate, FQ12

CHAIN="52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
PK="83cf0f2896adee7eb8b5f01fcad3912212c437e0073e911fb90022d3e760183c8c4b450b6a0a6c3ac6a5776a2d1064510d1fec758c921cc22b0e17e63aaf4bcb5ed66304de9cf809bd274ca73bab4af5a6e9c76a4bc09e76eae8991ef5ece45a"
GENESIS=1692803367; PERIOD=3
DST=b"BLS_SIG_BLS12381G1_XMD:SHA-256_SSWU_RO_NUL_"
TSA="https://freetsa.org"
PINS={"tsa.crt":"8bfb0305bb64e2571ca507552ef3245cb1c2fee8728e0ff8689225081ea13467","cacert.pem":"2151b61137ffa86bf664691ba67e7da0b19f98c758e3d228d5d8ebf27e044438"}
RELAY="https://api.drand.sh"
def require(c,msg):
    if not c:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def write(p,x):p.write_bytes(canon(x)+b"\n")
def get(url,data=None):
    req=urllib.request.Request(url,data=data,headers={"User-Agent":"AIFC-SNAP-pilot/1","Content-Type":"application/timestamp-query"} if data is not None else {"User-Agent":"AIFC-SNAP-pilot/1"})
    with urllib.request.urlopen(req,timeout=20) as r:
        b=r.read(2_000_001);require(len(b)<=2_000_000,"oversize response");return b
def openssl(*args):
    return subprocess.run(["openssl",*map(str,args)],check=True,capture_output=True,text=True).stdout
def timestamp(root,name):
    p=root/name;query=root/(name+".tsq");reply=root/(name+".tsr")
    openssl("ts","-query","-data",p,"-sha256","-cert","-out",query)
    reply.write_bytes(get(TSA+"/tsr",query.read_bytes()))
    return verify_stamp(root,name)
def verify_stamp(root,name):
    p=root/name;query=root/(name+".tsq");reply=root/(name+".tsr")
    for n,pin in PINS.items():require(sha((root/n).read_bytes())==pin,"TSA certificate pin mismatch "+n)
    common=["-in",reply,"-CAfile",root/"cacert.pem","-untrusted",root/"tsa.crt"]
    openssl("ts","-verify","-queryfile",query,*common)
    openssl("ts","-verify","-data",p,*common)
    txt=openssl("ts","-reply","-in",reply,"-text")
    m=re.search(r"^Time stamp: (.+)$",txt,re.M);require(m is not None,"missing signed timestamp")
    return int(dt.datetime.strptime(m.group(1).strip(),"%b %d %H:%M:%S %Y GMT").replace(tzinfo=dt.timezone.utc).timestamp())
def verify_beacon(obj,r):
    require(type(r) is int and 0<r<2**64 and type(obj.get("round")) is int and obj["round"]==r,"wrong round")
    sig=obj["signature"];value=obj["randomness"]
    require(re.fullmatch("[0-9a-f]{96}",sig) and re.fullmatch("[0-9a-f]{64}",value),"noncanonical hex")
    require(sha(bytes.fromhex(sig))==value,"randomness hash mismatch")
    s=decompress_G1(int(sig,16));p=decompress_G2((int(PK[:96],16),int(PK[96:],16)))
    require(not is_inf(s) and not is_inf(p) and is_inf(multiply(s,curve_order)) and is_inf(multiply(p,curve_order)),"invalid subgroup")
    h=hash_to_G1(hashlib.sha256(r.to_bytes(8,"big")).digest(),DST,hashlib.sha256)
    require(final_exponentiate(pairing(G2,s,final_exponentiate=False)*pairing(neg(p),h,final_exponentiate=False))==FQ12.one(),"invalid BLS signature")
    return bytes.fromhex(value)
def schedule(r):return GENESIS+(r-1)*PERIOD
def read(root,n):
    raw=(root/n).read_bytes();obj=json.loads(raw);require(raw==canon(obj)+b"\n","noncanonical manifest "+n);return obj
def verify(root):
    plan=read(root,"plan.json");candidate=read(root,"candidate.json")
    require(plan["schema"]=="SNAP!/pilot/v1" and plan["chain"]==CHAIN and plan["K"]==1 and plan["derivation"]=="IDENTITY_DRAND_RANDOMNESS_32_BYTES","plan mismatch")
    r=plan["round"];pt=verify_stamp(root,"plan.json");ct=verify_stamp(root,"candidate.json")
    require(candidate["plan_sha256"]==sha((root/"plan.json").read_bytes()),"plan binding")
    require(candidate["plan_stamp_sha256"]==sha((root/"plan.json.tsr").read_bytes()),"plan receipt binding")
    require(pt<=ct and ct+30<=schedule(r),"timestamp order or margin")
    require(candidate["candidate"]==sha(b"SNAP! CONTROL ONLY\x00"+(root/"plan.json").read_bytes()+(root/"plan.json.tsr").read_bytes()),"control candidate mismatch")
    target=verify_beacon(json.loads((root/"beacon.json").read_bytes()),r)
    return {"name":"SNAP!","round":r,"plan_timestamp":pt,"candidate_timestamp":ct,"scheduled_round":schedule(r),"margin_seconds":schedule(r)-ct,"source_signature_verified":True,"timestamp_verified":True,"exact_match":target.hex()==candidate["candidate"],"candidate_kind":"DETERMINISTIC_CONTROL_NOT_TACHYON","witness_count":1,"external_quorum":False,"entropy_certified":False,"terminal_grade":"NOT_ADMITTED","unresolved":["single external TSA, no independent quorum or global ledger","drand threshold computational assumptions and possible early signing not established by signature","historical key lifecycle, external ratification and independent verifier incomplete"]}
def pilot(root):
    root.mkdir(parents=True,exist_ok=False)
    for n,pin in PINS.items():
        v=get(TSA+"/files/"+n);require(sha(v)==pin,"certificate pin mismatch");(root/n).write_bytes(v)
    # Fixed event before candidate generation; never replace it after a failure.
    r=(int(time.time())+120-GENESIS+PERIOD-1)//PERIOD+1
    plan={"schema":"SNAP!/pilot/v1","chain":CHAIN,"round":r,"K":1,"derivation":"IDENTITY_DRAND_RANDOMNESS_32_BYTES","run":os.environ.get("GITHUB_RUN_ID","local"),"attempt":os.environ.get("GITHUB_RUN_ATTEMPT","0"),"candidate_method":"DETERMINISTIC_CONTROL"}
    write(root/"plan.json",plan);pt=timestamp(root,"plan.json")
    candidate={"plan_sha256":sha((root/"plan.json").read_bytes()),"plan_stamp_sha256":sha((root/"plan.json.tsr").read_bytes()),"candidate":sha(b"SNAP! CONTROL ONLY\x00"+(root/"plan.json").read_bytes()+(root/"plan.json.tsr").read_bytes())}
    write(root/"candidate.json",candidate);ct=timestamp(root,"candidate.json")
    require(pt<=ct and ct+30<=schedule(r),"missed fixed round cutoff")
    # Never query latest; fetch only the predetermined round after its scheduled time.
    time.sleep(max(0,schedule(r)+5-time.time()))
    raw=get(RELAY+"/"+CHAIN+"/public/"+str(r));(root/"beacon.json").write_bytes(raw)
    result=verify(root)
    # Fail-closed adversarial checks on the real response and real timestamp.
    obj=json.loads(raw);checks={}
    for n,bad,rr in [("wrong_round",obj,r+1),("wrong_randomness",dict(obj,randomness="00"*32),r),("wrong_signature",dict(obj,signature="00"*48,randomness=sha(bytes(48))),r)]:
        try:verify_beacon(bad,rr);checks[n]=False
        except Exception:checks[n]=True
    p=root/"candidate.json";original=p.read_bytes()
    try:
        p.write_bytes(original+b" ")
        try:verify_stamp(root,"candidate.json");checks["tampered_candidate"]=False
        except Exception:checks["tampered_candidate"]=True
    finally:p.write_bytes(original)
    require(all(checks.values()),"adversarial test failed")
    result["checks"]=checks;write(root/"result.json",result);print("SNAP_RESULT="+json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":
    root=Path(sys.argv[2])
    if sys.argv[1]=="pilot":pilot(root)
    elif sys.argv[1]=="verify":print(json.dumps(verify(root),sort_keys=True))
    else:raise ValueError("unknown command")
