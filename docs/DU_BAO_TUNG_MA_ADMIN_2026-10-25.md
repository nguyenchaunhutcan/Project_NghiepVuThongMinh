# Dự báo từng mã dành riêng cho admin — 25/10/2026

## Chức năng

Trong **Thị trường → Cổ phiếu → Bảng giá chứng khoán**, tài khoản admin có thêm mục thu gọn **Dự báo từng mã**. Nhập mã thuộc phạm vi huấn luyện, chọn **Xem dự báo** để xem xu hướng sau **1 tháng (20 phiên)**, ngày dữ liệu, điểm tăng và kiểm định lịch sử. Không đặt lệnh hay thay đổi phân bổ tài sản.

Người dùng thường và khách không thấy mục này. API dự báo vẫn kiểm tra quyền độc lập với giao diện; biết URL hoặc sửa localStorage không cấp quyền.

## Sửa cột “Tín hiệu ONNX” bị ghi sai

Trước đây `MarketTab.tsx` tạo `signal` bằng chính biến động giá trong ngày:

```ts
signal: changeRatio > 0 ? 'BULLISH' : changeRatio < 0 ? 'BEARISH' : 'NEUTRAL'
```

Sau đó hiển thị `+1 Mua` / `-1 Bán` dưới tiêu đề “Tín hiệu ONNX”. Đoạn này **không chạy ONNX**, không dự báo tương lai và không đủ cơ sở làm khuyến nghị giao dịch.

Đã bỏ cột này và phép gán signal ở bước ghép giá cập nhật. Giữ giá, thay đổi trong ngày, khối lượng và nút đặt lệnh mô phỏng; rút gọn tiêu đề bảng và tên cột. Không đổi các dự báo VN-Index hợp lệ ở những phần khác.

## Phân quyền

`AdminForecastAccess` yêu cầu đồng thời:

```java
adminId > 0
&& authentication.isAuthenticated()
&& principal instanceof UserPrincipal
&& principal.getId() == adminId
&& "admin".equals(principal.getUsername())
```

`ADMIN_FORECAST_USER_ID` được gắn với ID **4** của tài khoản có username `admin` đang tồn tại trong database này. Không cấu hình biến này thì mặc định khóa tính năng. Nếu triển khai database khác phải xác định lại đúng ID, không sao chép số 4 một cách máy móc.

Gắn thêm ID để khi admin đổi username, người đăng ký/đổi tên thành `admin` về sau không tự có quyền. Đây là quyền hẹp của chức năng, không biến tài khoản đó thành quản trị viên của mọi API khác.

- `GET /api/v1/admin/stock-forecast/access`: người đăng nhập xem mình có quyền không.
- `GET /api/v1/admin/stock-forecast?ticker=FPT`: chỉ đúng admin được chạy dự báo.
- Khách gọi API bị 401; tài khoản khác bị 403 trước khi service chạy.

## Model riêng và ý nghĩa đầu ra

Không dùng model xếp hạng cổ phiếu v3 để suy ra chiều tăng/giảm. Điểm xếp hạng là thứ tự tương đối giữa các mã, khác mục tiêu dự báo giá tăng tuyệt đối.

Model mới là `StandardScaler + LogisticRegression`, xuất ONNX vào **`backend/src/main/resources/admin-stock-forecast/`**, độc lập với toàn bộ model thị trường cũ. Mã train: `ml/train_admin_stock_direction.py`.

