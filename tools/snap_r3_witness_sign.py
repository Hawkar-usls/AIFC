"""Offline operator helper; native typed signature, local anti-equivocation.
Operator must independently inspect evidence and registry root before signing.
Local SQLite is not external freshness or protection against rollback.
Never run this helper with production witness keys on a JANUS-controlled runner.
"""
import argparse,json,sqlite3,sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"reference/verifier"))
from canonical import load_json_strict,protocol_hash,canonical_json_bytes
from schema_runtime import validate_protocol_object
from signature_preimage import compile_signature_preimage

def require(ok,message):
    if not ok:raise ValueError(message)

def sign(receipt,policy,registry,content,key,db):
    require(receipt.get("schema") in ("AIFC/witness-receipt/v1","AIFC/experiment-plan-receipt/v1"),"UNSUPPORTED_SCOPE")
    require(isinstance(key,Ed25519PrivateKey),"ED25519_REQUIRED")
    validate_protocol_object(registry,"AIFC/witness-registry/v1")
    validate_protocol_object(content,receipt["content_schema"])
    require(registry["experiment_id"]==receipt["experiment_id"],"WRONG_EXPERIMENT")
    require(protocol_hash(registry)==receipt["registry_hash"] and registry["registry_sequence"]==receipt["registry_sequence"],"REGISTRY_MISMATCH")
    require(content["schema"]==receipt["content_schema"] and protocol_hash(content)==receipt["content_hash"],"CONTENT_MISMATCH")
    if "experiment_id" in content:require(content["experiment_id"]==receipt["experiment_id"],"CONTENT_EXPERIMENT")
    if "trial_index" in content:require(content["trial_index"]==receipt.get("trial_index"),"CONTENT_TRIAL")
    witnesses=registry["witnesses"];fm=registry["fault_model"]
    require((fm["n"],fm["f"],fm["q"])==(4,1,3) and len(witnesses)==4 and len({w["failure_domain"] for w in witnesses})==4 and len({w["witness_id"] for w in witnesses})==4,"R3_REGISTRY_SHAPE")
    require(len({k["public_key"] for w in witnesses for k in w["keys"]})==sum(len(w["keys"]) for w in witnesses),"DUPLICATE_REGISTRY_KEY")
    if content["schema"]=="AIFC/trial-ledger-event/v1":require(content["state_to"]==receipt["logical_position"],"POSITION_MISMATCH")
    eligible=[k for w in witnesses if w["witness_id"]==receipt["witness_id"] and w["status"]=="ACTIVE" for k in w["keys"] if k["key_id"]==receipt["key_id"] and k["status"]=="ACTIVE" and k["valid_from_registry_sequence"]<=registry["registry_sequence"] and (k.get("valid_until_registry_sequence") is None or registry["registry_sequence"]<=k["valid_until_registry_sequence"])]
    pub=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    require(len(eligible)==1 and eligible[0]["public_key"]==pub,"KEY_NOT_ELIGIBLE")
    require(receipt.get("signature") in ("0"*128,None),"UNSIGNED_TEMPLATE_REQUIRED")
    r=dict(receipt,signature="0"*128)
    msg=compile_signature_preimage(r,policy)
    # Position deliberately independent of registry/key rotation.
    pos=json.dumps([r["experiment_id"],r["schema"],r.get("trial_index"),r["logical_position"],r["witness_id"]],separators=(",",":"))
    with sqlite3.connect(db,timeout=10) as conn:
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("CREATE TABLE IF NOT EXISTS signed (position TEXT PRIMARY KEY, preimage BLOB NOT NULL, receipt BLOB NOT NULL)")
        conn.execute("BEGIN IMMEDIATE")
        old=conn.execute("SELECT preimage,receipt FROM signed WHERE position=?",(pos,)).fetchone()
        if old:
            require(old[0]==msg,"EQUIVOCATION_OR_REBINDING_BLOCKED")
            return json.loads(old[1])
        r["signature"]=key.sign(msg).hex()
        key.public_key().verify(bytes.fromhex(r["signature"]),msg)
        conn.execute("INSERT INTO signed VALUES (?,?,?)",(pos,msg,canonical_json_bytes(r)))
        return r

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",required=True);p.add_argument("--policy",required=True);p.add_argument("--registry",required=True);p.add_argument("--content",required=True);p.add_argument("--key",required=True);p.add_argument("--ledger",required=True);p.add_argument("--operator-reviewed",action="store_true")
    a=p.parse_args();require(a.operator_reviewed,"INDEPENDENT_MANUAL_REVIEW_REQUIRED")
    # Encrypted PEMs are intentionally not supported by this narrow prototype; use a reviewed local signer for production.
    key=serialization.load_pem_private_key(Path(a.key).read_bytes(),password=None)
    result=sign(*[load_json_strict(x) for x in (a.receipt,a.policy,a.registry,a.content)],key,a.ledger)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
