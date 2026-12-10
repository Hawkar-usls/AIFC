"""R1.8 source-bound outcome intake, AURA evidence routing and protected candidate training."""
import hashlib,json,math,os,pathlib,random,sys,time,types
from datetime import datetime
ROOT=pathlib.Path(__file__).resolve().parents[1]
from adaptive_epistemic_metabolism_r16 import flow,i0,WEIGHTS,ag,route,forward,check,seal,nimb,read,write,req,pinned,request_plan,memory
from tools.conductor_organism_observation import gh_read
sys.path.insert(0,str(ROOT/"aura/tools"))
from aura_semantic_predictive_core_v2 import AuraIndex
import numpy as np
PARENT_RUN=48566759874
R17_HEAD="4415c9fc5b02e12bfe412c4800ebef9551c14240"
R16_EXAM="7575426eb1d8d586b0b75f55e1d74a33244dfda012613eb5b774039f06beb706"
TERMINAL={"success":0,"failure":1,"timed_out":1}
def sha(b):return hashlib.sha256(b).hexdigest()
def ts(s):return datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
def fetch_json(path):
    d=gh_read("repos/Hawkar-usls/AIFC/contents/"+path+"?ref=evidence/aifc-r13-recovery-ledger")
    if not isinstance(d,dict) or d.get("encoding")!="base64":return None
    import base64
    raw=base64.b64decode("".join(d["content"].split()),validate=True)
    req(len(raw)<8000000,"SIZE")
    return raw
def get(path):
    raw=fetch_json(path);req(raw is not None,"ARCHIVE_MISSING:"+path);return raw
