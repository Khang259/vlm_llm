from collections.abc import Iterator
from threading import Thread
import warnings

import torch
from transformers import AutoProcessor, Qwen2VLForConditionalGeneration, TextIteratorStreamer

MODEL_ID = "Qwen/Qwen2-VL-2B-Instruct"


class QwenVL:
    def __init__(self, model_id: str = MODEL_ID) -> None:
        self.model_id = model_id
        self._model = Qwen2VLForConditionalGeneration.from_pretrained(
            model_id,
            torch_dtype=torch.bfloat16,
            device_map="cuda",
        )
        self._processor = AutoProcessor.from_pretrained(model_id)

    def count(self, text: str) -> int:
        return len(self._processor.tokenizer.encode(text, add_special_tokens=False))

    def max_context_tokens(self) -> int:
        return int(self._model.config.max_position_embeddings)

    def generate(self, messages: list[dict], max_new_tokens: int) -> str:
        return "".join(self.generate_stream(messages, max_new_tokens))

    def generate_stream(
        self, messages: list[dict], max_new_tokens: int
    ) -> Iterator[str]:
        text = self._processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self._processor(text=[text], padding=True, return_tensors="pt").to(
            "cuda"
        )
        streamer = TextIteratorStreamer(
            self._processor.tokenizer,
            skip_prompt=True,
            skip_special_tokens=True,
        )
        kwargs = dict(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
            repetition_penalty=1.15,
            no_repeat_ngram_size=8,
            streamer=streamer,
        )
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=".*flash attention.*",
                category=UserWarning,
            )
            thread = Thread(target=self._model.generate, kwargs=kwargs)
            thread.start()
            for token in streamer:
                yield token
            thread.join()
