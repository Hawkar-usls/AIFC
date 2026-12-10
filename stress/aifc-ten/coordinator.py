"""Coordinator only: blind inputs, reference differential exam, original EGO/SNAP/RUBICON review."""
import hashlib,itertools,json,os,pathlib,random,sys,subprocess,time
ROOT=pathlib.Path(__file__).resolve().parents[2]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n")
def records(path):return [json.loads(x) for x in path.read_text().splitlines()]
def req(b,m):
    if not b:raise ValueError(m)
STATES=[None,"CREATED","PRE_RETURN_FROZEN","QUORUM_CERTIFIED","TARGET_ARMED","TARGET_OBSERVED","VERIFIED","TERMINAL"]
SUB=[None,"COMPLETED_HIT","COMPLETED_MISS","INVALIDATED_EVIDENCE","ABORTED_PRE_FREEZE","ABORTED_POST_FREEZE_PRE_TARGET","ABORTED_POST_TARGET_PRE_VERIFY","ABORTED_RECOVERY_FAILURE","UNKNOWN"]
def corpus(shard):
    rows=[]
    def add(k,x):rows.append({"kind":k,"input":x})
    for s in ['{}',' {"z":0,"a":1} ','{"a":1,"a":2}','{"a":1,"\\u0061":2}','{"\\ud83d\\ude00":1,"\\ue000":2}','{"2":"x","10":"y"}','"e\\u0301"','"\\ud800"','"\\udfff"','"é"','\ufeff{}','1.0','1e0','-0','9007199254740991','9007199254740992','-9007199254740992','[true,false,null,0]','[1,]','{"a":0,}','"\x01"','"\\u0001"','{} \n','{"__proto__":0,"constructor":1}', '"\\/"','"\\u2028"','"\\u2029"','NaN','Infinity','true false']:add("json",s)
    for n,d in itertools.product(["0","1","2","01","-1","+1","1\n","１",None,1,"9"*80],["0","1","2","4","01","1\n",None,1,"9"*80]):
        for flag in (True,False):add("rational",{"numerator_dec":n,"denominator_dec":d,"canonical_reduced":flag})
    for n in range(0,9):
        for f in range(-1,n+1):
            for q in range(0,n+2):add("quorum",{"n":n,"f":f,"q":q})
    for a,b,t in itertools.product(STATES,STATES,SUB):add("transition",{"from":a,"to":b,"terminal":t})
    rng=random.Random(2026121000+shard)
    for i in range(600):
        mode=i%3
        if mode==0:
            pairs=[(rng.choice(["a","é","😀","𐀀","\ue000","10","2","x\n","\\"])+str(j),rng.choice([None,True,False,rng.randint(-9007199254740991,9007199254740991),["é",1]])) for j in range(rng.randrange(1,9))]
            rng.shuffle(pairs);s=json.dumps(dict(pairs),ensure_ascii=bool(rng.randrange(2)),separators=(",",":") if i%2 else (", ",": "))
            if i%11==0:s=s[:-1]+',"x":1,"x":2}'
            add("json",s)
        elif mode==1:
            n=rng.randrange(0,10**45);d=rng.randrange(1,10**45);add("rational",{"numerator_dec":str(n),"denominator_dec":str(d),"canonical_reduced":bool(i%7)})
        else:
            add("quorum",{"n":rng.randrange(1,9),"f":rng.randrange(-1,9),"q":rng.randrange(0,10)})
    common=len(rows)-600
    for i,r in enumerate(rows):r["id"]=("common" if i<common else f"shard-{shard}")+f"-{i:05d}"
    return rows
