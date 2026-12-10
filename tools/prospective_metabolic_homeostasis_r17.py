"""R1.7: freeze forecasts before new real main runs, then resolve without outcome substitution."""
import hashlib,json,math,os,pathlib,sys,time
from datetime import datetime,timezone
from urllib.parse import quote
ROOT=pathlib.Path(__file__).resolve().parents[1]
from adaptive_epistemic_metabolism_r16 import flow,i0,QuotaLedger,Hold,WEIGHTS,stable,ag,route,forward,check,seal,nimb,read,write,req,pinned,request_plan,memory
from tools.conductor_organism_observation import gh_read,read_manifest
sys.path.insert(0,str(ROOT/"ego/research/ego"))
import critic
sys.path.insert(0,str(ROOT/"snap/tools"))
import snap_r3_bound
REPOS=("Hawkar-usls/AIFC","Hawkar-usls/Janus-Demiurge","Hawkar-usls/janus-lapis","Hawkar-usls/Janus_Genesis")
TERMINAL={"success":0,"failure":1,"timed_out":1}
CAP=16
def sha(b):return hashlib.sha256(b).hexdigest()
def ts(s):return datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
def now():return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def history(repo,cut):
    d=gh_read(f"repos/{repo}/actions/runs?branch=main&per_page=100")
    if not isinstance(d,dict) or not isinstance(d.get("workflow_runs"),list):return None
    return sorted([r for r in d["workflow_runs"] if r.get("head_branch")=="main" and r.get("status")=="completed" and r.get("run_attempt")==1 and r.get("conclusion") in TERMINAL and ts(r["updated_at"])<ts(cut)],key=lambda r:(r["updated_at"],r["id"]))
def features(rows,wid,cut):
    same=[r for r in rows if r["workflow_id"]==wid]
    if len(rows)<8 or len(same)<2:return None
    rate=lambda s:sum(TERMINAL[r["conclusion"]] for r in s)/len(s)
    return [rate(rows[-20:]),rate(same[-10:]),TERMINAL[same[-1]["conclusion"]],min(1,len(same)/20),min(1,(ts(cut)-ts(same[-1]["updated_at"]))/86400)]
