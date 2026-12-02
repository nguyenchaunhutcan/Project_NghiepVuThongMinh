# Kiến trúc hệ thống

## Tổng quan

```mermaid
flowchart LR
    User[Người dùng] --> Web[React / TypeScript]
    Web --> Proxy[Nginx / Vite proxy]
    Proxy --> API[Spring Boot REST API]
    API --> DB[(PostgreSQL + pgvector)]
    API --> Inference[ONNX Runtime trong JVM]
    Market[Nguồn dữ liệu thị trường] --> Python[Python: xử lý / train / đánh giá]
    Python --> Models[ONNX + metadata]
    Models --> Inference
    API --> Optional[Gemini / dịch vụ ngoài tùy cấu hình]
```

## Thành phần

| Thành phần | Trách nhiệm | Mã nguồn |
| --- | --- | --- |
| Frontend | Màn hình, biểu đồ, gọi API, trạng thái người dùng | `frontend/src` |
| Backend | Xác thực, nghiệp vụ, dữ liệu thị trường và suy luận | `backend/src/main/java/com/equifolio` |
| Database | Lưu giao dịch, cấu hình, tri thức và dữ liệu nghiệp vụ | `backend/src/main/resources/db/migration` |
| ML | Chuẩn bị dữ liệu, tạo feature, nhãn, train, đánh giá, export | `ml` |
| Vận hành | Docker, reverse proxy, sao lưu và giám sát | `docker-compose.yml`, `frontend/nginx.conf`, `ops` |

## Luồng học máy

1. Lưu dữ liệu nguồn và thông tin xuất xứ; kiểm tra ngày, mã và chất lượng.
2. Tạo đặc trưng, gắn nhãn tương lai; chỉ dùng nhãn đã hoàn tất tại mốc train.
3. Chia theo thời gian; fit tiền xử lý trên train riêng của từng fold.
4. Đánh giá ngoài mẫu, lưu metric và dự đoán; chọn cấu hình bằng validation.
5. Export mô hình cùng thứ tự feature, scaler và metadata cần thiết.
6. Backend nạp mô hình đã chọn; frontend hiển thị kết quả do API trả về.

Một số nghiên cứu có worker Python riêng; xem cấu hình `ml.native-*` trong
`backend/src/main/resources/application.yml`. Không mặc định mọi thí nghiệm
trong repo đều đã được tích hợp vào ứng dụng.

## Các quyết định giữ nguyên

- Giữ package Java `com.equifolio`, tên image/container và định danh VNxCapital
  để không làm thay đổi tích hợp, migration, đường dẫn mô hình và kiểm thử.
- Tên đề tài, tài liệu giới thiệu và quản lý repo sử dụng tên dự án mới.
- Triển khai cloud, khóa dịch vụ và lịch chạy trong tài liệu kế thừa phải được
  cấu hình lại cho môi trường mới; việc sao chép source không tạo các dịch vụ đó.