def load(raw):return memory.strict(raw)
def intake(run,attempt):
    rid=str(run);aid=str(attempt)
    root=f"conformance/r17-prospective/{rid}/{aid}"
    meta=gh_read(f"repos/Hawkar-usls/AIFC/actions/runs/{rid}/attempts/{aid}")
    if not isinstance(meta,dict) or meta.get("status")!="completed" or meta.get("conclusion")!="success":return None
    req(meta.get("head_sha")==R17_HEAD and meta.get("head_branch")=="research/aifc-r17-prospective-metabolic-homeostasis","SOURCE_HEAD")
    jobs=gh_read(f"repos/Hawkar-usls/AIFC/actions/runs/{rid}/attempts/{aid}/jobs?per_page=100")
    req(isinstance(jobs,dict),"JOBS")
    by={j["name"]:j for j in jobs["jobs"]}
    req(all(by.get(k,{}).get("conclusion")=="success" for k in ("freeze","publish","resolve","preserve")),"SOURCE_JOBS")
    start=by["resolve"]["started_at"];req(ts(by["publish"]["completed_at"])<=ts(start),"PUBLICATION_ORDER")
    fraw=get(root+"/pre/freeze.json");f=check(load(fraw));predraw=get(root+"/pre/forecasts.json");hraw=get(root+"/pre/history.json")
    req(f["files"]=={"forecasts.json":sha(predraw),"history.json":sha(hraw)} and f["run"]==rid and f["attempt"]==aid and f["head"]==R17_HEAD,"PRECOMMIT")
    manifest=load(get(root+"/result/manifest.json"))
    req(set(manifest)=={"exam.json","metrics.json","outcomes.json","autodidact.json"},"RESULT_LAYOUT")
    contents={k:get(root+"/result/"+k) for k in manifest}
    req(all(sha(contents[k])==v for k,v in manifest.items()),"RESULT_DIGEST")
    exam=check(load(contents["exam.json"]));rows=load(contents["outcomes.json"]);pred=load(predraw)
    req(exam["freeze_sha256"]==sha(fraw) and exam["resolver_started_at"]==start and exam["run"]==rid and exam["attempt"]==aid and exam["head"]==R17_HEAD,"RESULT_BINDING")
    req(exam["science"]=="HOLD" and exam["gs_delta"]==exam["paid_calls"]==0 and exam["production_admitted"] is False,"AUTHORITY")
    req([r["forecast"] for r in rows]==pred and len(rows)==exam["targets"],"FORECAST_BINDING")
    verified=[]
    for r in rows:
        if r["status"]!="RESOLVED":
            req(r["y"] is None,"UNKNOWN_LABEL");continue
        p=r["forecast"];o=r["observed"];y=r["y"]
        req(type(y) is int and y in (0,1) and o["workflow_id"]==p["workflow_id"] and ts(o["created_at"])>ts(start) and ts(o["updated_at"])>=ts(o["created_at"]) and o["run_attempt"]==1 and o["status"]=="completed" and TERMINAL.get(o["conclusion"])==y,"OUTCOME")
        live=gh_read(f"repos/{p['repo']}/actions/runs/{o['id']}/attempts/1")
        req(isinstance(live,dict) and live.get("id")==o["id"] and live.get("head_branch")=="main" and live.get("workflow_id")==p["workflow_id"] and live.get("head_sha")==o["head_sha"] and live.get("created_at")==o["created_at"] and live.get("conclusion")==o["conclusion"] and live.get("status")=="completed","LIVE_OUTCOME")
        req(len(p["x"])==5 and all(type(x) in (float,int) and math.isfinite(x) and 0<=x<=1 for x in p["x"]),"FEATURES")
        verified.append({"repo":p["repo"],"workflow":p["workflow_id"],"event":o["id"],"created":o["created_at"],"updated":o["updated_at"],"head":o["head_sha"],"forecast_start":start,"x":p["x"],"y":y,"cheap":p["cheap"],"neural":p["neural"],"adaptive":p["adaptive"],"route":p["route"],"cpu_ns":{"cheap":p["cheap_ns"],"neural":p["neural_ns"],"route":p["route_ns"]},"source_run":rid,"source_attempt":aid})
    req(len(verified)==exam["resolved"],"RESOLVED_COUNT")
    # FLOW only learns from complete waves, as recorded in R1.7; recompute utility.
    feedback=[]
    req(len(f["waves"])==len(exam["next_cycle_flow_feedback"]),"WAVE_COUNT")
    for wave,z in zip(f["waves"],exam["next_cycle_flow_feedback"]):
        matched=[r for r in rows if [r["forecast"]["repo"],r["forecast"]["workflow_id"]] in wave["targets"]]
        if len(matched)==len(wave["targets"]) and all(r["y"] is not None for r in matched):
            useful=sum((r["forecast"]["adaptive"]-r["y"])**2<(r["forecast"]["cheap"]-r["y"])**2 for r in matched)
            req(z["status"]=="FINALIZED" and z["useful"]==useful and z["receipt_sha256"]==nimb.digest(matched),"FLOW_FEEDBACK")
            feedback.append(z)
        else:req(z["status"]=="UNKNOWN" and z["useful"] is None,"FLOW_UNKNOWN")
    return {"run":rid,"attempt":aid,"precommit_sha256":sha(fraw),"exam_sha256":sha(contents["exam.json"]),"rows":verified,"feedback":feedback,"unknown":exam["unknown"]}
def discover():
    # Only this exact reviewed R1.7 source, no arbitrary candidate-supplied paths.
    d=gh_read("repos/Hawkar-usls/AIFC/actions/workflows/aifc-prospective-metabolic-homeostasis-r17.yml/runs?branch=research/aifc-r17-prospective-metabolic-homeostasis&per_page=30")
    if not isinstance(d,dict) or not isinstance(d.get("workflow_runs"),list):return [(PARENT_RUN,1)]
    pairs={(PARENT_RUN,1)}
    for r in d["workflow_runs"]:
        if r.get("head_sha")==R17_HEAD and r.get("status")=="completed" and r.get("conclusion")=="success":
            pairs.add((r["id"],r["run_attempt"]))
    return sorted(pairs)