def prepare(out):
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(ROOT/"spawnch/tools"))
    from spawnch_poroelastic_r11 import trajectory
    plan=trajectory(tiers=(2,5,10),cycles=1)
    req(max(n for _,_,n in plan)==10,"SPAWNCH")
    manifest={"run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"spawnch_trajectory":plan,"jobs":10,"input_only":True,"files":{}}
    for i in range(1,11):
        p=out/f"input-{i}.jsonl";p.write_text("".join(json.dumps(r,ensure_ascii=True,separators=(",",":"))+"\n" for r in corpus(i)))
        manifest["files"][p.name]={"sha256":sha(p.read_bytes()),"count":len(records(p))}
    dump(out/"manifest.json",manifest)
def expected(r,table):
    from canonical import loads_strict,canonical_json_bytes,raw_evidence_hash
    from frontier import validate_canonical_rational
    k,x=r["kind"],r["input"]
    if k=="json":
        try:
            b=canonical_json_bytes(loads_strict(x));return {"ok":True,"canonical_hex":b.hex(),"stored":b==x.encode("utf8"),"hash":raw_evidence_hash(b)}
        except (ValueError,UnicodeError):return {"ok":False}
    if k=="rational":
        res,_=validate_canonical_rational(x);return {"ok":res.ok}
    if k=="quorum":
        n,f,q=(x[k] for k in ("n","f","q"));return {"ok":1<=n<=8 and 0<=f<n and 1<=q<=n and 2*q>n+f}
    if k=="transition":
        a,b,t=x["from"],x["to"],x["terminal"]
        return {"ok":(t in table["terminal_subtypes_by_state"].get(a,[]) if b=="TERMINAL" else t is None and [a,b] in table["normal_transitions"])}
    raise ValueError(k)
def compare(inp,results,out):
    out.mkdir(parents=True,exist_ok=False);m=json.loads((inp/"manifest.json").read_text())
    for k in ("run","attempt","head"):req(m[k]==os.environ[{"run":"GITHUB_RUN_ID","attempt":"GITHUB_RUN_ATTEMPT","head":"GITHUB_SHA"}[k]],"RUN_BINDING")
    sys.path.insert(0,str(ROOT/"reference/verifier"));sys.path.insert(0,str(ROOT/"ego/research/ego"));sys.path.insert(0,str(ROOT/"snap/tools"))
    import critic,snap_r3_bound
    table=json.loads((ROOT/"conformance/state-machine-v1.json").read_text())
    deviations=[];workers=[];common={};cross=[];total=0;missing=[]
    for i in range(1,11):
        p=inp/f"input-{i}.jsonl";raw=p.read_bytes();req(sha(raw)==m["files"][p.name]["sha256"],"INPUT_SHA")
        d=results/f"worker-{i}";f=d/"output.jsonl";receipt=d/"receipt.json"
        if not f.is_file() or not receipt.is_file():missing.append(i);continue
        info=json.loads(receipt.read_text());req(info["worker"]==i and info["input_sha256"]==sha(raw) and info["output_sha256"]==sha(f.read_bytes()) and info["run"]==m["run"] and info["head"]==m["head"],"WORKER_RECEIPT")
        data=records(p);observed=records(f);req([r["id"] for r in data]==[r["id"] for r in observed],"RESULT_COMPLETENESS")
        n=0
        for a,b in zip(data,observed):
            exp=expected(a,table);got=b["result"]
            if exp!=got:
                n+=1;deviations.append({"worker":i,"case":a,"reference":exp,"alternative":got})
            if a["id"].startswith("common"):
                if a["id"] in common and common[a["id"]]["result"]!=got:cross.append({"case":a,"first":common[a["id"]],"worker":i,"result":got})
                else:common.setdefault(a["id"],{"worker":i,"result":got})
        total+=len(data);workers.append(dict(info,cases=len(data),disagreements=n))
    dump(out/"disagreements.json",deviations);dump(out/"cross-runner.json",cross)
    report={"schema":"janus.aifc.ten-runner-stress.v1","run":m["run"],"attempt":m["attempt"],"head":m["head"],"workers":workers,"missing_workers":missing,"total_cases":total,"reference_disagreements":len(deviations),"cross_runner_disagreements":len(cross),"scope":["canonical parsing/bytes","canonical rational","quorum safety n<=8","state transition table"],"reference_scope":{"json_rational":"actual Verifier A","quorum_transition":"published formula/state-machine table, not full A replay"},"distinct_alternative_codebases":2,"original_spawnch_trajectory":m["spawnch_trajectory"],"armored_checkout":"alternative worker files only; no reference or expected answers in checkout","external_independence":False,"scientific_status":"HOLD","implementation_b":"NOT_ESTABLISHED","gs_delta":0,"paid_calls":0}
    dump(out/"metrics.json",report)
    ego=critic.review(m["head"],{"SCIENTIFIC_FALSIFICATION":{"verdict":"FAIL" if deviations or cross or missing else "PASS","receipt_sha256":sha((out/"metrics.json").read_bytes()),"change_sha":m["head"]}})
    dump(out/"ego.json",ego);dump(out/"snap.json",snap_r3_bound.report(256,0,1,1))
    # Original RUBICON proposal queue, not code generation or automatic promotion.
    candidates=[{"key":sha(json.dumps(d,sort_keys=True).encode()),"mechanism_id":"AIFC."+d["case"]["kind"],"organ":"AIFC","template":"counterexample-revision"} for d in deviations[:20]]
    js="const r=require('./spawnch/tools/rubicon_builder_r1.cjs');let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',()=>console.log(JSON.stringify(r.nextRubiconCycle(JSON.parse(s),[],3))))"
    q=subprocess.run(["node","-e",js],cwd=ROOT,input=json.dumps({"status":"COMPILED_PROPOSALS","candidates":candidates}),text=True,capture_output=True,check=True,timeout=10)
    dump(out/"rubicon.json",json.loads(q.stdout))
    report["status"]="HOLD_MISSING_WORKERS" if missing else "COUNTEREXAMPLES_FOUND" if deviations or cross else "INTERNAL_SUBGATE_AGREEMENT"
    report["files"]={p.name:sha(p.read_bytes()) for p in out.glob("*.json")};dump(out/"exam.json",report)
    print("TEN_RUNNER_EXAM",report["status"],total,len(deviations),len(cross),missing)
if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(pathlib.Path(sys.argv[2]))
    else:compare(*map(pathlib.Path,sys.argv[2:]))
