from app.domain.gateways import TokenCounter
from app.domain.message import Message, Role

MODEL_ROLES = {Role.USER, Role.ASSISTANT, Role.SYSTEM}
MESSAGE_OVERHEAD = 4


class CountTokens:
    def __init__(self, counter: TokenCounter) -> None:
        self._counter = counter

    def of_text(self, text: str) -> int:
        return self._counter.count(text)

    def of_message(self, message: Message) -> int:
        return self._counter.count(message.content) + MESSAGE_OVERHEAD

    def of_messages(self, messages: list[Message]) -> int:
        return sum(
            self.of_message(m) for m in messages if m.role in MODEL_ROLES
        )
