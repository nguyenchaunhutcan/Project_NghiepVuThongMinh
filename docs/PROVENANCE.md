# Nguồn gốc và phạm vi kế thừa

| Thuộc tính | Giá trị |
| --- | --- |
| Đề tài | Hệ thống dự đoán xu hướng chứng khoán |
| Repo mới | https://github.com/nguyenchaunhutcan/Project_NghiepVuThongMinh |
| Repo nguồn | https://github.com/Hungcb123/CT250H_NienLuanChuyenNganh |
| Commit nguồn | `0163f61ae06da1fd704770274d463657353cc365` |
| Ngày chuẩn bị repo | 02/12/2026 |
| Cách lấy source | Snapshot các tệp được Git quản lý tại commit nguồn |

## Phần được giữ

Mã nguồn backend, frontend, script ML, test, dữ liệu snapshot đã được theo dõi,
ONNX/metadata triển khai, cấu hình Docker, công cụ vận hành và tài liệu nghiên cứu.
Tên package, API và hành vi nghiệp vụ được giữ nguyên trong lần tổ chức repo này.
Cấu hình entry của Vite được đổi từ URL pathname sang `fileURLToPath` để build
được trên Windows, kể cả đường dẫn có dấu và khoảng trắng.
Các thay đổi local chưa commit và khóa riêng trên máy không được đưa vào snapshot.

## Phần được loại khỏi bản repo gọn

- Thư mục tạm `tmp/`, output cá nhân và cache `catboost_info/`.
- Cấu hình agent/index gắn với máy nguồn.
- Bundle trung gian `.txt`, `.joblib`, `.npz`, `.pt`, `.pth`, `.lock` trong
  `ml/reports` và `ml/artifacts`. Các file ONNX vẫn được giữ.
- Symlink trỏ đến môi trường phụ thuộc trên máy tác giả.

Danh sách tệp đã giữ và đã loại có trong
[source-snapshot.json](source-snapshot.json). Một số báo cáo kế thừa còn liên kết
đến bundle đã loại; lấy lại từ đúng commit nguồn khi cần tái lập thí nghiệm đó.

```bash
git clone https://github.com/Hungcb123/CT250H_NienLuanChuyenNganh.git upstream-reference
git -C upstream-reference checkout 0163f61ae06da1fd704770274d463657353cc365
```

Bản repo mới bắt đầu bằng lịch sử commit riêng, không giả mạo lịch sử tác giả của
repo gốc. Đối chiếu lịch sử đầy đủ tại repo nguồn. README, hướng dẫn và quy trình
cộng tác mới bổ sung không chứng nhận lại các điểm số nghiên cứu được kế thừa.
