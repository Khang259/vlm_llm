# Quá trình cải tiến memory và retrieval

Tài liệu này ghi lại các bước từ lúc chat chưa có bộ nhớ đến trạng thái hiện tại. Mỗi mục gồm trạng thái trước khi áp dụng, kỹ thuật đã dùng, và chỗ thể hiện trong code. Nếu đoạn cũ đã bị thay hoặc xóa, phần đó được ghi lại bằng pseudo code.

## 0. Trạng thái ban đầu

Trước khi tách kiến trúc, toàn bộ luồng nằm trong `main.py` và `web_search.py`. Mỗi câu hỏi được gửi cho model như một lượt độc lập. Ảnh và search đã có từ commit đầu, nhưng không có lịch sử hội thoại.

Pseudo code của lượt hỏi lúc đó:

```text
messages = [{ role: "user", content: [{ type: "text", text: question }] }]
answer = generate(messages)
return answer
```

Hệ quả: hỏi `bầu trời màu gì`, rồi hỏi `trước đó tôi hỏi màu gì`, model không thấy câu trước. Checklist ghi nhận lỗi này ở mục memory.

Phiên bản text-only ngay trước khi làm memory cũng chỉ gửi đúng một message của câu hiện tại.

## 1. Clean architecture và lưu lịch sử chat

### Trước khi áp dụng

- Không có kết nối PostgreSQL trong luồng chat.
- Không có `session_id`.
- Không lưu câu hỏi và câu trả lời.
- `ask()` chỉ nhận một `question`.

### Kỹ thuật

Clean architecture tách domain, application, infrastructure và presentation. Mỗi lần chạy chat tạo một session mới. Tin nhắn được lưu với `seq` tăng dần. History gần nhất được đọc lại và đổi sang format message của Qwen2-VL.

### Phần thể hiện

- Kết nối DB: `app/infrastructure/db/connection.py`
- Tạo session: `app/application/create_session.py`, `app/infrastructure/db/pg_session_repository.py`
- Lưu tin với `seq` tiếp theo: `PgMessageRepository.add`
- Đọc N tin gần nhất, `status = ok`: `app/application/load_recent.py` và `list_recent_ok`

`LoadRecent` vẫn còn trong code, nhưng `ChatTurn` hiện không gọi hàm này nữa.

Pseudo code lúc mới làm memory:

```text
session_id = create_session(user_id)
history = load_recent(session_id, n=10)
save_message(session_id, role=user, content=question)  # seq = max(seq) + 1
answer = generate(history + current_question)
save_message(session_id, role=assistant, content=answer, status=ok)
# nếu generate lỗi: lưu assistant với status=error
```

`seq` được tính trong một câu SQL:

```text
INSERT messages
SELECT session_id, COALESCE(MAX(seq), 0) + 1, role, content, status
RETURNING seq
```

`load_recent` chỉ lấy `status = ok`, đảo về thứ tự tăng dần, rồi map:

```text
{ role: role, content: [{ type: "text", text: content }] }
```

Chỉ giữ role `user`, `assistant`, `system`.

## 2. Cửa sổ N tin không giữ được câu đầu phiên

### Trước khi áp dụng

History chỉ lấy N tin gần nhất, mặc định 10. Khi hội thoại dài hơn 10 tin, câu đầu bị cắt.

Quan sát lúc test:

```text
Bạn: câu hỏi đầu tiên tôi hỏi bạn là gì
Bot: Câu hỏi đầu tiên tôi hỏi bạn là "Hôm nay có gì vui không bạn?"
```

Câu đầu thật đã ra khỏi cửa sổ, model bịa câu trả lời. Auto-search cũng bị kích hoạt nhầm ở lượt đó.

### Kỹ thuật

Thay cửa sổ cố định bằng history theo session, rồi bổ sung đếm token và tóm tắt khi context dài. `load_recent` không còn là nguồn history của mỗi lượt.

## 3. Đếm token và summarizer

### Trước khi áp dụng

Context phụ thuộc số tin, không phụ thuộc độ dài token. Tin dài và tin ngắn được đối xử như nhau. Không có bản tóm tắt.

### Kỹ thuật

- Đếm token bằng tokenizer của Qwen2-VL.
- Ngân sách mặc định là `max_position_embeddings`, khoảng 32768.
- Khi context đạt 80% ngân sách, tóm tắt phần cũ, giữ 4 tin gần nhất.
- Lưu bản tóm tắt vào `session_summaries` với `version` và `covers_up_to_seq`.
- In số token mỗi lượt, và in log khi đạt ngưỡng.

Ngưỡng 80% được tính trên ngân sách token, không nén xuống sát 80%, để tránh tóm tắt lại ở lượt kế tiếp. Mục tiêu sau khi nén là khoảng 40% ngân sách.

