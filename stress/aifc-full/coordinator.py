"""Freeze fixture-only corpus, then compare results and replay actual AIFC fixture."""
import copy,hashlib,json,os,pathlib,random,subprocess,sys,tempfile,itertools,shutil
from fractions import Fraction
ROOT=pathlib.Path(__file__).resolve().parents[2]
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,x):p.write_bytes(canon(x)+b"\n")
def rows(p):return [json.loads(l) for l in p.read_text().splitlines()]
def req(x,m):
    if not x:raise ValueError(m)
def rat(x):return [str(x.numerator),str(x.denominator)]
def sign(msg):
    # RFC test key, public fixture only. Never a real witness.
    seed="9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/"key").write_bytes(bytes.fromhex("302e020100300506032b657004220420"+seed));(p/"message").write_bytes(msg)
        s=subprocess.check_output(["openssl","pkeyutl","-sign","-keyform","DER","-inkey",str(p/"key"),"-rawin","-in",str(p/"message")])
    return {"key":"d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a","message":msg.hex(),"signature":s.hex()}
def ledger(payloads):
    events=[];head="0"*64
    for i,b in enumerate(payloads):
        e={"index":i,"id":"event-"+str(i),"previous":head,"payload":b.hex(),"payload_hash":sha(b)}
        events.append(e);head=sha(b"AIFC-STRESS:EVENT:v1\0"+canon(e))
    c={"count":len(events),"head":head};proof=sign(canon(c))
    return {"events":events,"trusted_head":head,"trusted_key":proof["key"],"checkpoint":dict(c,proof=proof)}
def corpus():
    data=[];expected={}
    def add(k,x,y=None):
        id=f"{k}-{len(data):05d}";data.append({"id":id,"kind":k,"input":x})
        if y is not None:expected[id]=y
    for i in range(12):
        s=sign(b"test fixture "+str(i).encode());add("ed25519",s,{"ok":True})
        for field in ("message","signature","key"):
            t=copy.deepcopy(s);b=bytearray.fromhex(t[field]);b[0]^=1;t[field]=b.hex();add("ed25519",t,{"ok":False})
    def dag(edges,z=(),forbidden=()):return {"nodes":["a","b","c","d","e"],"edges":edges,"a":"a","b":"b","z":list(z),"forbidden":list(forbidden)}
    motifs=[(dag([["a","c"],["c","b"]]),False),(dag([["a","c"],["c","b"]],["c"]),True),(dag([["c","a"],["c","b"]]),False),(dag([["c","a"],["c","b"]],["c"]),True),(dag([["a","c"],["b","c"]]),True),(dag([["a","c"],["b","c"]],["c"]),False),(dag([["a","c"],["b","c"],["c","d"]],["d"]),False)]
    for x,y in motifs:add("dag",x,{"ok":True,"separated":y})
    for x in [dag([["a","b"],["b","a"]]),dag([["a","missing"]]),dag([["a","c"],["b","c"]],["c"],["c"])]:add("dag",x,{"ok":False})
    rng=random.Random(20261210)
    for _ in range(400):
        v=list("abcde");rng.shuffle(v);es=[[a,b] for i,a in enumerate(v) for b in v[i+1:] if rng.random()<.45];z=[n for n in "cde" if rng.random()<.45]
        add("dag",dag(es,z))
    for n in range(2,10):
        l=ledger([f"event {i}".encode() for i in range(n)]);add("ledger",l,{"ok":True})
        old=ledger([f"event {i}".encode() for i in range(n-1)]);old["trusted_head"]=l["trusted_head"];add("ledger",old,{"ok":False})
        for action in ("duplicate","mutate","reorder","wrong_anchor","sig"):
            t=copy.deepcopy(l)
            if action=="duplicate":t["events"].append(t["events"][0])
            if action=="mutate":t["events"][0]["payload"]="00"
            if action=="reorder":t["events"][0],t["events"][1]=t["events"][1],t["events"][0]
            if action=="wrong_anchor":t["trusted_head"]="f"*64
            if action=="sig":t["checkpoint"]["proof"]["signature"]="00"*64
            add("ledger",t,{"ok":False})
    for p,k in itertools.product([Fraction(0),Fraction(1),Fraction(1,2),Fraction(1,2**256),Fraction(1,3),Fraction(2,7)],[1,2,3,5,256,1000000]):
        add("entropy",{"p":rat(p),"k":k},{"ok":True,"cap":rat(min(Fraction(1),k*p)),"admission":False})
    for p in [["2","4"],["01","2"],["0","0"],["2","1"],["1","-3"]]:add("entropy",{"p":p,"k":1},{"ok":False})
    for _ in range(300):
        steps=[];e=peak=Fraction(1)
        for j in range(rng.randrange(1,10)):
            a=rng.choice([Fraction(1,2),Fraction(1,3),Fraction(1),Fraction(1,7)]);l=rng.choice([Fraction(0),Fraction(1),Fraction(1,3),Fraction(1,2)]);h=rng.randrange(2)
            steps.append([rat(a),rat(l),h]);e*=1-l+l*h/a;peak=max(peak,e)
        add("eprocess",{"steps":steps},{"ok":True,"e":rat(e),"peak":rat(peak)})
    add("eprocess",{"steps":[[["0","1"],["1","2"],1]]},{"ok":False,"zero_cap_hit":True})
    # Zero-cap misses intentionally omitted pending exact policy interpretation.
    d=motifs[4][0];e={"p":["1","2"],"k":1};s={"steps":[[["1","2"],["1","2"],0]]}
    bind=canon({k:sha(canon(v)) for k,v in (("dag",d),("entropy",e),("eprocess",s))})
    c={"dag":d,"entropy":e,"eprocess":s,"ledger":ledger([b"created",b"freeze",bind])}
    add("chain",c,{"ok":True,"admission":False})
    for k in ("dag","entropy","eprocess","ledger"):
        t=copy.deepcopy(c)
        if k=="dag":t[k]["z"]=["c"]
        if k=="entropy":t[k]["k"]=2
        if k=="eprocess":t[k]["steps"][0][2]=1
        if k=="ledger":t[k]["events"].pop()
        add("chain",t,{"ok":False,"admission":False})
    return data,expected
