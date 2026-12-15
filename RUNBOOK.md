# Runbook vận hành GenAI (Phase 4)

## Người chịu trách nhiệm

- On-call mặc định: team sở hữu repo `vlm_llm`
- Kênh hỗ trợ user: giá trị `SUPPORT_CHANNEL` trong `.env`

## Tắt nhanh tính năng (feature flag)

Sửa `.env` rồi restart process:

| Flag | Tác dụng |
|------|----------|
| `FF_RAG=false` | Tắt trả lời RAG |
| `FF_READ_TOOLS=false` | Tắt toàn bộ tool chỉ đọc |
| `FF_WRITE_TOOLS=false` | Tắt toàn bộ thao tác ghi |
| `FF_TOOL_LIST_DOCUMENTS=false` | Tắt từng tool đọc |
| `FF_WRITE_CREATE_REMINDER=false` | Tắt tạo nhắc |

Mục tiêu: tắt được trong vài phút bằng đổi env + restart.

## Canary

- `CANARY_PERCENT=5` → khoảng 5% user (hash `CHAT_USER_ID`)
- Tăng dần: `5` → `25` → `100`
- Tiêu chí dừng: error_rate cao hoặc circuit open liên tục — hạ `CANARY_PERCENT=0` hoặc `5`

## Circuit breaker

- Model: `CIRCUIT_FAILURE_THRESHOLD`, `CIRCUIT_OPEN_SECONDS`
- Khi open: gateway chuyển fallback an toàn
- Tool đọc: tạm từ chối gọi tool, báo rõ lỗi

## Chaos test

```env
CHAOS_MODEL_TIMEOUT=true
CHAOS_TOOL_ERROR=list_documents
CHAOS_RATE_LIMIT=true
```

Chạy `uv run python scripts/chaos_check.py` rồi tắt các biến trên.

## Metrics

Bảng `request_metrics`: route, ok, latency_ms, canary, error_type.

```sql
SELECT route, COUNT(*),
       AVG(latency_ms)::int AS avg_ms,
       AVG(CASE WHEN ok THEN 0 ELSE 1 END) AS error_rate
FROM request_metrics
WHERE created_at > now() - interval '1 hour'
GROUP BY route
ORDER BY 2 DESC;
```

Hoặc: `uv run python scripts/metrics_summary.py`

## Ngưỡng cảnh báo (khởi điểm)

- error_rate > 5% trong 15 phút
- p95 latency > 30s
- circuit model `open` > 2 phút

## PII và lưu giữ

- Log tool args qua `redact_pii` (che email/SĐT)
- `LOG_RETENTION_DAYS` (mặc định 30): xóa metrics/traces cũ theo yêu cầu

```sql
DELETE FROM request_metrics WHERE created_at < now() - interval '30 days';
DELETE FROM tool_traces WHERE created_at < now() - interval '30 days';
```

## Sự cố thường gặp

1. User bị block canary → tăng `CANARY_PERCENT` hoặc đổi user test
2. Ghi bị từ chối → kiểm tra `cấp quyền ghi` và `FF_WRITE_TOOLS`
3. Model timeout → xem fallback/circuit; chạy chaos rồi tắt
4. ACL denied → `CHAT_USER_ID` vs `CHAT_ACL_OWNER`
