"""R3 TEST FIXTURES ONLY; never enroll these keys."""
import copy,sys,tempfile,unittest
from pathlib import Path
from fractions import Fraction
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
sys.path.insert(0,str(ROOT/"reference/tests"))
from snap_r3_witness_sign import sign, protocol_hash, compile_signature_preimage
from snap_r3_bound import bound,cap,report
from test_signature_preimage import policy,trial_receipt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

class R3(unittest.TestCase):
    def setUp(self):
        self.keys=[Ed25519PrivateKey.generate() for _ in range(4)]
        self.registry={"schema":"AIFC/witness-registry/v1","registry_id":"fixture","experiment_id":"exp-1","registry_sequence":0,"previous_registry_hash":"0"*64,"fault_model":{"n":4,"f":1,"q":3,"independence_unit":"FAILURE_DOMAIN"},"witnesses":[{"witness_id":f"w{i}","failure_domain":f"TEST_ONLY_{i}","status":"ACTIVE","keys":[{"key_id":f"k{i}","algorithm":"Ed25519","public_key_encoding":"hex","public_key":k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex(),"valid_from_registry_sequence":0,"status":"ACTIVE"}]} for i,k in enumerate(self.keys)]}
        self.content={"schema":"AIFC/trial-ledger-event/v1","experiment_id":"exp-1","event_index":1,"trial_index":7,"run_id":"TEST_ONLY","transition_ordinal":1,"state_from":"CREATED","state_to":"PRE_RETURN_FROZEN","previous_event_hash":"11"*32,"prerequisite_certificate_hash":None,"payload_hash":"22"*32,"reason_code":"TEST_ONLY"}
        self.receipt=dict(trial_receipt(),registry_sequence=0,registry_hash=protocol_hash(self.registry),content_hash=protocol_hash(self.content),signature="0"*128)
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=Path(self.tmp.name)/"test.sqlite"
    def s(self,r=None,c=None,reg=None,key=None):
        return sign(r or self.receipt,policy(),reg or self.registry,c or self.content,key or self.keys[0],self.db)
    def test_native_and_idempotent(self):
        x=self.s();self.keys[0].public_key().verify(bytes.fromhex(x["signature"]),compile_signature_preimage(x,policy()));self.assertEqual(x,self.s())
    def test_equivocation(self):
        self.s();c=dict(self.content,payload_hash="33"*32)
        with self.assertRaisesRegex(ValueError,"EQUIVOCATION"):self.s(dict(self.receipt,content_hash=protocol_hash(c)),c)
    def test_content_rebind(self):
        with self.assertRaisesRegex(ValueError,"CONTENT_MISMATCH"):self.s(c=dict(self.content,payload_hash="33"*32))
    def test_wrong_key(self):
        with self.assertRaisesRegex(ValueError,"KEY_NOT_ELIGIBLE"):self.s(key=self.keys[1])
    def test_domain_duplicate(self):
        r=copy.deepcopy(self.registry);r["witnesses"][1]["failure_domain"]=r["witnesses"][0]["failure_domain"]
        with self.assertRaisesRegex(ValueError,"REGISTRY_SHAPE"):self.s(dict(self.receipt,registry_hash=protocol_hash(r)),reg=r)
    def test_key_duplicate(self):
        r=copy.deepcopy(self.registry);r["witnesses"][1]["keys"][0]["public_key"]=r["witnesses"][0]["keys"][0]["public_key"]
        with self.assertRaisesRegex(ValueError,"DUPLICATE_REGISTRY_KEY"):self.s(dict(self.receipt,registry_hash=protocol_hash(r)),reg=r)
    def test_wrong_position(self):
        with self.assertRaisesRegex(ValueError,"POSITION_MISMATCH"):self.s(dict(self.receipt,logical_position="TARGET_ARMED"))
    def test_exact_arithmetic(self):
        self.assertEqual(bound(8,1,256),Fraction(1,128));self.assertEqual(cap(bound(8,1,256),2),Fraction(1,64));self.assertEqual(bound(8,1,1),1)
        self.assertFalse(report(256,0,1,1)["premise_verified"])
        self.assertEqual(report(256,0,1,1)["unadmitted_default_cap"]["numerator_dec"],"1")
        with self.assertRaises(ValueError):bound(256,-1,1)
if __name__=="__main__":unittest.main()
