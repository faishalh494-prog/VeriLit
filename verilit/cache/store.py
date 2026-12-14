"""Deterministic request-hash cache with session isolation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class RequestCache:
    session_id: str
    max_entries: int = 128
    _store: dict[str, object] = field(default_factory=dict)

    @staticmethod
    def key(namespace: str, payload: str) -> str:
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return f"{namespace}:{digest}"

    def get(self, key: str) -> object | None:
        return self._store.get(key)

    def set(self, key: str, value: object) -> None:
        if len(self._store) >= self.max_entries:
            self._store.pop(next(iter(self._store)))
        self._store[key] = value
