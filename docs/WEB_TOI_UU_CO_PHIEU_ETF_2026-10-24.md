# Đưa luồng cổ phiếu và ETF lên web

Theo yêu cầu đưa giao diện lên trước, tiếp tục huấn luyện sau. Tab Tối ưu danh mục có màn chính mới; sáu tab cũ được giữ trong mục Công cụ phân tích chuyên sâu.

## Luồng đang dùng

1. Lấy phần vốn cổ phiếu từ tổng tài sản nhân tỷ trọng STOCK trong kế hoạch phân bổ hiện tại. Chưa có dữ liệu thì không điền số giả.
2. Chọn từ 2 đến 8 mã cổ phiếu hoặc ETF. Chọn sẵn các mã đang giữ có trong rổ hỗ trợ, tối đa 8; có tìm mã và lọc ETF. Mã đang giữ ngoài tập chọn được nêu rõ khi xem kịch bản.
3. Xem điểm xếp hạng nguyên bản của 33 mã từ bản dự báo giấy ngày 23/10/2026, kỳ hạn 20 phiên. Điểm không phải xác suất tăng hay lợi suất kỳ vọng; không biến điểm âm thành tín hiệu giảm giá.
4. Xem phương án qua GET `/api/v1/research/optimize`, dùng bộ tối ưu lịch sử có sẵn và mức ngại rủi ro từ hồ sơ. Điểm ML chưa tham gia tỷ trọng vì kết quả kiểm định chưa đạt.
5. Bảng kết quả thể hiện vốn đang giữ, tỷ trọng và vốn dự kiến trong phần cổ phiếu. Không tạo giao dịch, không sửa phân bổ tài sản. Chưa quy đổi lô hoặc trừ phí/thuế. Có nhắc khi phương án tập trung trên 40% vào một mã.

Đổi mã, dữ liệu danh mục hoặc khẩu vị đầu tư sẽ hủy yêu cầu đang chạy và xóa kết quả cũ. API lỗi hoặc dữ liệu không hợp lệ không sinh kết quả thay thế. Bản điểm quá 7 ngày có thông báo cũ.

## Nối dữ liệu model

`frontend/public/data/equity-ranking.json` là bản xuất công khai chỉ có dữ liệu thị trường và nguồn gốc dự báo; không chứa danh mục hay thông tin cá nhân. Màn hình tải bản điểm này, không chạy ONNX trong trình duyệt hoặc thay model backend.

Xuất lại đúng artifact hiện có từ thư mục gốc repo:

```bash
python3 frontend/scripts/publish-equity-ranking.py
```

Script kiểm tra trạng thái nghiên cứu, cờ cấm tạo lệnh và SHA256 của model. Khi có artifact mới cần cập nhật đường dẫn nguồn một cách tường minh, xuất lại và build frontend. Không tự động thay model hay giả lập dự báo mới mỗi lần tải trang. Chưa có lịch cập nhật dự báo hằng ngày.

## Kiểm tra

- Build TypeScript/Vite thành công; cảnh báo kích thước bundle là cảnh báo hiện có.
- 8 bài `npm run test:ui` và 3 bài `npm run test:security` qua.
- Chromium kiểm tra: chọn sẵn mã đang giữ, ngân sách đúng 30% của tổng tài sản fixture, ETF, hủy kết quả khi đổi mã, chống kết quả trả chậm, lỗi API, giới hạn 8 mã, màn 390px không tràn ngang, snapshot mất/HTML không bị coi là JSON, không gửi yêu cầu ghi trong các thao tác của màn mới.
- Browser test lưu tại `frontend/tests/equity-allocation.browser.cjs`. Cần `playwright-core` và Chromium; có thể đặt `PLAYWRIGHT_MODULE`, `CHROMIUM_PATH`, `EQUITY_UI_URL`, `SCREENSHOT_DIR`. Fixture chỉ nằm trong test, không dùng làm dữ liệu ứng dụng.
- API thật qua cookie tài khoản demo: tập FPT/HPG/E1VFVN30 và ba ETF đều trả 252 khoảng giá chung. Bộ tối ưu lịch sử trả 100% E1VFVN30 trong hai tập tại thời điểm kiểm tra; đây là kết quả lịch sử có thể tập trung, không phải ML được phê duyệt.
- Đã build/redeploy riêng frontend bằng `docker compose up -d --build --no-deps frontend`. HTTP kiểm tra bundle mới và đủ 33 điểm đúng từng byte với JSON nguồn; JSON có Cache-Control no-store. Nginx kiểm tra cấu hình thành công, cả bốn service đang chạy.
- Đối chiếu trước/sau: 44 checksum không đổi; ID, image và thời điểm khởi động backend không đổi. Không restart backend và không thay model thị trường.

Bước sau là cải thiện và kiểm định model từng mã. Chỉ khi đạt tiêu chí mới nối điểm vào bộ phân bổ; việc đã hiển thị điểm trên web không thay đổi trạng thái nghiệm thu model.

## Cập nhật dọn giao diện ngày 24/10/2026

Nhóm sáu tab công cụ cũ đã được gỡ khỏi Tối ưu danh mục. Các chức năng hữu ích được chuyển về đúng màn; trạng thái và kiểm chứng model tách sang `/research.html`. Chi tiết và kiểm tra tại [báo cáo dọn giao diện](DON_GON_TOI_UU_DANH_MUC_2026-10-24.md).
