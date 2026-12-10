"""R1.4: historical workflow prediction, controlled intervention, independent-randomness quarantine.
No claim of physical retrocausality, independent attestation or production authority.
"""
import hashlib,json,math,os,pathlib,sys,types,zipfile
from datetime import datetime
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"organs"))
from tools.beacon_external_receiver import seal,check
from tools.conductor_organism_observation import gh_read
from tools.key_resource_immunity import request_plan
from janus_model.extensions import temporal_address as nimb
TERMINAL={"success":0,"failure":1,"timed_out":1}
def req(ok,reason):
    if not ok: raise ValueError(reason)
def sha(x): return hashlib.sha256(x).hexdigest()
def write(p,x): p.write_bytes(nimb.canonical(x)+b"\n")
def t(s): return datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
def collect():
    rows={}; coverage="BOUNDED"
    for page in range(1,7):
        data=gh_read("repos/Hawkar-usls/AIFC/actions/runs?per_page=100&page="+str(page))
        if not isinstance(data,dict) or not isinstance(data.get("workflow_runs"),list):
            coverage="PARTIAL_UNKNOWN"; break
        batch=data["workflow_runs"]
        for x in batch:
            req(x["id"] not in rows,"PAGINATION_MOVED")
            rows[x["id"]]={k:x.get(k) for k in ("id","workflow_id","name","head_sha","created_at","updated_at","status","conclusion","run_attempt","event")}
        if len(batch)<100: break
    return sorted(rows.values(),key=lambda r:(r["created_at"],r["id"])),coverage
def examples(rows,now):
    clean=[r for r in rows if r["status"]=="completed" and r["conclusion"] in TERMINAL and r["run_attempt"]==1 and t(r["updated_at"])<now and t(r["created_at"])<=t(r["updated_at"])]
    result=[]
    for r in clean:
        prior=[z for z in clean if t(z["updated_at"])<t(r["created_at"])]
        same=[z for z in prior if z["workflow_id"]==r["workflow_id"]]
        if len(prior)<8 or len(same)<2: continue
        prior.sort(key=lambda z:(z["updated_at"],z["id"]));same.sort(key=lambda z:(z["updated_at"],z["id"]))
        rate=lambda zs:sum(TERMINAL[z["conclusion"]] for z in zs)/len(zs)
        f=[rate(prior[-20:]),rate(same[-10:]),TERMINAL[same[-1]["conclusion"]],min(1,len(same)/20),min(1,(t(r["created_at"])-t(same[-1]["updated_at"]))/86400)]
        result.append({"id":r["id"],"head":r["head_sha"],"created":r["created_at"],"updated":r["updated_at"],"workflow":r["workflow_id"],"x":f,"y":TERMINAL[r["conclusion"]],"prior_ids":[z["id"] for z in prior[-20:]],"same_ids":[z["id"] for z in same[-10:]]})
    return result
