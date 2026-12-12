def to_model_message(role: str, text: str) -> dict:
    return {"role": role, "content": [{"type": "text", "text": text}]}
