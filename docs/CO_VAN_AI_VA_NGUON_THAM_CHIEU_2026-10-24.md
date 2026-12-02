# Cố vấn AI và nguồn đối chiếu — 24/10/2026

## Luồng trả lời

1. Xác định người dùng từ phiên đăng nhập, không nhận user ID hoặc API key từ nội dung chat.
2. Đọc định giá, mục tiêu đang áp dụng và dự báo đang được chọn. Không gọi model thị trường khác để thay hướng dự báo.
3. Tìm các đoạn tài liệu dùng chung hoặc tài liệu riêng thuộc chính người dùng.
4. Gửi ngữ cảnh và tối đa 8 lượt gần nhất cho Gemini; lịch sử chỉ để hiểu câu hỏi nối tiếp, không thay thế số liệu hệ thống.
5. Nhận câu trả lời và kiểm tra mã nguồn dạng `[1]`. Mã không tồn tại bị từ chối. Chỉ trả về thẻ nguồn đã được dẫn, không gắn mọi tài liệu tìm thấy vào câu trả lời như thể tất cả đều được dùng.
6. Nếu AI không sẵn sàng, trả dữ liệu hệ thống và trích đoạn tìm được kèm chế độ `DATA_ONLY`, để giao diện báo rõ. Không dùng khuyến nghị vàng 25–35%, cổ phiếu tăng nóng hoặc tự tái tục viết sẵn.

Kiểm tra mã nguồn chỉ xác nhận mã có trong ngữ cảnh, chưa chứng minh mọi nhận định của LLM được đoạn tài liệu đó hỗ trợ. Người dùng vẫn cần đối chiếu nội dung nguồn; giao diện nhắc AI có thể sai.

## Tìm tài liệu

- Tìm từ khóa tiếng Việt bỏ dấu, loại từ đệm và ghép các từ có ý nghĩa theo OR thay vì bắt toàn bộ câu phải khớp theo AND. Giới hạn 12 từ khóa, xếp hạng và lấy tối đa 5 đoạn.
- Câu hỏi tiếp nối ngắn được bổ sung câu hỏi gần nhất của người dùng để tìm tài liệu; không lấy lời AI cũ làm sự thật mới.
- Bộ lọc quyền đọc vẫn áp dụng cả truy xuất từ khóa và vector. Tài liệu của người khác không được dùng.
- Chế độ hiện tại vẫn là tìm từ khóa. Chưa cấu hình embedding và chưa tạo vector mới; không gọi đây là tìm kiếm ngữ nghĩa. Nhánh hybrid RRF hiện có vẫn dùng khi cấu hình embedding hợp lệ.
- Truy xuất được ít nhất một đoạn chỉ có nghĩa là tìm được tài liệu liên quan, không khẳng định đó là nguồn bên ngoài đã được kiểm chứng.

## Giao diện

- Màn bắt đầu gọn với bốn gợi ý hỏi về phân bổ, thị trường, vàng và lãi kép.
- Ô nhập nhiều dòng, Enter gửi và Shift+Enter xuống dòng; có dừng trả lời, thử lại khi lỗi và trò chuyện mới.
- Lịch sử giữ trong bộ nhớ của phiên giao diện, không lưu cuộc hội thoại xuống database. Trò chuyện mới xóa lịch sử chat hiện tại; đăng xuất hoặc đổi tài khoản hủy yêu cầu còn chạy và reset qua khóa tài khoản của App.
- Thẻ nguồn đánh số, phân biệt dữ liệu danh mục/phân bổ/dự báo và tài liệu. Bấm để đọc đúng số liệu hoặc đoạn tài liệu; chỉ mở nguồn gốc nếu là HTTP/HTTPS hợp lệ không chứa thông tin đăng nhập.
- HTML và ảnh từ câu trả lời không thực thi. Link do LLM viết chỉ hiển thị chữ; URL bấm được lấy từ metadata nguồn ở cửa sổ đối chiếu.
- Câu nhắc dưới ô nhập: **Cố vấn sử dụng AI và có thể mắc sai sót. Hãy kiểm tra thông tin trước khi quyết định.**
- Tab Tài liệu của bạn giữ thao tác nạp văn bản và tìm kiếm hiện có. Không thêm khả năng đọc PDF hoặc tự tải URL.

