# Sắp xếp tab — 27/10/2026

Đã triển khai frontend `equifolio-tabs-reorg-frontend:20261027` trên cổng production 80.

## Điều hướng mới

- Danh mục: Tổng quan tài sản → Phân bổ danh mục → Sổ giao dịch → Sổ tiết kiệm.
- Phân tích: Thị trường → Tối ưu cổ phiếu → So sánh đầu tư.
- Cá nhân: Khảo sát → Cố vấn.

“Phân bổ tài sản” được đổi thành “Phân bổ danh mục”, chuyển lên nhóm Danh mục. “Tối ưu danh mục” đổi thành “Tối ưu cổ phiếu”. Tên tiêu đề, menu thu gọn, menu điện thoại và liên kết từ trang thị trường/tối ưu đã đồng bộ. Các khóa nội bộ `taa`, `markowitz` giữ nguyên nên điều hướng từ cố vấn và các luồng hiện có vẫn hoạt động.

## Code

- `frontend/src/components/tabs/InvestmentComparisonTab.tsx`: tab riêng, nhận hồ sơ rủi ro và tỷ trọng SAA (fallback tỷ trọng kế hoạch) rồi truyền xuống InvestmentComparison cũ. Khách vẫn dùng được.
- `frontend/src/components/tabs/TaaTab.tsx`: bỏ phần so sánh khỏi cả trạng thái có và chưa có kế hoạch; giữ phần phân bổ/tái cân bằng hiện có.
- `frontend/src/App.tsx`: khai báo React.lazy cho tab mới, render theo khóa `comparison`, nhóm menu điện thoại bằng optgroup; key theo tài khoản để tránh dùng lại trạng thái mô phỏng của tài khoản khác.
- `frontend/src/types/index.ts`: thêm khóa tab `comparison`.
- `frontend/src/components/layout/Sidebar.tsx`: đổi nhãn, thứ tự và nhóm, thêm biểu tượng/tab so sánh.
- `frontend/src/components/layout/Header.tsx`: đồng bộ tiêu đề.
- `frontend/src/components/tabs/MarketTab.tsx`, `EquityAllocationTab.tsx`: cập nhật lời dẫn tới Phân bổ danh mục.

Giữ nguyên engine, dataset, công thức và giả định mô phỏng. Không thay backend hoặc schema/database. Phần mô phỏng không ghi giao dịch và billing vẫn giả lập.

## Lazy loading và kiểm chứng

Có chín tab; lần vào đầu chỉ tải tab Tổng quan, tám tab còn lại chưa tải. Mở Phân bổ danh mục không tải tab so sánh, JSON hoặc Worker. Chỉ khi mở So sánh đầu tư mới tải module/JSON và chạy Worker. Chuyển tab vẫn hủy Worker như trước.

- TypeScript/Vite build thành công; bundle riêng `InvestmentComparisonTab` khoảng 18,43 KB trước gzip, TaaTab khoảng 19,89 KB.
- 31/31 kiểm tra UI/engine qua.
- `frontend/tests/lazy-tabs.browser.cjs`: thêm xác nhận thứ tự/nhóm sidebar, optgroup điện thoại, tab thứ chín và không tải mô phỏng khi mở phân bổ. Kiểm tra chunk chậm/lỗi, chuyển tab, quay lại, biểu đồ chọn mã và mobile đều qua trên preview và production.
- `frontend/tests/investment-comparison.browser.cjs`: chuyển điểm vào sang So sánh đầu tư; chạy Worker thật, so kết quả tham chiếu, dòng tiền, lãi 0, kỳ giảm, tỷ trọng sai, dữ liệu lỗi rồi phục hồi; dark/mobile và không có request ghi dữ liệu đều qua trên preview và production.
- Cập nhật tên nút trong các kịch bản allocation-display, equity-allocation và navigation-cleanup; ba kịch bản này chỉ cập nhật nhãn, không chạy lại toàn bộ trong lần này.
- GitNexus: Sidebar/Header LOW (1 caller, 1 process); App/các tab tải động UNKNOWN do không nối được cạnh React.lazy, đã kiểm tra trực tiếp các điểm import/render trong App.

Bằng chứng tại `tabs-reorganization-evidence/`. Backend vẫn `equifolio-universal-backend:20261026`; rollback dùng frontend cũ `equifolio-comparison-frontend:20261026`. Override mới: `~/.local/state/equifolio-tabs-reorg-rollout/override.json`. Không commit hoặc dọn các thay đổi có sẵn trong repo.

GitNexus detect_changes toàn working tree trả CRITICAL (67 file, 362 symbol thay đổi), vì repo đang có nhiều thay đổi backend/frontend từ các đợt trước; đây không phải phạm vi riêng lần đổi tab. Không commit toàn bộ working tree. Phạm vi lần này được kiểm tra theo các file nêu trên và kiểm thử trình duyệt production.
