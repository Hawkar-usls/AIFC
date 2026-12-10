"""R1.9: AURA gap discovery and bounded real evidence acquisition, no invented learning."""
import hashlib,json,math,os,pathlib,sys,time,resource
ROOT=pathlib.Path(__file__).resolve().parents[1]
from autonomous_metabolic_plasticity_r18 import get,load,sha,intake,WEIGHTS,PARENT_RUN,R17_HEAD,AuraIndex
from adaptive_epistemic_metabolism_r16 import flow,i0,QuotaLedger,Hold,ag,forward,check,seal,nimb,read,write,req,pinned,request_plan,memory
from predictive_epistemic_intelligence_r15 import descriptor
from tools.conductor_organism_observation import gh_read
R18="67d30e2fef9b0d50d185a1f857b67a6eb41f2761323958f963de0154f566a95c"
R17="f3c280d7ff5b3ba832b1999c1d24ab3a6bb1824a22c4588e9ba74a0b45d4df40"
CAP=8
def measure():
    c=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns()+int((c.ru_utime+c.ru_stime)*1e9)
def clean_job(j):
    return {"id":j["id"],"name":j["name"],"conclusion":j.get("conclusion"),"failed_steps":[{"number":s["number"],"name":s["name"],"conclusion":s.get("conclusion")} for s in j.get("steps",[]) if s.get("conclusion") in ("failure","timed_out")]}
