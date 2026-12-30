"""EvidenceContext — shared state plus rule execution diagnostics."""
import hashlib
import json

class EvidenceContext:
    def __init__(self, initial: dict = None):
        self._data = dict(initial or {})
        self._rule_statuses = {}
        self._execution_outcome = None
        self._active_capture_rule = None
        self._input_reads = []

    def has(self, key: str) -> bool:
        present = key in self._data
        if self._active_capture_rule is not None:
            self._input_reads.append({
                "rule_id": self._active_capture_rule,
                "context_key": key,
                "access_method": "has",
                "present": present,
                "fingerprint": None,
                "fingerprint_status": "presence_only",
            })
        return present

    def has_all(self, keys) -> bool:
        return all(self.has(k) for k in keys)

    def get(self, key: str, default=None):
        present = key in self._data
        value = self._data.get(key, default)
        if self._active_capture_rule is not None:
            fingerprint = None
            fingerprint_status = "missing" if not present else "unsupported"
            if present:
                try:
                    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
                    fingerprint = "sha256:" + hashlib.sha256(encoded).hexdigest()
                    fingerprint_status = "fingerprinted"
                except (TypeError, ValueError, OverflowError):
                    fingerprint_status = "unsupported"
            self._input_reads.append({
                "rule_id": self._active_capture_rule,
                "context_key": key,
                "access_method": "get",
                "present": present,
                "fingerprint": fingerprint,
                "fingerprint_status": fingerprint_status,
            })
        return value

    def begin_input_capture(self, rule_id: str) -> None:
        if self._active_capture_rule is not None:
            raise RuntimeError("rule input capture is already active")
        self._active_capture_rule = rule_id

    def end_input_capture(self) -> None:
        self._active_capture_rule = None

    @property
    def input_reads(self) -> list:
        return [dict(record) for record in self._input_reads]

    def set(self, key: str, value) -> None:
        self._data[key] = value

    def update(self, mapping: dict) -> None:
        self._data.update(mapping)

    def snapshot(self) -> dict:
        return dict(self._data)

    def set_execution_outcome(self, status: str) -> None:
        self._execution_outcome = status

    def consume_execution_outcome(self):
        status = self._execution_outcome
        self._execution_outcome = None
        return status

    def record_rule_status(self, rule_id: str, status: str, *, missing_inputs=None, missing_outputs=None, error=None) -> None:
        self._rule_statuses[rule_id] = {
            "status": status,
            "missing_inputs": list(missing_inputs or []),
            "missing_outputs": list(missing_outputs or []),
            "error": error,
        }

    @property
    def rule_statuses(self) -> dict:
        return {
            rule_id: {
                **record,
                "missing_inputs": list(record["missing_inputs"]),
                "missing_outputs": list(record["missing_outputs"]),
            }
            for rule_id, record in self._rule_statuses.items()
        }
}
