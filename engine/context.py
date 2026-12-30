"""EvidenceContext — shared state plus rule execution diagnostics."""


class EvidenceContext:
    def __init__(self, initial: dict = None):
        self._data = dict(initial or {})
        self._rule_statuses = {}
        self._execution_outcome = None

    def has(self, key: str) -> bool:
        return key in self._data

    def has_all(self, keys) -> bool:
        return all(self.has(k) for k in keys)

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value

    def update(self, mapping: dict) -> None:
        self._data.update(mapping)

    def snapshot(self) -> dict:
        return dict(self._data)

    def set_execution_outcome(self, status: str) -> None:
        """Set an explicit non-error outcome for the currently executing rule."""
        self._execution_outcome = status

    def consume_execution_outcome(self):
        status = self._execution_outcome
        self._execution_outcome = None
        return status

    def record_rule_status(
        self,
        rule_id: str,
        status: str,
        *,
        missing_inputs=None,
        missing_outputs=None,
        error=None,
    ) -> None:
        """Record execution metadata separately from taxpayer evidence."""
        self._rule_statuses[rule_id] = {
            "status": status,
            "missing_inputs": list(missing_inputs or []),
            "missing_outputs": list(missing_outputs or []),
            "error": error,
        }

    @property
    def rule_statuses(self) -> dict:
        """Return a defensive copy of rule execution statuses."""
        return {
            rule_id: {
                **record,
                "missing_inputs": list(record["missing_inputs"]),
                "missing_outputs": list(record["missing_outputs"]),
            }
            for rule_id, record in self._rule_statuses.items()
        }
