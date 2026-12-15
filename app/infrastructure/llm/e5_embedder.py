import torch
from transformers import AutoModel, AutoTokenizer

MODEL_NAME = "intfloat/multilingual-e5-small"
EMBEDDING_DIM = 384


class E5Embedder:
    model_name = MODEL_NAME

    def __init__(self, model_name: str = MODEL_NAME) -> None:
        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModel.from_pretrained(model_name)
        self._model.eval()

    def embed_query(self, text: str) -> list[float]:
        return self._embed(f"query: {text}")

    def embed_passage(self, text: str) -> list[float]:
        return self._embed(f"passage: {text}")

    def _embed(self, text: str) -> list[float]:
        inputs = self._tokenizer(
            text, padding=True, truncation=True, max_length=512, return_tensors="pt"
        )
        with torch.no_grad():
            output = self._model(**inputs)
        mask = inputs["attention_mask"].unsqueeze(-1)
        summed = (output.last_hidden_state * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp(min=1e-9)
        vector = torch.nn.functional.normalize(summed / counts, p=2, dim=1)[0]
        return vector.tolist()
