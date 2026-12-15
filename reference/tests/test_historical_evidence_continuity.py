import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verifier"))
from historical_evidence import EvidenceUnavailable, require_metadata, require_bytes

class EvidenceContinuityTests(unittest.TestCase):
    def test_not_found_and_gone_hold(self):
        for code in (404, 410, 403, 429, 503):
            def fail(_):
                raise HTTPError("https://api.github.com/", code, "test", {}, None)
            for read in (lambda: require_metadata(fail, "url", 42), lambda: require_bytes(fail, 42)):
                with self.subTest(code=code), self.assertRaises(EvidenceUnavailable) as ctx:
                    read()
                self.assertEqual(ctx.exception.artifact_id, 42)
    def test_expired_holds(self):
        with self.assertRaisesRegex(EvidenceUnavailable, "EXPIRED"):
            require_metadata(lambda _: {"id": 42, "expired": True}, "url", 42)
    def test_wrong_identity_left_for_strict_verifier(self):
        row = {"id": 43, "expired": True}
        self.assertIs(require_metadata(lambda _: row, "url", 42), row)
    def test_transport_unknown_holds(self):
        def fail(_):
            raise URLError("unavailable")
        with self.assertRaisesRegex(EvidenceUnavailable, "TRANSPORT_UNKNOWN"):
            require_bytes(fail, 42)
    def test_live_bytes_unchanged(self):
        self.assertEqual(require_bytes(lambda _: b"original", 42), b"original")
    def test_other_errors_not_swallowed(self):
        def fail(_):
            raise ValueError("malformed")
        with self.assertRaises(ValueError):
            require_metadata(fail, "url", 42)
