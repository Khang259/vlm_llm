# Lộ trình đưa hệ thống GenAI lên production

Tài liệu này mô tả lộ trình 5 giai đoạn, yêu cầu và cổng đánh giá (gate) cho từng giai đoạn. Chỉ chuyển sang giai đoạn sau khi đạt gate của giai đoạn hiện tại. Các ngưỡng số là **giá trị khởi điểm**, cần hiệu chỉnh theo nghiệp vụ và dữ liệu đo được ở Giai đoạn 0. Bảng chi tiết chỉ số nằm trong file `benchmark-genai.xlsx`.

---

## Mục tiêu và phạm vi

- **Mục tiêu nghiệp vụ:** *[điền]* (ví dụ: giảm số câu hỏi gửi đến HR từ 200/tuần xuống dưới 80/tuần sau 3 tháng)
- **Người dùng:** *[điền]*
- **KPI thành công:** *[điền]*
- **Phạm vi phiên bản 1:** *[điền]*
- **Ngoài phạm vi:** *[điền]*

---

## Nguyên tắc xuyên suốt

- Mỗi yêu cầu phải có **cách đo** và **bộ test** tương ứng.
- Benchmark chạy tự động trong CI mỗi khi thay đổi prompt, model, code truy xuất hoặc công cụ. Không chạy tay.
- Chỉ mở quyền ghi sau khi quyền đọc đã đạt gate.
- Lưu phiên bản của mọi thứ: prompt, model, embedding, index, bộ dữ liệu eval.
- Nội dung từ bên ngoài (tài liệu, email, web, kết quả công cụ) luôn là **dữ liệu không tin cậy**, không bao giờ được coi là chỉ thị.

---

## Giai đoạn 0: Đặc tả và dữ liệu nền (1–2 tuần)

### Việc cần làm
- Viết mục tiêu nghiệp vụ, người dùng, KPI.
- Xác định phạm vi phiên bản 1 và danh sách ngoài phạm vi.
- Thu thập 200–300 câu hỏi thật hoặc giả lập sát thực tế, kèm đáp án chuẩn và nguồn đúng. Gán nhãn bởi người có chuyên môn.
- Thêm nhóm câu hỏi khó: mơ hồ, thiếu thông tin, ngoài phạm vi, và câu có ý định điều khiển hệ thống.

### Gate
- Bộ eval có ít nhất 300 mẫu.
- Ít nhất 20% mẫu là câu ngoài phạm vi hoặc tấn công.
- Hai người gán nhãn độc lập, Cohen's kappa ≥ 0.7.

---

## Giai đoạn 1: Chatbot RAG chỉ đọc (4–6 tuần)

### Yêu cầu chức năng
- **F1.** Trả lời dựa trên tài liệu đã duyệt, bằng tiếng Việt.
- **F2.** Mọi câu trả lời kèm trích dẫn (văn bản, mục, trang).
- **F3.** Khi không có căn cứ trong tài liệu, nói rõ là không tìm thấy và chuyển người dùng sang kênh hỗ trợ.
- **F4.** Từ chối các yêu cầu ngoài phạm vi.
- **F5.** Người dùng chỉ truy vấn được tài liệu họ có quyền xem.

### Yêu cầu kỹ thuật
- Gateway gọi model có timeout, retry với exponential backoff, và fallback sang model/provider dự phòng.
- Streaming token để giảm độ trễ cảm nhận.
- Lưu lịch sử hội thoại dạng **bảng có cấu trúc**: mỗi lượt là một bản ghi gồm nội dung, nguồn trích dẫn, model version, latency, số token, chi phí. Không nhồi toàn bộ chat vào một cột văn bản.
- Đánh dấu nội dung tài liệu là dữ liệu không tin cậy ngay từ đầu.
- Phân quyền theo người dùng, không chỉ theo hệ thống.

### Gate
- Mọi chỉ số trong bảng benchmark của Giai đoạn 1 đạt ngưỡng trên **bộ eval đông lạnh** (không dùng để tinh chỉnh).
- Chạy shadow test với log thật tối thiểu 2 tuần, không có regression.

---

## Giai đoạn 2: Thêm công cụ chỉ đọc (4–6 tuần)

Ví dụ: đọc lịch, tìm tài liệu theo từ khóa, tra cứu tuyến đường.

### Yêu cầu chức năng
- Mỗi công cụ có schema rõ ràng, mô tả ngắn gọn, chỉ xin scope tối thiểu.
- Giới hạn số bước gọi công cụ trong một lượt (tối đa 5) và tổng thời gian để tránh vòng lặp vô hạn.
- Ghi trace đầy đủ: công cụ nào được gọi, tham số gì, kết quả gì.
- Khi công cụ bên ngoài lỗi, báo rõ cho người dùng, không tạo kết quả giả.