- Mục tiêu: `Close(t+20) > Close(t)`; không xét phí, thuế, giá vào lệnh hoặc lãi vượt VN-Index.
- 8 đặc trưng: lợi suất 5/20/60 phiên, độ lệch chuẩn lợi suất 20 phiên, mức giảm so với đỉnh 60 phiên, lợi suất thị trường 20 phiên, lợi suất tương đối 20 phiên và khoảng cách tới MA20.
- Nguồn train: snapshot đã lưu `ml/data/research/equity_20261023_close_v3`, xác minh checksum qua manifest; không tải thêm dữ liệu mạng khi train.
- Chia theo thời gian: dữ liệu train trước 2025, loại nhãn chưa kết thúc trước ranh giới test. Test từ 02/01/2025 đến 25/09/2026, là ngày đặc trưng cuối có đủ 20 giá đóng cửa tương lai trong snapshot.
- Cấu hình cố định `C=0.1`; không quét nhiều cấu hình để lấy kết quả đẹp trên test này.
- Sau khi đo kiểm định, fit bản phục vụ trên các nhãn đã quan sát được tới ngày dữ liệu cuối; không coi đó là model được đánh giá lại độc lập.
- Mỗi ngày có tổng trọng số train như nhau. Universe gồm 30 cổ phiếu hiện tại và 3 ETF đã có trong snapshot; mã ngoài phạm vi được báo chưa hỗ trợ.

Điểm tăng là đầu ra model nhân 100 để tiện đọc. **Chưa hiệu chuẩn thành độ tin cậy/xác suất thực tế**, không phải tỷ lệ lãi kỳ vọng:

| Điểm | Hiển thị |
|---|---|
| Từ 55 | Nghiêng tăng |
| Từ trên 45 đến dưới 55 | Chưa rõ xu hướng |
| Đến 45 | Nghiêng giảm |

Ngưỡng này dành cho cách hiển thị, chưa được tối ưu và chứng minh thành chiến lược giao dịch. Không tạo nhãn Mua/Bán.

## Kết quả và giới hạn

| Chỉ số test lịch sử | Kết quả |
|---|---:|
| AUC — khả năng xếp trường hợp tăng cao hơn giảm, 0,5 gần ngẫu nhiên | 0,532 |
| Accuracy — tỷ lệ đoán đúng chiều tại ngưỡng 0,5 | 52,12% |
| Accuracy của cách luôn đoán chiều phổ biến trong train | 52,80% |
| Brier — sai số bình phương của đầu ra 0–1, nhỏ hơn tốt hơn | 0,24900 |
| Brier của đầu ra cố định bằng tỷ lệ tăng trong train | 0,24932 |
| Số dòng train / test | 29.916 / 13.664 |
| Sai lệch lớn nhất ONNX Python so với sklearn trên mẫu parity | 5,96 × 10⁻⁸ |

**Chất lượng còn thấp, chưa vượt cách đoán đơn giản theo accuracy.** Giao diện ghi rõ chỉ dùng kiểm tra nội bộ. Không tuyên bố đây là model đủ chất lượng đầu tư.

Các dòng test có nhãn 20 phiên chồng lấn và nhiều mã cùng ngày; 13.664 dòng không phải 13.664 quan sát độc lập. Test là kiểm tra lịch sử trên tập mã hiện tại, không phải kiểm định forward mù hay bằng chứng sinh lợi sau phí. Giá do nhà cung cấp báo, chưa xác minh đầy đủ điều chỉnh cổ tức/chia tách; có thiên lệch sống sót do tập mã hiện tại. Chưa có hiệu chuẩn xác suất hoặc khoảng tin cậy.

## Khi bấm dự báo, dữ liệu lấy từ đâu?

Backend dùng 61 phiên gần nhất từ `close-history.json` khởi tạo bằng snapshot đã xác minh (tới 23/10/2026), sau đó ghép thêm các phiên **sau ngày snapshot** từ `market_prices`, ghép mã với VNINDEX theo ngày. File lịch sử riêng có checksum trong contract. Không ghi đè hoặc vá lịch sử của bảng giá chung. Cách này xử lý việc bảng `market_prices` hiện thiếu một số phiên đầu tháng 10, đồng thời giữ đặc trưng cùng nguồn lịch sử với dữ liệu train. Không trộn giá database cũ vào đoạn snapshot; không nội suy giá cho ngày thiếu. Màn hình ghi rõ ngày và nguồn dữ liệu. Chỉ dùng thứ Hai–thứ Sáu và ngày đủ điều kiện kết thúc phiên (sau 15:30 giờ Việt Nam cho ngày hiện tại). Đây là quy tắc thời gian của ứng dụng, chưa phải lịch nghỉ lễ sàn đầy đủ. Không gọi giá từ frontend, không lấy chiều biến động hôm nay làm dự báo.

