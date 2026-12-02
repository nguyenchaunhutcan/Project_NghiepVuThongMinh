> **Rollback theo yêu cầu người dùng ngày 27/10/2026:** frontend đang chạy lại `equifolio-etf-label-frontend:20261027`, bản trước đợt cải thiện bên dưới. Docker Compose đã trỏ về image này. Backend và database không thay đổi. Kiểm tra trình duyệt chuyển Thị trường, Khảo sát, So sánh đầu tư, Tổng quan thành công; không có dải bốn bước. Các request ghi bị chặn trong kiểm tra. Mã nguồn đợt cải thiện vẫn được giữ để đối chiếu, chưa được hoàn tác; không build/deploy lại mã nguồn này nếu chưa xử lý yêu cầu rollback. Lịch vận hành độc lập vẫn giữ nguyên. Rollback giao diện không xác nhận khắc phục lỗi phiên đăng nhập 401.

# Luồng sử dụng, thời điểm dữ liệu và vận hành — 27/10/2026

Đợt này thực hiện các cải thiện đã thống nhất: luồng Khảo sát → Phân bổ → Xem kế hoạch → Xác nhận mô phỏng; ngày dữ liệu; giải thích thuật ngữ; thông báo thao tác; giải thích ETF; backup/kiểm tra vận hành.

## Giao diện và hành vi

- Thêm dải bốn bước ở Tổng quan, Khảo sát và Phân bổ. Mở kế hoạch chỉ mở phần kiểm tra; bước xác nhận vẫn cần người dùng bấm nút riêng. Không có lệnh tự thực hiện khi chuyển bước. Chuyển tab đưa người dùng về đầu trang.
- **Sửa lỗi báo lưu sai ở Khảo sát:** trước đây API lỗi vẫn bị nuốt, ghi profile trong localStorage rồi báo thành công. Hiện chỉ báo đã lưu sau API thành công; lỗi giữ nguyên trang. Khách có thể xem thử nhưng nút lưu mở đăng nhập. Lưu thành công tải lại hồ sơ/kế hoạch và chuyển sang Phân bổ.
- Nhãn và thông báo phân biệt rõ: lưu cách đầu tư/phân bổ chưa tạo giao dịch; cấp Pro là giả lập, có ngày hiệu lực; giao dịch và tái cân bằng được ghi trong danh mục mô phỏng. Bỏ từ kỹ thuật “ACID” khỏi thông báo giao dịch.
- ETF giữ nhãn “Khuyến nghị”, thêm lý do cách tiếp cận đơn giản theo rổ VN30 và nêu giá quỹ vẫn có thể giảm.
- Thêm phần thuật ngữ có thể mở bằng chuột, bàn phím hoặc chạm: NAV, ETF, SAA, TAA, MA, RSI và điểm dự báo. Điểm mô hình không được mô tả mặc định thành xác suất thắng hay lợi nhuận.
- Dùng DataStamp chung cho ngày giá và ngày dự báo. Tổng quan phân biệt ngày giá với thời điểm máy chủ tính toán danh mục; vàng phân biệt phiên với thời điểm nguồn ghi nhận. Không dùng giờ tải trang để giả thành giờ cập nhật nguồn. Bỏ câu “giá thị trường cập nhật thời gian thực” trong Tổng quan.
- Trạng thái độ mới dùng giờ Việt Nam và phiên ngày thường sau 16 giờ; không báo cũ chỉ vì qua cuối tuần. Giá cùng ngày trước 16 giờ ghi rõ có thể còn cập nhật. Thiếu ngày, ngày không hợp lệ hoặc ngày tương lai được báo rõ. Đây là kiểm tra ngày thường, chưa có lịch nghỉ lễ đầy đủ; giao diện giải thích giới hạn này.
- Biểu đồ lịch sử So sánh đầu tư giữ ngày chốt dữ liệu và nhãn mô phỏng lịch sử, không đánh giá một giai đoạn lịch sử như báo giá hiện tại.

Không đổi model, giá thị trường, công thức danh mục hoặc logic thực hiện giao dịch backend.

## Backup và theo dõi

Đã thêm `ops/equifolio_ops.py`, tài liệu `ops/README.md`, ba service/timer và bật chúng trong systemd user với lingering để tiếp tục chạy khi đăng xuất:

