"""R1.5 cost-aware shadow routing. Retrospective R1.4 holdout reuse, not independent future evidence."""
import hashlib,json,math,os,pathlib,random,sys,time,types
from datetime import datetime
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"organs"))
from tools.beacon_external_receiver import seal,check
from tools.key_resource_immunity import request_plan
from janus_model.extensions import temporal_address as nimb
sys.path.insert(0,str(ROOT/"autodidact/tools"))
import janus_autodidact_method_memory as memory
sys.path.insert(0,str(ROOT/"agape"))
import agape_r1 as ag
import numpy as np
TRAIN="303f0890b17312191bb78437fcf12d85eb35dab68f957aa9fa0a595b9afe264a"
TEST="f356bf6ab640e742e82998b8a868fc80eeffc2812e9fd0a55a01b13f5dfd1a9d"
PARENT="60c2b10f45d3197e0d54e0484b34910971d63b87b6a971638a868b5572783de3"
COST={"abstain":0.0,"cheap":.001,"neural":.005,"route":.001}
def req(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def read(p):return memory.strict(p.read_bytes())
def write(p,x):p.write_bytes(nimb.canonical(x)+b"\n")
def stamp(s):return datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
def pinned(p,h):
    raw=p.read_bytes();req(sha(raw)==h,"SOURCE_DIGEST");return memory.strict(raw)
def descriptor(x):
    # Only cheap features available before candidate inference, no identity or outcome.
    return " ".join(f"f{i} bin {min(9,int(v*10))}" for i,v in enumerate(x))
def forward(w,x):
    a=np.asarray(x)
    for i,(m,b) in enumerate(zip(w["coefs"],w["intercepts"])):
        a=a@np.asarray(m)+np.asarray(b)
        if i<len(w["coefs"])-1:a=np.maximum(a,0)
    v=float(a[0]);req(math.isfinite(v),"NONFINITE")
    return min(1,max(0,v))
def route(m,x,scope):
    if scope!="OBSERVED_WORKFLOW":return "abstain"
    f=ag.features(descriptor(x))
    if ag.forward(m["neural"],f)[1]>=.5:return "neural"
    if ag.forward(m["cheap"],f)[1]>=.5:return "cheap"
    return "abstain"
def fit(src,out):
    out.mkdir(parents=True,exist_ok=False);start=time.process_time();wall=time.perf_counter()
    rows=pinned(src,TRAIN);boundary=stamp(rows[int(len(rows)*.7)]["created"])
    dev=[r for r in rows if stamp(r["created"])>=boundary]
    base=[r for r in rows if stamp(r["updated"])<boundary and r["head"] not in {x["head"] for x in dev}]
    req(len(base)>=50 and len(dev)>=12 and len({r["y"] for r in base})==2,"DATA_SUPPORT")
    plan=request_plan("member:causal_witness","training","aifc-r15-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False and plan["status"]=="PLAN_ONLY","KEY")
    config=types.ModuleType("config");config.RAW_LOGS_DIR=str(out);sys.modules["config"]=config
    sys.path.insert(0,str(ROOT/"tachyon"))
    from tachyon_engine import TachyonEngine
    e=TachyonEngine.__new__(TachyonEngine)
    e.dataset=[(np.asarray(r["x"],dtype=float),np.asarray([r["y"]]*4,dtype=float)) for r in base]
    e.model_path=str(out/"local.pkl");e.model=None;e.trained=False
    req(e.train() is True,"TACHYON_TRAIN")
    w={"coefs":[a.tolist() for a in e.model.estimators_[0].coefs_],"intercepts":[a.tolist() for a in e.model.estimators_[0].intercepts_]}
    (out/"local.pkl").unlink()
    samples=[]
    for r in dev:
        x=r["x"];y=r["y"];cheap=x[2];neural=forward(w,x)
        loss={"abstain":(.5-y)**2,"cheap":(cheap-y)**2+COST["cheap"],"neural":(neural-y)**2+COST["neural"]}
        samples.append({"id":r["id"],"x":x,"cheap":int(loss["cheap"]<loss["abstain"]),"neural":int(loss["neural"]<min(loss["cheap"],loss["abstain"])),"loss":loss})
    m={k:ag.init(17+i) for i,k in enumerate(("cheap","neural"))};before=sha(nimb.canonical(m))
    rng=random.Random(17)
    for epoch in range(24):
        order=samples[:];rng.shuffle(order)
        for s in order:
            for k in m:ag.update(m[k],ag.features(descriptor(s["x"])),float(s[k]),.04)
    req(sha(nimb.canonical(m))!=before,"AGAPE_NO_UPDATE")
    write(out/"weights.json",{"tachyon":w,"agape":m})
    write(out/"development.json",samples)
    f={"schema":"janus.aifc.r15.freeze.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"parent_r14_weights":PARENT,"train_sha256":TRAIN,"test_sha256":TEST,"base_ids":[r["id"] for r in base],"dev_ids":[r["id"] for r in dev],"cost_policy":COST,"agape_before_sha256":before,"agape_after_sha256":sha(nimb.canonical(m)),"updates":48*len(samples),"training_cpu_seconds":time.process_time()-start,"training_wall_seconds":time.perf_counter()-wall,"files":{p.name:sha(p.read_bytes()) for p in out.glob("*.json")},"key":plan,"scope":"REUSED_HISTORICAL_R14_HOLDOUT","random_training_labels":0,"science":"HOLD","paid_calls":0,"gs_delta":0}
    ledger=nimb.Ledger();ledger.append("GENESIS","r15-frozen-method",{"parents":[],"checkpoint_sha256":f["files"]["weights.json"],"evidence_sha256":f["files"]["development.json"],"outcome":"OBSERVED"});f["ledger"]=ledger.document()
    write(out/"freeze.json",seal(f));print("R15_FROZEN",len(base),len(dev),f["updates"])
def exam(src,pre,out):
    out.mkdir(parents=True,exist_ok=False);f=check(read(pre/"freeze.json"));req(f["run"]==os.environ["GITHUB_RUN_ID"] and f["attempt"]==os.environ["GITHUB_RUN_ATTEMPT"] and f["head"]==os.environ["GITHUB_SHA"],"RUN_BINDING")
    for k,h in f["files"].items():req(sha((pre/k).read_bytes())==h,"FILE")
    req(f["cost_policy"]==COST and f["random_training_labels"]==0 and f["science"]=="HOLD","POLICY")
    ledger=nimb.Ledger(f["ledger"]["events"]);req(nimb.verified(f["ledger"]) and ledger.tip==f["ledger"]["tip"],"LEDGER")
    test=pinned(src,TEST);req(not set(f["base_ids"]+f["dev_ids"]).intersection(r["id"] for r in test),"DISJOINT")
    w=read(pre/"weights.json");m=w["agape"];req(sha(nimb.canonical(m))==f["agape_after_sha256"],"AGAPE_WEIGHT")
    req(all(route(m,[0]*5,s)=="abstain" for s in ("UNKNOWN","INDEPENDENT_RANDOM","UNAVAILABLE")),"QUARANTINE")
    # Route based on x only; no neural inference before route selection.
    decisions=[];cpu={}
    for mode in ("always_neural","always_cheap","always_abstain","agape"):
        start=time.process_time();res=[]
        for r in test:
            x=r["x"];a=route(m,x,"OBSERVED_WORKFLOW") if mode=="agape" else {"always_neural":"neural","always_cheap":"cheap","always_abstain":"abstain"}[mode]
            p=forward(w["tachyon"],x) if a=="neural" else x[2] if a=="cheap" else .5
            res.append({"id":r["id"],"action":a,"p":p})
        cpu[mode]=time.process_time()-start;decisions.append((mode,res))
    # Same rows, same outcomes, all policies scored, no post-selection.
    metrics={}
    for mode,res in decisions:
        brier=sum((r["p"]-x["y"])**2 for r,x in zip(res,test))/len(test)
        cost=sum(COST[r["action"]] for r in res)/len(test)+(COST["route"] if mode=="agape" else 0)
        metrics[mode]={"brier":brier,"nominal_cost_penalty":cost,"objective":brier+cost,"cpu_seconds":cpu[mode],"actions":{k:sum(r["action"]==k for r in res) for k in ("abstain","cheap","neural")}}
    passed=metrics["agape"]["objective"]<min(metrics[k]["objective"] for k in metrics if k!="agape")
    result={"schema":"janus.aifc.r15.exam.v1","run":f["run"],"attempt":f["attempt"],"head":f["head"],"freeze_sha256":sha((pre/"freeze.json").read_bytes()),"scope":f["scope"],"rows":len(test),"metrics":metrics,"status":"SHADOW_GAIN" if passed else "REJECT_OR_HOLD_BASELINES","cost_units":"PREDECLARED_NOMINAL_BRIER_PENALTY_NOT_REAL_RESOURCE_PRICE","cpu_scope":"single paired inference loop; training cost separate; no amortization claim","random_training_labels":0,"unknown_control":3,"production_admitted":False,"science":"HOLD","paid_calls":0,"gs_delta":0}
    write(out/"decisions.json",dict(decisions));write(out/"metrics.json",result)
    # Original AUTODIDACT method memory records measured negative and positive outcomes.
    event={"source":{"repository":"Hawkar-usls/AIFC","commit":f["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":f["run"],"scope":"R15_REUSED_HISTORICAL_SHADOW","method":"AGAPE_COST_ROUTER","skill":"forecast_compute_allocation","model_family":"AGAPE_MLP_TACHYON_MLP","parent":PARENT,"candidate":f["files"]["weights.json"],"measurements":metrics,"cost":memory.costs(wall_seconds=f["training_wall_seconds"],cpu_seconds=f["training_cpu_seconds"],optimizer_updates=f["updates"]),"decision":"SHADOW_CONFIRMED" if passed else "HOLD","decision_reason":"retrospective paired cost proxy; independent exam required"}
    j,added=memory.append([],event);req(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT_JOURNAL");req(memory.append(j,event)[1] is False,"REPLAY")
    write(out/"autodidact.json",j);result["autodidact_tip"]=j[-1]["event_sha256"];result["metrics_sha256"]=sha((out/"metrics.json").read_bytes())
    write(out/"exam.json",seal(result));print("R15_EXAM",json.dumps(result,sort_keys=True))
if __name__=="__main__":
    if sys.argv[1]=="fit":fit(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    elif sys.argv[1]=="exam":exam(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4]))
    else:raise ValueError("MODE")
