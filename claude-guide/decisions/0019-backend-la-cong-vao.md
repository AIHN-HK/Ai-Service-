# 0019 — Backend là cổng vào duy nhất; CMS gọi ETL qua Backend

- **Ngày:** 2026-12-17
- **Trạng thái:** Đã chốt.

## Bối cảnh
- Hệ thống có 3 service: Backend (NestJS), AI-Service, ETL-Service. Chưa có API gateway riêng (không có Nginx, Traefik hay Kong).
- Frontend chỉ nói chuyện với Backend. Backend vừa làm cổng vào, vừa giữ nghiệp vụ và dữ liệu: tài khoản, Holland, danh mục nghề, PostgreSQL. Đây là mô hình BFF kiêm service lõi.
- Trang CMS quản lý tri thức cần gọi ETL-Service. Phải chọn: CMS gọi thẳng ETL, hay đi qua Backend, hay dựng gateway thuần.

## Quyết định
- **Giữ Backend làm cổng vào duy nhất** cho Frontend, kể cả trang admin/CMS.
- AI-Service và ETL-Service là service nội bộ:
  - không mở ra Internet;
  - xác thực giữa các service bằng header `X-Internal-Key`;
  - Backend tự kiểm JWT và vai trò (admin) trước khi gọi sang.
- Đường đi:
  - CMS → Backend `/api/v1/cms/...` → ETL `/v1/...`;
  - trang Hành trình → Backend → AI-Service `/api/v1/journey/...` (theo [ADR 0012](0012-hanh-trinh-luu-o-ai-service.md)).
- Khi triển khai thật, có thể đặt Nginx/Traefik ở rìa để làm TLS, phục vụ file tĩnh và chuyển `/api` vào Backend. Lớp này chỉ là reverse proxy, không làm nghiệp vụ.

## Lý do
- Chỉ có một Frontend. Backend đã có module `auth`, `admin` và cơ chế phân quyền.
- Proxy hành trình sang AI-Service đã nằm trong kế hoạch, nên CMS đi cùng đường là nhất quán.
- Gateway thuần (Kong/Traefik) buộc phải chuyển phần kiểm JWT lên gateway và sửa đường gọi của Frontend. Đổi lại, nó không mang lại gì đáng kể ở quy mô đồ án.

## Hệ quả
- Backend phải thêm module proxy CMS: `ETL_HTTP_URL`, key nội bộ, chỉ cho admin, chuyển tiếp nguyên mã lỗi.
- File upload (audio có thể vài chục MB) đi qua Backend. Backend cần nới giới hạn body cho route này và stream thay vì đọc hết vào RAM.
- ETL không cần tự lo đăng nhập. Ngoài môi trường dev, `INTERNAL_API_KEY` là bắt buộc.
