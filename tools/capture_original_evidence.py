#!/usr/bin/env python3
"""Capture original public AIFC evidence, never recreate historical bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import zipfile
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reference/verifier"))
from scientific_assurance_lineage_v15 import _github_json, _download_artifact_zip
from historical_evidence import require_metadata, require_bytes

BASE = "https://api.github.com/repos/Hawkar-usls/AIFC"

def capture(run_id, artifact_id, head_sha, digest, api_get, download):
    if not re.fullmatch(r"[0-9a-f]{40}", head_sha) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("INVALID_PIN")
    if run_id <= 0 or artifact_id <= 0:
        raise ValueError("INVALID_ID")
    run = api_get(f"{BASE}/actions/runs/{run_id}")
    row = require_metadata(api_get, f"{BASE}/actions/artifacts/{artifact_id}", artifact_id)
    name = row.get("name", "")
    if not re.fullmatch(r"(?:verifier-a-v04-(?:ci-attestation|platform-receipt)|sal-v[0-9]+-[a-z0-9-]+)-[0-9]+", name) or not name.endswith(f"-{run_id}"):
        raise ValueError("UNAPPROVED_EVIDENCE_NAME")
    origin = row.get("workflow_run") or {}
    if (run.get("id") != run_id or run.get("head_sha") != head_sha
        or run.get("status") != "completed" or run.get("conclusion") != "success"
        or row.get("id") != artifact_id or row.get("digest") != digest
        or row.get("expired") is not False or origin.get("id") != run_id
        or origin.get("head_sha") != head_sha):
        raise ValueError("ORIGIN_BINDING_MISMATCH")
    raw = require_bytes(download, artifact_id)
    if "sha256:" + hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("ORIGINAL_ZIP_DIGEST_MISMATCH")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        if not z.namelist():
            raise ValueError("EMPTY_ZIP")
    manifest = {"schema":"AIFC/evidence-continuity-capture/v1", "repository":"Hawkar-usls/AIFC",
                "artifact_id":artifact_id,"run_id":run_id,"name":name,"head_sha":head_sha,
                "digest":digest,"size_bytes":len(raw),"workflow_id":run.get("workflow_id"),
                "workflow_path":run.get("path"),"event":run.get("event"),
                "archive_kind":"ORIGINAL_ZIP_BYTES", "authority_promotion":False}
    return raw, manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--run-id", type=int, required=True)
    p.add_argument("--artifact-id", type=int, required=True)
    p.add_argument("--head-sha", required=True)
    p.add_argument("--digest", required=True)
    p.add_argument("--out", type=Path, required=True)
    a=p.parse_args()
    token=os.environ["GH_TOKEN"]
    raw, manifest=capture(a.run_id,a.artifact_id,a.head_sha,a.digest,
        lambda url:_github_json(url,token),
        lambda aid:_download_artifact_zip(f"{BASE}/actions/artifacts/{aid}/zip",token))
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/"original.zip").write_bytes(raw)
    (a.out/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("ORIGINAL_CAPTURE_VERIFIED; AUTHORITY_PROMOTION=FALSE")

if __name__=="__main__":
    main()
