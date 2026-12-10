# Independent replication handoff — 10 December 2026

Status: **invitation / draft only; no independent scientific admission**.

The source snapshot is [bad4132a4c2b6c56fb19a3c2e1002276ddf434cd](https://github.com/Hawkar-usls/AIFC/tree/bad4132a4c2b6c56fb19a3c2e1002276ddf434cd). The companion manifest identifies 18 entrypoint files by Git blob SHA-1. These are not the entire normative corpus. The snapshot contains the full draft repository and reference implementation; its claim ceiling is unchanged.

## Work package A — independently authored Implementation B

1. Retrieve the pinned snapshot. Verify the manifest paths against the exact tree with `git rev-parse <commit>:<path>`.
2. Implement the public specification independently, in any appropriate language. Do not import Verifier A or adapt to its decision outputs. Record implementer identity, implementation provenance, exact code revision, toolchain, and independence/conflicts. Record specification ambiguities before consulting A.
3. Start with canonical UTF-8/JCS profile, duplicate keys, NFC, bounded integers, canonical reduced rational, typed framing, domain-separated hashes and genesis sentinel. Distinguish parser acceptance from exact stored-byte acceptance.
4. Next implement complete ledger/state machine, target selection and derivation, multiplicity, causal DAG, witness/key lifecycle, quorum/reconfiguration, freshness, entropy assumptions, statistical replay, evidence resolution and release gating. Do not equate passing one subset with full Implementation B.
5. Freeze the independently generated vector corpus, input bytes and expected outputs before comparison to A. Preserve disagreements and counterexamples, including invalid and null cases; no filtering after comparison.
6. Submit the independently authored code, exact revision, inputs, expected and actual outputs, artifact hashes, reproducible invocation, unsupported gates, and conflicts via the existing [replication form](https://github.com/Hawkar-usls/AIFC/issues/new?template=independent-replication.yml) and [issue #66](https://github.com/Hawkar-usls/AIFC/issues/66). No secrets or private keys.

## Work package B — independent custody and witnesses

The [existing SNAP! enrollment](https://github.com/Hawkar-usls/AIFC/issues/74) requires four independently administered failure domains (n=4, f=1, q=3) and independent entropy/security review. The external operator should describe public Ed25519 key identity, administrative and rollback boundaries, key lifecycle, anti-equivocation, durable retention and external ratification. Do not submit private keys. Four runners under one owner do not qualify.

Before any new challenge is begun, obtain a reviewed trial-creation certificate, exact pre-target freeze, deterministic future selector, justified history-wise entropy bound, multiplicity and frozen statistical analysis, and independent retention. Follow existing SNAP! policy: **no new scientific randomness campaign until the required external gates are satisfied**. Null and invalid outcomes must be published. A target source signature is not an entropy proof.

## Work package C — historical evidence review

The nine original artifact IDs and digests are pinned in `conformance/AIFC-AUTHORITY-RECEIPT-PROVENANCE-v2.json` at the source revision. The [bounded custody audit](https://github.com/Hawkar-usls/AIFC/actions/runs/48570729813) recovered 0/9 exact ZIPs; its [durable report](https://github.com/Hawkar-usls/AIFC/tree/evidence/original-custody-audit/conformance/original-custody-audit/48570729813/1) preserves both negative evidence and successful local SAL checks. Anyone holding a legitimate original copy can submit a public provenance pointer, original ID, exact SHA-256, and custody history for review. Never recreate a ZIP to fill an old ID. A new epoch must carry new receipt IDs and independent review.

Prior [SNAP! R2](https://github.com/Hawkar-usls/AIFC/actions/runs/46320801790) had 0 exact matches over 8 signed rounds and 1005/2048 matching bits; NOT_ADMITTED. This is not evidence of predictive advantage.

## Acceptance

A public contribution is not automatically an independent attestation. Evaluate provenance and independence first, then exact evidence, then scope. Local CI and this handoff do not advance GS, close the historical gates, certify a physical effect or establish Implementation B. All unresolved gates remain HOLD. This document invites review; it is not a claim that anyone accepted or performed it.
