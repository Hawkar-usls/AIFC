"""Fail-closed availability classification; never substitutes evidence."""
from urllib.error import HTTPError, URLError

class EvidenceUnavailable(RuntimeError):
    """No conclusion about the historical claim can be drawn."""
    def __init__(self, artifact_id, stage, reason):
        self.artifact_id, self.stage, self.reason = artifact_id, stage, reason
        super().__init__(f"EVIDENCE_HOLD:{artifact_id}:{stage}:{reason}")

def _read(read, argument, artifact_id, stage):
    try:
        return read(argument)
    except HTTPError as exc:
        reason = "NOT_FOUND" if exc.code == 404 else "GONE" if exc.code == 410 else f"HTTP_{exc.code}"
        raise EvidenceUnavailable(artifact_id, stage, reason) from exc
    except (URLError, TimeoutError) as exc:
        raise EvidenceUnavailable(artifact_id, stage, "TRANSPORT_UNKNOWN") from exc

def require_metadata(api_get, url, artifact_id):
    row = _read(api_get, url, artifact_id, "METADATA")
    # Only classify expiration after identifying the exact requested object.
    if row.get("id") == artifact_id and row.get("expired") is True:
        raise EvidenceUnavailable(artifact_id, "METADATA", "EXPIRED")
    return row

def require_bytes(artifact_bytes, artifact_id):
    return _read(artifact_bytes, artifact_id, artifact_id, "ZIP")
