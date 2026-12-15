# Checklist — VLM Chat + Search

## Đã xong

- [x] Lỗi FlashAttention2 (Phi-3.5): dùng `eager` hoặc cài `flash_attn`
- [x] Đổi nguồn ảnh từ URL sang path local
- [x] Lỗi import Qwen2-VL: nâng `transformers` ≥ 4.45
- [x] Chạy thử Qwen2-VL mô tả ảnh thành công

---

## A. Trải nghiệm chat

- [x] Load model **1 lần**, giữ process sống (không `uv run` lại mỗi câu)
- [x] Câu hỏi lấy từ `input()` (bỏ hardcode prompt)
- [x] Vòng lặp hỏi đáp + lệnh thoát (`exit` / `quit`)

## B. Nguồn ảnh linh hoạt

- [x] Load ảnh từ path local (giữ / chuẩn hóa)
- [x] Load ảnh từ URL internet
- [x] Hỗ trợ nhiều ảnh (số `{"type": "image"}` khớp `images=[...]`)
- [x] User nhập thêm path/URL ảnh trong session (`add` / `list` / `remove` / `clear`)

## C. Search thông tin rồi trả lời

**Quy tắc search (đã chốt):**

1. Search khi user **yêu cầu** (ví dụ: “tìm”, “tra cứu”, “search”…)
2. Nếu **không có đủ thông tin** để trả lời → **tự động search**

**Provider:** You.com Web Search SDK (`youdotcom`) + `YDC_API_KEY` trong `.env`

- [x] Thêm bước web search (You.com SDK / `web_search.py`)
- [x] Detect yêu cầu search từ câu hỏi user
- [x] Detect “thiếu thông tin” → trigger auto-search
- [x] Ghép kết quả search vào prompt rồi mới `generate`
- [x] Prompt có nguồn `[1][2]`; thiếu thì nói không chắc
- [x] Kết hợp ảnh + search trong cùng lượt hỏi (nếu đang có ảnh)

## D. Cải thiện kỹ thuật (phụ)

- [ ] Xử lý warning Flash Attention / cuDNN (không bắt buộc lúc đầu)
- [ ] Cân nhắc model text nhẹ hơn cho luồng chỉ text + search; giữ Qwen2-VL khi cần ảnh

## E. Vấn đề phát hiện khi test (cần làm tiếp)

### Context / memory trong phiên chat
- [x] **Không nhớ câu hỏi trước trong cùng 1 phiên** (chưa `quit`) — mỗi lượt hỏi độc lập
- [x] Thêm **conversation memory / chat history**: lưu `messages` vào PostgreSQL theo session, `load_recent` gửi lại N lượt trước khi `generate`
- [x] Đếm token bằng tokenizer của model; khi context đạt 80% ngân sách thì summarize và lưu `session_summaries`
- [x] Retrieval: lưu embedding tin nhắn, tìm theo thứ tự câu hỏi và theo nghĩa khi hỏi lại nội dung cũ
- [x] Hybrid search: xếp hạng BM25 theo từ khóa, xếp hạng vector, rồi gộp bằng RRF

### Cơ chế auto-search cần kiểm tra lại
- [ ] Hỏi thông tin ngoài lề / không truy cập được từ ảnh → **không tự gọi search** như kỳ vọng
- [ ] Hiện auto-search phụ thuộc nhiều vào từ khóa (`tìm`, `tra cứu`, `search`…) hoặc pattern “thiếu thông tin” sau khi model trả lời
- [ ] Cần cơ chế tốt hơn: **vẫn tự động search được mà không bắt buộc từ khóa** (ví dụ classify intent / model tự quyết định cần tool / heuristic câu hỏi kiến thức thời sự)
- [ ] Review lại luồng: hỏi → (thiếu context?) → gọi tool search → trả lời có nguồn

### Hallucination khi có ảnh
- [ ] **Bị hallucinate khi có ảnh** — model bịa / lệch khi ảnh + câu hỏi (đặc biệt câu không liên quan ảnh)
- [ ] Cần tách rõ: câu về ảnh vs câu kiến thức web; tránh gửi ảnh không liên quan vào prompt search/Q&A
- [ ] Cân nhắc system prompt / grounding chặt hơn (“chỉ nói những gì thấy trong ảnh / trong nguồn”)

### Giao diện Streamlit
- [ ] Build UI **Streamlit** để upload/insert file ảnh
- [ ] Hiển thị rõ khi nào gọi search, nguồn `[1][2]`, câu trả lời model
- [ ] Dùng UI để **kiểm tra tính đúng đắn** của luồng gọi (ảnh / search / memory) dễ hơn terminal

---

## Thứ tự làm gợi ý

1. Chat loop + `input()` (A) — done
2. Nguồn ảnh path/URL/multi (B) — done
3. Search theo yêu cầu + auto khi thiếu thông tin (C) — done (cần refine ở E)
4. Sửa memory + auto-search + giảm hallucinate ảnh (E)
5. Streamlit UI để test luồng (E)
6. Tối ưu warning / model (D)
