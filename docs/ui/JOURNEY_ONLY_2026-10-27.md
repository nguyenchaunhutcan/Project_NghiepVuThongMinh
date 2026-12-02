# Khôi phục riêng thanh bốn bước

Đã triển khai image `equifolio-journey-only-frontend:20261027` trên nền bản ETF đã rollback. Chỉ bổ sung component InvestmentJourney ở Tổng quan, Khảo sát, Phân bổ. Không triển khai lại toàn bộ mã nguồn đợt UX trước. Backend và database giữ nguyên.

Dùng ops/ui/restore-journey.cjs để biên dịch riêng component vào artifact gốc có kiểm tra SHA256; tách module graph vào thư mục release để không bootstrap App hai lần. Bản live sử dụng thư mục journey-20261027. Giữ nguyên tài nguyên bản cũ cho trang đã cache.

Theo yêu cầu người dùng, dừng kiểm thử thêm và triển khai ngay. Không tuyên bố kiểm thử chuyển tab đã qua cho bản cuối.
