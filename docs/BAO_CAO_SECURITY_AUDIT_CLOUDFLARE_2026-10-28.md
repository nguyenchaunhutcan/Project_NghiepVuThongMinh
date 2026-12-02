# Rà soát và khắc phục bảo mật — 28/10/2026

Đã cài skill `security-audit` từ https://github.com/cloudflare/security-audit-skill và thực hiện ba đợt rà soát source, có kiểm tra độc lập và coverage critic. Đã sửa ba nhóm lỗi vòng đời phiên ở frontend. Đây là rà soát có giới hạn, không phải chứng nhận website không còn lỗ hổng.

Profile: standard, phạm vi backend, frontend và cấu hình Compose; source tại HEAD `8ca117f4ca4abbd1efdda20d08697375724cbcda` cùng worktree có nhiều thay đổi từ trước. Không có coverage ledger tương thích của lần trước; chỉ đối chiếu báo cáo dạng văn bản. Không đặt ngân sách agent. Có 13 đơn vị coverage: 8 covered bằng source, 5 candidate đã có kết luận độc lập (hai root cause đã được sửa, một root cause cần xác minh; các root cause có thể nối nhiều đơn vị). Hai lượt critic cuối không yêu cầu thêm đơn vị source trong phạm vi này.

## Đã sửa trong source

1. **Đăng xuất báo thành công dù server thất bại.** `logoutUser` trước đây bỏ qua status và nuốt lỗi mạng/CSRF. Hiện chỉ xóa trạng thái cục bộ khi server phản hồi thành công; lỗi được truyền lên và hiển thị ở cả Header và trang nghiên cứu. Không tự retry giao dịch bị rate limit. Trước sửa, năm ca lỗi tái hiện thất bại; sau sửa sáu ca logout qua.
2. **Giữ dữ liệu riêng qua lần đổi tài khoản.** AuthProvider hiện gắn key theo ID người dùng cho toàn bộ subtree. App, Toast, tab và modal được tạo mới khi nhận dạng đổi; state setter của request cũ thuộc cây đã nghỉ, không cập nhật cây của tài khoản mới. Điều này bảo vệ các lần đổi nhận dạng đã được context ghi nhận. Chưa có browser test đầy đủ chứng minh chuỗi hiển thị A → B.
3. **Phản hồi nhận dạng đến muộn ghi đè trạng thái mới.** `refreshUser` dùng số thứ tự request và kiểm tra sau cả fetch lẫn đọc JSON. Đăng xuất thành công vô hiệu hóa request còn chạy. Bổ sung đồng bộ với server khi storage người dùng thay đổi/xóa, tab nhận focus hoặc trở lại hiển thị; không tin danh tính từ storage event. Ba ca phản hồi sai thứ tự thất bại trước guard và qua sau guard. Kiểm thử thêm các sự kiện và cleanup listener.

File sửa: `frontend/src/services/api.ts`, `frontend/src/context/AuthContext.tsx`, `frontend/src/components/layout/Header.tsx`, `frontend/src/research/main.tsx`, `frontend/package.json`. Hai file regression mới: `frontend/tests/logout-security.test.mjs`, `frontend/tests/auth-state-security.test.mjs`. Lệnh `test:security` đã bao gồm các regression mới và CSRF.

## Điểm cần xác minh

| Lead | Bằng chứng source | Giới hạn và bước tiếp theo |
| --- | --- | --- |
| Embedding ngoài hạn mức AI riêng | `KnowledgeController` gọi ingest/search trực tiếp; tài liệu 40.000 ký tự có thể tạo 45 lượt embedding bên trong transaction; hạn mức API/write chung vẫn có | URL/model mặc định trống. Chưa biết cấu hình thực tế, quota phía provider và chính sách embedding. Không gán mức độ nghiêm trọng. Dùng stub loopback + DB dùng một lần để đo đúng 45 lượt và thời gian giữ transaction, không gọi provider thật. Nếu chính sách yêu cầu, dành ngân sách có trọng số và permit trước khi gọi provider, đưa thời gian chờ mạng ra ngoài transaction ghi tài liệu. |

Không khẳng định đã có mất phí, cạn pool hoặc khai thác production. Hai claim frontend trước sửa được ghi `rejected` đối với source sau vá; lỗi chức năng đã tái hiện được không đồng nghĩa chuỗi khai thác trình duyệt đã được chứng minh. Không có record `confirmed` được gán severity trong lần này.

## Kiểm chứng

- **24/24 kiểm thử qua**, gồm logout, thứ tự phản hồi identity, đồng bộ storage/focus/visibility, CSRF, account và security API. Dùng dữ liệu giả và mocked transport/hook; không thử tài khoản thật.
- **TypeScript `tsc --noEmit`: qua.** Diff check các file sửa qua khi giữ đúng CRLF hiện hữu.
- Thực thi trong container cục bộ: không mạng ngoài (`--network none`, chỉ namespace loopback), `--ipc none`, root/source chỉ đọc, không mount socket/credential, môi trường xóa sạch chỉ có PATH/HOME/TMPDIR trỏ scratch, scratch tmpfs 64 MiB, CPU 1, RAM/swap 768 MiB, PID 64, file 2 MiB, nofile 256 và timeout 40–45 giây. Không cài dependency hoặc chạy Compose/migration.
- GitNexus impact trước sửa: logoutUser LOW (1 caller trực tiếp); Header LOW (App, hai luồng); AuthProvider LOW (hai entry point); refreshUser LOW (4 tham chiếu trực tiếp; kết quả có giới hạn callback); ResearchPage LOW (một entry point). Đã đối chiếu source cho các callback. Không suy ra ít cạnh graph có nghĩa không có ảnh hưởng.

## Giới hạn

Chưa chạy browser end-to-end, backend/database integration, scanner CVE/image hoặc kiểm chứng cấu hình Cloudflare/provider thực tế. ML training và công cụ vận hành nằm ngoài phạm vi. Chỉ cập nhật source; chưa deploy hoặc commit. Các thay đổi có sẵn của người dùng được giữ nguyên. Báo cáo đầy đủ, findings JSON, ledger và metadata được lưu ngoài repo tại `~/security-audit-skill/CT250H_NienLuanChuyenNganh/run-1/`.

GitNexus detect-changes cuối phiên trên **toàn worktree chưa commit**: 72 file, 360 symbol, 255 process, risk CRITICAL. Kết quả gồm thay đổi có sẵn trước phiên, không phải đánh giá riêng bản vá này. Danh sách CLI được rút gọn; không dùng kết quả này để xác nhận toàn worktree chỉ chứa thay đổi mong đợi hoặc sẵn sàng commit. Phần chênh lệch so với source đã lưu trước sửa được đối chiếu riêng.
