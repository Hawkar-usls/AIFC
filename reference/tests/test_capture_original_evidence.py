import hashlib
import io
from pathlib import Path
import sys
import unittest
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from capture_original_evidence import capture

class ArchiveCaptureTests(unittest.TestCase):
    def setUp(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("report.txt","evidence")
        self.raw=b.getvalue()
        self.sha="a"*40
        self.digest="sha256:"+hashlib.sha256(self.raw).hexdigest()
        self.run={"id":1,"head_sha":self.sha,"status":"completed","conclusion":"success"}
        self.row={"id":2,"name":"sal-v14-lineage-activation-1","digest":self.digest,"expired":False,
                  "workflow_run":{"id":1,"head_sha":self.sha}}
    def call(self, raw=None):
        return capture(1,2,self.sha,self.digest,lambda u:self.row if "/artifacts/" in u else self.run,
                       lambda _: self.raw if raw is None else raw)
    def test_original_round_trip(self):
        raw,m=self.call()
        self.assertEqual(raw,self.raw)
        self.assertFalse(m["authority_promotion"])
    def test_substitute_zip_rejected(self):
        with self.assertRaisesRegex(ValueError,"DIGEST_MISMATCH"):
            self.call(b"replacement")
    def test_wrong_run_rejected(self):
        self.row["workflow_run"]["id"]=9
        with self.assertRaisesRegex(ValueError,"ORIGIN_BINDING_MISMATCH"):
            self.call()
    def test_wrong_head_rejected(self):
        self.run["head_sha"]="b"*40
        with self.assertRaisesRegex(ValueError,"ORIGIN_BINDING_MISMATCH"):
            self.call()
    def test_unapproved_name_rejected(self):
        self.row["name"]="private-data-1"
        with self.assertRaisesRegex(ValueError,"UNAPPROVED_EVIDENCE_NAME"):
            self.call()
