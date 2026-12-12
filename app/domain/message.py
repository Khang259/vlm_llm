from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class Status(str, Enum):
    OK = "ok"
    ERROR = "error"


@dataclass(frozen=True)
class Message:
    seq: int
    role: Role
    content: str
    status: Status