### Phần thể hiện

- Đếm token: `app/application/count_tokens.py`, `QwenVL.count`
- Tóm tắt: `app/application/summarize_session.py`
- Lưu summary: `app/infrastructure/db/pg_summary_repository.py`
- Quyết định nén: `BuildContext._compress`
- In kiểm tra: `[tokens] context=... ngưỡng=...` và các dòng `[summarizer]`

Pseudo code:

```text
history = messages status=ok có seq > summary.covers_up_to_seq
used = tokens(summary) + tokens(history) + tokens(question) + 512
print("[tokens]", used, threshold)
if used >= 80% * budget:
    print("[summarizer] Đạt ngưỡng")
    older = history trừ 4 tin cuối
    summary = generate(summary cũ + older)
    lưu session_summaries
    history = 4 tin cuối
```

Bảng `messages` vẫn giữ toàn bộ tin. Summary chỉ dùng để rút context.

## 4. Lỗi quan sát được khi chat

Các lỗi này dẫn tới các bước sửa tiếp theo.

- Model lặp `màu xanh lá cây` đến khi chạm `max_new_tokens`. Đây là repetition loop, không phải exception.
- Câu `sao bạn biết` kích hoạt auto-search vì câu trả lời lần đầu khớp regex thiếu thông tin.
- Câu trả lời `tôi không thể trả lời` cũng khớp regex `không thể trả lời`, dù model đang nói không nhìn thấy.
- Câu `câu thứ hai tôi hỏi bạn là gì` bị trả lời sai vì model tự đếm lượt hỏi.

## 5. Giữ câu trả lời lần đầu khi auto-search

### Trước khi áp dụng

Khi câu trả lời lần đầu bị coi là thiếu thông tin, hệ thống search rồi generate lại. Câu lần đầu bị bỏ. Terminal chỉ in câu sau search, nên có lúc model bịa dựa trên nguồn web.

Pseudo code đã bị thay:

```text
answer = generate(history, question)
if looks_insufficient(answer):
    prompt = search(question) + nguồn
    return generate(history, prompt)
return answer
```

Có lúc đã in câu lần đầu để debug:

```text
print("[debug] câu trả lời lần đầu:", answer)
```

Hai dòng debug này đã bị xóa.

Sau đó từng ghép gợi ý tìm kiếm vào sau câu trả lời:

```text
return answer + "Gợi ý tìm kiếm:" + title + snippet + url
```

Cách này làm câu trả lời đứng sau phần search, và phần gợi ý nằm sau câu trả lời.

### Kỹ thuật

Giữ câu trả lời lần đầu. In câu đó trước phần search. Không generate lại từ kết quả web. Không gắn khối gợi ý vào cuối câu trả lời. Chỉ lưu câu trả lời lần đầu.

### Phần thể hiện

`app/application/answer_question.py`:

```text
answer = generate(history, question)
if looks_insufficient(answer):
    print("Bot:", answer)
    print("Câu trả lời thiếu thông tin → tự động search...")
    search(question)   # chỉ in tiêu đề nguồn
    return answer
```

`app/presentation/cli.py` không in lại câu trả lời nếu nó đã được in trước search.

Nhánh người dùng chủ động yêu cầu search vẫn generate dựa trên nguồn.

## 6. Retrieval theo thứ tự và theo nghĩa

### Trước khi áp dụng

History chỉ đọc lại tin theo `seq`. Không có bước tìm tin cũ theo nội dung câu hỏi. Bảng `message_embeddings` đã có trong schema nhưng chưa được dùng.

Câu hỏi theo vị trí, như `câu thứ hai tôi hỏi bạn là gì`, bị model nhớ lệch. Trong một lần test, câu thứ hai là `bầu trời màu gì`, model trả lời `Màu của quả táo là gì?`.

### Kỹ thuật

- Mỗi tin `status = ok` được embed bằng `intfloat/multilingual-e5-small`, 384 chiều.
- Cột `message_embeddings.embedding` đổi từ `VECTOR(1536)` sang `VECTOR(384)` vì model local không ra 1536 chiều.
- Câu hỏi theo thứ tự lấy tin `user` thứ N theo `seq`.
- Câu hỏi nhớ lại nội dung tìm theo cosine similarity.
- Kết quả được ghi thành ghi chú system và ghép vào context, bỏ tin trùng `seq`.

Ban đầu, tìm theo nghĩa chỉ chạy khi câu hỏi chứa memory marker.

Pseudo code đã bị thay:

```text
MEMORY_MARKERS = ["trước đó", "lúc nãy", "đã hỏi", "vừa nói", "bạn nhớ", ...]

if question_index(question) is not None:
    return nth_user_ok(session_id, index)
if any(marker in question for marker in MEMORY_MARKERS):
    return vector_search(question, top_k=5)
return []
```

