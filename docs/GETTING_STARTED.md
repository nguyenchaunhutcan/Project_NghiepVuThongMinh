# Cài đặt và chạy dự án

## 1. Chuẩn bị

- Git; Docker và Docker Compose v2 cho cách chạy đồng bộ.
- Khi phát triển riêng: Node.js 22.12+ hoặc bản Node 22 mới hơn, npm,
  Java 21 và Maven 3.9+.
- Phần ML dùng môi trường Python 3.11 riêng; không cần cài Python để build web mặc định.

## 2. Cấu hình môi trường

Sao chép `.env.example` thành `.env` tại thư mục gốc. Thay các giá trị có tiền tố
`replace_` trước khi chạy. Tạo ba giá trị ngẫu nhiên bằng:

```bash
python -c "import secrets; print(secrets.token_hex(24)); print(secrets.token_hex(24)); print(secrets.token_hex(48))"
```

Dùng lần lượt cho `DB_PASSWORD`, `DB_APP_PASSWORD`, `JWT_SECRET`.
Secret chỉ lưu trong `.env` local, không commit vào repo.

`DB_PASSWORD` thuộc tài khoản PostgreSQL quản trị dùng cho migration;
`DB_APP_PASSWORD` thuộc tài khoản ứng dụng do migration tạo.
`JWT_SECRET` cần đủ dài cho cơ chế ký token của ứng dụng.

Các khóa Gemini, dữ liệu ngoài và embedding là tùy chọn. Khi chưa cấu hình,
những chức năng phụ thuộc các dịch vụ đó có thể không khả dụng.

## 3. Khởi động toàn bộ

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 backend frontend migrate
```

Truy cập `http://localhost`. Nginx chuyển tiếp API sang backend trong mạng Docker.
Compose hiện khởi tạo database mới; dữ liệu thị trường/tri thức trong database
cần được nạp riêng. Các snapshot trong `ml/data` không tự động trở thành dữ liệu DB.
Xem migration tại `backend/src/main/resources/db/migration` và các script thu thập
trong `ml/` trước khi chạy tác vụ nạp dữ liệu.

Nếu cổng 80 đã bị chiếm, thay port bên trái trong mapping `80:80` của frontend.
Để dừng các container mà vẫn giữ volume database:

```bash
docker compose down
```

## 4. Frontend trong môi trường phát triển

```bash
cd frontend
npm ci
npm run dev
```

Mở `http://localhost:5173`. Proxy `/api` mặc định dùng `http://localhost:8080`.
Biến `VNX_BACKEND_URL` cho phép đổi đích proxy khi chạy Vite.

## 5. Backend trong môi trường phát triển

Cần PostgreSQL 16 + pgvector và một database đã chuẩn bị migration.
Đặt biến môi trường `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`,
`JWT_SECRET` trong terminal hiện tại. Spring Boot không tự đọc file `.env`
theo cơ chế của Docker Compose.

```bash
cd backend
mvn spring-boot:run
```

Backend dùng cổng 8080. Unit test chạy bằng `mvn -B test`;
integration test database chỉ chạy khi có biến môi trường test tương ứng.

## 6. Kiểm tra trước khi tạo PR

Chạy `npm run test:security`, `npm run test:ui`, `npm run build` trong `frontend/`
và `mvn -B test` trong `backend/`. Chạy thêm các test ML bị ảnh hưởng nếu sửa pipeline.
Ghi rõ những test chưa chạy hoặc bị bỏ qua do thiếu dịch vụ/dữ liệu.
