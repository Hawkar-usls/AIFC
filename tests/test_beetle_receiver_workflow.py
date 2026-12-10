import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/janus-beetle-memory-receiver.yml"


class ReceiverRestoreTest(unittest.TestCase):
    def restore(self, remote_status):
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
            )
            git.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}",
                       CALLS=str(path / "calls"), REMOTE_STATUS=str(remote_status))
            result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
            return result.returncode, (path / "calls").read_text().splitlines()

    def test_existing_branch_is_restored(self):
        status, calls = self.restore(0)
        self.assertEqual(status, 0)
        self.assertIn("fetch origin beetle-memory", calls)
        self.assertIn("switch -C beetle-memory origin/beetle-memory", calls)

    def test_missing_branch_is_initialized(self):
        status, calls = self.restore(2)
        self.assertEqual(status, 0)
        self.assertIn("switch --orphan beetle-memory", calls)

    def test_remote_failure_never_initializes_an_inbox(self):
        status, calls = self.restore(128)
        self.assertNotEqual(status, 0)
        self.assertEqual(calls, ["ls-remote --exit-code --heads origin beetle-memory"])


if __name__ == "__main__":
    unittest.main()