| Tác vụ | Lịch UTC+7 |
|---|---|
| Backup PostgreSQL | 03:10 mỗi ngày |
| Khôi phục thử | 03:45 Chủ nhật |
| Kiểm tra dịch vụ | Mỗi 5 phút |

Các lịch có jitter tối đa 30 giây. Giữ backup 14 ngày và ít nhất hai bản hoàn tất gần nhất. File dump 0600, thư mục 0700; kiểm tra archive rồi mới đổi tên từ file partial. Lỗi sao chép ngoài máy không làm mất bản local. Backup tự động ở đây là backup database, không bao gồm credential của ứng dụng.

Đã chạy thật cả backup và khôi phục qua service: khôi phục **5 user, 543 transaction, 1.649 entry**, không có migration lỗi. Database thử nằm trong container không có mạng, không publish cổng; container và volume được dọn sau kiểm tra. Không khôi phục đè database chính.

Theo dõi bao gồm container, HTTP trang/API, ERROR gần đây, dung lượng trống, tuổi backup, tuổi bản thử khôi phục và trạng thái bản sao ngoài máy. Cảnh báo ghi vào journal và JSON riêng ngoài repo, không gửi email/tin nhắn. Health-check trả mã khác 0 khi còn điều kiện cần xử lý; cần xem trường `warnings`, không suy ra web đã ngừng chạy. Đã dọn cache build không dùng; lần kiểm tra sau có khoảng 2,8 GiB trống, backend ERROR gần đây bằng 0.

**Chưa hoàn tất backup ngoài máy chủ:** chủ dự án chưa cung cấp nơi nhận/tài khoản. Không tự chọn tài khoản hoặc gửi dữ liệu ra ngoài. Đã hỏi trong chat. Có cấu hình SSH upload với batch mode và kiểm tra known-host nghiêm ngặt; S3/Google Drive cần uploader và kết nối phù hợp khi người dùng chọn. Trạng thái hiện tại báo `offsite_backup_not_configured`. Không tính bản backup local hoặc database khôi phục cùng máy thành backup ngoài máy chủ.

Cấu hình và cách kiểm tra lịch: [ops/README.md](../../ops/README.md).

## Kiểm chứng

- Build TypeScript/Vite thành công.
- 41 test frontend qua: 2 nhóm test ngày dữ liệu, 31 UI, 5 security, 3 CSRF. Ngày dữ liệu kiểm tra cả cuối tuần, trước/sau giờ chốt, ngày tương lai, ngày không hợp lệ và múi giờ.
- Hai test vận hành qua: pg_dump lỗi không công bố file partial; upload lỗi vẫn giữ dump local đã hoàn tất.
- Kiểm tra khôi phục database thật và chạy trực tiếp qua service đều qua.
- Browser preview và web cổng 80: API lưu khảo sát lỗi không báo thành công; thành công chuyển sang Phân bổ; xem kế hoạch không ghi lệnh; chỉ xác nhận mới gọi endpoint thực hiện đúng một lần; thuật ngữ và ngày dữ liệu mở được trên mobile; khách lưu thì mở đăng nhập. Toàn bộ request ghi trong bài browser được mock/chặn, không sửa hồ sơ hay giao dịch thật.
- Bằng chứng tại [product-improvements-evidence](product-improvements-evidence/). Test browser có thể chạy lại bằng `frontend/tests/product-guidance.browser.cjs`.

GitNexus đã kiểm tra phạm vi các component trước khi sửa; các caller resolve được có mức LOW. App và các tab lazy loading không có đủ cạnh caller trong index, đã đối chiếu import/nơi render trực tiếp trong App. Không sửa tính toán model hoặc thực hiện lệnh backend. Không commit/push.

## Triển khai

Image frontend: `equifolio-product-improvements-frontend:20261027`. Chỉ recreate frontend bằng `--no-deps`; backend giữ nguyên container. Image quay lui trước đợt này: `equifolio-etf-label-frontend:20261027`. Cấu hình bảo mật nginx được giữ từ image trước. Các lịch backup/restore/health đã bật trên máy chủ độc lập với container frontend.
