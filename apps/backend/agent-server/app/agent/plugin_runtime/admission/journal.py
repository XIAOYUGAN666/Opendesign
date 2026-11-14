"""Track the in-process admissions used by checkpoint settlement."""

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from ..errors import PluginRuntimeError


@dataclass
class _Admission:
    thread: UUID
    references: set[str] = field(default_factory=set)
    closing: bool = False


class AdmissionJournal:
    def __init__(self):
        self._scopes: dict[str, _Admission] = {}
        self._epochs: dict[UUID, int] = {}

    def open(self, reference, thread):
        self._scopes[reference] = _Admission(thread)
        self._epochs[thread] = self._epochs.get(thread, 0) + 1

    def require_open(self, reference):
        record = self._scopes.get(reference)
        if record is None or record.closing:
            raise PluginRuntimeError("scopeUnavailable")
        return record

    def register(self, reference):
        record = self.require_open(reference)
        admission = "pa_" + uuid4().hex
        record.references.add(admission)
        self._epochs[record.thread] += 1
        return admission

    def boundary(self, reference):
        record = self._scopes[reference]
        return self._epochs[record.thread], frozenset(record.references)

    def closing(self, reference):
        record = self._scopes.get(reference)
        return record is not None and record.closing

    def close(self, reference):
        self._scopes[reference].closing = True

    def settle(self, reference, epoch, confirmed):
        record = self._scopes.get(reference)
        if record is None or self._epochs[record.thread] != epoch or not record.references <= confirmed:
            return False
        record.closing = True
        return True

    def release(self, reference):
        record = self._scopes.pop(reference)
        if all(other.thread != record.thread for other in self._scopes.values()):
            self._epochs.pop(record.thread, None)
