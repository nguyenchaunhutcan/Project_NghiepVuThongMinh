<div align="center">
  <img src="docs/assets/project-banner.svg" alt="Hệ thống dự đoán xu hướng chứng khoán" width="100%" />

  <p><strong>Hệ thống dự đoán xu hướng chứng khoán</strong></p>
  <p>Đồ án môn Nghiệp vụ thông minh</p>
  <p>Phân tích dữ liệu thị trường Việt Nam · Học máy theo thời gian · Ứng dụng web</p>

  [![CI](https://github.com/nguyenchaunhutcan/Project_NghiepVuThongMinh/actions/workflows/ci.yml/badge.svg)](https://github.com/nguyenchaunhutcan/Project_NghiepVuThongMinh/actions/workflows/ci.yml)
  ![React](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)
  ![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
  ![Java](https://img.shields.io/badge/Java-21-ED8B00)
  ![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)

  [Cài đặt](docs/GETTING_STARTED.md) · [Kiến trúc](docs/ARCHITECTURE.md) · [Machine Learning](docs/ML_GUIDE.md) · [Đóng góp](CONTRIBUTING.md)
</div>

## Giới thiệu

Dự án xây dựng hệ thống dự đoán xu hướng chứng khoán từ dữ liệu giá, khối lượng,
chỉ báo kỹ thuật và các nhóm đặc trưng thị trường. Kết quả được trình bày trên giao
diện web, cùng các công cụ theo dõi tài sản và mô phỏng quyết định đầu tư.

Đồ án môn **Nghiệp vụ thông minh** tập trung vào dự đoán và phân tích xu hướng
thị trường chứng khoán Việt Nam.

## Chức năng

| Nhóm | Nội dung trong mã nguồn |
| --- | --- |
| Dữ liệu | Thu thập và xử lý VNINDEX, VN30, VN100; dữ liệu cổ phiếu và đặc trưng thị trường |
| Học máy | So sánh XGBoost, Decision Tree, LightGBM, Random Forest, Logistic Regression và MLP trên D0–D6 |
| Ensemble | Kết hợp điểm dự đoán; đánh giá theo các khoảng thời gian và cấu hình đã lưu |
| Feature selection | Thí nghiệm Boruta, xếp hạng đặc trưng, tương quan và lựa chọn số lượng feature |
| Phân tích | Biểu đồ thị trường, phân tích tác động tin tức và kết quả mô hình |
| Nghiệp vụ | Sổ giao dịch, sổ tiết kiệm, phân bổ danh mục và cố vấn hỗ trợ người dùng |

Các báo cáo lịch sử mô tả từng lần chạy cụ thể. Không dùng điểm train làm điểm test
và không xem kết quả hồi cứu là cam kết dự đoán tương lai.

## Công nghệ

| Thành phần | Công nghệ |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| Backend | Java 21, Spring Boot 3.5, Spring Security, JPA, Flyway |
| Cơ sở dữ liệu | PostgreSQL 16, pgvector |
| Machine Learning | Python, scikit-learn, XGBoost, LightGBM, PyTorch, ONNX Runtime |
| Vận hành | Docker Compose, Nginx, GitHub Actions |

## Cấu trúc repo

```text
.
├── frontend/                 # Giao diện, biểu đồ và kiểm thử frontend
├── backend/                  # REST API, nghiệp vụ, migration và ONNX inference
├── ml/                       # Pipeline dữ liệu, huấn luyện và đánh giá
│   ├── data/                 # Snapshot dữ liệu được kế thừa
│   ├── deployment/           # Gói triển khai mô hình
│   ├── artifacts/            # ONNX và metadata; bỏ bundle huấn luyện trung gian
│   └── reports/              # Báo cáo và kết quả nghiên cứu đã lưu
├── docs/                     # Hướng dẫn, kiến trúc và tài liệu kỹ thuật
├── docker/                   # Khởi tạo PostgreSQL
├── ops/                      # Công cụ vận hành và sao lưu
├── scripts/                  # Tiện ích hỗ trợ
├── .github/                  # CI, issue templates và pull request template
├── .env.example              # Mẫu cấu hình local, không chứa khóa thật
└── docker-compose.yml        # Backend, frontend, database và migration
```

## Chạy demo dự báo trên máy

Từ nhánh `main`, làm theo [hướng dẫn chạy demo localhost](frontend/demo-server/README.md) để xem biểu đồ thị trường, huấn luyện lại VNINDEX và dự báo theo kỳ hạn.

## Chạy nhanh bằng Docker

Các nút **Huấn luyện lại** và **Dự báo lại** trong demo sử dụng API của Vite khi chạy theo hướng dẫn localhost ở trên.

Yêu cầu Git và Docker Compose v2. Frontend build sử dụng Node.js 22; backend dùng Java 21.

```bash
git clone https://github.com/nguyenchaunhutcan/Project_NghiepVuThongMinh.git
cd Project_NghiepVuThongMinh
cp .env.example .env
# Đặt DB_PASSWORD, DB_APP_PASSWORD và JWT_SECRET riêng trong .env.
docker compose up --build -d
```

PowerShell dùng `Copy-Item .env.example .env` thay cho `cp`.
Mở **http://localhost** sau khi các container sẵn sàng.
Xem [hướng dẫn đầy đủ](docs/GETTING_STARTED.md) để tạo secret, xem log,
chạy frontend/backend riêng và xử lý cấu hình tùy chọn.

## Huấn luyện và đánh giá

Đọc [hướng dẫn ML](docs/ML_GUIDE.md) trước khi chạy thí nghiệm.
Mỗi lần chạy phải lưu cấu hình, mốc dữ liệu, tập đặc trưng và kết quả ngoài mẫu.
Một số thí nghiệm cần bộ dữ liệu hoặc bundle theo phiên bản. Xem phần chuẩn bị
dữ liệu trong hướng dẫn học máy trước khi chạy.

## Kiểm thử

```bash
cd frontend
npm ci
npm run test:security
npm run test:ui
npm run build
```

```bash
cd backend
mvn -B test
```

CI kiểm tra frontend, unit test backend và một nhóm smoke test ML.
Các integration test cần PostgreSQL hoặc dịch vụ bên ngoài có cấu hình riêng;
CI mặc định không thay thế kiểm thử triển khai đầy đủ.

## Thành viên

| Thành viên | GitHub |
| --- | --- |
| Nguyễn Châu Nhựt Cần | [@nguyenchaunhutcan](https://github.com/nguyenchaunhutcan) |
| Trang Minh Chánh | [@minhchanhtrang](https://github.com/minhchanhtrang) |

Phân công công việc được quản lý bằng Issues và Pull Requests; mỗi thay đổi cần
mô tả kết quả kiểm tra tương ứng.

## Tài liệu và đóng góp

- [Mục lục tài liệu](docs/README.md)
- [Quy trình đóng góp](CONTRIBUTING.md)
- [Báo cáo lỗ hổng](SECURITY.md)
- [Lịch sử thay đổi](CHANGELOG.md)
- [Ghi nhận đóng góp và quyền sử dụng](NOTICE.md)

Repo gốc chưa kèm giấy phép chung. Bản sao này giữ thông tin tác giả và nguồn gốc;
chưa gán một giấy phép mã nguồn mở mới cho phần mã kế thừa.