def freeze(weights_path,out):
    out.mkdir(parents=True,exist_ok=False);w=pinned(weights_path,WEIGHTS);cut=now()
    plan=request_plan("member:causal_witness","evaluation","aifc-r17-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False,"KEY")
    try:
        _,head,digest=read_manifest();top={"head":head,"manifest_sha256":digest,"state":"OBSERVED"}
    except ValueError:top={"state":"UNKNOWN"}
    candidates=[];hist={}
    for repo in REPOS:
        rows=history(repo,cut);hist[repo]=None if rows is None else [{k:r[k] for k in ("id","workflow_id","created_at","updated_at","conclusion","head_sha")} for r in rows]
        if not rows:continue
        for wid in sorted({r["workflow_id"] for r in rows}):
            x=features(rows,wid,cut)
            if x is None:continue
            start=time.process_time_ns();cheap=x[2];cheap_ns=time.process_time_ns()-start
            start=time.process_time_ns();neural=forward(w["tachyon"],x);neural_ns=time.process_time_ns()-start
            candidates.append({"repo":repo,"workflow_id":wid,"x":x,"cheap":cheap,"neural":neural,"cheap_ns":cheap_ns,"neural_ns":neural_ns,"route":"cheap","route_ns":0,"utility_score":None})
    # Escalation budget covers adaptive route evaluations only. Neural comparator is separately metered.
    led=QuotaLedger(out/"quota.sqlite");t=int(time.time());led.observe("local-investigations",CAP,t,t+600,t+600,WEIGHTS,reviewed=True)
    q=[r for r in candidates if not stable(r["x"])];waves=[];feedback=[];pos=0
    while pos<len(q):
        remaining=led.inspect("local-investigations",t)["remaining"];epoch=len(waves)+1
        state={"epoch":epoch,"available":"OBSERVED","quota":remaining,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
        advice=flow.choose(state,feedback);size=advice["suggested_batch"]
        if not size:break
        batch=q[pos:pos+size];pos+=len(batch);res=led.reserve("wave-"+str(epoch),{"local-investigations":len(batch)},t)
        start=time.process_time_ns()
        for r in batch:
            s=time.process_time_ns();r["route"]=route(w["agape"],r["x"],"OBSERVED_WORKFLOW");r["route_ns"]=time.process_time_ns()-s
            r["utility_score"]=ag.forward(w["agape"]["neural"],ag.features(" ".join(f"f{i} bin {min(9,int(v*10))}" for i,v in enumerate(r["x"]))))[1]
        elapsed=time.process_time_ns()-start
        fb={"epoch":epoch,"size":size,"cost":max(size,math.ceil(elapsed/1000)),"useful":None,"status":"UNKNOWN","receipt_sha256":nimb.digest({"epoch":epoch,"reservation":res,"elapsed":elapsed})}
        feedback.append(fb);waves.append({"state":state,"advice":advice,"reservation":res,"feedback":fb,"targets":[[r["repo"],r["workflow_id"]] for r in batch]})
    req(led.inspect("local-investigations",t)["remaining"]==CAP-pos,"ROWAN")
    for r in candidates:r["adaptive"]=r[r["route"]] if r["route"] in ("cheap","neural") else .5
    write(out/"history.json",hist);write(out/"forecasts.json",candidates)
    f={"schema":"janus.aifc.r17.freeze.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"cutoff":cut,"repos":list(REPOS),"target_rule":"FIRST_NEW_MAIN_RUN_PER_ELIGIBLE_WORKFLOW_AFTER_RESOLVER_JOB_START; NO REPLACEMENT; MAX 360 SECONDS","parent_weights":WEIGHTS,"candidate_count":len(candidates),"quota_cap":CAP,"quota_used":pos,"waves":waves,"conductor":top,"key":plan,"files":{k:sha((out/k).read_bytes()) for k in ("history.json","forecasts.json")},"science":"HOLD","gs_delta":0,"paid_calls":0}
    write(out/"freeze.json",seal(f));print("R17_FREEZE",len(candidates),pos,len(waves))
def job_start():
    rid=os.environ["GITHUB_RUN_ID"];attempt=os.environ["GITHUB_RUN_ATTEMPT"]
    d=gh_read(f"repos/Hawkar-usls/AIFC/actions/runs/{rid}/attempts/{attempt}/jobs?per_page=100")
    req(isinstance(d,dict),"JOB_METADATA")
    j=[x for x in d["jobs"] if x["name"]=="resolve" and x.get("started_at")]
    req(len(j)==1,"JOB_START");return j[0]["started_at"]
def resolve(pre,out):
    out.mkdir(parents=True,exist_ok=False);f=check(read(pre/"freeze.json"));req(f["run"]==os.environ["GITHUB_RUN_ID"] and f["attempt"]==os.environ["GITHUB_RUN_ATTEMPT"] and f["head"]==os.environ["GITHUB_SHA"],"RUN")
    for k,h in f["files"].items():req(sha((pre/k).read_bytes())==h,"DIGEST")
    forecasts=read(pre/"forecasts.json");start=job_start();req(ts(start)>ts(f["cutoff"]),"TIME_ORDER")
    # Resolve job starts only after durable precommit job successfully published and read back the exact bytes.
    deadline=time.monotonic()+360;found={};unknown=set();observed={}
    while True:
        for repo in REPOS:
            eligible={r["workflow_id"] for r in forecasts if r["repo"]==repo}
            if not eligible:continue
            d=gh_read(f"repos/{repo}/actions/runs?branch=main&per_page=100&created="+quote(">"+start,safe=""))
            if not isinstance(d,dict) or not isinstance(d.get("workflow_runs"),list) or d.get("total_count",101)>100:
                unknown.add(repo);continue
            unknown.discard(repo)
            for r in sorted(d["workflow_runs"],key=lambda x:(x["created_at"],x["id"])):
                if r["workflow_id"] not in eligible or r["head_branch"]!="main" or ts(r["created_at"])<=ts(start):continue
                k=(repo,r["workflow_id"])
                if k not in found:found[k]=r["id"]
                if r["id"]==found[k]:observed[k]={x:r.get(x) for x in ("id","workflow_id","created_at","updated_at","status","conclusion","run_attempt","head_sha")}
        if time.monotonic()>=deadline:break
        if len(found)==len(forecasts) and all(r["status"]=="completed" for r in observed.values()):break
        time.sleep(30)
    rows=[]
    for p in forecasts:
        k=(p["repo"],p["workflow_id"]);r=observed.get(k);y=None
        if p["repo"] not in unknown and r and r["status"]=="completed" and r["run_attempt"]==1 and r["conclusion"] in TERMINAL:y=TERMINAL[r["conclusion"]]
        rows.append({"forecast":p,"observed":r,"y":y,"status":"RESOLVED" if y is not None else "UNKNOWN"})
    scored=[r for r in rows if r["y"] is not None];metrics={}
    if scored:
        for k in ("cheap","neural","adaptive"):
            metrics[k]={"brier":sum((r["forecast"][k]-r["y"])**2 for r in scored)/len(scored),"n":len(scored)}
    # Report measured forecast comparator and router cost separately; no invented global savings.
    facts={k:{"state":"OBSERVED","current":True,"value":sum(r[k] for r in forecasts),"unit":"cpu_ns"} for k in ("cheap_ns","neural_ns","route_ns")}
    summary={"schema":i0.INPUT_SCHEMA,"measurement_id":"aifc-r17-"+f["run"],"source_bundle_sha256":nimb.digest(forecasts),"status":"OBSERVATION_ONLY","integrity_valid":True,"comparability_valid":True,"holdout_replication":False,"overlapping_views_counted_as_independent":False,"independent_replications":0,"exposure":{"known":False,"checked_hashes":None},"facts":facts,"derived_metrics":{},"claim_flags":{k:False for k in i0.FORBIDDEN_CLAIMS}}
    receipt=i0.build_receipt(summary);req(i0.verify_receipt(summary,receipt),"I0")
    # Feedback becomes eligible only after actual outcomes, fully resolved waves only.
    feedback=[]
    for w in f["waves"]:
        matched=[r for r in rows if [r["forecast"]["repo"],r["forecast"]["workflow_id"]] in w["targets"]]
        z=dict(w["feedback"])
        if len(matched)==len(w["targets"]) and all(r["y"] is not None for r in matched):
            z["status"]="FINALIZED";z["useful"]=sum((r["forecast"]["adaptive"]-r["y"])**2<(r["forecast"]["cheap"]-r["y"])**2 for r in matched)
            z["receipt_sha256"]=nimb.digest(matched)
        feedback.append(z)
    write(out/"outcomes.json",rows)
    status="HOLD_INSUFFICIENT_PROSPECTIVE_OUTCOMES"
    if len(scored)>=20 and len({r["y"] for r in scored})==2:status="SHADOW_GAIN" if metrics["adaptive"]["brier"]<min(metrics["cheap"]["brier"],metrics["neural"]["brier"]) else "REJECT_OR_HOLD_BASELINES"
    result={"schema":"janus.aifc.r17.resolve.v1","run":f["run"],"attempt":f["attempt"],"head":f["head"],"freeze_sha256":sha((pre/"freeze.json").read_bytes()),"resolver_started_at":start,"targets":len(rows),"resolved":len(scored),"unknown":len(rows)-len(scored),"metrics":metrics,"status":status,"i0_summary":summary,"i0_receipt":receipt,"next_cycle_flow_feedback":feedback,"random_control":snap_r3_bound.report(256,0,1,1),"external_snap_quorum":"PENDING","science":"HOLD","paid_calls":0,"gs_delta":0,"production_admitted":False}
    write(out/"metrics.json",result)
    review=critic.review(f["head"],{"SCIENTIFIC_FALSIFICATION":{"verdict":"UNKNOWN","receipt_sha256":sha((out/"metrics.json").read_bytes()),"change_sha":f["head"]}})
    req(review["authority"] is False and review["results"]["SCIENTIFIC_FALSIFICATION"]["verdict"]=="UNKNOWN","EGO")
    event={"source":{"repository":"Hawkar-usls/AIFC","commit":f["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":f["run"],"scope":"R17_NEW_MAIN_OUTCOMES_SAME_PLATFORM","method":"FROZEN_METABOLIC_ROUTER","skill":"forecast_compute_allocation","model_family":"AGAPE_TACHYON","parent":WEIGHTS,"candidate":WEIGHTS,"measurements":{"resolved":len(scored),"metrics":metrics},"cost":memory.costs(cpu_seconds=sum(r["route_ns"] for r in forecasts)/1e9),"decision":"HOLD","decision_reason":"no independent witness or scientific admission"}
    j,added=memory.append([],event);req(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT");write(out/"autodidact.json",j)
    result["ego"]=review;result["metrics_sha256"]=sha((out/"metrics.json").read_bytes());result["autodidact_tip"]=j[-1]["event_sha256"];write(out/"exam.json",seal(result));print("R17_RESOLVE",status,len(scored),len(rows),metrics)
if __name__=="__main__":
    if sys.argv[1]=="freeze":freeze(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    elif sys.argv[1]=="resolve":resolve(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    else:raise ValueError("MODE")