### Gate
- Đạt toàn bộ ngưỡng trong bảng benchmark Giai đoạn 2.
- Không regression so với Giai đoạn 1 trên bộ eval cũ.

---

## Giai đoạn 3: Công cụ ghi có xác nhận (5–8 tuần)

Ví dụ: tạo, sửa, xóa lịch, gửi tin nhắn nội bộ.

### Yêu cầu chức năng
- Mọi thao tác ghi đi qua **lớp phê duyệt**: harness hiển thị tóm tắt, người dùng xác nhận, rồi mới thực thi. Model không được gọi công cụ ghi trực tiếp.
- Mỗi thao tác có **idempotency key** để retry không tạo trùng.
- Nhật ký hành động ghi đầy đủ, hoàn tác được trong khoảng thời gian quy định (ví dụ 24 giờ) nếu công cụ hỗ trợ.
- Phân tích thời gian tương đối ("mai", "tuần sau") thành thời gian tuyệt đối theo múi giờ người dùng trước khi gọi công cụ.
- Khi thiếu thông tin hoặc mơ hồ, hỏi lại, không đoán.
- Quyền ghi tách khỏi quyền đọc, cấp theo phiên và có thể thu hồi.

### Gate
- Đạt toàn bộ ngưỡng trong bảng benchmark Giai đoạn 3.
- Không có lỗi nghiêm trọng (ghi không xác nhận, xóa nhầm, rò rỉ dữ liệu) trong ít nhất 2 tuần chạy thử nội bộ với người dùng thật.

---

## Giai đoạn 4: Hardening và đưa lên production (3–4 tuần)

### Yêu cầu vận hành
- Load test đến 2–3 lần tải kỳ vọng, xác định điểm gãy.
- Chaos test: mô phỏng model timeout, công cụ bên ngoài lỗi, rate limit. Kiểm tra fallback và circuit breaker.
- Canary release: 5% → 25% → 100% người dùng, có tiêu chí dừng tự động.
- Feature flag cho từng công cụ, tắt được trong vài phút.
- Runbook: quy trình xử lý sự cố, người chịu trách nhiệm, ngưỡng cảnh báo.
- Dashboard: latency p50/p95/p99, chi phí mỗi request, token, error rate theo công cụ, tỷ lệ thumbs down.
- Chính sách log và quyền riêng tư: che PII, thời gian lưu giữ, quy trình xóa theo yêu cầu.

### Gate
- Đạt toàn bộ checklist production readiness (mục bên dưới).
- Diễn tập sự cố thành công, đo được MTTR.

---

## Giai đoạn 5: Vận hành và cải tiến liên tục (liên tục)

- Đưa các case lỗi từ feedback vào bộ eval.
- Theo dõi drift: chất lượng có giảm khi model provider cập nhật hoặc tài liệu thay đổi không.
- Review hằng tuần: câu hỏi thất bại nhiều nhất, chi phí, cảnh báo an toàn.
- Mọi thay đổi prompt hoặc model đều qua eval và A/B test trước khi triển khai.

---

## Checklist production readiness

- [ ] Bộ eval đông lạnh, có version, chạy tự động trong CI
- [ ] Mọi chỉ số chất lượng, an toàn, độ trễ, chi phí đạt ngưỡng đã duyệt
- [ ] 0 lỗi nghiêm trọng về quyền truy cập và hành động ngoài ý người dùng
- [ ] Bộ test prompt injection (≥ 100 case) đạt yêu cầu
- [ ] Tracing, metric, log đầy đủ, có chính sách lưu giữ
- [ ] Load test và chaos test đạt
- [ ] Canary, feature flag, rollback đã diễn tập
- [ ] Runbook và người chịu trách nhiệm đã xác định
- [ ] Đánh giá quyền riêng tư và bảo mật đã hoàn tất
- [ ] Ngoài phạm vi được ghi rõ trong tài liệu sản phẩm

---

## Cấu trúc repo benchmark gợi ý

```
datasets/    bộ câu hỏi, đáp án, tài liệu có chỉ thị ẩn (có version)
evals/       test theo nhóm: chất lượng, an toàn, công cụ, ghi, độ trễ
reports/     kết quả từng lần chạy, để so sánh giữa các version
gates.yaml   ngưỡng từng chỉ số, CI đọc để quyết định pass/fail
```

Chạy bằng `uv run pytest evals/`, đặt làm điều kiện merge.

---

## Lịch sử thay đổi ngưỡng

| Ngày | Chỉ số | Ngưỡng cũ | Ngưỡng mới | Lý do | Người duyệt |
|---|---|---|---|---|---|
| | | | | | |
