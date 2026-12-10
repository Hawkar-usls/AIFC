import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/janus-beetle-memory-receiver.yml"


class ReceiverRestoreTest(unittest.TestCase):
    def restore(self, remote_status, fetch_status=0):
        workflow = WORKFLOW.read_text()
        block = workflow.split("      - name: Restore durable discovery inbox\n", 1)[1]
        block = block.split("        run: |\n", 1)[1].split("\n      - name:", 1)[0]
        script = "\n".join(line[10:] for line in block.splitlines())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            git = path / "git"
            git.write_text(
                "#!/bin/bash\n"
                'echo "$*" >> "$CALLS"\n'
                'if [[ "$1" == ls-remote ]]; then exit "$REMOTE_STATUS"; fi\n'
                'if [[ "$1" == fetch ]]; then exit "$FETCH_STATUS"; fi\n'
            )
            git.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}",
                       CALLS=str(path / "calls"), REMOTE_STATUS=str(remote_status),
                       FETCH_STATUS=str(fetch_status))
            result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
            return result.returncode, (path / "calls").read_text().splitlines(), result.stdout

    def test_existing_branch_is_restored(self):
        status, calls, output = self.restore(0)
        self.assertEqual(status, 0)
        self.assertIn("fetch origin beetle-memory", calls)
        self.assertIn("switch -C beetle-memory origin/beetle-memory", calls)
        self.assertIn("BEETLE_INBOX_BRANCH=EXISTING", output)

    def test_missing_branch_is_initialized(self):
        status, calls, output = self.restore(2)
        self.assertEqual(status, 0)
        self.assertIn("switch --orphan beetle-memory", calls)
        self.assertIn("BEETLE_INBOX_BRANCH=MISSING", output)

    def test_remote_failure_never_initializes_an_inbox(self):
        for error in (1, 124, 128):
            with self.subTest(error=error):
                status, calls, output = self.restore(error)
                self.assertEqual(status, error)
                self.assertEqual(calls, ["ls-remote --exit-code --heads origin beetle-memory"])
                self.assertIn("BEETLE_INBOX_BRANCH=LOOKUP_FAILED", output)

    def test_existing_branch_fetch_failure_never_switches(self):
        status, calls, output = self.restore(0, 128)
        self.assertEqual(status, 128)
        self.assertEqual(calls, [
            "ls-remote --exit-code --heads origin beetle-memory",
            "fetch origin beetle-memory",
        ])
        self.assertIn("BEETLE_INBOX_BRANCH=FETCH_FAILED", output)

    def test_workflow_runs_tests_without_pr_delivery(self):
        workflow = WORKFLOW.read_text()
        self.assertIn("  pull_request:\n", workflow)
        self.assertIn("      - 'tests/test_beetle_receiver_workflow.py'", workflow)
        validate, receive = workflow.split("  receive:\n", 1)
        self.assertIn("  contents: read", validate)
        self.assertIn("test_beetle_receiver_workflow.py -v", validate)
        self.assertIn("if: github.event_name != 'pull_request'", receive)
        self.assertIn("needs: validate", receive)
        self.assertEqual(workflow.count("ref: c35b9af34ce56a3545a8d60addc01f947997f4e8"), 2)


class PinnedReceiverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        receiver = Path(os.environ["BEETLE_RECEIVER_PATH"])
        spec = importlib.util.spec_from_file_location("beetle_memory_receiver", receiver)
        cls.receiver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.receiver)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.inbox = Path(self.temp.name) / "inbox"
        self.repo = "Hawkar-usls/AIFC"
        self.batches = {}
        self.entries = []

    def add_batch(self, sequence):
        batch_id = f"{sequence:020x}"
        packet = {
            "schema": "janus.beetle.repo_memory_batch.v1",
            "target_repository": self.repo,
            "batch_id": batch_id,
            "claim_ceiling": self.receiver.CLAIM_CEILING,
            "items": [{"target_repository": self.repo,
                       "epistemic_status": "DISCOVERY_INBOX__UNVERIFIED__NO_PROOF_AUTHORITY"}],
        }
        data = json.dumps(packet, sort_keys=True).encode()
        self.batches[batch_id] = data
        self.entries.append({"sequence": sequence, "batch_id": batch_id,
                             "sha256": hashlib.sha256(data).hexdigest()})

    def fetch(self, url, max_bytes):
        if url.endswith("/delivery.json"):
            data = json.dumps({"schema": "janus.beetle.delivery_queue.v1",
                               "target_repository": self.repo, "entries": self.entries,
                               "next_sequence": len(self.entries) + 1}).encode()
        else:
            batch_id = url.rsplit("/", 1)[-1].removesuffix(".json")
            if batch_id not in self.batches:
                raise FileNotFoundError(url)
            data = self.batches[batch_id]
        self.assertLessEqual(len(data), max_bytes)
        return data

    def stage(self):
        return self.receiver.stage(self.inbox, self.repo, fetch=self.fetch)

    def snapshot(self):
        return {str(p.relative_to(self.inbox)): p.read_bytes()
                for p in self.inbox.rglob("*") if p.is_file()}

    def test_corrupted_ack_and_durable_batch_fail_closed(self):
        self.add_batch(1)
        self.stage()
        self.add_batch(2)
        ack_path = self.inbox / "ACK.json"
        original = ack_path.read_bytes()
        for field, value in (("sha256", "0" * 64), ("batch_id", "0" * 20),
                             ("last_sequence", 3)):
            with self.subTest(field=field):
                ack = json.loads(original)
                ack[field] = value
                ack_path.write_text(json.dumps(ack))
                before = self.snapshot()
                with self.assertRaises(ValueError):
                    self.stage()
                self.assertEqual(before, self.snapshot())
        ack_path.write_bytes(original)
        batch = self.inbox / "batches" / f"{self.entries[0]['batch_id']}.json"
        batch.write_bytes(batch.read_bytes() + b"corrupt")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "corrupted durable batch"):
            self.stage()
        self.assertEqual(before, self.snapshot())

    def test_corrupted_sender_batch_and_malformed_ack_fail_closed(self):
        self.add_batch(1)
        self.stage()
        self.add_batch(2)
        self.batches[self.entries[1]["batch_id"]] += b"corrupt"
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            self.stage()
        self.assertEqual(before, self.snapshot())
        (self.inbox / "ACK.json").write_text("{")
        before = self.snapshot()
        with self.assertRaises(json.JSONDecodeError):
            self.stage()
        self.assertEqual(before, self.snapshot())

    def test_delayed_next_batch_preserves_ack_then_replays_idempotently(self):
        self.add_batch(1)
        self.assertEqual(self.stage()["last_sequence"], 1)
        self.add_batch(2)
        self.add_batch(3)
        delayed = self.batches.pop(self.entries[1]["batch_id"])
        before = self.snapshot()
        with self.assertRaises(FileNotFoundError):
            self.stage()
        self.assertEqual(before, self.snapshot())
        self.batches[self.entries[1]["batch_id"]] = delayed
        result = self.stage()
        self.assertEqual((result["status"], result["last_sequence"], result["new_batches"]),
                         ("STAGED_NOT_YET_PUSHED", 3, 2))
        ack = json.loads((self.inbox / "ACK.json").read_bytes())
        self.assertEqual(ack["status"], "INBOX_DURABLE_UNVERIFIED__NOT_RUNTIME_CONSUMPTION")
        self.assertEqual(ack["sha256"], self.entries[2]["sha256"])
        before = self.snapshot()
        self.assertEqual(self.stage()["status"], "UP_TO_DATE")
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
