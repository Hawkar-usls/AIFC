# FLOW R1 — adaptive flight outside the evidence boundary

Original contracts: [FLOW](https://github.com/Hawkar-usls/janus-meta-registry/blob/main/data/FLOW.json), [FLOW R1.1](https://github.com/Hawkar-usls/janus-meta-registry/blob/main/data/FLOW_R1_1.json).

This experimental advisory module allocates bounded diagnostic work using verified operational feedback. It cannot receive target or candidate bytes, modify the experiment plan, choose targets or promote evidence. Open trials must follow the existing immutable ledger protocol, including terminal recording on cancellation. It is not wired to a live source. Caller must authenticate operational receipts and keep a complete decision ledger. Existing conformance and external ratification gates are untouched.

Run: python -m unittest discover -s reference/tests -p test_flow_advisory.py -v

Cross-repository companion: [Fundamentum FLOW branch](https://github.com/Hawkar-usls/Janus-Fundamentum/tree/flow/r1-adaptive-flight). No new physical claim.
