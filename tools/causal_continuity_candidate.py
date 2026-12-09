#!/usr/bin/env python3
"""Re-admit archived prospective evidence as a candidate only, never as historic authority."""
import argparse, hashlib, json, os, re, tempfile, zipfile
from pathlib import Path
from io import BytesIO
from prospective_causal_recovery import compare

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"conformance/CAUSAL-CONTINUITY-RELEASE-PIN-48403332309.json"
ORIGINAL=ROOT/"conformance/PROSPECTIVE-ARCHIVE-PIN-48403332309.json"

def digest(raw):
    return "sha256:"+hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out: raise ValueError("DUPLICATE_JSON_KEY")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs)

def unzip(raw, expected):
    with zipfile.ZipFile(BytesIO(raw)) as z:
        rows=z.infolist()
        if sorted(i.filename for i in rows)!=sorted(expected) or any(i.file_size>1_000_000 or i.is_dir() for i in rows):
            raise ValueError("ZIP_MEMBER_SET_MISMATCH")
        return {i.filename:z.read(i) for i in rows}

def verify(bundle, out):
    pin=strict_json(PIN.read_bytes())
    original=strict_json(ORIGINAL.read_bytes())
    if set(p.name for p in bundle.iterdir()) != {x["name"] for x in pin["assets"]} or len(pin["assets"])!=15:
        raise ValueError("ASSET_SET_MISMATCH")
    for asset in pin["assets"]:
        raw=(bundle/asset["name"]).read_bytes()
        if len(raw)!=asset["size"] or digest(raw)!=asset["digest"]:
            raise ValueError("RELEASE_ASSET_DIGEST_MISMATCH:"+asset["name"])
    if (bundle/"archive-pin.json").read_bytes()!=ORIGINAL.read_bytes():
        raise ValueError("ARCHIVE_PIN_REBINDING")
    if original["source_run"]!=pin["source_run"] or original["source_head"]!=pin["source_head"] or original["authority_promotion"] is not False:
        raise ValueError("SOURCE_SCOPE_MISMATCH")
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)/"replicas"
        root.mkdir()
        comparison=None
        for row in original["artifacts"]:
            aid=str(row["artifact_id"])
            raw=(bundle/(aid+".zip")).read_bytes()
            m=strict_json((bundle/(aid+".json")).read_bytes())
            if digest(raw)!=row["digest"] or len(raw)!=row["size_bytes"]:
                raise ValueError("ORIGINAL_ZIP_MISMATCH")
            for k in ("artifact_id","run_id","head_sha","name","digest","size_bytes"):
                if row[k]!=m[k]: raise ValueError("ORIGIN_MISMATCH:"+k)
            if m["authority_promotion"] is not False or m["archive_kind"]!="ORIGINAL_ZIP_BYTES" or m["repository"]!=pin["repository"]:
                raise ValueError("ARCHIVE_SCOPE_MISMATCH")
            if row["name"]==f"sal-v14-prospective-comparison-{pin['source_run']}":
                if comparison is not None: raise ValueError("DUPLICATE_COMPARISON")
                comparison=strict_json(unzip(raw,["comparison.json"])["comparison.json"])
            else:
                if not re.fullmatch(r"sal-v1[234]-prospective-[ab]-"+str(pin["source_run"]),row["name"]):
                    raise ValueError("REPLICA_NAME_MISMATCH")
                d=root/row["name"]
                d.mkdir()
                for name,content in unzip(raw,["candidate.json","report.txt"]).items():
                    if name=="candidate.json": strict_json(content)
                    (d/name).write_bytes(content)
        os.environ.update(GITHUB_RUN_ID=str(pin["source_run"]),GITHUB_RUN_ATTEMPT=str(pin["source_attempt"]),HARNESS_SHA=pin["source_head"])
        compare(root,Path(td)/"comparison")
        rebuilt=strict_json((Path(td)/"comparison/comparison.json").read_bytes())
        if rebuilt!=comparison: raise ValueError("COMPARISON_REPLAY_MISMATCH")
    receipt={"schema":"AIFC/causal-continuity-candidate/v1","source_run":pin["source_run"],
        "source_head":pin["source_head"],"release_id":pin["release_id"],"release_pin_sha256":digest(PIN.read_bytes()),
        "verified_assets":15,"verified_original_zips":7,"reproduced_versions":3,"scope":"PROSPECTIVE_LOCAL_REPRODUCTION_ONLY",
        "beacon":{"origin_binding":"VERIFIED_FROM_PINNED_ARCHIVE","external_witness":"PENDING"},
        "nimb":{"archive_replay":"PASS","storage":"GITHUB_DRAFT_RELEASE"},
        "anarchy":{"historical_evidence":"HOLD","authority_promotion":False},
        "ego":{"independent_review":"PENDING","gs_delta":0},
        "historical_artifacts_restored":0,"scientific_status":"HOLD"}
    out.mkdir(parents=True,exist_ok=False)
    (out/"candidate-admission.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print("CANDIDATE_ARCHIVE_REPLAY=PASS; SCIENTIFIC_STATUS=HOLD")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("bundle",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    verify(a.bundle,a.out)
