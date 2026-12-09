from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class Status(StrEnum):
    INITIAL = "initial"
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Outcome:
    device: str
    status: Status
    finished_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    commit: str | None = None
    diff: str = ""
    added: int = 0
    removed: int = 0
    lines: int = 0
    hostname: str | None = None
    error: str | None = None
