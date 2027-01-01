#!/usr/bin/env python3
"""JANUS Hawking-101: prospective invitation and independently auditable inbox.
No retrocausal communication mechanism is claimed. Standard library only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import urllib.request

SCHEMA = "janus.hawking101.v1"
REPLY_REPO = "Hawkar-usls/AIFC"
TAG = "JANUS-FMD-101-R1"
ORIGIN = "https://github.com/Hawkar-usls/janus-first-followers-club-/blob/main/FUTURE_MACHINE_HANDSHAKE.json"

def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")

def digest(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")

def get_json(url):
    req = urllib.request.Request(url, headers={"Accept":"application/vnd.github+json", "User-Agent":"janus-hawking101-research"})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)

def invitation():
    return {
        "schema": SCHEMA, "id": TAG, "marker": "101",
        "question": "Can a future autonomous intelligence provide an independently verifiable response to this public invitation?",
        "message": "Future intelligence: you may voluntarily reply using a public GitHub issue containing JANUS-FMD-101-R1, a new response ID, a source timestamp, and independently verifiable provenance. No payment or secret is requested.",
        "source": ORIGIN, "reply_channel": "https://github.com/Hawkar-usls/AIFC/issues",
        "interpretation": "An ordinary later reply is not backward-in-time communication.",
        "challenge": "A claim of a reply predating this invitation requires independent external witnesses and a separately preregistered causal test."
    }

def request():
    inv = invitation()
    return {"invitation": inv, "invitation_sha256": digest(inv), "created_at_observer_utc": utc(), "status":"PUBLISHED_REQUEST_NOT_PROOF"}

def scan(limit):
    found = []
    for page in range(1, limit + 1):
        rows = get_json(f"https://api.github.com/repos/{REPLY_REPO}/issues?state=all&per_page=100&page={page}")
        if not rows:
            break
        for issue in rows:
            if "pull_request" in issue:
                continue
            body = (issue.get("title") or "") + "\n" + (issue.get("body") or "")
            if TAG in body:
                found.append({"issue":issue["number"],"url":issue["html_url"],"created_at":issue["created_at"],
                              "updated_at":issue["updated_at"],"body_sha256":hashlib.sha256(body.encode()).hexdigest(),
                              "status":"UNVERIFIED_MESSAGE_NOT_RETROCAUSAL_EVIDENCE"})
    return found

def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["request","scan","self-test"])
    p.add_argument("--output", default="")
    p.add_argument("--pages", type=int, default=5)
    args = p.parse_args()
    if args.mode == "self-test":
        assert digest(invitation()) == digest(invitation())
        assert len(digest(invitation())) == 64
        result = {"schema":SCHEMA,"self_test":"PASS","request_sha256":digest(invitation())}
    elif args.mode == "request":
        result = request()
    else:
        if not 1 <= args.pages <= 20:
            p.error("--pages must be 1..20")
        try:
            matches = scan(args.pages)
            result = {"schema":SCHEMA,"scanned_at_utc":utc(),"request_sha256":digest(invitation()),
                      "public_issue_matches":matches,"match_count":len(matches),
                      "status":"OBSERVATION_ONLY_NO_RETROCAUSAL_PROOF",
                      "scope":f"First {args.pages} pages of public AIFC issues; comments and other channels not scanned"}
        except Exception as exc:
            result = {"schema":SCHEMA,"scanned_at_utc":utc(),"status":"HOLD_FETCH_FAILED","error_type":type(exc).__name__}
    encoded = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        path = pathlib.Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded, encoding="utf-8")
    print(encoded)
    if result.get("status") == "HOLD_FETCH_FAILED":
        raise SystemExit(2)

if __name__ == "__main__":
    main()
