# Cập nhật giao diện và nguồn giá vàng — 23/10/2026

Đã sửa source, chưa deploy hoặc thay đổi dữ liệu production. Các bản vá bảo mật ở lượt trước vẫn được giữ lại.

## Giao diện

- Form cổ tức có vùng nhập số lớn, phần thuế/thực nhận tách riêng và bố cục dễ đọc hơn.
- Đặt lệnh chuyển sang hộp thoại gọn, co giãn theo màn hình, không còn panel dài trống. Giá, số lượng, phí và tổng tiền được phân cấp rõ hơn.
- Các thẻ vai trò tài sản, bảng tái cân bằng và kết quả khảo sát có bố cục, khoảng cách và nhãn dễ đọc hơn. Không hiển thị mã lỗi mô hình vàng thô cho người dùng.
- Hiệu suất danh mục mở sẵn ở chế độ lợi suất, khoảng thời gian từ đầu năm. Vẫn có thể thu gọn.
- Ô tiền/số lượng trong cổ tức, nạp/rút tài sản, đặt lệnh, gửi tiết kiệm và mục tiêu tài chính dùng định dạng Việt Nam: `5000000` → `5.000.000`. Vàng có thể nhập `1,5` chỉ.
- Dấu phân cách chỉ dùng để hiển thị. State/API vẫn giữ giá trị số thuần; form dùng `FormData` gửi qua trường canonical riêng. Giữ kiểm tra required/min/max/step và xử lý con trỏ khi sửa giữa số.
- Không tự biến mật khẩu, mã chứng khoán, ngày tháng hay tham số biểu đồ thành ô nhập tiền.

## Vì sao tab vàng trước đây trắng?

Kiểm tra đọc trên server cho thấy bảng `gold_price_observations` chưa có dữ liệu và container backend chưa có `VNAPPMOB_API_KEY`. Bảng `market_prices` có một ít giá danh mục cũ, nhưng không đủ thông tin chứng minh nguồn. Bản sửa không lấy những giá này giả làm bảng giá thị trường.

Nguồn mới là API công khai **vang.today**, có tài liệu, không cần key, cung cấp cả giá hiện tại và lịch sử tối đa 30 ngày. Đây là nguồn tổng hợp; không phải API chính thức của SJC. Giao diện ghi rõ **“SJC qua vang.today”**, kèm ngày/giờ cập nhật. [Tài liệu của nhà cung cấp](https://www.vang.today/vi/api).

Đã kiểm tra trực tiếp endpoint và schema thực tế:

```text
GET https://vang.today/api/prices?type=SJL1L10          # Vàng miếng SJC
GET https://vang.today/api/prices?type=SJ9999           # Nhẫn SJC
GET https://vang.today/api/prices?type=SJL1L10&days=30   # Lịch sử SJC
GET https://vang.today/api/prices?type=SJ9999&days=30    # Lịch sử nhẫn
```

Luồng hoạt động:

1. Tác vụ backend lấy tối đa 30 ngày khi chưa có cursor của nguồn mới; sau đó cập nhật giá mới nhất theo lịch 5 phút. Các lời gọi lặp ngay sau lần thành công dùng cursor để tránh tải thừa.
2. Mã `SJL1L10` ánh xạ sang `GOLD_SJC`; `SJ9999` sang `GOLD_RING_9999`. Đơn vị nguồn là đồng/lượng, chia 10 để lưu đồng/chỉ.
3. Kiểm tra loại vàng, giá mua/bán, ngày và timestamp. Tải/parse đủ hai loại rồi mới gọi lưu transaction; thất bại không ghi giá hoặc đẩy cursor.
4. Lưu nguồn `vang.today` cùng dữ liệu, không gán nhãn VnAppMob cho nguồn mới. Quote mới được đồng bộ vào bảng giá phục vụ định giá theo luồng server hiện có.
5. Trình duyệt chỉ đọc API của ứng dụng. Nút “Tải lại” không kích hoạt ghi hoặc gọi đồng bộ từ client. Các API ghi market bị đóng ở bản vá bảo mật vẫn bị đóng.
6. Có giá nhưng chưa có lịch sử thì vẫn xem được bảng giá. Mất kết nối thì giữ dữ liệu đã tải và thông báo; chưa có dữ liệu thì hiện trạng thái rõ ràng. Không tạo điểm giá giả để lấp lịch sử. Biểu đồ một điểm có marker.

Nguồn này có thể thay đổi schema hoặc gián đoạn; lịch sử ban đầu tối đa 30 ngày, không cam kết dữ liệu dài hạn/SLA. Các bản ghi lịch sử chỉ có ngày được dùng như snapshot ngày, không coi là tick intraday. Dữ liệu tiếp tục tích lũy khi hệ thống chạy.

## Cấu hình và API

Mặc định đã nằm trong cấu hình backend, không cần key mới:

```text
GOLD_PRICE_PROVIDER=vangtoday
GOLD_PRICE_URL=https://vang.today/api/prices
```

Có thể chọn `GOLD_PRICE_PROVIDER=vnappmob` để dùng adapter cũ khi vận hành đã cấu hình credential tương ứng. Tham số URL là cấu hình server, không nhận URL từ request người dùng.

API đọc bổ sung: `GET /api/v1/market/gold-status`. Trong envelope `data` có `available` và `series` chứa ticker, source, observedAt, fetchedAt. API không tải nguồn ngoài hoặc ghi DB.

Không thêm migration schema. Các bảng vàng hiện tại cần có migration `V12__verified_gold_history.sql` như trước. Sau khi release phải cập nhật cả backend và frontend; chỉ thay frontend không tự sinh dữ liệu vào DB.

## Đã kiểm tra

- Frontend: build thành công; 4 test định dạng số và 3 test bảo mật đạt.
- Trình duyệt desktop 1440px, mobile 390px và dark mode: kiểm tra form, dấu phân cách, sửa giữa số, FormData canonical, giới hạn bước nhập, biểu đồ mở sẵn, đổi loại vàng, nguồn lỗi/nguồn rỗng, không tràn ngang và không có page error.
- Request cổ tức thử nghiệm nhận `totalAmount: 5000000`; request vàng nhận `quantity: 1.5`, `price: 14200000`. Các request trình duyệt này được mock, không ghi giao dịch thật.
- Adapter Java gọi trực tiếp API công khai thành công, lấy 62 observation cho hai loại; storage của probe được mock, không ghi production.
- Test PostgreSQL thật chạy trên container/DB tạm và network test riêng: provenance, cursor theo provider, upsert, đọc trạng thái và rollback đều đạt. Không mount volume/.env production.
- Toàn bộ backend: **114 test, 107 đạt, 4 bỏ qua, 2 failure + 1 error**. Ba lỗi vẫn là các lỗi baseline trước đó: checksum ONNX contract (hai test) và timeout Python worker (một test). Không sửa model/manifest hay bỏ assertion để làm xanh.
- Đã chạy GitNexus impact trước các thay đổi và detect-changes; công cụ đánh dấu các luồng tài chính/giá mức HIGH/CRITICAL. Phân tích đồ thị có giới hạn, nên đã đối chiếu caller và chạy thêm kiểm thử thực tế.

Chi tiết: [ui-gold-test-results-2026-10-23.json](security/ui-gold-test-results-2026-10-23.json).

Chạy lại phần frontend:

```bash
cd frontend
npm ci
npm run test:ui
npm run test:security
npm run build
```

Các thay đổi chỉ có trong workspace. Chưa rebuild/restart các container production, chưa commit/push và chưa thay credential.
