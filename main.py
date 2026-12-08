import os
from io import BytesIO

import requests
import torch
from dotenv import load_dotenv
from PIL import Image
from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

from web_search import (
    build_prompt_with_search,
    format_search_context,
    looks_insufficient,
    needs_search,
    web_search,
)

load_dotenv()

model_id = "Qwen/Qwen2-VL-2B-Instruct"
default_image_path = (
    "D:/Prj/vlm_llm/"
    "1789439927061_275214116496251044_2920432797058524658_a45f0791e484ad45aaf5f2f257d1dc55.jpg"
)
EXIT_COMMANDS = {"exit", "quit", "q"}
HELP_TEXT = """
Lệnh:
  add <path|url>   Thêm ảnh (local hoặc internet)
  list             Xem danh sách ảnh đang dùng
  remove <số>      Xóa ảnh theo số thứ tự (bắt đầu từ 1)
  clear            Xóa hết ảnh
  help             Hiện hướng dẫn
  exit / quit / q  Thoát

Hỏi thường → trả lời theo ảnh (nếu có).
Có từ khóa tìm/tra cứu/search → search web (text-only, trừ khi câu hỏi nhắc ảnh).
Nếu câu trả lời thiếu thông tin → tự động search thêm 1 lần.
""".strip()


def is_url(source: str) -> bool:
    return source.startswith("http://") or source.startswith("https://")


def load_image(source: str) -> Image.Image:
    source = source.strip().strip('"').strip("'")
    if is_url(source):
        resp = requests.get(source, timeout=30)
        resp.raise_for_status()
        image = Image.open(BytesIO(resp.content)).convert("RGB")
    else:
        if not os.path.exists(source):
            raise FileNotFoundError(f"Không tìm thấy ảnh: {source}")
        image = Image.open(source).convert("RGB")

    image.thumbnail((768, 768))  # tiết kiệm VRAM trên RTX 3060
    return image


def mentions_image(question: str) -> bool:
    q = question.lower()
    return any(word in q for word in ("ảnh", "anh", "hình", "image", "photo", "pic"))


def ask(
    model,
    processor,
    images: list[Image.Image],
    question: str,
    max_new_tokens: int = 256,
) -> str:
    content = [{"type": "image"} for _ in images]
    content.append({"type": "text", "text": question})
    messages = [{"role": "user", "content": content}]

    text = processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    kwargs = {"text": [text], "padding": True, "return_tensors": "pt"}
    if images:
        kwargs["images"] = images

    inputs = processor(**kwargs).to("cuda")
    generated_ids = model.generate(**inputs, max_new_tokens=max_new_tokens)
    generated_ids = [
        out[len(inp) :] for inp, out in zip(inputs.input_ids, generated_ids)
    ]
    return processor.batch_decode(
        generated_ids,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False,
    )[0]


def run_search(question: str) -> str:
    print("Đang search trên internet...")
    results = web_search(question)
    context = format_search_context(results)
    print(f"Tìm được {len(results)} nguồn:")
    for i, item in enumerate(results, start=1):
        print(f"  [{i}] {item['title']}")
    return build_prompt_with_search(question, context)


def answer_question(
    model,
    processor,
    images: list[Image.Image],
    question: str,
) -> str:
    do_search = needs_search(question)
    prompt = question
    searched = False

    if do_search:
        try:
            prompt = run_search(question)
            searched = True
        except Exception as exc:
            print(f"Search lỗi: {exc}")
            return f"Không search được: {exc}"

    if not images and not searched:
        return (
            "Chưa có ảnh và câu hỏi không yêu cầu search. "
            "Dùng: add <path|url>  hoặc hỏi kèm từ khóa tìm/tra cứu/search."
        )

    # Search kiến thức web: bỏ ảnh không liên quan (tránh model bị nhiễu).
    # Chỉ giữ ảnh nếu user nhắc đến ảnh trong câu hỏi.
    use_images = images if (not searched or mentions_image(question)) else []
    max_tokens = 512 if searched else 256
    answer = ask(model, processor, use_images, prompt, max_new_tokens=max_tokens)

    # Thiếu thông tin → tự động search 1 lần (nếu chưa search)
    if not searched and looks_insufficient(answer):
        print("Câu trả lời thiếu thông tin → tự động search...")
        try:
            prompt = run_search(question)
            use_images = images if mentions_image(question) else []
            answer = ask(model, processor, use_images, prompt, max_new_tokens=512)
        except Exception as exc:
            print(f"Auto-search lỗi: {exc}")
            answer = f"{answer}\n\n(Auto-search thất bại: {exc})"

    return answer


def print_images(sources: list[str]) -> None:
    if not sources:
        print("Chưa có ảnh nào.")
        return
    print(f"Đang có {len(sources)} ảnh:")
    for i, source in enumerate(sources, start=1):
        print(f"  {i}. {source}")


def handle_command(
    raw: str,
    sources: list[str],
    images: list[Image.Image],
) -> bool:
    """Xử lý lệnh quản lý ảnh. Trả về True nếu đã xử lý (không hỏi bot)."""
    parts = raw.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "help":
        print(HELP_TEXT)
        return True

    if cmd == "list":
        print_images(sources)
        return True

    if cmd == "clear":
        sources.clear()
        images.clear()
        print("Đã xóa hết ảnh.")
        return True

    if cmd == "add":
        if not arg:
            print("Thiếu nguồn ảnh. Ví dụ: add D:/a.jpg  hoặc  add https://...")
            return True
        try:
            images.append(load_image(arg))
            sources.append(arg)
            print(f"Đã thêm ảnh #{len(sources)}: {arg}")
        except Exception as exc:
            print(f"Không thêm được ảnh: {exc}")
        return True

    if cmd in {"remove", "rm"}:
        if not arg.isdigit():
            print("Dùng: remove <số>  (xem list để biết số)")
            return True
        idx = int(arg)
        if idx < 1 or idx > len(sources):
            print(f"Số không hợp lệ. Hiện có {len(sources)} ảnh.")
            return True
        removed = sources.pop(idx - 1)
        images.pop(idx - 1)
        print(f"Đã xóa ảnh #{idx}: {removed}")
        return True

    return False


def main() -> None:
    if not os.getenv("YDC_API_KEY"):
        print("Cảnh báo: thiếu YDC_API_KEY trong .env — search sẽ không chạy được.")

    sources: list[str] = [default_image_path]
    images: list[Image.Image] = [load_image(default_image_path)]

    print("Đang load model (chỉ 1 lần)...")
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        model_id,
        torch_dtype=torch.bfloat16,
        device_map="cuda",
    )
    processor = AutoProcessor.from_pretrained(model_id)
    print("Sẵn sàng.")
    print(HELP_TEXT)
    print_images(sources)
    print()

    while True:
        raw = input("Bạn: ").strip()
        if not raw:
            continue
        if raw.lower() in EXIT_COMMANDS:
            print("Tạm biệt.")
            break
        if handle_command(raw, sources, images):
            print()
            continue

        answer = answer_question(model, processor, images, raw)
        print(f"Bot: {answer}\n")


if __name__ == "__main__":
    main()
