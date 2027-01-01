#!/usr/bin/env python3
"""Audit a frozen Hawking-101 drand trial; no retrocausality inference."""
import argparse, datetime as dt, hashlib, json, pathlib, urllib.request
CHAIN="52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"
def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"janus-aifc-hawking101/1.0"})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)
def audit(path, offline=False):
    trial=json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    e=trial["entropy"];c=trial["candidate"]
    assert e["chain_hash"]==CHAIN and e["period_seconds"]==3
    assert e["genesis_unix"]+(e["round"]-1)*e["period_seconds"]==int(dt.datetime.fromisoformat(e["round_timestamp_utc"].replace("Z","+00:00")).timestamp())
    assert hashlib.sha256(c["preimage"].encode("ascii")).hexdigest()==c["hex"]
    assert len(bytes.fromhex(c["hex"]))==32
    result={"schema":"aifc.hawking101.audit.v1","trial_id":trial["trial_id"],"round":e["round"],"candidate":c["hex"],"status":"HOLD"}
    now=dt.datetime.now(dt.timezone.utc).timestamp()
    target=e["genesis_unix"]+(e["round"]-1)*e["period_seconds"]
    if now<target:
        result["status"]="AWAITING_FUTURE_ROUND"
        return result
    if offline:
        result["status"]="HOLD_OFFLINE"
        return result
    data=fetch(f"https://api.drand.sh/{CHAIN}/public/{e['round']}")
    assert data["round"]==e["round"]
    sig=bytes.fromhex(data["signature"])
    assert len(sig)==48
    # drand quicknet randomness is SHA256(signature). This check is NOT BLS signature verification.
    actual=hashlib.sha256(sig).hexdigest()
    assert actual==data["randomness"].lower()
    result.update({"observed_randomness":actual,"signature_sha256":hashlib.sha256(sig).hexdigest(),
                   "exact_match":actual==c["hex"],
                   "status":"HOLD_BLS_AND_EXTERNAL_WITNESS_NOT_VERIFIED",
                   "note":"Fetch and hash verified only; independent BLS signature and AIFC witness quorum remain mandatory."})
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument("--trial",default="research/trials/hawking101-20270103-01.json")
    p.add_argument("--offline",action="store_true");p.add_argument("--output");a=p.parse_args()
    try:r=audit(a.trial,a.offline)
    except Exception as ex:r={"schema":"aifc.hawking101.audit.v1","status":"HOLD_INVALID_EVIDENCE","error_type":type(ex).__name__}
    s=json.dumps(r,sort_keys=True,indent=2)+"\n"
    if a.output:pathlib.Path(a.output).write_text(s,encoding="utf-8")
    print(s)
    if r["status"].startswith("HOLD_INVALID"):raise SystemExit(2)
if __name__=="__main__":main()