`MEMORY_MARKERS` và `needs_memory` đã bị xóa khi chuyển sang hybrid search.

### Phần thể hiện

- Embed và lưu: `app/application/index_message.py`, `app/infrastructure/llm/e5_embedder.py`, `app/infrastructure/db/pg_embedding_repository.py`
- Lấy câu thứ N: `PgMessageRepository.nth_user_ok`
- Ghép context: `BuildContext._to_model`
- Ghi embedding sau mỗi lần lưu: `ChatTurn._store`

Quan sát sau bước này: retrieval tìm đúng `seq=1 user: chào bạn` cho câu đầu tiên, nhưng model vẫn trả lời không biết. Câu `tôi tên là ?` không chạy retrieval vì không chứa marker, dù seq 5 đã lưu `tôi tên là Đức cướp`.

## 7. Hybrid search

### Trước khi áp dụng

Retrieval theo nghĩa phụ thuộc memory marker. Câu hỏi không chứa marker thì không tìm lại tin cũ. Vector search dễ xếp câu hỏi giống query lên trước câu trả lời chứa thông tin, ví dụ `tôi tên là gì` đứng trước `tôi tên là Đức cướp`.

### Kỹ thuật

Hybrid search chạy cho mọi câu không phải câu hỏi theo thứ tự.

- BM25 xếp hạng theo từ khóa.
- Vector search lấy 10 tin gần nghĩa.
- Reciprocal Rank Fusion gộp hai danh sách và giữ 5 tin.
- Terminal in riêng kết quả `keyword`, `vector` và `hybrid`.

### Phần thể hiện

- `app/application/hybrid_search.py`: `keyword_rank`, `fuse`, BM25
- `app/application/retrieve_messages.py`: `_by_hybrid`
- `PgMessageRepository.list_ok`

Pseudo code:

```text
if question_index(question):
    return nth user message
keywords = BM25(question, all ok messages)[:10]
vectors = cosine_search(question)[:10]
return RRF(keywords, vectors)[:5]
print keyword, vector, hybrid
```

Trên session đã lưu, query `tôi tên là ?` đưa được `tôi tên là Đức cướp` vào kết quả hybrid.

## 8. Trạng thái trước Phase 1

Một lượt chat lúc đó đi theo thứ tự:

```text
history = summary + các tin ok sau covers_up_to_seq
đếm token, summarize nếu đạt 80% ngân sách
retrieval: theo thứ tự, hoặc hybrid search trên tin nhắn
generate câu trả lời lần đầu
nếu looks_insufficient: in câu lần đầu, search web, vẫn giữ câu lần đầu
lưu user và assistant, embed tin status=ok
```

## 9. Phase 1 — Chatbot RAG chỉ đọc

### Trước khi áp dụng

- Không có corpus tài liệu đã duyệt; grounding chính là history + web search.
- Không citation có cấu trúc (văn bản / mục / trang).
- Không ACL theo user trên document.
- Không model gateway (timeout / retry / fallback) và chưa stream token.
- Bảng `messages` thiếu citations, model_version, latency, tokens, cost.

### Kỹ thuật

- Ingest PDF `Patterns of Enterprise Application Architecture.pdf` → chunks + E5 embeddings.
- Retrieve hybrid (BM25 + vector) có filter ACL; lọc grounded theo từ khóa neo.
- Scope gate từ chối ngoài phạm vi / injection (F4).
- Không đủ căn cứ → template F3 + kênh hỗ trợ.
- Prompt bọc `UNTRUSTED_DOCUMENT`; trả lời tiếng Việt kèm citation.
- `ModelGateway`: timeout, retry exponential backoff, fallback an toàn.
- Stream token trên CLI; ALTER `messages` thêm telemetry.
- Chống lặp: `repetition_penalty`, `no_repeat_ngram_size`, cắt stream khi phát hiện lặp.

### Phần thể hiện

- Schema: `db/phase1_rag.sql`
- Ingest: `app/application/ingest_pdf.py`, `app/infrastructure/docs/pdf_loader.py`
- Retrieve + ACL: `app/application/retrieve_chunks.py`, `pg_chunk_repository`, `pg_acl_repository`
- Answer: `app/application/answer_from_docs.py`, `scope_gate.py`
- Gateway / stream: `app/infrastructure/llm/model_gateway.py`, `qwen_vl.py`
- Luồng: `chat_turn.py` → scope → retrieve docs → answer → lưu meta
- Verify: `scripts/verify_phase1.py`

Pseudo code một lượt Phase 1:

