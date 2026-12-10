"""R1.6 local measured metabolic replay; no external execution authority."""
import hashlib,json,math,os,pathlib,sys,time,statistics
from datetime import datetime
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"wave/tools"))
import flow_i0_wave as flow
import i0_measurement_adapter as i0
sys.path.insert(0,str(ROOT/"rowan/tools"))
from scavenger_r21_atlas import QuotaLedger,Hold
from predictive_epistemic_intelligence_r15 import ag,route,forward,check,seal,nimb,read,write,req,pinned,TEST,request_plan,memory
from tools.conductor_organism_observation import read_manifest
from tools.key_resource_immunity import reconcile
WEIGHTS="8fa0f345fac0a0b0346de3d637c73cd5d0aeab39c0aa0674ad1cf85d3783d40f"
PREV="639ce79a96b8c342f92483f2f57a38e93490c4688e184e8214cec63c810c570a"
CAP=32
def sha(b):return hashlib.sha256(b).hexdigest()
def stable(x):return x[1]<=.1 and x[2]==0 or x[1]>=.9 and x[2]==1
def plain(rows,weights,mode):
    out=[]
    for r in rows:
        x=r["x"]
        a=route(weights["agape"],x,"OBSERVED_WORKFLOW") if mode=="r15" else mode
        p=forward(weights["tachyon"],x) if a=="neural" else x[2] if a=="cheap" else .5
        out.append({"id":r["id"],"action":a,"p":p})
    return out