## Kiểm tra

- 22 bài Java qua: API xác thực, giới hạn request/history, nguồn hợp lệ/nguồn giả, URL nguồn, chế độ chỉ dữ liệu, mục tiêu đang áp dụng, bảo toàn hướng dự báo và ONNX.
- Kiểm tra PostgreSQL bằng schema tạm: câu hỏi tự nhiên về vàng và lãi kép tìm được đoạn liên quan, không đọc tài liệu người khác. Schema được xóa sau test; không ghi tài liệu vào kho của người dùng thật.
- Sau bổ sung chỉ dẫn giá đang lưu, 9 bài kiểm tra nguồn và dự báo qua lại.
- TypeScript/Vite build qua; 14 kiểm tra UI và 5 kiểm tra bảo mật frontend qua.
- Chromium: câu nhắc AI, lịch sử câu hỏi tiếp nối, mở nguồn, không thực thi HTML/URL nguy hiểm, không biến lỗi thành câu trả lời mẫu, thử lại không nhân đôi câu hỏi, chế độ chỉ dữ liệu, dừng và bắt đầu lại, khách chưa đăng nhập, màn 390px và không lỗi JavaScript.
- Browser test: `frontend/tests/advisor.browser.cjs`. Biến môi trường: `PLAYWRIGHT_MODULE`, `CHROMIUM_PATH`, `ADVISOR_UI_URL`, `SCREENSHOT_DIR`. Dữ liệu API trong bài này được mock.

Không sửa file model, huấn luyện, lịch cron hoặc logic dự báo/phân bổ trong đợt này. Không có migration database mới.

## Model dùng để trò chuyện

Kiểm tra thực tế ngày 24/10/2026: Gemini 2.5 Flash-Lite và 2.5 Flash trả HTTP 404, thông báo không còn phục vụ người dùng mới với key hiện tại. Google chỉ dẫn Flash-Lite sang `gemini-3.5-flash-lite`; một yêu cầu kiểm tra ngắn với model đó trả HTTP 200. Đã đổi mặc định model chat sang bản này; vẫn cho phép cấu hình `GEMINI_MODEL` trên server. Gỡ nhánh Vertex thử lại bằng model 2.5 đã cũ.

Bộ đọc phản hồi ghép các phần văn bản công khai, không hiển thị phần có cờ thought. 13 kiểm tra dịch vụ, nguồn, đọc phản hồi và bảo toàn dự báo qua sau thay đổi model chat. Việc này không thay model ONNX của thị trường.

## Xác nhận trên bản triển khai

Đã triển khai backend và frontend. API thật trên tài khoản mẫu SRS `alex_nguyen`: câu hỏi vàng và câu hỏi nối tiếp về cổ phiếu đều trả `mode=AI`, nguồn loại ALLOCATION; câu hỏi lãi kép/tái tục trả `mode=AI` và hai nguồn DOCUMENT. Tất cả mã trích dẫn đều nằm trong nguồn trả về; nội dung và thông tin đăng nhập không được ghi vào báo cáo kiểm tra.

Đã xác nhận bundle frontend có giao diện mới và câu nhắc AI, API qua Nginx trả HTTP 200, cấu hình Nginx hợp lệ. 42 checksum của mã optimizer và tài nguyên model không đổi; 15 tài nguyên model bên trong JAR đang chạy khớp bản gốc, lịch ONNX vẫn 15:30 thứ Hai đến thứ Sáu. Schema thử tìm kiếm đã được dọn; không có migration mới.
