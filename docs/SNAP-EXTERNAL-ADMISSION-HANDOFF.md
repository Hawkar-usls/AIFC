# SNAP! — external admission and replication handoff

Status: **OPEN / external authorities not yet enrolled / NOT_ADMITTED**.

SNAP! R1 verified one FreeTSA timestamp and one Quicknet signature. R2 adds real
Tachyon predictions, an externally timestamped plan, CREATED batch, PRE_RETURN
batch, conditioning-view pilot, fixed rounds and terminal publication. Neither
run is an independent AIFC experiment in the normative sense.

## Required external operators

Freeze an externally ratified registry with n=4, f=1, q=3 distinct independently
administered failure domains. 2q=6 > n+f=5. Do not create keys on behalf of
operators or count different GitHub runners, timestamp endpoints or drand relays
as independent AIFC witnesses. A timestamp service signs an imprint, not an
anti-equivocation decision about an AIFC ledger.

Each prospective operator should submit only its public Ed25519 key, stable
witness ID, key ID, independently auditable administrative/failure-domain
description, key lifecycle policy, public authority/provenance evidence and
agreement to preserve and compare append-only ledger heads. Keep private keys
with the operators. Independent acceptance and ratification must precede the
first new experiment plan. An internally created registry is not its own
ratification evidence.

Use the existing AIFC witness-registry, experiment-plan-receipt,
experiment-plan-quorum, witness-receipt and quorum-certificate schemas. Sign
the native AIFC-ED25519-DIRECT-TYPED-V1 preimage. Do not translate an RFC3161
timestamp into a native Ed25519 receipt. For every logical position require
at least q eligible unique failure domains bound to the same experiment,
registry and exact object hash. Maintain external freshness, conflict
detection and terminal publication outside the candidate controller.

## Entropy authority

Use the pinned Quicknet chain and one fixed selector/identity derivation.
Source: https://docs.drand.love/docs/security-model/ and
https://docs.drand.love/docs/specification/ .
A threshold key compromise allows future outputs to be computed; a valid BLS
signature does not establish earliest generation or a conditional
information-theoretic probability of 2^-256. Require a separate review of
the computational null, threshold security, early-signing and source history,
complete pre-target conditioning and the conservative guessing bound. No
numeric bound is admitted until supporting evidence is independently accepted.

## Native handoff

Use docs/REPLICATION_GUIDE-v0.2.md and the content-addressed evidence store.
Supply actual external receipts and ratification material, not placeholders.
The current native verifier can be executed as:

    python reference/verifier/aifc_verify_v06.py --package replay-package.json --store-index evidence-store/index.json --store-root evidence-store/

Its historical key lifecycle and other scientific gates remain blocked in
current source. Green local replay cannot override them. An independent
implementation and external replication remain necessary.

Public intake: use the existing independent-replication issue template.
Do not publish credentials or private keys. No ratification candidate,
operator participation, or accepted entropy bound is asserted by this file.
