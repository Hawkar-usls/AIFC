"""R2.0 bounded recurring research: published forecast -> first future event -> paired utility.
No theorem, retrocausality, model promotion, or external provider authority."""
import argparse,hashlib,json,math,os,pathlib,sys,time,resource
from datetime import datetime,timezone,timedelta
from urllib.parse import quote
ROOT=pathlib.Path(__file__).resolve().parents[1]
for p in ("organs/tools","wave/tools","rowan/tools","aura/tools","akinator/research/ego","beetle/tools","autodidact/tools"):
    sys.path.insert(0,str(ROOT/p))
from conductor_organism_observation import gh_read,read_manifest
from key_resource_immunity import request_plan
from beacon_external_receiver import seal,check
from flow_i0_wave import choose
from scavenger_r21_atlas import QuotaLedger
from aura_semantic_predictive_core_v2 import AuraIndex
from causal_inquiry_fixture import gain,best,update
import beetle_runtime_consumer as beetle
import i0_measurement_adapter as i0
import janus_autodidact_method_memory as memory
REPOS=("Hawkar-usls/AIFC","Hawkar-usls/Janus-Demiurge","Hawkar-usls/janus-lapis","Hawkar-usls/Janus_Genesis")
CAP=8
TERMINAL={"success":0,"failure":1,"timed_out":1}
def require(b,m):
    if not b:raise ValueError(m)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,x):p.write_bytes(canonical(x)+b"\n")
def read(p):return memory.strict(p.read_bytes())
def dt(s):return datetime.fromisoformat(s.replace("Z","+00:00"))
def iso(t):return t.isoformat(timespec="seconds").replace("+00:00","Z")
def now():return datetime.now(timezone.utc)
def cpu():
    c=resource.getrusage(resource.RUSAGE_CHILDREN);return time.process_time_ns()+int((c.ru_utime+c.ru_stime)*1e9)
def row(r):
    return {k:r.get(k) for k in ("id","workflow_id","head_sha","created_at","updated_at","status","conclusion","run_attempt","head_branch")}
def valid(r,cut):
    return r["head_branch"]=="main" and r["run_attempt"]==1 and r["status"]=="completed" and r["conclusion"] in TERMINAL and dt(r["updated_at"])<cut
def get_runs(repo,query):
    d=gh_read("repos/"+repo+query)
    if not isinstance(d,dict) or not isinstance(d.get("workflow_runs"),list):return None
    return d
def resolve(prior,cut):
    if not prior:return [],[],None
    p=check(prior)
    require(p["schema"]=="janus.aifc.r20.cycle.v1" and p["science"]=="HOLD" and p["production_admitted"] is False,"PRIOR")
    rid=p["run"];aid=p["attempt"]
    jobs=gh_read(f"repos/Hawkar-usls/AIFC/actions/runs/{rid}/attempts/{aid}/jobs?per_page=100")
    if not isinstance(jobs,dict):return [],[], "PREVIOUS_PUBLICATION_UNKNOWN"
    j=[x for x in jobs.get("jobs",[]) if x["name"]=="publish" and x.get("conclusion")=="success"]
    if len(j)!=1:return [],[],"PREVIOUS_PUBLICATION_UNKNOWN"
    start=dt(j[0]["completed_at"]);require(start>=dt(p["cutoff"]),"TIME")
    end=start+timedelta(hours=p.get("horizon_hours",6))
    if cut<end:return [],[],"WINDOW_NOT_OPEN"
    outcomes=[];resolved=[]
    for repo in REPOS:
        targets=[x for x in p["forecasts"] if x["repo"]==repo]
        if not targets:continue
        q=quote(iso(start)+".."+iso(end),safe="")
        d=get_runs(repo,"/actions/runs?branch=main&per_page=100&created="+q)
        complete=d is not None and d.get("total_count",101)<=100 and d.get("total_count")==len(d["workflow_runs"])
        rows=sorted([row(r) for r in d["workflow_runs"] if dt(r["created_at"])>start and dt(r["created_at"])<=end],key=lambda r:(r["created_at"],r["id"])) if complete else []
        for f in targets:
            r=next((x for x in rows if x["workflow_id"]==f["workflow_id"]),None)
            y=TERMINAL[r["conclusion"]] if r and valid(r,cut) else None
            record={"forecast":f,"observed":r,"y":y,"status":"RESOLVED" if y is not None else "UNKNOWN","window_start":iso(start),"window_end":iso(end),"coverage_complete":complete}
            outcomes.append(record)
            if y is not None:resolved.append(record)
    return outcomes,resolved,"WINDOW_CLOSED"
