import torch
from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

MODEL_ID = "Qwen/Qwen2-VL-2B-Instruct"


class QwenVL:
    def __init__(self, model_id: str = MODEL_ID) -> None:
        self._model = Qwen2VLForConditionalGeneration.from_pretrained(
            model_id,
            torch_dtype=torch.bfloat16,
            device_map="cuda",
        )
        self._processor = AutoProcessor.from_pretrained(model_id)

    def generate(self, messages: list[dict], max_new_tokens: int) -> str:
        text = self._processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self._processor(text=[text], padding=True, return_tensors="pt").to("cuda")
        generated_ids = self._model.generate(**inputs, max_new_tokens=max_new_tokens)
        generated_ids = [
            out[len(inp) :] for inp, out in zip(inputs.input_ids, generated_ids)
        ]
        return self._processor.batch_decode(
            generated_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )[0]
