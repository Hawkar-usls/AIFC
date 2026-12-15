#!/usr/bin/env python3
"""Prospective reproducibility, not historical receipt reconstruction."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

PINS = {
    "v12": ("7e58b47398fe585b24db6304ee6122871095d668", "e3aa8a8cd09f0faa9a6f9e976d0f5cbe8291f2c9"),
    "v13": ("eeee61c6143cde1bea64c643def6eaec461e7aa2", "2e939271d22d0a1906c93bd7e0fced77780aa88c"),
    "v14": ("56370d60f43feca8b82871d30a0b71acf1409a2f", "495188b12f8b8d728732ee44a502b2089203ebb9"),
}
CLAIM = "PROSPECTIVE_LOCAL_REPRODUCTION_ONLY"
V14 = """import sys,json,dataclasses
sys.path.insert(0,'reference/verifier')
from scientific_assurance_lineage_v14 import verify_lineage_activation_local
r=verify_lineage_activation_local()
if not (r.historical_root_commit_membership and r.predecessor_root_registry_membership and r.lineage_transition_replay and r.successor_registry_non_self_promotion) or r.authority_receipt_provenance:
    raise SystemExit('LOCAL_SCOPE_VIOLATION')
print(json.dumps(dataclasses.asdict(r),sort_keys=True))
print('SAL_V14_LOCAL_ONLY = PASS')
print('AUTHORITY_RECEIPT_PROVENANCE = NOT_ESTABLISHED')
"""

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git(path, *args):
    return subprocess.check_output(["git","-C",str(path),*args], text=True).strip()

def run(version, replica, source, out):
    commit, tree = PINS[version]
    if git(source,"rev-parse","HEAD") != commit or git(source,"rev-parse","HEAD^{tree}") != tree:
        raise ValueError("SOURCE_PIN_MISMATCH")
    if git(source,"status","--porcelain","--untracked-files=no"):
        raise ValueError("SOURCE_TRACKED_CHANGES")
    command = {
        "v12":[sys.executable,"tools/check_sal_conformance_v12.py"],
        "v13":[sys.executable,"tools/check_sal_root_closure_v13.py"],
        "v14":[sys.executable,"-c",V14],
    }[version]
    p = subprocess.run(command,cwd=source,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240,check=False)
    out.mkdir(parents=True,exist_ok=False)
    (out/"report.txt").write_bytes(p.stdout)
    print(p.stdout.decode("utf-8",errors="replace"))
    manifest = {"schema":"AIFC/prospective-recovery/v1","claim":CLAIM,"version":version,"replica":replica,
        "source_commit":commit,"source_tree":tree,"run_id":os.environ["GITHUB_RUN_ID"],
        "run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"harness_sha":os.environ["HARNESS_SHA"],
        "report_sha256":sha(p.stdout),"exit_code":p.returncode,"historical_artifact_restored":False,
        "authority_promotion":False,"python":sys.version.split()[0]}
    (out/"candidate.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    if p.returncode:
        raise SystemExit(p.returncode)

def compare(root, out):
    results = []
    expected_dirs = {f"sal-{v}-prospective-{r}-{os.environ['GITHUB_RUN_ID']}" for v in PINS for r in ("a","b")}
    if {p.name for p in root.iterdir()} != expected_dirs:
        raise ValueError("EXACT_REPLICA_SET_MISMATCH")
    for version,(commit,tree) in PINS.items():
        reports=[]
        for replica in ("a","b"):
            d=root/f"sal-{version}-prospective-{replica}-{os.environ['GITHUB_RUN_ID']}"
            m=json.loads((d/"candidate.json").read_text())
            raw=(d/"report.txt").read_bytes()
            expected={"schema":"AIFC/prospective-recovery/v1","claim":CLAIM,"version":version,"replica":replica,
                "source_commit":commit,"source_tree":tree,"run_id":os.environ["GITHUB_RUN_ID"],
                "run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"harness_sha":os.environ["HARNESS_SHA"],
                "report_sha256":sha(raw),"exit_code":0,"historical_artifact_restored":False,"authority_promotion":False,
                "python":"3.12.13"}
            if m != expected or not raw:
                raise ValueError("REPLICA_MANIFEST_MISMATCH")
            if version=="v14" and b"AUTHORITY_RECEIPT_PROVENANCE = NOT_ESTABLISHED" not in raw:
                raise ValueError("V14_SCOPE_MISMATCH")
            reports.append(raw)
        if reports[0]!=reports[1]:
            raise ValueError(f"CROSS_RUNNER_REPORT_MISMATCH:{version}")
        results.append({"version":version,"source_commit":commit,"source_tree":tree,"report_sha256":sha(reports[0]),
            "replicas":2,"status":"CANDIDATE_REPRODUCED"})
    summary={"schema":"AIFC/prospective-recovery-comparison/v1","claim":CLAIM,"run_id":os.environ["GITHUB_RUN_ID"],
        "run_attempt":os.environ["GITHUB_RUN_ATTEMPT"],"harness_sha":os.environ["HARNESS_SHA"],
        "results":results,"historical_artifacts_restored":0,"independent_external_attestation":False,
        "authority_promotion":False,"scientific_status":"HOLD"}
    out.mkdir(parents=True,exist_ok=False)
    (out/"comparison.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(summary,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("run")
    a.add_argument("version",choices=PINS)
    a.add_argument("replica",choices=("a","b"))
    a.add_argument("source",type=Path)
    a.add_argument("out",type=Path)
    b=sub.add_parser("compare")
    b.add_argument("root",type=Path)
    b.add_argument("out",type=Path)
    x=p.parse_args()
    if x.mode=="run":
        run(x.version,x.replica,x.source,x.out)
    else:
        compare(x.root,x.out)