def fit(out):
    out.mkdir(parents=True,exist_ok=False)
    cutoff=datetime.now().astimezone().timestamp()
    plan=request_plan("member:causal_witness","training","aifc-r14-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["status"]=="PLAN_ONLY" and plan["execution_authority"] is False,"KEY")
    rows,coverage=collect(); data=examples(rows,cutoff)
    boundary=t(data[int(len(data)*.7)]["created"]) if len(data)>=10 else cutoff
    test=[x for x in data if t(x["created"])>=boundary]
    test_heads={x["head"] for x in test}
    train=[x for x in data if t(x["updated"])<boundary and x["head"] not in test_heads]
    train_ids={x["id"] for x in train}
    req(not train_ids.intersection(x["id"] for x in test),"SPLIT")
    write(out/"history.json",rows);write(out/"train.json",train);write(out/"test.json",test)
    baseline=sum(x["y"] for x in train)/len(train) if train else .5
    status="HOLD_INSUFFICIENT_DATA";weights=[];pred=[]
    if len(train)>=50 and len(test)>=12 and min(sum(x["y"] for x in train),sum(1-x["y"] for x in train))>=3:
        import numpy as np
        # Original trainer expects config.RAW_LOGS_DIR only; explicit isolated CPU path adapter.
        config=types.ModuleType("config");config.RAW_LOGS_DIR=str(out);sys.modules["config"]=config
        sys.path.insert(0,str(ROOT/"tachyon"))
        from tachyon_engine import TachyonEngine
        engine=TachyonEngine.__new__(TachyonEngine)
        engine.dataset=[(np.asarray(x["x"],dtype=float),np.asarray([x["y"]]*4,dtype=float)) for x in train]
        engine.model_path=str(out/"local.pkl");engine.trained=False;engine.model=None
        req(engine.train() is True,"TACHYON_TRAIN")
        weights=[{"coefs":[a.tolist() for a in m.coefs_],"intercepts":[a.tolist() for a in m.intercepts_]} for m in engine.model.estimators_]
        (out/"local.pkl").unlink()
        for x in test:
            v=float(engine.model.predict(np.asarray([x["x"]]))[0][0]);req(math.isfinite(v),"NONFINITE")
            pred.append({"id":x["id"],"model":min(1,max(0,v)),"frequency":baseline,"persistence":x["x"][2],"workflow_frequency":x["x"][1]})
        status="TRAINED_SHADOW"
    write(out/"weights.json",weights);write(out/"predictions.json",pred)
    # Separate historical null observation from learnable labels. Aggregate, not reconstructed raw bits.
    null={"source":"https://github.com/Hawkar-usls/AIFC/issues/74","exact_matches":0,"bit_agreements":1005,"bits":2048,"training_labels":0,"scope":"HISTORICAL_REPORTED_AGGREGATE_ONLY"}
    source=ROOT/"conformance/distributed-causal-immunity/48405426641/original.zip"
    evidence={"schema":"janus.aifc.r14.freeze.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"status":status,"coverage":coverage,"cutoff":cutoff,"boundary":boundary,"training_rows":len(train),"heldout_rows":len(test),"training_failures":sum(x["y"] for x in train),"excluded_or_unlabelled":len(rows)-len(data),"key":plan,"null_history":null,"random_control":{"count":2048,"probability":.5,"guess":0,"training_labels":0,"source":"FRESH_OS_CSPRNG_LOCAL_CONTROL_NOT_EXTERNAL_WITNESS"},"r13_candidate_zip_sha256":sha(source.read_bytes()),"tachyon_source_sha256":sha((ROOT/"tachyon/tachyon_engine.py").read_bytes()),"files":{p.name:sha(p.read_bytes()) for p in out.glob("*.json")},"paid_calls":0,"gs_delta":0,"scientific_status":"HOLD"}
    ledger=nimb.Ledger();anchor=ledger.append("GENESIS","r14-training",{"parents":[],"checkpoint_sha256":evidence["files"]["weights.json"],"evidence_sha256":evidence["files"]["history.json"],"outcome":"OBSERVED"})
    ledger.append("FORECAST","r14-heldout-freeze",{"anchor":anchor["id"],"target":"r14-evaluation","predicted_sha256":evidence["files"]["predictions.json"],"confidence_ppm":0})
    evidence["ledger"]=ledger.document()
    write(out/"freeze.json",seal(evidence))
    print("R14_FREEZE",status,"train",len(train),"test",len(test),"failures",sum(x["y"] for x in train))
def verify(pre,out):
    out.mkdir(parents=True,exist_ok=False)
    f=check(json.loads((pre/"freeze.json").read_bytes()))
    req(f["run"]==os.environ["GITHUB_RUN_ID"] and f["attempt"]==os.environ["GITHUB_RUN_ATTEMPT"] and f["head"]==os.environ["GITHUB_SHA"],"RUN")
    for k,h in f["files"].items():req(sha((pre/k).read_bytes())==h,"DIGEST")
    rows=json.loads((pre/"history.json").read_bytes());train=json.loads((pre/"train.json").read_bytes());test=json.loads((pre/"test.json").read_bytes());pred=json.loads((pre/"predictions.json").read_bytes())
    data=examples(rows,f["cutoff"]);expected_test=[x for x in data if t(x["created"])>=f["boundary"]]
    expected_train=[x for x in data if t(x["updated"])<f["boundary"] and x["head"] not in {z["head"] for z in expected_test}]
    req(train==expected_train and test==expected_test,"TIME_SPLIT_REPLAY")
    req(f["null_history"]["training_labels"]==f["random_control"]["training_labels"]==0,"RANDOM_QUARANTINE")
    journal=nimb.Ledger(f["ledger"]["events"]);req(nimb.verified(f["ledger"]) and journal.tip==f["ledger"]["tip"],"LEDGER")
    metrics={};status="HOLD_INSUFFICIENT_DATA"
    if f["status"]=="TRAINED_SHADOW":
        req([x["id"] for x in test]==[x["id"] for x in pred],"PREDICTION_BINDING")
        weights=json.loads((pre/"weights.json").read_bytes())
        import numpy as np
        def forward(x):
            a=np.asarray(x)
            for i,(w,b) in enumerate(zip(weights[0]["coefs"],weights[0]["intercepts"])):
                a=a@np.asarray(w)+np.asarray(b)
                if i<len(weights[0]["coefs"])-1:a=np.maximum(a,0)
            return min(1,max(0,float(a[0])))
        for x,p in zip(test,pred):req(abs(forward(x["x"])-p["model"])<1e-9,"WEIGHT_REPLAY")
        for k in ("model","frequency","persistence","workflow_frequency"):
            metrics[k]=sum((p[k]-x["y"])**2 for p,x in zip(pred,test))/len(test)
        status="SHADOW_IMPROVEMENT" if sum(x["y"] for x in test)>=3 and sum(1-x["y"] for x in test)>=3 and metrics["model"]<min(metrics[k] for k in metrics if k!="model") else "REJECT_OR_HOLD_BASELINES"
    # Real byte-level controlled intervention: original archive vs mutation.
    from independent_causal_recovery_r13 import original,SOURCE
    raw=(SOURCE/"original.zip").read_bytes();r=(SOURCE/"candidate-admission.json").read_bytes()
    original(raw,r); rejected=0
    for i in range(32):
        x=bytearray(raw);x[i]^=1
        try:original(bytes(x),r)
        except ValueError:rejected+=1
    req(rejected==32,"MUTATION_GATE")
    # Fresh OS entropy generated only after prior runner's frozen declaration.
    bits=os.urandom(256);matches=2048-sum(x.bit_count() for x in bits)
    (out/"random-control.hex").write_text(bits.hex()+"\n")
    report={"schema":"janus.aifc.r14.exam.v1","run":f["run"],"attempt":f["attempt"],"head":f["head"],"freeze_sha256":sha((pre/"freeze.json").read_bytes()),"status":status,"metrics_brier":metrics,"train":len(train),"test":len(test),"train_failures":sum(x["y"] for x in train),"test_failures":sum(x["y"] for x in test),"controlled_archive_mutations_rejected":rejected,"local_random_matches":matches,"local_random_bits":2048,"random_brier":.25,"random_sha256":sha(bits),"random_training_labels":0,"scientific_status":"HOLD","production_admitted":False,"gs_delta":0,"paid_calls":0}
    # This resolves the frozen evaluation record, not a forecast of future external outcomes.
    state=journal.append("ADVANCE","r14-evaluation",{"parents":[journal.events[0]["id"]],"checkpoint_sha256":f["files"]["weights.json"],"evidence_sha256":nimb.digest(report),"outcome":"OBSERVED"})
    report["ledger"]=journal.document()
    write(out/"exam.json",seal(report))
    print("R14_EXAM",json.dumps({k:v for k,v in report.items() if k!="ledger"},sort_keys=True))
if __name__=="__main__":
    if sys.argv[1]=="fit":fit(pathlib.Path(sys.argv[2]))
    elif sys.argv[1]=="verify":verify(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    else:raise ValueError("MODE")