def metabolic(rows,weights,db,source):
    # Local quota units are candidate investigations, never provider credits or CPU seconds.
    ledger=QuotaLedger(db);now=int(time.time())
    ledger.observe("local-escalation",CAP,now,now+600,now+600,source,reviewed=True)
    out=[{"id":r["id"],"action":"cheap","p":r["x"][2]} for r in rows]
    queue=[i for i,r in enumerate(rows) if not stable(r["x"])]
    pos=0;history=[];waves=[];epoch=1
    while pos<len(queue):
        remaining=ledger.inspect("local-escalation",now)["remaining"]
        state={"epoch":epoch,"available":"OBSERVED" if remaining is not None else "UNKNOWN","quota":remaining,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
        d=flow.choose(state,history[-64:])
        size=d["suggested_batch"]
        if not size:break
        batch=queue[pos:pos+size];pos+=len(batch)
        reservation=ledger.reserve("wave-"+str(epoch),{"local-escalation":len(batch)},now)
        start=time.process_time_ns()
        for idx in batch:
            r=rows[idx];a=route(weights["agape"],r["x"],"OBSERVED_WORKFLOW")
            p=forward(weights["tachyon"],r["x"]) if a=="neural" else r["x"][2] if a=="cheap" else .5
            out[idx]={"id":r["id"],"action":a,"p":p}
        elapsed=time.process_time_ns()-start
        # Use only executed work as feedback. Actual label-based utility is unavailable until exam.
        # Thus no false zero-gain label and no feedback from future outcomes.
        h={"epoch":epoch,"size":size,"cost":max(size,math.ceil(elapsed/1000)),"useful":None,"status":"UNKNOWN","receipt_sha256":nimb.digest({"epoch":epoch,"reservation":reservation,"elapsed":elapsed})}
        history.append(h);waves.append({"state":state,"decision":d,"reservation":reservation,"feedback":h,"actual_batch":len(batch),"cpu_ns":elapsed})
        epoch+=1
    req(ledger.inspect("local-escalation",now)["remaining"]==CAP-pos,"ROWAN_ACCOUNTING")
    # Negative controls: no replay reservation, overbudget or unknown quota allocation.
    for key,cost in (("wave-1",1),("overbudget",CAP+1)):
        if key=="wave-1" and not waves:continue
        try:ledger.reserve(key,{"local-escalation":cost},now)
        except Hold:pass
        else:raise ValueError("ROWAN_CONTROL")
    unknown={"epoch":epoch,"available":"UNKNOWN","quota":None,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
    req(flow.choose(unknown,history[-64:])["action"]=="HOLD","UNKNOWN")
    return out,waves,pos
def run(src,out):
    out.mkdir(parents=True,exist_ok=False)
    weights=pinned(src/"weights.json",WEIGHTS);previous=pinned(src/"previous.json",PREV);rows=pinned(src/"test.json",TEST)
    req(previous["status"]=="REJECT_OR_HOLD_BASELINES" and previous["metrics"]["always_cheap"]["brier"]==0,"PARENT_BOUNDARY")
    plan=request_plan("member:causal_witness","evaluation","aifc-r16-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False and plan["status"]=="PLAN_ONLY","KEY")
    try:
        m,h,d=read_manifest();topology={"head":h,"manifest_sha256":d,"inventory_count":reconcile(m["members"])["inventory_count"],"state":"OBSERVED"}
    except ValueError:topology={"state":"UNKNOWN"}
    results={};times={}
    modes=("cheap","neural","r15","metabolic")
    waves=[];spent=0
    for rep in range(5):
        for mode in modes[rep%4:]+modes[:rep%4]:
            t=time.process_time_ns()
            if mode=="metabolic":
                rr,ww,ss=metabolic(rows,weights,out/("quota-"+str(rep)+".sqlite"),TEST)
            else:rr=plain(rows,weights,mode)
            elapsed=time.process_time_ns()-t
            times.setdefault(mode,[]).append(elapsed)
            if mode in results:req(rr==results[mode],"REPLAY")
            results[mode]=rr
            if mode=="metabolic" and rep==0:waves=ww;spent=ss
    metrics={}
    for mode,rr in results.items():
        req([r["id"] for r in rr]==[r["id"] for r in rows],"ROW_BINDING")
        metrics[mode]={"brier":sum((p["p"]-r["y"])**2 for p,r in zip(rr,rows))/len(rows),"cpu_ns_samples":times[mode],"median_cpu_ns":statistics.median(times[mode]),"neural_calls":sum(p["action"]=="neural" for p in rr)}
    summary={"schema":i0.INPUT_SCHEMA,"measurement_id":"aifc-r16-"+os.environ["GITHUB_RUN_ID"],"source_bundle_sha256":nimb.digest(metrics),"status":"OBSERVATION_ONLY","integrity_valid":True,"comparability_valid":True,"holdout_replication":False,"overlapping_views_counted_as_independent":False,"independent_replications":0,"exposure":{"known":False,"checked_hashes":None},"facts":{k:{"state":"OBSERVED","current":True,"value":v["median_cpu_ns"],"unit":"cpu_ns"} for k,v in metrics.items()},"derived_metrics":{},"claim_flags":{k:False for k in i0.FORBIDDEN_CLAIMS}}
    receipt=i0.build_receipt(summary);req(i0.verify_receipt(summary,receipt),"I0_REPLAY")
    # Original FLOW receipt binding, no authority to schedule real work.
    packet=flow.build_packet(summary,receipt,{"epoch":1,"available":"UNKNOWN","quota":None,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True},[])
    req(packet["decision"]["action"]=="HOLD","FLOW_RECEIPT")
    result={"schema":"janus.aifc.r16.metabolic.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"parent_weights_sha256":WEIGHTS,"parent_exam_sha256":PREV,"scope":"REUSED_R14_HOLDOUT_LOCAL_MEASUREMENT","rows":len(rows),"metrics":metrics,"quota_units_cap":CAP,"quota_units_used":spent,"stable_fast_path":sum(stable(r["x"]) for r in rows),"flow_waves":waves,"flow_feedback":"UNKNOWN_BEFORE_EXAM_NO_FUTURE_LABELS","i0_receipt":receipt,"i0_summary":summary,"flow_packet":packet,"conductor":topology,"key":plan,"science":"HOLD","production_admitted":False,"paid_calls":0,"gs_delta":0}
    result["status"]="SHADOW_CPU_GAIN" if metrics["metabolic"]["brier"]<=metrics["cheap"]["brier"] and metrics["metabolic"]["median_cpu_ns"]<min(metrics["cheap"]["median_cpu_ns"],metrics["r15"]["median_cpu_ns"]) else "REJECT_OR_HOLD_BASELINES"
    write(out/"decisions.json",results);write(out/"metrics.json",result)
    event={"source":{"repository":"Hawkar-usls/AIFC","commit":result["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":result["run"],"scope":"R16_REUSED_HISTORICAL_LOCAL_CPU","method":"FLOW_ROWAN_STABILITY_FAST_PATH","skill":"forecast_compute_allocation","model_family":"FROZEN_AGAPE_TACHYON","parent":WEIGHTS,"candidate":WEIGHTS,"measurements":metrics,"cost":memory.costs(cpu_seconds=metrics["metabolic"]["median_cpu_ns"]/1e9),"decision":"HOLD" if result["status"]!="SHADOW_CPU_GAIN" else "SHADOW_CONFIRMED","decision_reason":"local repeated CPU measurement, no new independent holdout"}
    j,added=memory.append([],event);req(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT")
    write(out/"autodidact.json",j);result["metrics_sha256"]=sha((out/"metrics.json").read_bytes());result["autodidact_tip"]=j[-1]["event_sha256"]
    write(out/"exam.json",seal(result));print("R16_EXAM",json.dumps({k:result[k] for k in ("status","metrics","quota_units_used","stable_fast_path","science")},sort_keys=True))
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
