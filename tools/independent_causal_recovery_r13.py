"""R1.3 recovery bridge. Observation and local replay only; never grants scientific authority."""
import hashlib, json, os, pathlib, sys, zipfile
from io import BytesIO
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "organs"))
from tools.beacon_external_receiver import seal, check
from tools.conductor_organism_observation import gh_read, read_manifest
from tools.key_resource_immunity import request_plan, reconcile
from janus_model.extensions import temporal_address as nimb

SOURCE = ROOT / "conformance/distributed-causal-immunity/48405426641"
ZIP_HASH = "c3ff94f3cffd422996a3a68f484727eb2d357963b97d045efaf117cd71d05ab8"
ORGAN_SHA = "26787209bf1a717c9e4ccd1d086b1f65364d55bd"
def require(ok, reason):
    if not ok: raise ValueError(reason)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def original(raw, receipt):
    require(sha(raw) == ZIP_HASH, "ARCHIVE_DIGEST")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        require(z.namelist() == ["candidate-admission.json"], "ARCHIVE_LAYOUT")
        require(z.getinfo("candidate-admission.json").file_size <= 4096, "ARCHIVE_BOUND")
        require(z.read("candidate-admission.json") == receipt, "RECEIPT_BINDING")
    x = json.loads(receipt)
    require(x["scientific_status"] == "HOLD" and x["historical_artifacts_restored"] == 0, "HISTORICAL_BOUNDARY")
    require(x["anarchy"]["authority_promotion"] is False and x["ego"]["gs_delta"] == 0, "AUTHORITY")
    return x
def collect(out):
    raw=(SOURCE/"original.zip").read_bytes()
    receipt=(SOURCE/"candidate-admission.json").read_bytes()
    old=original(raw,receipt)
    plan=request_plan("member:causal_witness","evaluation","aifc-r13-"+os.environ["GITHUB_RUN_ID"])
    require(check(plan)["paid_budget"]==0 and plan["execution_authority"] is False and plan["status"]=="PLAN_ONLY","KEY_DENY")
    try:
        manifest, head, digest=read_manifest()
        inventory=reconcile(manifest["members"])
        topology={"state":"OBSERVED","head":head,"manifest_sha256":digest,"inventory":inventory}
    except ValueError:
        topology={"state":"UNKNOWN","inventory":None}
    # Read the known failed ID only. No substitution, no interpretation of API failure as absence.
    artifact=gh_read("repos/Hawkar-usls/AIFC/actions/artifacts/9011542150")
    if isinstance(artifact,dict) and artifact.get("id")==9011542150:
        observation={"state":"EXPIRED" if artifact.get("expired") is True else "METADATA_ONLY_UNVERIFIED","artifact_id":9011542150}
    else:
        observation={"state":"UNKNOWN_OR_UNAVAILABLE","artifact_id":9011542150}
    report={"schema":"janus.aifc.r13.recovery.v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],
            "head":os.environ["GITHUB_SHA"],"organ_source":ORGAN_SHA,"key":plan,"conductor":topology,"historical_probe":observation,
            "candidate_zip_sha256":sha(raw),"candidate_receipt_sha256":sha(receipt),
            "historical_artifacts_restored":0,"scientific_status":"HOLD","external_witness":"PENDING",
            "independent_implementation_b":"PENDING","gs_delta":0,"paid_calls":0,"authority_promotion":False,
            "scope":"LOCAL_ORIGINAL_ORGAN_EXECUTION_NOT_LIVE_FEDERATION"}
    ledger=nimb.Ledger()
    ledger.append("GENESIS","aifc-r13-original-candidate",{"parents":[],"checkpoint_sha256":sha(raw),"evidence_sha256":sha(receipt),"outcome":"OBSERVED"})
    ledger.append("ADVANCE","aifc-r13-observation",{"parents":[ledger.events[0]["id"]],"checkpoint_sha256":sha(raw),"evidence_sha256":nimb.digest(report),"outcome":"OBSERVED"})
    report["nimb"]=ledger.document()
    result=seal(report)
    out.mkdir(parents=True,exist_ok=False)
    (out/"recovery.json").write_bytes(nimb.canonical(result)+b"\n")
    print("RECOVERY_LOCAL_RECEIPT_CREATED SCIENCE=HOLD")
def verify(path,out):
    r=json.loads(path.read_bytes()); b=check(r)
    require(b["run"]==os.environ["GITHUB_RUN_ID"] and b["attempt"]==os.environ["GITHUB_RUN_ATTEMPT"] and b["head"]==os.environ["GITHUB_SHA"],"RUN_BINDING")
    raw=(SOURCE/"original.zip").read_bytes(); old=(SOURCE/"candidate-admission.json").read_bytes()
    original(raw,old)
    require(b["candidate_zip_sha256"]==sha(raw) and b["candidate_receipt_sha256"]==sha(old),"CANDIDATE_REPLAY")
    require(b["scientific_status"]=="HOLD" and b["authority_promotion"] is False and b["historical_artifacts_restored"]==0 and b["paid_calls"]==0 and b["gs_delta"]==0,"FAIL_CLOSED")
    p=check(b["key"])
    require(p["component"]=="member:causal_witness" and p["task_id"]=="aifc-r13-"+b["run"] and p["execution_authority"] is False and p["paid_budget"]==0,"KEY_BINDING")
    j=b["nimb"]
    require(nimb.verified(j),"NIMB_SEAL")
    l=nimb.Ledger(j["events"])
    require(l.tip==j["tip"] and len(l.events)==2,"NIMB_REPLAY")
    data={k:v for k,v in b.items() if k!="nimb"}
    require(l.events[1]["data"]["evidence_sha256"]==nimb.digest(data),"NIMB_EVIDENCE_BINDING")
    def rejects(fn):
        try: fn()
        except ValueError: return
        raise AssertionError("NEGATIVE_CONTROL_ACCEPTED")
    rejects(lambda:original(raw+b"X",old))
    rejects(lambda:original(raw,old+b" "))
    rejects(lambda:check({**r,"authority_promotion":True}))
    require(b["external_witness"]=="PENDING" and b["independent_implementation_b"]=="PENDING","EXTERNAL_BOUNDARY")
    out.mkdir(parents=True,exist_ok=False)
    (out/"exam.json").write_bytes(nimb.canonical(seal({"schema":"janus.aifc.r13.replay.v1","run":b["run"],"attempt":b["attempt"],"head":b["head"],"input_sha256":sha(path.read_bytes()),"negative_controls":3,"local_replay":"PASS","scientific_status":"HOLD","gs_delta":0}))+b"\n")
    print("LOCAL_REPLAY=PASS NEGATIVE_CONTROLS=3/3 SCIENCE=HOLD")
if __name__=="__main__":
    if sys.argv[1]=="collect": collect(pathlib.Path(sys.argv[2]))
    elif sys.argv[1]=="verify": verify(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    else: raise ValueError("MODE")
