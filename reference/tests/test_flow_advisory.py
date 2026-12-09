import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verifier"))
from flow_advisory import Option, Feedback, advise


class FlowAdvisoryTests(unittest.TestCase):
    def decide(self, options, history=(), budget=3, **changes):
        flags = dict(authorized=True, cancelled=False, trial_open=False,
                     free_only_confirmed=True)
        flags.update(changes)
        return advise(options, history, budget, **flags)

    def test_probe_and_unavailability(self):
        d = self.decide((Option("a", 1, False), Option("b", 2, True)))
        self.assertEqual((d.action, d.option, d.cost), ("probe", "b", 2))

    def test_feedback_adapts(self):
        opts = (Option("a", 1, True), Option("b", 1, True))
        past = (Feedback("a", False, "r1"), Feedback("b", True, "r2"),
                Feedback("a", False, "r3"))
        self.assertEqual(self.decide(opts, past).option, "b")
        changed = past + tuple(Feedback("b", False, "b"+str(i)) for i in range(8))
        changed += tuple(Feedback("a", True, "a"+str(i)) for i in range(8))
        self.assertEqual(self.decide(opts, changed).option, "a")

    def test_stop_and_frozen_trial(self):
        opts = (Option("a", 1, True),)
        for flags in ({"cancelled": True}, {"authorized": False},
                      {"free_only_confirmed": False}):
            self.assertEqual(self.decide(opts, **flags).action, "stop")
        self.assertEqual(self.decide(opts, budget=0).action, "stop")
        self.assertEqual(self.decide(opts, trial_open=True).action, "continue")
        self.assertEqual(self.decide(opts, trial_open=True, cancelled=True).action, "stop")
        self.assertEqual(self.decide((Option("a", 4, True),)).action, "defer")

    def test_replayed_receipt_rejected(self):
        opts = (Option("a", 1, True),)
        with self.assertRaises(ValueError):
            self.decide(opts, (Feedback("a", True, "r"), Feedback("a", False, "r")))


if __name__ == "__main__":
    unittest.main()
