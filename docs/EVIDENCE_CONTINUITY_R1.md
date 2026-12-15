# Evidence continuity R1 — incident and recovery contract

2026-12-09: the SAL v1.4 and v1.5 checks on Conductor PR #77 failed at historical Actions artifact metadata lookup (HTTP 404). All six referenced source runs list zero artifacts; nine pinned artifacts are unavailable in those lists. No releases were listed during the audit. Expiry is a possible explanation, not proven. The historical receipts, IDs, digests, and scientific claim ceilings are unchanged.

- 31224356379: 9011542150, 9011548464
- 31224356683: 9011541276
- 31226916602: 9012409581, 9012413383
- 31226916624: 9012408634
- 31229795995: 9013357830, 9013364432
- 31229796000: 9013358172

Availability failures yield EVIDENCE_HOLD and a nonzero exit. Wrong metadata or bytes still fail the original strict verification. No archive is substituted for live verification in these historical versions.

For future public, reviewed evidence, use the manually authorized durable original evidence capture workflow on main. Supply original run ID, artifact ID, exact source SHA and receipt-pinned digest. Capture validates origin and exact original ZIP bytes, stores original + manifest in a uniquely named draft GitHub release, and checks round-trip bytes; do not overwrite assets. Review and publish separately. Draft releases are not immutable; the independently pinned digest remains the integrity anchor. No additional paid provider is configured. The workflow does not grant normative authority and is not an automatic archive scheduler.

Historical recovery requires original ZIP bytes and independently verifiable provenance. A fresh rerun is new evidence and requires a new versioned receipt and independent review, not replacement of historical receipt IDs. Until either recovery or separately admitted prospective lineage, SAL live gates remain blocked. Conductor readiness and historical scientific authority are distinct gates; no bypass proposed here.
