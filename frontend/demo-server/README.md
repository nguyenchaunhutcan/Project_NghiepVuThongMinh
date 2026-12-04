# Demo thị trường trên localhost

Demo chạy từ nhánh `main`. Cần Node.js 22+, Python, JDK 21+ và kết nối Internet. Cài phụ thuộc từ thư mục gốc bằng PowerShell:

```powershell
npm ci --prefix frontend
python -m venv .venv-data
.\.venv-data\Scripts\python.exe -m pip install pandas numpy onnxruntime scikit-learn
npm run dev --prefix frontend
```

- Tài khoản local `nhutcan`, mật khẩu `123456`.
- Mở http://127.0.0.1:5173 sau khi Vite khởi động.
- Tài khoản và API demo nằm trong Vite, chỉ lắng nghe loopback. Phiên đăng nhập tồn tại 8 giờ hoặc đến khi khởi động lại server.
- Giá, OHLCV và danh mục VN100/VN30 được tải từ API công khai của https://caotuonghung.id.vn, cache tối đa 60 giây. Cần Internet. Ngày phiên được hiển thị theo dữ liệu nguồn.
- VNINDEX có nến Nhật, đường giá, MA, RSI, khối lượng và thanh chọn vùng thời gian.
- Dự báo được suy luận local bằng các file ONNX hiện có trong backend, cần Java/Javac 21+ và `.venv-data` có pandas, numpy, onnxruntime.
- VNINDEX tái sử dụng trực tiếp `CloseFeatures.java` và `ShockFeatures.java`. Dữ liệu seed được giữ nguyên và nối các phiên mới từ website. Mô hình chặn khi quá 63 phiên sau boundary refit, theo chính sách backend.
- Điểm T+20 có trạng thái EMA local riêng, có thể khác điểm đang được lưu trên server online. T+60/T+120 là bundle experimental trong repo. Đây là suy luận local trên dữ liệu cập nhật, không phải đọc kết quả dự báo đã lưu của website.
- Dự báo Logistic, CatBoost, RBF dùng lịch sử cập nhật từng mã và chỉ báo VNINDEX/VN30. Mã không đủ 61 phiên hợp lệ sẽ báo chưa đủ dữ liệu.
- `snapshot.json.gz` giữ metadata model của bộ mẫu cũ. Dữ liệu giá và kết quả dự báo lịch sử cũ không được dùng làm fallback cho chế độ cập nhật.

Đăng nhập demo thuộc server local và không gửi mật khẩu tài khoản demo lên website.

## Huấn luyện lại VNINDEX tại máy

Cài thêm `scikit-learn` trong môi trường Python của demo (`.venv-data\Scripts\python.exe -m pip install scikit-learn`). Đăng nhập, chọn kỳ hạn rồi bấm **Huấn luyện lại**. Bản demo huấn luyện Logistic riêng cho kỳ hạn đó từ lịch sử VNINDEX, gồm dữ liệu nền và các phiên đã đóng lấy từ API. Mỗi mẫu train phải có đủ số phiên tương lai để xác định nhãn. Mô hình được lưu tại `frontend/demo-server/.trained/` cùng thời điểm hoàn tất và ngày dữ liệu.

Bấm **Dự báo lại** để chạy Logistic vừa lưu. Trước khi huấn luyện lần đầu thành công cho một kỳ hạn, dự báo dùng gói ONNX gốc. Các gói ONNX và mô hình dự báo từng mã vẫn được giữ nguyên. Kết quả Logistic chưa được đánh giá theo cùng quy trình với các gói gốc.
