"""SNAP! R2: frozen real Tachyon candidates, external signed future rounds.

Research pilot. Never emits an admitted AIFC statistical or physical grade.
"""
import hashlib,json,math,os,re,sys,time
from collections import Counter
from pathlib import Path
import snap_external_pilot as s

N=8; BITS=256; START=20000
MODEL="69bb35b776b9d5364ad14bd03289e6484ec9b4c6"
R6H="ee3b38d26ab900ebd83e6eecb59095c6e7b6128c"
POLICY=[.03,.05]
SOURCE="DRAND_QUICKNET"
def hashfile(root,name):return s.sha((root/name).read_bytes())
def bind(root,name):
    return {"sha256":hashfile(root,name),"timestamp_sha256":hashfile(root,name+".tsr")}
def stamped(root,name,obj):
    s.write(root/name,obj)
    return s.timestamp(root,name)
def plan_check(plan):
    s.require(plan["schema"]=="SNAP!/tachyon-external/v1" and plan["model_commit"]==MODEL and plan["r6h_blob"]==R6H,"wrong model or schema")
    s.require(plan["N"]==N and plan["K"]==1 and plan["bits"]==BITS and plan["history_start"]==START and plan["policy"]==POLICY,"policy mismatch")
    s.require(plan["source"]==SOURCE and plan["chain"]==s.CHAIN and plan["derivation"]=="IDENTITY_DRAND_RANDOMNESS_32_BYTES","source or derivation mismatch")
    rr=plan["rounds"]
    s.require(type(rr)==list and len(rr)==N and type(rr[0]) is int and rr[0]>0 and rr==list(range(rr[0],rr[0]+N)),"round schedule mismatch")
    s.require(plan["entropy_bound"]=="NOT_ADMITTED" and plan["quorum"]=="NOT_ESTABLISHED","premature grade")
    return rr