```text
history = build_context(session, question)
if out_of_scope(question): return refuse
chunks = retrieve_chunks(user_id, question)  # ACL + hybrid + grounded
if not chunks: return no_evidence + support_channel
answer = stream(generate(untrusted_docs + question))
save assistant với citations, model_version, latency_ms, tokens, cost
```

## 10. Việc còn mở (sau Phase 1)

- Eval đông lạnh / CI gate và shadow test 2 tuần chưa làm.
- Web search còn code nhưng không còn trên đường RAG Phase 1.
- `facts` vẫn chưa dùng.
- `LoadRecent` còn trong code nhưng không còn trên đường chat.
- Model 2B vẫn có thể trả lời lệch dù đã có chunk; chống lặp đã giảm nhưng chưa triệt tiêu mọi case.

## 11. Phase 2 — Công cụ chỉ đọc

### Trước khi áp dụng

- Chỉ có RAG / memory; không có tool schema, giới hạn bước, hay trace gọi công cụ.
- Web search không được đóng gói như công cụ có schema/scope.

### Kỹ thuật

- 3 công cụ chỉ đọc: `list_documents`, `search_documents_keyword`, `get_document_pages`.
- Mỗi tool có JSON schema + scope tối thiểu `documents:read`.
- `PlanTools` heuristic → `RunTools` (max 5 bước, timeout tổng).
- Lỗi tool báo rõ, không bịa kết quả; trace lưu `tool_traces`.
- Tách `CHAT_USER_ID` (user chat) và `CHAT_ACL_OWNER` (user được grant khi ingest) để test ACL đúng.

### Phần thể hiện

- Schema: `db/phase2_tools.sql`
- Tools: `app/infrastructure/tools/read_tools.py`
- Plan / run: `plan_tools.py`, `run_tools.py`, `answer_from_tools.py`
- Trace: `pg_tool_trace_repository.py`
- Verify: `scripts/verify_phase2.py`

Pseudo code:

```text
planned = plan_tools(question)
if planned:
    results = run_tools(planned, user_id)  # max_steps + timeout
    answer = answer_from_tools(results)    # lỗi → báo rõ
    save tool_traces
else:
    đi đường RAG Phase 1
```

## 12. Phase 3 — Công cụ ghi có xác nhận

### Trước khi áp dụng

- Tool chỉ đọc; không có lớp phê duyệt ghi, idempotency, quyền ghi theo phiên.

### Kỹ thuật

- Write harness: đề xuất → user `đồng ý`/`hủy` → mới thực thi; model không gọi ghi trực tiếp.
- Idempotency key gồm `user_id|tool|args`; hoàn tác trong 24h.
- Parse thời gian tương đối theo `USER_TIMEZONE`.
- Thiếu tiêu đề/thời gian → hỏi lại.
- Quyền ghi theo phiên (`cấp quyền ghi` / `thu hồi quyền ghi`) tách khỏi ACL đọc.

### Marker tạo nhắc (siết)

- Bắt buộc động từ tạo/đặt: `tạo nhắc`, `tạo lịch`, `đặt lịch`, `đặt nhắc`, `create reminder`.
- Câu kiểu `nhắc team họp lúc 9h ngày mai` (không có `tạo`/`đặt`) **không** vào luồng ghi.

### Phần thể hiện

- Schema: `db/phase3_write.sql`
- `plan_write.py`, `write_harness.py`, `parse_relative_time.py`
- Verify: `scripts/verify_phase3.py`

## 13. Việc còn mở (sau Phase 3, trước Phase 4)

- Eval đông lạnh / CI / shadow 2 tuần / benchmark gate đầy đủ.
- Canary production thật với traffic người dùng thật.
- Dashboard UI đầy đủ.
- Bộ test prompt injection ≥ 100 case.
- `facts` / `LoadRecent` vẫn chưa dùng trên đường chính.

## 14. Phase 4 — Hardening tối thiểu

### Kỹ thuật đã làm

- Feature flag theo nhóm/tool (`FF_*`), tắt được bằng `.env` + restart.
- Canary theo `%` hash `CHAT_USER_ID` (`CANARY_PERCENT`).
- Circuit breaker cho model gateway và tool đọc.
- Chaos hooks: `CHAOS_MODEL_TIMEOUT`, `CHAOS_TOOL_ERROR`, `CHAOS_RATE_LIMIT`.
- Metrics bảng `request_metrics` + `scripts/metrics_summary.py`.
- Che PII cơ bản trong log tool (`redact_pii`).
- Runbook: `RUNBOOK.md`.
- Smoke load/chaos: `scripts/load_smoke.py`, `scripts/chaos_check.py`.

### Phần thể hiện

- Schema: `db/phase4_ops.sql`
- Ops: `app/infrastructure/ops/*`
- Verify: `scripts/verify_phase4.py`
