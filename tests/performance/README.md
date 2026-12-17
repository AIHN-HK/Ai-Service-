# Performance (Locust): bản cũ

Các script Locust này đo **bản LangGraph cũ** để lấy số liệu cho báo cáo. Kết quả nằm ở `results/` và ở `../../results/` (hai thư mục trùng vai trò).

| File | Đo gì |
|---|---|
| `phase1_baseline.py` | Một người dùng, độ trễ cơ bản |
| `phase2_load.py` | Tải 10 người dùng |
| `phase5_context.py` | Hội thoại dài |
| `phase8_isolation.py` | Tách biệt dữ liệu giữa các người dùng |
| `common.py` | Hàm đo qua WebSocket, bộ câu hỏi dùng chung |

```bash
locust -f tests/performance/phase1_baseline.py --host=localhost:8000 --headless --users 1 --spawn-rate 1 --run-time 3m
```

**Chưa chạy được với agent mới:** các script gửi frame theo contract cũ. Muốn đo lại thì phải gửi frame đúng contract mới `{sessionId, message, profile_json, test_json, history, user_id}` và chỉ chờ 4 loại frame `start`, `token`, `end`, `error`. Xem README gốc.