def prepare(out):
    out.mkdir(parents=True,exist_ok=False);data,expected=corpus()
    sys.path.insert(0,str(ROOT/"spawnch/tools"));from spawnch_poroelastic_r11 import trajectory
    plan=trajectory(tiers=(2,5,10),cycles=1);req(max(x[2] for x in plan)==10,"SPAWNCH")
    m={"run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"spawnch":plan,"files":{}}
    for i in range(1,11):
        p=out/f"input-{i}.jsonl";d=data[:];random.Random(i).shuffle(d);p.write_bytes(b"".join(canon(x)+b"\n" for x in d));m["files"][p.name]={"sha256":sha(p.read_bytes()),"count":len(d)}
    dump(out/"manifest.json",m)
    # Separate artifact: expected answers NOT included in any worker download.
    dump(out.parent/"expected.json",expected)
def compare(inp,res,out):
    out.mkdir(parents=True,exist_ok=False);m=json.loads((inp/"manifest.json").read_text());expected=json.loads((inp.parent/"expected.json").read_text())
    req(all(m[k]==os.environ[{"run":"GITHUB_RUN_ID","attempt":"GITHUB_RUN_ATTEMPT","head":"GITHUB_SHA"}[k]] for k in ("run","attempt","head")),"RUN")
    dev=[];cross=[];common={};workers=[];missing=[];counts={};total=0
    for i in range(1,11):
        p=inp/f"input-{i}.jsonl";req(sha(p.read_bytes())==m["files"][p.name]["sha256"],"INPUT")
        d=res/f"worker-{i}";f=d/"output.jsonl";rp=d/"receipt.json"
        if not f.is_file() or not rp.is_file():missing.append(i);continue
        w=json.loads(rp.read_text());req(w["worker"]==i and w["input_sha256"]==sha(p.read_bytes()) and w["output_sha256"]==sha(f.read_bytes()) and w["head"]==m["head"] and w["run"]==m["run"] and w["attempt"]==m["attempt"],"RECEIPT")
        a,b=rows(p),rows(f);req([x["id"] for x in a]==[x["id"] for x in b],"COMPLETE")
        for x,y in zip(a,b):
            k=x["id"];v=y["result"];counts[x["kind"]]=counts.get(x["kind"],0)+1
            if k in expected and expected[k]!=v:dev.append({"worker":i,"case":x,"expected":expected[k],"actual":v})
            if k in common and common[k]["result"]!=v:cross.append({"worker":i,"case":x,"first":common[k],"actual":v})
            else:common.setdefault(k,{"worker":i,"result":v})
        total+=len(a);workers.append(w)
    # Execute original replay suite, not a replacement or a fabricated receipt.
    sys.path.insert(0,str(ROOT/"reference/tests"));sys.path.insert(0,str(ROOT/"reference/verifier"))
    from test_replay import build_fixture
    from replay_engine import verify_replay_manifest
    with tempfile.TemporaryDirectory() as td:
        store,pkg,_=build_fixture(pathlib.Path(td));real=verify_replay_manifest(pkg,store.resolver())
        req(real["terminal_grade"]=="NOT_ADMITTED" and real["fail_open"] is False,"REFERENCE_GRADE")
        dump(out/"original-replay.json",real)
        dump(out/"original-package.json",pkg)
        shutil.copytree(pathlib.Path(td)/"objects",out/"original-store"/"objects")
        dump(out/"original-store"/"index.json",{"schema":"AIFC/evidence-store-index/v1","store_id":"test-store","entries":store.entries})
    suite=subprocess.run([sys.executable,"-m","unittest","discover","-s","reference/tests","-v"],cwd=ROOT,capture_output=True,text=True,timeout=240)
    (out/"original-suite.log").write_text(suite.stdout+suite.stderr)
    sys.path.insert(0,str(ROOT/"ego/research/ego"));sys.path.insert(0,str(ROOT/"snap/tools"));import critic,snap_r3_bound
    dump(out/"disagreements.json",dev);dump(out/"cross-runner.json",cross)
    report={"schema":"janus.aifc.full-protocol-stress.v1","run":m["run"],"attempt":m["attempt"],"head":m["head"],"workers":workers,"missing_workers":missing,"total_cases":total,"unique_cases":len(common),"cases_by_family":counts,"expected_cases":len(expected),"reference_disagreements":len(dev),"cross_runner_disagreements":len(cross),"original_suite_exit":suite.returncode,"original_replay_grade":real["terminal_grade"],"original_replay_gates":real["gate_results"],"scope":"synthetic subgate stress plus actual original structural replay; no full alternative AIFC verifier","distinct_alternative_codebases":2,"scientific_status":"HOLD","external_independence":False,"implementation_b":"NOT_ESTABLISHED","gs_delta":0,"paid_calls":0}
    dump(out/"metrics.json",report)
    dump(out/"ego.json",critic.review(m["head"],{"SCIENTIFIC_FALSIFICATION":{"verdict":"FAIL" if dev or cross or missing or suite.returncode else "PASS","receipt_sha256":sha((out/"metrics.json").read_bytes()),"change_sha":m["head"]}}))
    dump(out/"snap.json",snap_r3_bound.report(256,0,1,1))
    candidates=[{"key":sha(canon(d)),"mechanism_id":"AIFC."+d["case"]["kind"],"organ":"AIFC","template":"counterexample-revision"} for d in (dev+cross)[:20]]
    js="const r=require('./spawnch/tools/rubicon_builder_r1.cjs');let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',()=>console.log(JSON.stringify(r.nextRubiconCycle(JSON.parse(s),[],3))))"
    q=subprocess.run(["node","-e",js],cwd=ROOT,input=json.dumps({"status":"COMPILED_PROPOSALS","candidates":candidates}),text=True,capture_output=True,check=True,timeout=10);dump(out/"rubicon.json",json.loads(q.stdout))
    report["status"]="HOLD_MISSING_WORKERS" if missing else "COUNTEREXAMPLES_FOUND" if dev or cross or suite.returncode else "INTERNAL_SUBGATE_AGREEMENT"
    report["files"]={p.name:sha(p.read_bytes()) for p in out.iterdir() if p.is_file()};dump(out/"exam.json",report)
    print("FULL_PROTOCOL_STRESS",report["status"],total,len(dev),len(cross),suite.returncode)
if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(pathlib.Path(sys.argv[2]))
    else:compare(*map(pathlib.Path,sys.argv[2:]))
