import re

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"\b(?:\+?84|0)\d{8,10}\b")


def redact_pii(text: str) -> str:
    cleaned = EMAIL.sub("[EMAIL]", text)
    cleaned = PHONE.sub("[PHONE]", cleaned)
    return cleaned
