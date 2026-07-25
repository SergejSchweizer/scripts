"""Shared unit-test fakes."""

from __future__ import annotations

import logging


class DummyLogger(logging.Logger):
    """Logger test double that accepts standard logging calls."""

    def __init__(self) -> None:
        super().__init__("dummy-test-logger")
        self.addHandler(logging.NullHandler())


class DummyResult:
    """Minimal completed-process test double."""

    def __init__(self, returncode: int = 0, stdout: str = "") -> None:
        self.returncode = returncode
        self.stdout = stdout
