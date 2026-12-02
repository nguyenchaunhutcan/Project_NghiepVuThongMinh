# Trang chủ HTML theo mẫu người dùng — 27/10/2026

Live: https://caotuonghung.id.vn/

## Giao diện và đường dẫn

- Bố cục theo mẫu: thương hiệu, menu tính năng/cách hoạt động/FAQ, đăng nhập và **Đăng ký**; tiêu đề “Tài sản rõ ràng. Tương lai vững vàng.” bên trái, ảnh ứng dụng thật với dữ liệu minh họa bên phải, nền núi–sông–thành phố.
- Nội dung chính là HTML tĩnh, CSS riêng, JavaScript nhỏ cho kiểm tra phiên và form. Tính năng, FAQ, lời giới thiệu, bảo mật và điều khoản đọc được khi tắt JavaScript.
- `/`: giới thiệu; `/dang-nhap/` và `/dang-ky/`: form riêng; `/app/`: ứng dụng đang chạy trước đợt này; `/chinh-sach-bao-mat/`, `/dieu-khoan-su-dung/`: thông tin công khai.
- Title, description, canonical, Open Graph, alt ảnh, H1, sitemap và robots. Trang ứng dụng và form gắn noindex. URL không tồn tại trả 404 thay vì trả ứng dụng giả 200. Không hứa thứ hạng SEO.

## Phiên và form

- `public-session-v1.js` GET `/api/v1/auth/me` với cookie và no-store; chỉ redirect `/app/` khi server trả 200 có tài khoản. Không dùng localStorage để chứng minh đăng nhập và không đọc JWT HttpOnly.
- `app-entry-v1.js` xác thực trước khi import đúng module ứng dụng cũ. 401 dẫn về form đăng nhập; lỗi mạng/server hiển thị thử lại. Không đổi JWT, role hoặc backend.
- Form gọi API đăng nhập/đăng ký hiện có, lấy CSRF trước POST, chỉ retry khi server từ chối rõ `CSRF_INVALID`. Không lưu mật khẩu/token vào localStorage. Sai xác nhận mật khẩu không gửi đăng ký. Kết quả thành công đi vào `/app/`.
- Privacy/terms mô tả tính chất mô phỏng, Pro giả lập chưa thu tiền, cookie, lưu trữ trình duyệt, AI và giới hạn dữ liệu. Không bịa chứng nhận, lời chứng thực, số khách hàng hoặc lợi nhuận.

## Artifact và triển khai

Nguồn trang công khai: `frontend/site/`. Helper `frontend/site/build-site.cjs` chuyển HTML entry ứng dụng gốc sang `/app/index.html`, giữ tất cả module/CSS/worker hash cũ, rồi thêm trang HTML và tài nguyên công khai. Dockerfile đã gọi helper cho những lần build từ source. Chú ý mã nguồn ứng dụng vẫn có lịch sử UX đã rollback; lần này dùng artifact frontend đang chạy để không đưa lại các thay đổi đó.

Image `equifolio-public-home-frontend:20261027`, base `equifolio-comparison-summary-frontend:20261027`; chỉ recreate frontend. Backend container ID so sánh trước/sau bằng nhau. Giữ CSP, HSTS theo host và các header bảo mật, giới hạn API. Redirect Nginx dùng đường dẫn tương đối để giữ HTTPS qua proxy và cổng preview.

## Ảnh và prompt

Dùng built-in imagegen, không dùng API/CLI. Ảnh nền đã lưu trong workspace: `frontend/site/assets/vietnam-river-v1.webp` (khoảng 131 KB). Ảnh giao diện: `frontend/site/assets/dashboard-demo-v1.webp` (khoảng 76 KB), chụp ứng dụng ở chế độ khách, dữ liệu hiệu suất được giả lập riêng cho minh họa; không có dữ liệu tài khoản thật. Logo SVG tại `frontend/site/assets/brand-mark-v1.svg`.

Prompt ảnh nền cuối: “Create a wide panoramic decorative landscape illustration for the lower edge of the hero of VNxCapital, a Vietnamese personal finance website. Asset only, NO text, NO logos, NO interface, NO borders. Aspect ratio around 3:1. Sophisticated high quality watercolor / lightly painterly realistic matte landscape inspired by Vietnam. A calm pale turquoise river occupies lower third with delicate reflections. On the left banks: lush elegant trees and distant overlapping blue-green mountains and tiny warm-roof Vietnamese homes. In distant center-right: subtle modern Ho Chi Minh City skyline with an elegant tall tower, softened by morning haze. Mostly open pale white sky in upper 65 percent, fade naturally into almost pure white at top and right so HTML headings and a dashboard screenshot can overlay it without visual competition. Restrained emerald, sage, dusty blue, warm ochre touches, bright morning diffused light, refined calm financial planning mood, beautiful organic details, no people in foreground, no stacks of money, no coins, no growth arrows, no typography. Composition: primary mountains and trees on far left and bottom left, city farther away around middle. Keep right side much quieter and faded. This landscape complements a clean white-and-emerald Vietnamese fintech landing page.”

## Kiểm chứng

- Nginx config hợp lệ. Curl trên tên miền thật nhận HTML trang chủ mới.
- Trình duyệt: desktop/mobile 390px không tràn ngang, links đăng ký mở đúng form; cookie không hợp lệ về đăng nhập; session giả lập hợp lệ từ root vào app; tab so sánh vẫn tính và hiện ba lợi suất năm hóa; không có pageerror.
- Form đăng nhập và đăng ký: request giả lập có CSRF, đúng endpoint, thành công redirect; xác nhận mật khẩu sai không gửi POST.
- Tắt JavaScript vẫn có H1, nội dung và liên kết; policy, robots, sitemap trả 200.
- Tất cả thao tác auth trong kiểm tra dùng network mock, không tạo tài khoản hay ghi giao dịch thật.
- Bằng chứng `docs/ui/public-home-evidence/desktop.png`, `mobile.png`; kiểm tra tại `frontend/tests/public-home*.browser.cjs`, biến PUBLIC_HOME_URL chọn URL đích. Đây là kiểm tra phạm vi trang mới, không chạy lại bộ test rộng.

## Chỉnh lệch bố cục theo ảnh người dùng

Image live equifolio-home-alignment-frontend:20261027. Chỉ đổi CSS: mở rộng container desktop, giảm chiều cao header/hero và khoảng trống phía trên, giới hạn/căn ảnh ứng dụng; nền landscape hiển thị toàn khung thay cho cover cắt mép và dùng mask chuyển mềm; bỏ nền trắng của hero-note. Kiểm tra 1850, 1280, 1024 và 390px không tràn ngang. Ở 1850px, đáy bìa khoảng 706px thay cho khoảng 800px trước đó. Bằng chứng alignment-1850.png. Không đổi HTML, phiên, backend hay dữ liệu.
