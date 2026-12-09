"""Dos lectores ficticios: devuelven exactamente el fixture, no infieren cobertura."""
from dataclasses import dataclass

from capture_contract import Capture


@dataclass(frozen=True, slots=True)
class FakeExecutionSource:
    snapshot: Capture | None

    def read(self):
        return self.snapshot


@dataclass(frozen=True, slots=True)
class FakeRegisterDestination:
    snapshot: Capture | None

    def read(self):
        return self.snapshot