def prepare(root):
    root.mkdir(parents=True,exist_ok=False)
    for n,pin in s.PINS.items():
        v=s.get(s.TSA+"/files/"+n);s.require(s.sha(v)==pin,"TSA pin mismatch");(root/n).write_bytes(v)
    first=(int(time.time())+300-s.GENESIS+s.PERIOD-1)//s.PERIOD+1
    plan={"schema":"SNAP!/tachyon-external/v1","model_commit":MODEL,"r6h_blob":R6H,"N":N,"K":1,"bits":BITS,"history_start":START,"policy":POLICY,"source":SOURCE,"chain":s.CHAIN,"derivation":"IDENTITY_DRAND_RANDOMNESS_32_BYTES","rounds":list(range(first,first+N)),"run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"entropy_bound":"NOT_ADMITTED","quorum":"NOT_ESTABLISHED"}
    plan_check(plan)
    pt=stamped(root,"plan.json",plan)
    slots={"schema":"SNAP!/created/v1","plan":bind(root,"plan.json"),"slots":[{"trial":i+1,"round":r,"K":1} for i,r in enumerate(plan["rounds"])]}
    st=stamped(root,"created.json",slots)
    s.require(pt<=st and st+30<=s.schedule(first),"CREATED deadline")
    # Real frozen Tachyon code, not a hash of a control message.
    sys.path.insert(0,str(Path("tachyon").resolve()))
    from tools import tachyon_r6h_conditional_regret as h
    from tools import tachyon_r6c_fractal_adaptive as c
    m,bo,training=h.train(h.bank(5000,140,h.OLD))
    histories=iter(h.bank(START,math.ceil(N*BITS/6),h.OLD+h.NEW))
    records=[];work=Counter();pos=0
    for slot in slots["slots"]:
        n=0
        for j in range(BITS):
            row=next(histories);o,_=h.live(c.public(row),m,bo,80,tuple(POLICY))
            bit=int(o["flat"]>=0);n=(n<<1)|bit
            pos+=int(bit==int(row["gold"]>=0));work.update(o["work"])
        records.append(dict(slot,candidate=n.to_bytes(32,"big").hex()))
    pre={"schema":"SNAP!/pre-return/v1","created":bind(root,"created.json"),"plan":bind(root,"plan.json"),"candidates":records,"work":dict(work),"training":training,"structured_control_correct":pos,"structured_control_total":N*BITS}
    ct=stamped(root,"pre-return.json",pre)
    view={"schema":"SNAP!/conditioning-view-pilot/v1","plan":bind(root,"plan.json"),"created":bind(root,"created.json"),"pre_return":bind(root,"pre-return.json"),"source":SOURCE,"chain":s.CHAIN,"rounds":plan["rounds"],"candidate_runtime":"GitHub Actions","source_query_before_freeze":False,"declared_unresolved":["off-system information and common controller not independently audited","threshold key lifecycle and source unpredictability not certified","one external TSA, no independent quorum"],"complete_normative_view":False}
    vt=stamped(root,"view.json",view)
    s.require(st<=ct<=vt and vt+30<=s.schedule(first),"PRE_RETURN or conditioning deadline")
    verify_freeze(root)
    print("SNAP_R2_FREEZE="+json.dumps({"rounds":plan["rounds"],"plan_time":pt,"created_time":st,"candidate_time":ct,"view_time":vt,"margin_seconds":s.schedule(first)-vt,"pre_return_sha256":hashfile(root,"pre-return.json"),"view_sha256":hashfile(root,"view.json"),"work":dict(work),"structured_control_correct":pos,"structured_control_total":N*BITS},sort_keys=True),flush=True)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("view_sha="+hashfile(root,"view.json")+"\n")
def verify_freeze(root):
    plan=s.read(root,"plan.json");rr=plan_check(plan)
    created=s.read(root,"created.json");pre=s.read(root,"pre-return.json");view=s.read(root,"view.json")
    s.require(created["schema"]=="SNAP!/created/v1" and pre["schema"]=="SNAP!/pre-return/v1" and view["schema"]=="SNAP!/conditioning-view-pilot/v1","object type")
    s.require(created["plan"]==pre["plan"]==view["plan"]==bind(root,"plan.json"),"plan rebind")
    s.require(pre["created"]==view["created"]==bind(root,"created.json") and view["pre_return"]==bind(root,"pre-return.json"),"receipt rebind")
    s.require(view["source"]==SOURCE and view["chain"]==s.CHAIN and view["rounds"]==rr and view["complete_normative_view"] is False,"view mismatch")
    slots=[{"trial":i+1,"round":r,"K":1} for i,r in enumerate(rr)]
    s.require(created["slots"]==slots and len(pre["candidates"])==N,"slot completeness")
    for row,slot in zip(pre["candidates"],slots):
        s.require(set(row)==set(slot)|{"candidate"} and all(row[k]==v for k,v in slot.items()),"candidate rebinding")
        s.require(isinstance(row["candidate"],str) and re.fullmatch("[0-9a-f]{64}",row["candidate"]) is not None,"candidate bytes")
    times=[s.verify_stamp(root,n) for n in ("plan.json","created.json","pre-return.json","view.json")]
    s.require(times==sorted(times) and times[-1]+30<=s.schedule(rr[0]),"timestamp order or margin")
    return plan,pre,times
def observe(root):
    plan,pre,times=verify_freeze(root)
    s.require(plan["run"]==os.environ["GITHUB_RUN_ID"] and plan["attempt"]==os.environ["GITHUB_RUN_ATTEMPT"],"run replay")
    s.require(hashfile(root,"view.json")==os.environ["EXPECTED_VIEW_SHA"],"freeze hash mismatch")
    records=[]
    for r in pre["candidates"]:
        event=r["round"]
        time.sleep(max(0,s.schedule(event)+5-time.time()))
        name="round-"+str(event)+".json"
        try:
            raw=s.get(s.RELAY+"/"+s.CHAIN+"/public/"+str(event))
            (root/name).write_bytes(raw)
            target=s.verify_beacon(json.loads(raw),event)
            candidate=bytes.fromhex(r["candidate"])
            records.append({"trial":r["trial"],"round":event,"status":"OBSERVED","raw_sha256":hashfile(root,name),"exact_match":target==candidate,"equal_bits":BITS-(int.from_bytes(target,"big")^int.from_bytes(candidate,"big")).bit_count()})
        except Exception as exc:
            records.append({"trial":r["trial"],"round":event,"status":"FAILED_NO_SUBSTITUTION","error":type(exc).__name__})
    terminal={"schema":"SNAP!/terminal-pilot/v1","view":bind(root,"view.json"),"records":records,"grade":"NOT_ADMITTED"}
    stamped(root,"terminal.json",terminal)
    result=verify(root)
    s.write(root/"result.json",result)
    print("SNAP_R2_RESULT="+json.dumps(result,sort_keys=True),flush=True)
    s.require(result["observed"]==N,"incomplete external target acquisition; see terminal records")
def verify(root):
    plan,pre,times=verify_freeze(root);terminal=s.read(root,"terminal.json")
    s.require(terminal["schema"]=="SNAP!/terminal-pilot/v1" and terminal["view"]==bind(root,"view.json") and terminal["grade"]=="NOT_ADMITTED","terminal rebind")
    s.require(len(terminal["records"])==N,"terminal slot gap")
    hits=0;bits=0;observed=0
    for slot,row in zip(pre["candidates"],terminal["records"]):
        r=slot["round"];s.require(row["trial"]==slot["trial"] and row["round"]==r,"terminal slot mismatch")
        if row["status"]=="FAILED_NO_SUBSTITUTION":continue
        s.require(row["status"]=="OBSERVED","invalid terminal state")
        name="round-"+str(r)+".json";s.require(row["raw_sha256"]==hashfile(root,name),"target evidence tamper")
        target=s.verify_beacon(json.loads((root/name).read_bytes()),r);cand=bytes.fromhex(slot["candidate"])
        match=target==cand;eq=BITS-(int.from_bytes(target,"big")^int.from_bytes(cand,"big")).bit_count()
        s.require(row["exact_match"] is match and row["equal_bits"]==eq,"score mismatch")
        hits+=match;bits+=eq;observed+=1
    tt=s.verify_stamp(root,"terminal.json")
    s.require(tt>=max(times[-1],s.schedule(plan["rounds"][-1])),"terminal timestamp too early")
    return {"name":"SNAP!","candidate_kind":"REAL_TACHYON_R6H","N":N,"observed":observed,"missing":N-observed,"bits_per_trial":BITS,"exact_matches":hits,"equal_bits":bits,"total_bits":BITS*observed,"rounds":plan["rounds"],"signed_times":times+[tt],"margin_seconds":s.schedule(plan["rounds"][0])-times[-1],"structured_control_correct":pre["structured_control_correct"],"structured_control_total":pre["structured_control_total"],"witness_count":1,"external_quorum":False,"entropy_certified":False,"grade":"NOT_ADMITTED","physical_interpretation":"NO_AUTOMATIC_PHYSICAL_RETROCAUSALITY_CLAIM"}
if __name__=="__main__":
    root=Path(sys.argv[2]);cmd=sys.argv[1]
    if cmd=="prepare":prepare(root)
    elif cmd=="observe":observe(root)
    elif cmd=="verify":print("SNAP_R2_REPLAY="+json.dumps(verify(root),sort_keys=True))
    else:raise ValueError("unknown command")