def run(prior_path,out):
    out.mkdir(parents=True,exist_ok=False);cut=now()
    prior=read(prior_path) if prior_path.exists() else None
    outcomes,resolved,resolution=resolve(prior,cut)
    if prior is not None and resolution in ("WINDOW_NOT_OPEN","PREVIOUS_PUBLICATION_UNKNOWN"):
        write(out/"deferred.json",{"status":resolution,"prior_sha256":sha(prior_path.read_bytes()),"prior_run":prior["run"],"cutoff":iso(cut),"advanced":False})
        print("R20_HOLD_PREVIOUS_WINDOW",resolution)
        return
    prev_seen=set(prior.get("seen_event_ids",[])) if prior else set()
    fresh=[]
    for z in resolved:
        k=z["forecast"]["repo"]+":"+str(z["observed"]["id"])
        if k not in prev_seen:prev_seen.add(k);fresh.append(z)
    metrics={"resolved":len(resolved),"new_unique":len(fresh),"unknown":len(outcomes)-len(resolved),"paired":len(fresh),"comparison_scope":prior.get("comparison_scope","LEGACY_MIXED_ESTIMATORS") if prior else None}
    if fresh:
        for k in ("baseline","acquired"):metrics[k+"_brier"]=sum((r["forecast"][k]-r["y"])**2 for r in fresh)/len(fresh)
        metrics["paired_gain"]=metrics["baseline_brier"]-metrics["acquired_brier"]
        metrics["eligible_for_knowledge_utility_learning"]=metrics["comparison_scope"]=="MATCHED_BETA_ESTIMATOR"
    plan=request_plan("member:causal_witness","evaluation","aifc-r20-"+os.environ["GITHUB_RUN_ID"])
    require(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False,"KEY")
    hist=[];candidates=[]
    for repo in REPOS:
        d=get_runs(repo,"/actions/runs?branch=main&per_page=100")
        if d is None:continue
        rows=sorted([row(r) for r in d["workflow_runs"] if valid(r,cut)],key=lambda r:(r["updated_at"],r["id"]))
        for r in rows:hist.append(dict(r,repo=repo))
        for wid in sorted({r["workflow_id"] for r in rows}):
            same=[r for r in rows if r["workflow_id"]==wid]
            if not same:continue
            p=(sum(TERMINAL[r["conclusion"]] for r in same)+1)/(len(same)+2)
            # Real observed outcome hypotheses: whether an event belongs to each of two observed classes.
            table={str(r["id"]):{"failed":bool(TERMINAL[r["conclusion"]])} for r in same}
            ig=gain(table,list(table),"failed")
            # Low sample support is an explicit knowledge gap, not a failure.
            if len(same)<=10 or ig>0:
                candidates.append({"repo":repo,"workflow_id":wid,"support":len(same),"entropy_bits":ig,"baseline":float(TERMINAL[same[-1]["conclusion"]]),"prior":p,"question":"Does additional exact workflow history improve the next observed outcome forecast?","score":round(1/(1+len(same))+ig,8)})
    write(out/"history.json",hist)
    idx=AuraIndex(out/"aura.sqlite");ing=idx.ingest_file(out/"history.json")
    # Original BEETLE triage consumes a local adapter batch derived from actual source rows.
    # Its target field is the original consumer namespace; no remote delivery is asserted.
    items=[];by={}
    for c in candidates:
        url=f"https://github.com/{c['repo']}/actions/workflows/{c['workflow_id']}"
        cid=sha(url.encode())[:20];by[cid]=c
        items.append({"schema":"janus.beetle.repo_memory_item.v2","target_repository":beetle.REPOSITORY,"epistemic_status":"DISCOVERY_INBOX__UNVERIFIED__NO_PROOF_AUTHORITY","url":url,"score":c["score"],"candidate_id":cid,"context_id":cid,"title":c["question"],"direction_id":c["repo"]})
    batchid=sha(canonical(items))[:20];packet={"schema":"janus.beetle.repo_memory_batch.v1","target_repository":beetle.REPOSITORY,"batch_id":batchid,"claim_ceiling":beetle.CLAIM_CEILING,"items":items}
    triage=beetle.triage(packet,{"batch_id":batchid,"sequence":1,"sha256":sha(canonical(packet))},sha(pathlib.Path(beetle.__file__).read_bytes()))
    queue=[by[r["candidate_id"]] for r in triage["research_routes"]][:CAP]
    for c in queue:
        hits=idx.semantic_search(str(c["workflow_id"]),limit=5)
        c["aura_hits"]=[h["content_hash"] for h in hits if c["repo"] in h["excerpt"] and str(c["workflow_id"]) in h["excerpt"]]
    idx.close()
    write(out/"questions.json",queue)
    ledger=QuotaLedger(out/"quota.sqlite");t=int(time.time());ledger.observe("curiosity-read",CAP,t,t+600,t+600,sha((out/"questions.json").read_bytes()),reviewed=True)
    feedback=[];forecasts=[];acquisitions=[];pos=0
    while pos<len(queue):
        epoch=len(feedback)+1;remaining=ledger.inspect("curiosity-read",t)["remaining"]
        state={"epoch":epoch,"available":"OBSERVED","quota":remaining,"free_confirmed":True,"authorized":True,"cancelled":False,"in_flight":0,"drained":True}
        advice=choose(state,feedback);size=advice["suggested_batch"]
        if not size:break
        batch=queue[pos:pos+size];pos+=len(batch)
        ledger.reserve("wave-"+str(epoch),{"curiosity-read":len(batch)},t)
        st=time.perf_counter_ns();wave=[]
        for c in batch:
            start=cpu();d=get_runs(c["repo"],f"/actions/workflows/{c['workflow_id']}/runs?branch=main&per_page=100")
            cost=max(0,cpu()-start)
            rows=sorted([row(r) for r in d["workflow_runs"] if valid(r,cut) and r["workflow_id"]==c["workflow_id"]],key=lambda r:(r["updated_at"],r["id"])) if d else []
            initial={r["id"]:r for r in hist if r["repo"]==c["repo"] and r["workflow_id"]==c["workflow_id"]}
            new=[r for r in rows if r["id"] not in initial]
            merged={**initial,**{r["id"]:r for r in new}}
            # Both arms predict identical future event. Additional evidence must be genuinely new.
            acquired=(sum(TERMINAL[r["conclusion"]] for r in merged.values())+1)/(len(merged)+2) if new else c["prior"]
            z={"question":c,"observed_new_history":len(new),"source_rows":rows,"cpu_ns":cost,"status":"OBSERVED" if new else "UNKNOWN_OR_NO_NEW_HISTORY"}
            wave.append(z);acquisitions.append(z)
            if new:forecasts.append({"repo":c["repo"],"workflow_id":c["workflow_id"],"baseline":c["prior"],"persistence_control":c["baseline"],"acquired":acquired,"question_sha256":sha(canonical(c)),"new_history":len(new),"acquisition_cpu_ns":cost})
        elapsed=time.perf_counter_ns()-st
        known=all(z["status"]=="OBSERVED" for z in wave)
        feedback.append({"epoch":epoch,"size":size,"cost":max(size,math.ceil(elapsed/1000)),"useful":len(wave) if known else None,"status":"FINALIZED" if known else "UNKNOWN","receipt_sha256":sha(canonical(wave))})
    require(ledger.inspect("curiosity-read",t)["remaining"]==CAP-pos,"QUOTA")
    scale=read(ROOT/"fundamentum/research_targets/FUNDAMENTUM_EVIDENCE_STRENGTH_SCALE_V1.json")
    require(scale["schema"]=="janus.fundamentum.evidence_strength_scale.v1" and scale["evidence_strength_levels"][0]["level"]=="ES0","FUNDAMENTUM")
    write(out/"outcomes.json",outcomes);write(out/"acquisitions.json",acquisitions);write(out/"triage.json",triage)
    report={"schema":"janus.aifc.r20.cycle.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"cutoff":iso(cut),"horizon_hours":5,"comparison_scope":"MATCHED_BETA_ESTIMATOR","previous_sha256":sha(prior_path.read_bytes()) if prior else None,"resolution":resolution,"metrics":metrics,"seen_event_ids":sorted(prev_seen),"forecasts":forecasts,"questions":len(queue),"acquired":sum(x["status"]=="OBSERVED" for x in acquisitions),"quota_used":pos,"flow_feedback":feedback,"aura_ingest":ing,"fundamentum":{"source_sha256":sha((ROOT/"fundamentum/research_targets/FUNDAMENTUM_EVIDENCE_STRENGTH_SCALE_V1.json").read_bytes()),"theorem_ceiling":"ES0","novelty":"N0"},"key":plan,"science":"HOLD","gs_delta":0,"paid_calls":0,"production_admitted":False,"scope":"SAME_PLATFORM_BOUNDED_PAIRED_PROSPECTIVE"}
    write(out/"metrics.json",report)
    event={"source":{"repository":"Hawkar-usls/AIFC","commit":report["head"],"path":"metrics.json","blob":memory.gitblob((out/"metrics.json").read_bytes())},"run":report["run"],"scope":"R20_PROSPECTIVE_GAP_UTILITY","method":"AKINATOR_AURA_BEETLE_FUNDAMENTUM","skill":"knowledge_acquisition","model_family":"FROZEN_STATISTICAL_BASELINES","parent":None,"candidate":None,"measurements":metrics,"cost":memory.costs(cpu_seconds=sum(z["cpu_ns"] for z in acquisitions)/1e9),"decision":"HOLD","decision_reason":"no independent attestation or sufficient prospective paired outcomes"}
    j,added=memory.append([],event);require(added and memory.verify_chain(j)==j[-1]["event_sha256"],"AUTODIDACT")
    write(out/"autodidact.json",j);report["files"]={p.name:sha(p.read_bytes()) for p in out.glob("*.json")};write(out/"cycle.json",seal(report))
    print("R20",json.dumps({"metrics":metrics,"questions":len(queue),"acquired":report["acquired"],"forecasts":len(forecasts)},sort_keys=True))
if __name__=="__main__":run(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