def key(r):return (r["repo"],r["event"])
def tag(r):return "workflow_"+str(r["workflow"])
def train(rows,parent,out):
    # Three chronologically ordered partitions. Earlier outcomes must be known before next forecast.
    b1=ts(rows[int(len(rows)*.6)]["forecast_start"]);b2=ts(rows[int(len(rows)*.8)]["forecast_start"])
    test=[r for r in rows if ts(r["forecast_start"])>=b2]
    dev=[r for r in rows if b1<=ts(r["forecast_start"])<b2 and ts(r["updated"])<b2 and r["head"] not in {x["head"] for x in test}]
    base=[r for r in rows if ts(r["updated"])<b1 and r["head"] not in {x["head"] for x in dev+test}]
    counts=[len(base),len(dev),len(test)]
    if min(counts[0]/50,counts[1]/12,counts[2]/20)<1 or any(len({r["y"] for r in part})<2 for part in (base,dev,test)):
        return {"status":"HOLD_INSUFFICIENT_DISJOINT_COHORTS","counts":counts}
    # Original TACHYON training and original AGAPE protected clone. No deployment mutation.
    config=types.ModuleType("config");config.RAW_LOGS_DIR=str(out);sys.modules["config"]=config
    sys.path.insert(0,str(ROOT/"tachyon"));from tachyon_engine import TachyonEngine
    e=TachyonEngine.__new__(TachyonEngine);e.dataset=[(np.asarray(r["x"]),np.asarray([r["y"]]*4)) for r in base]
    e.model_path=str(out/"local.pkl");e.model=None;e.trained=False
    start=time.process_time();req(e.train() is True,"TACHYON_TRAIN")
    w={"coefs":[a.tolist() for a in e.model.estimators_[0].coefs_],"intercepts":[a.tolist() for a in e.model.estimators_[0].intercepts_]};(out/"local.pkl").unlink()
    import copy
    m=copy.deepcopy(parent["agape"]);before=nimb.digest(m)
    # Measured cost is recorded separately, nominal utility penalty predeclared.
    from predictive_epistemic_intelligence_r15 import descriptor
    rng=random.Random(18)
    for epoch in range(24):
        order=dev[:];rng.shuffle(order)
        for r in order:
            x=r["x"];y=r["y"];cheap=(r["cheap"]-y)**2+.001;neural=(forward(w,x)-y)**2+.005;abstain=(.5-y)**2
            for k,label in (("cheap",cheap<abstain),("neural",neural<min(cheap,abstain))):ag.update(m[k],ag.features(descriptor(x)),float(label),.04)
    candidate={"tachyon":w,"agape":m};write(out/"candidate.json",candidate)
    # AURA indexes only base observations; retrieval supports a conservative route veto.
    write(out/"aura-base.json",[{"workflow_key":tag(r),"repository":r["repo"],"outcome":r["y"],"prior_neural_gain":(r["cheap"]-r["y"])**2-(r["neural"]-r["y"])**2,"source_run":r["source_run"],"event":r["event"]} for r in base])
    idx=AuraIndex(out/"aura-train.sqlite");ingest=idx.ingest_file(out/"aura-base.json")
    metrics={};decisions=[]
    for r in test:
        hits=idx.semantic_search(tag(r),limit=8)
        support=any(("workflow_key="+tag(r)+" ") in (h["excerpt"]+" ") and r["repo"] in h["excerpt"] for h in hits)
        a=route(m,r["x"],"OBSERVED_WORKFLOW") if support else "cheap"
        p=forward(w,r["x"]) if a=="neural" else r["cheap"] if a=="cheap" else .5
        decisions.append({"event":r["event"],"repo":r["repo"],"aura_support":support,"aura_hits":[h["content_hash"] for h in hits],"action":a,"candidate":p,"cheap":r["cheap"],"incumbent":r["adaptive"],"neural":forward(w,r["x"]),"y":r["y"]})
    idx.close()
    for k in ("candidate","cheap","incumbent","neural"):metrics[k]=sum((r[k]-r["y"])**2 for r in decisions)/len(decisions)
    write(out/"decisions.json",decisions)
    return {"status":"SHADOW_GAIN" if metrics["candidate"]<min(metrics[k] for k in ("cheap","incumbent","neural")) else "REJECT_OR_HOLD_BASELINES","counts":counts,"metrics":metrics,"training_cpu_seconds":time.process_time()-start,"agape_before":before,"agape_after":nimb.digest(m),"updates":48*len(dev),"candidate_sha256":sha((out/"candidate.json").read_bytes()),"aura_train_ingest":ingest,"production_admitted":False}