def run(parent_path,out):
    out.mkdir(parents=True,exist_ok=False);w=pinned(parent_path,WEIGHTS)
    plan=request_plan("member:causal_witness","evaluation","aifc-r19-"+os.environ["GITHUB_RUN_ID"])
    req(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False,"KEY")
    r18raw=get("conformance/r18-plasticity/48567633949/1/exam.json");req(sha(r18raw)==R18,"R18_PIN");r18=check(load(r18raw))
    root=f"conformance/r17-prospective/{PARENT_RUN}/1";r17raw=get(root+"/result/exam.json");req(sha(r17raw)==R17,"R17_PIN");r17=check(load(r17raw))
    fraw=get(root+"/pre/freeze.json");f=check(load(fraw));req(r17["freeze_sha256"]==sha(fraw) and f["head"]==R17_HEAD,"R17_BIND")
    hist_raw=get(root+"/pre/history.json");pred_raw=get(root+"/pre/forecasts.json")
    req(sha(hist_raw)==f["files"]["history.json"] and sha(pred_raw)==f["files"]["forecasts.json"],"R17_INPUT")
    hist=load(hist_raw);pred=load(pred_raw);lookup={(p["repo"],p["workflow_id"]):p for p in pred}
    # The source cohort is revalidated against actual completed attempts, not guessed from missing events.
    cohort=intake(PARENT_RUN,1);req(cohort is not None and len(cohort["rows"])==r17["resolved"],"SOURCE_COHORT")
    write(out/"observations.json",cohort["rows"])
    source=[{"repository":repo,"workflow_key":"workflow_"+str(r["workflow_id"]),"run_id":r["id"],"outcome":r["conclusion"],"created":r["created_at"],"head":r["head_sha"]} for repo,rows in hist.items() if rows for r in rows]
    write(out/"source-history.json",source);(out/"r18-exam.json").write_bytes(r18raw)
    idx=AuraIndex(out/"aura.sqlite");ingest=idx.ingest_file(out/"source-history.json");idx.ingest_file(out/"r18-exam.json")
    gaps=[]
    for repo,rows in hist.items():
        if not rows:continue
        for r in rows:
            if r["conclusion"] not in ("failure","timed_out"):continue
            p=lookup.get((repo,r["workflow_id"]))
            # Evidence question generated from the actual missing fields, not a free-form truth claim.
            tag="workflow_"+str(r["workflow_id"]);query=f"{tag} {r['id']} failure"
            hits=idx.semantic_search(query,limit=8)
            exact=[h for h in hits if f"run_id={r['id']}" in h["excerpt"] and repo in h["excerpt"]]
            if not exact:continue
            gap={"id":f"job-location:{repo}:{r['id']}","kind":"FAILURE_LOCATION","repo":repo,"workflow_id":r["workflow_id"],"run_id":r["id"],"head":r["head_sha"],"question":"Which recorded job and step failed in this exact first attempt?","source_outcome":r["conclusion"],"aura_hits":[h["content_hash"] for h in exact],"x":p["x"] if p else None,"prior_failure_location":"UNKNOWN"}
            gaps.append(gap)
    # Metadata gaps are distinct from failure localization; do not call a successful run an error.
    for p in pred:
        if p["x"][3]>.2:continue
        tag="workflow_"+str(p["workflow_id"]);hits=idx.semantic_search(tag,limit=8)
        if not hits:continue
        gaps.append({"id":f"workflow-metadata:{p['repo']}:{p['workflow_id']}","kind":"WORKFLOW_METADATA","repo":p["repo"],"workflow_id":p["workflow_id"],"question":"What current workflow name, path and enabled state correspond to this low-support workflow ID?","aura_hits":[h["content_hash"] for h in hits],"x":p["x"],"prior_metadata":"UNKNOWN"})
    idx.close()
    for g in gaps:
        x=g["x"];g["tachyon_failure_risk"]=forward(w["tachyon"],x) if x is not None else None
        g["agape_neural_route_proxy"]=ag.forward(w["agape"]["neural"],ag.features(descriptor(x)))[1] if x is not None else None
        # Explicit heuristic; these frozen heads were trained for workflow outcomes, not gap utility.
        g["priority"]=round((2 if g["kind"]=="FAILURE_LOCATION" else 1)+(g["tachyon_failure_risk"] or 0)+(g["agape_neural_route_proxy"] or 0),8)
    gaps.sort(key=lambda g:(-g["priority"],g["id"]))
    req(len({g["id"] for g in gaps})==len(gaps),"DUPLICATE")
    write(out/"gap-plan.json",{"gaps":gaps,"cap":CAP,"priority_scope":"HEURISTIC_FROZEN_WORKFLOW_RISK_AND_ROUTE_PROXY_NOT_LEARNED_GAP_UTILITY","source_sha256":sha(hist_raw)})
    plan_hash=sha((out/"gap-plan.json").read_bytes());led=QuotaLedger(out/"rowan.sqlite");t=int(time.time())
    led.observe("gap-reads",CAP,t,t+600,t+600,plan_hash,reviewed=True)
    results=[];feedback=[];waves=[];pos=0
    while pos<len(gaps):
        remaining=led.inspect("gap-reads",t)["remaining"];epoch=len(waves)+1
        state={"epoch":epoch,"available":"OBSERVED","quota":remaining,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
        advice=flow.choose(state,feedback);size=advice["suggested_batch"]
        if not size:break
        batch=gaps[pos:pos+size];pos+=len(batch);reservation=led.reserve("wave-"+str(epoch),{"gap-reads":len(batch)},t)
        begin=time.perf_counter_ns();wave=[]
        for g in batch:
            cpu=measure();wall=time.perf_counter_ns();data=None
            if g["kind"]=="FAILURE_LOCATION":
                d=gh_read(f"repos/{g['repo']}/actions/runs/{g['run_id']}/attempts/1/jobs?per_page=100")
                if isinstance(d,dict) and isinstance(d.get("jobs"),list) and d.get("total_count")==len(d["jobs"]) and all(j.get("run_id")==g["run_id"] and j.get("head_sha")==g["head"] for j in d["jobs"]):
                    failures=[clean_job(j) for j in d["jobs"] if j.get("conclusion") in ("failure","timed_out")]
                    if failures:data={"failed_jobs":failures,"scope":"RECORDED_FAILURE_LOCATION_NOT_ROOT_CAUSE"}
            else:
                d=gh_read(f"repos/{g['repo']}/actions/workflows/{g['workflow_id']}")
                if isinstance(d,dict) and d.get("id")==g["workflow_id"] and all(isinstance(d.get(k),str) and d[k] for k in ("name","path","state")):
                    data={k:d[k] for k in ("id","name","path","state","updated_at") if k in d}
            row={"gap":g,"status":"OBSERVED" if data is not None else "UNKNOWN","knowledge":data,"cpu_ns":max(0,measure()-cpu),"wall_ns":time.perf_counter_ns()-wall}
            results.append(row);wave.append(row)
        elapsed=time.perf_counter_ns()-begin
        known=all(r["status"]=="OBSERVED" for r in wave)
        fb={"epoch":epoch,"size":size,"cost":max(size,math.ceil(elapsed/1000)),"useful":len(wave) if known else None,"status":"FINALIZED" if known else "UNKNOWN","receipt_sha256":nimb.digest(wave)}
        feedback.append(fb);waves.append({"state":state,"advice":advice,"reservation":reservation,"feedback":fb,"gap_ids":[g["id"] for g in batch]})
    req(led.inspect("gap-reads",t)["remaining"]==CAP-pos,"ROWAN_ACCOUNTING")
    write(out/"acquisitions.json",results)
    idx=AuraIndex(out/"aura.sqlite");acquisition_ingest=idx.ingest_file(out/"acquisitions.json");hits=idx.semantic_search("failed_jobs failed_steps workflow_metadata",limit=8);idx.close()
    counts={"discovered":len(gaps),"investigated":len(results),"observed":sum(r["status"]=="OBSERVED" for r in results),"unknown":sum(r["status"]=="UNKNOWN" for r in results),"not_investigated":len(gaps)-len(results)}
    facts={k:{"state":"OBSERVED","current":True,"value":sum(r[k] for r in results),"unit":"ns"} for k in ("cpu_ns","wall_ns")}
    summary={"schema":i0.INPUT_SCHEMA,"measurement_id":"aifc-r19-"+os.environ["GITHUB_RUN_ID"],"source_bundle_sha256":sha((out/"acquisitions.json").read_bytes()),"status":"OBSERVATION_ONLY","integrity_valid":True,"comparability_valid":False,"holdout_replication":False,"overlapping_views_counted_as_independent":False,"independent_replications":0,"exposure":{"known":False,"checked_hashes":None},"facts":facts,"derived_metrics":{},"claim_flags":{k:False for k in i0.FORBIDDEN_CLAIMS}}
    receipt=i0.build_receipt(summary);req(i0.verify_receipt(summary,receipt),"I0")
    next_state={"epoch":len(waves)+1,"available":"OBSERVED","quota":CAP-pos,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
    report={"schema":"janus.aifc.r19.epistemic.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"counts":counts,"r17_resolved":len(cohort["rows"]),"r17_unknown":cohort["unknown"],"r18_exam_sha256":R18,"r17_exam_sha256":R17,"gap_plan_sha256":plan_hash,"acquisitions_sha256":sha((out/"acquisitions.json").read_bytes()),"aura":{"initial_ingest":ingest,"acquisition_ingest":acquisition_ingest,"hits":hits},"waves":waves,"next_flow_advice":flow.choose(next_state,feedback),"i0":receipt,"i0_summary":summary,"key":plan,"training":"HOLD_INSUFFICIENT_PROSPECTIVE_OBSERVATIONS","gap_utility_model_trained":False,"production_admitted":False,"science":"HOLD","paid_calls":0,"gs_delta":0}
    write(out/"metrics.json",report)
    event={"source":{"repository":"Hawkar-usls/AIFC","commit":report["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":report["run"],"scope":"R19_REAL_GAP_ACQUISITION_SHADOW","method":"AURA_RISK_PROXY_FLOW","skill":"knowledge_gap_acquisition","model_family":"FROZEN_AGAPE_TACHYON","parent":WEIGHTS,"candidate":None,"measurements":counts,"cost":memory.costs(cpu_seconds=facts["cpu_ns"]["value"]/1e9,wall_seconds=facts["wall_ns"]["value"]/1e9),"decision":"HOLD","decision_reason":"observed evidence coverage is not downstream intellectual benefit"}
    j,added=memory.append([],event);req(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT")
    write(out/"autodidact.json",j);report["metrics_sha256"]=sha((out/"metrics.json").read_bytes());report["autodidact_tip"]=j[-1]["event_sha256"]
    write(out/"exam.json",seal(report));print("R19_EXAM",json.dumps({"counts":counts,"r17_resolved":len(cohort["rows"]),"aura_hits":len(hits),"waves":len(waves)},sort_keys=True))
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
