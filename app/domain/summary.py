from dataclasses import dataclass


@dataclass(frozen=True)
class SessionSummary:
    version: int
    covers_up_to_seq: int
    content: str