def run(parent_path,out):
    out.mkdir(parents=True,exist_ok=False);parent=pinned(parent_path,WEIGHTS)
    plan=request_plan("member:causal_witness","training","aifc-r18-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False,"KEY")
    # AURA sees actual prior measurements, not imagined results.
    r16=get("conformance/r16-metabolism/48565447719/1/exam.json");req(sha(r16)==R16_EXAM,"R16_PIN")
    (out/"r16-history.json").write_bytes(r16)
    idx=AuraIndex(out/"aura.sqlite");ingest=idx.ingest_file(out/"r16-history.json")
    cohorts=[];pending=[]
    for rid,aid in discover():
        c=intake(rid,aid)
        if c is None:pending.append([rid,aid])
        else:cohorts.append(c)
    # One observed event is one learning row even if multiple forecasts targeted it.
    rows={}
    for c in cohorts:
        for r in c["rows"]:
            k=key(r)
            if k not in rows or ts(r["forecast_start"])<ts(rows[k]["forecast_start"]):rows[k]=r
    data=sorted(rows.values(),key=lambda r:(r["forecast_start"],r["created"],r["repo"],r["event"]))
    write(out/"observations.json",data);idx.ingest_file(out/"observations.json")
    hits=idx.semantic_search("workflow neural cheap adaptive cpu_ns outcome",limit=8)
    discriminator=idx.registry_discriminator("workflow neural cheap adaptive cpu_ns outcome",limit=8)
    idx.close()
    hist=[];seen=set()
    for c in cohorts:
        for h in c["feedback"]:
            if h["receipt_sha256"] in seen:continue
            seen.add(h["receipt_sha256"]);hist.append(dict(h,epoch=len(hist)+1))
    state={"epoch":len(hist)+1,"available":"OBSERVED","quota":16,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
    advice=flow.choose(state,hist[-64:])
    # No future labels, no fake training on missing data.
    fit={"status":"HOLD_INSUFFICIENT_OBSERVATIONS","counts":[0,0,0]} if len(data)<82 else train(data,parent,out)
    report={"schema":"janus.aifc.r18.metabolic_plasticity.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"source_head":R17_HEAD,"source_cohorts":[{k:v for k,v in c.items() if k!="rows"} for c in cohorts],"pending":pending,"resolved_unique":len(data),"failure_labels":sum(r["y"] for r in data),"minimum_rows":82,"fit":fit,"aura":{"ingest":ingest,"hits":hits,"discriminator":discriminator,"authority":False},"flow_feedback":hist,"next_flow_state":state,"next_flow_advice":advice,"key":plan,"parent_weights_sha256":WEIGHTS,"unknown_is_label":False,"science":"HOLD","production_admitted":False,"paid_calls":0,"gs_delta":0}
    write(out/"metrics.json",report)
    ev={"source":{"repository":"Hawkar-usls/AIFC","commit":report["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":report["run"],"scope":"R18_PROSPECTIVE_SOURCE_COHORT_SHADOW","method":"AURA_AGAPE_TACHYON_FLOW","skill":"metabolic_plasticity","model_family":"AGAPE_TACHYON","parent":WEIGHTS,"candidate":fit.get("candidate_sha256"),"measurements":{"resolved":len(data),"fit":fit},"cost":memory.costs(cpu_seconds=fit.get("training_cpu_seconds"),optimizer_updates=fit.get("updates")),"decision":"HOLD","decision_reason":"independent EGO SNAP and fresh candidate exam required"}
    j,added=memory.append([],ev);req(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT");write(out/"autodidact.json",j)
    report["metrics_sha256"]=sha((out/"metrics.json").read_bytes());report["autodidact_tip"]=j[-1]["event_sha256"];write(out/"exam.json",seal(report));print("R18",len(data),fit["status"],"aura_hits",len(hits),"flow_feedback",len(hist),"pending",pending)
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
