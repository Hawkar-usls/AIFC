"""Search exact original evidence bytes; never fabricate live provenance or rewrite receipts."""
import argparse,dataclasses,hashlib,io,json,os,pathlib,re,subprocess,sys,zipfile
from urllib.parse import quote
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"reference/verifier"))
from scientific_assurance_lineage_v14 import verify_lineage_activation_local
from scientific_assurance_lineage_v15 import verify_authority_closure_local
PIN_PATH=ROOT/"conformance/AIFC-AUTHORITY-RECEIPT-PROVENANCE-v2.json"
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT,timeout=120)
def gh(path,raw=False):
    try:
        a=["gh","api","--method","GET",path]
        if raw:a+=["-H","Accept: application/octet-stream"]
        p=subprocess.run(a,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        if p.returncode:return None,"HTTP_OR_TRANSPORT_UNAVAILABLE"
        return (p.stdout if raw else json.loads(p.stdout)),None
    except (ValueError,OSError,subprocess.TimeoutExpired):return None,"TRANSPORT_OR_PARSE_UNKNOWN"
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    p=json.loads(PIN_PATH.read_bytes());pins={a["digest"].split(":")[1]:a for r in p["receipts"] for a in r["artifacts"]}
    assert len(pins)==9
    ids={a["artifact_id"]:a for a in pins.values()}
    found={};checks=[];scopes=[];seen=set();budget=200;tested=0
    def inspect(raw,locator):
        nonlocal tested
        tested+=1
        h=sha(raw)
        if h not in pins:return
        a=pins[h];aid=str(a["artifact_id"])
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            assert z.namelist() and z.testzip() is None
        dest=out/("original-"+aid+".zip")
        if dest.exists():assert dest.read_bytes()==raw
        else:dest.write_bytes(raw)
        found.setdefault(aid,{"pin":a,"sha256":h,"size":len(raw),"locators":[],"status":"EXACT_DIGEST_MATCH_CUSTODY_REVIEW_REQUIRED"})["locators"].append(locator)
    for a in pins.values():
        d,e=gh("repos/Hawkar-usls/AIFC/actions/artifacts/"+str(a["artifact_id"]))
        checks.append({"artifact_id":a["artifact_id"],"metadata_status":e or ("EXPIRED" if d.get("expired") else "AVAILABLE"),"metadata_digest_matches":None if d is None else d.get("digest")==a["digest"]})
        if d and d.get("id")==a["artifact_id"] and d.get("digest")==a["digest"] and not d.get("expired"):
            try:
                from scientific_assurance_lineage_v15 import _download_artifact_zip
                raw=_download_artifact_zip("https://api.github.com/repos/Hawkar-usls/AIFC/actions/artifacts/"+str(a["artifact_id"])+"/zip",os.environ["GH_TOKEN"])
                if len(raw)<=32_000_000:inspect(raw,{"kind":"live_actions","artifact_id":a["artifact_id"]})
            except Exception as exc:checks[-1]["download_status"]=type(exc).__name__
    # All accessible AIFC branch tip trees plus tags fetched by checkout; no unrelated repositories.
    refs=git("for-each-ref","--format=%(refname)","refs/remotes/origin","refs/tags").decode().splitlines()
    refs=sorted(set(refs+["HEAD"]))
    trees={}
    for ref in refs:
        try:
            tree=git("rev-parse",ref+"^{tree}").decode().strip()
            trees.setdefault(tree,[]).append(ref)
        except subprocess.SubprocessError:scopes.append({"ref":ref,"status":"UNKNOWN"})
    candidates={}
    for tree,names in trees.items():
        try:
            for line in git("ls-tree","-r","-z",tree).split(b"\0"):
                if not line:continue
                meta,path=line.split(b"\t",1);_,kind,blob=meta.decode().split()
                path=path.decode("utf-8","replace")
                if kind=="blob" and path.lower().endswith((".zip",".artifact",".zip.bin")):
                    candidates.setdefault(blob,{"kind":"git_blob","blob":blob,"tree":tree,"ref":names[0],"path":path})
        except subprocess.SubprocessError:scopes.append({"tree":tree,"status":"UNKNOWN"})
    for blob,loc in sorted(candidates.items()):
        if tested>=budget:break
        try:
            size=int(git("cat-file","-s",blob))
            if 0<size<=32_000_000:inspect(git("cat-file","blob",blob),loc)
            else:scopes.append({"locator":loc,"status":"SIZE_LIMIT"})
        except (OSError,ValueError,subprocess.SubprocessError):scopes.append({"locator":loc,"status":"UNKNOWN"})
    scopes.append({"repository":"Hawkar-usls/AIFC","branch_tag_refs":len(refs),"distinct_tip_trees":len(trees),"zip_candidates":len(candidates),"scope":"TIP_TREES_NOT_ALL_HISTORICAL_COMMITS"})
    # Registry exact main and named AIFC archive branch: path filtering, no private files.
    for ref in ("main","aifc/temporal-continuity-20261209"):
        repo="Hawkar-usls/janus-meta-registry"
        d,e=gh("repos/"+repo+"/git/trees/"+quote(ref,safe="")+"?recursive=1")
        if d is None:scopes.append({"repository":repo,"ref":ref,"status":e});continue
        entries=[x for x in d.get("tree",[]) if x.get("type")=="blob" and re.search(r"aifc|sal[-_]|901[123]",x.get("path",""),re.I) and x["path"].lower().endswith((".zip",".artifact",".zip.bin"))]
        scopes.append({"repository":repo,"ref":ref,"tree_truncated":d.get("truncated"),"zip_candidates":len(entries)})
        for x in entries:
            if tested>=budget:break
            if x["sha"] in seen or not 0<x.get("size",0)<=32_000_000:continue
            seen.add(x["sha"])
            # Git blob JSON is base64, not a mutable raw-path alias.
            b,err=gh("repos/"+repo+"/git/blobs/"+x["sha"])
            if b and b.get("encoding")=="base64":
                import base64
                raw=base64.b64decode(b["content"])
                inspect(raw,{"kind":"registry_blob","repo":repo,"ref":ref,"blob":x["sha"],"path":x["path"]})
            else:scopes.append({"blob":x["sha"],"status":err or "UNSUPPORTED_ENCODING"})
    # Releases incl. drafts visible to this runner; metadata/name filter before downloading.
    for repo in ("Hawkar-usls/AIFC","Hawkar-usls/janus-meta-registry"):
        pages=0;assets=0
        for page in range(1,5):
            d,e=gh(f"repos/{repo}/releases?per_page=100&page={page}")
            if not isinstance(d,list):scopes.append({"repository":repo,"release_status":e or "UNKNOWN"});break
            pages+=1
            for r in d:
                for a in r.get("assets",[]):
                    name=a.get("name","");digest=a.get("digest","") or ""
                    if not (digest.removeprefix("sha256:") in pins or any(str(x["artifact_id"]) in name or x["name"] in name for x in pins.values())):continue
                    assets+=1
                    if tested>=budget or not 0<a.get("size",0)<=32_000_000:continue
                    raw,err=gh(f"repos/{repo}/releases/assets/{a['id']}",raw=True)
                    if raw:inspect(raw,{"kind":"release_asset","repo":repo,"release_id":r["id"],"asset_id":a["id"],"draft":r["draft"]})
                    else:scopes.append({"asset_id":a["id"],"status":err})
            if len(d)<100:break
        scopes.append({"repository":repo,"release_pages":pages,"matching_assets":assets,"page_cap":4})
    local14=dataclasses.asdict(verify_lineage_activation_local())
    local15=dataclasses.asdict(verify_authority_closure_local())
    assert local14["authority_receipt_provenance"] is False and local15["historical_artifact_semantic_replay"] is False and local15["authority_closed_finite_induction"] is False
    report={"schema":"AIFC/original-evidence-custody-audit/v1","run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"],"head":os.environ["GITHUB_SHA"],"pin_file_sha256":sha(PIN_PATH.read_bytes()),"expected_artifacts":9,"exact_original_byte_candidates":found,"unresolved_ids":sorted(set(ids)-{int(x) for x in found}),"live_metadata":checks,"search_scopes":scopes,"candidate_bytes_tested":tested,"candidate_budget":budget,"sal_v14_local":local14,"sal_v15_local":local15,"historical_live_gate":"HOLD","independent_custody":False,"authority_promotion":False,"scientific_status":"HOLD","paid_calls":0,"gs_delta":0}
    (out/"audit.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("CUSTODY_AUDIT",json.dumps({"exact_candidates":len(found),"unresolved":report["unresolved_ids"],"tested":tested,"v14_local":local14,"v15_local":local15},sort_keys=True))
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