Thiếu giá, giá không hợp lệ, dữ liệu quá cũ, hoặc bước nhảy giá trên 20% trong đoạn đầu vào thì từ chối dự báo để kiểm tra dữ liệu. Bước nhảy không mặc nhiên bị kết luận là sai; đó có thể là corporate action chưa được xác minh. Có đủ dữ liệu không có nghĩa giá đã được đối chiếu hoàn chỉnh với sàn.

Mỗi lần bấm chạy đặc trưng và inference với dữ liệu đang lưu; **không train lại mỗi lần bấm**, không tạo cron mới. Luồng cập nhật giá hiện có tiếp tục cung cấp dữ liệu. Huấn luyện lại model này là công việc riêng về sau. Không sửa lịch hay model dự báo thị trường.

## Kiểm chứng

- Build backend và frontend TypeScript/Vite thành công. Vite còn cảnh báo chunk lớn như trước.
- **7 test mới qua**: khóa theo ID + username, mặc định khóa khi chưa cấu hình, công thức đặc trưng Java đối chiếu Python, output ONNX đối chiếu sklearn, dùng lịch sử riêng khi bảng cũ khuyết giá, từ chối mã chưa hỗ trợ và kiểm tra quyền HTTP. Nhóm 5 test phân quyền cũ `SecurityRoutesTest` cũng qua.
- **Chromium + API thật trên bản sao database**: khách 401, tài khoản thường 403, admin 200; nút chỉ hiện cho admin; không còn cột ONNX sai; mã ngoài phạm vi có lỗi rõ ràng; thay mã xóa kết quả cũ; mobile không tràn trang; không có lỗi JavaScript.
- Ví dụ FPT trong lần kiểm tra: dữ liệu 23/10/2026, điểm tăng 51,8/100, kết luận **Chưa rõ xu hướng**. Đây là kết quả lần kiểm tra đó, không phải cam kết cho lần chạy sau.
- Tài khoản validation dùng khóa ký riêng, không dùng khóa JWT production; không sửa thông tin/tài sản hay tạo giao dịch trong database chính. Database và container validation được dọn sau kiểm tra.
- SHA-256 của 42 file mô hình/optimizer thị trường được bảo vệ vẫn khớp trước đợt sửa; chỉ thêm model trong thư mục riêng.

Các số liệu kiểm định là trên toàn bộ tập mã, không phải accuracy riêng của FPT hay bất kỳ mã đang chọn. Màn hình đặt phần kiểm định trong mục mở rộng để giữ giao diện gọn.

## Triển khai

Đã triển khai backend/frontend vào các container hiện tại. Kiểm tra sau triển khai trên localhost: API dự báo chặn khách 401, chặn tài khoản thường 403, capability của tài khoản thường là false; đăng nhập/đăng xuất còn hoạt động, API thị trường công khai trả 200. Biến runtime đã gắn đúng tài khoản admin hiện có.

15 tài nguyên model thị trường trong JAR đang chạy có hash khớp bản được bảo vệ; 4 tài nguyên của tính năng admin trong JAR khớp source. Không thay đổi khóa JWT, mật khẩu database, dữ liệu tài khoản hay lịch dự báo thị trường trong đợt tính năng này. Kiểm tra trình duyệt admin thật được thực hiện trên bản sao database với khóa test riêng, không tạo token admin bằng khóa production.

Không xác minh lại được toàn bộ luồng HTTPS công khai từ môi trường này; kiểm tra triển khai dùng localhost/nginx hiện tại. Tải lại trang khi dùng bản mới.
