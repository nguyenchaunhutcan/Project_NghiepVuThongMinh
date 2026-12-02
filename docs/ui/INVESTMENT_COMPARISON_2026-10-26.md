# Mô phỏng so sánh đầu tư — 26/10/2026

> Cập nhật 27/10/2026: mô phỏng đã chuyển thành tab **Phân tích → So sánh đầu tư** riêng; mục phân bổ đổi thành **Danh mục → Phân bổ danh mục**. Xem [báo cáo sắp xếp tab](TABS_REORGANIZATION_2026-10-27.md). Phần bên dưới ghi lại triển khai ban đầu.

## Kết quả và nơi sử dụng

Trong **Phân bổ tài sản → So sánh các cách đầu tư**, khách chưa đăng nhập cũng dùng được. Ba đường mặc định: gửi ngân hàng, ETF E1VFVN30 và Markowitz theo lịch sử. Người dùng đổi vốn ban đầu, góp tháng, lãi suất giả định, kỳ hạn, mức chịu biến động và khoảng ngày; các kỳ nửa năm được nhóm tăng/giảm/đi ngang. Chế độ nâng cao so thêm phân bổ cố định và chia đều cùng bốn tài sản, sửa phí, thuế, trượt giá, tái cân bằng và lãi rút trước hạn.

Biểu đồ tiền hoặc tăng trưởng đã loại dòng tiền góp; thẻ kết quả có tiền cuối kỳ có thể thu hồi, chênh lệch ngân hàng, mức giảm sâu nhất và thời gian phục hồi từ đáy về đỉnh. Không tạo giao dịch, không sửa tài khoản, không thanh toán. Đây là backtest giáo dục, không phải thành tích tài khoản thực tế hay bằng chứng chắc chắn thắng ngân hàng.

## Code

- `frontend/src/components/optimizer/InvestmentComparison.tsx`: biểu mẫu, biểu đồ/thẻ, nguồn, lỗi và thông báo thay đổi chưa áp dụng; khách mặc định rủi ro 50, người đăng nhập có thể dùng hồ sơ thực.
- `frontend/src/utils/investmentComparison.ts`: kiểm tra dữ liệu, bộ tối ưu, tiền gửi theo lô, phí, dòng tiền, TWR, drawdown và phục hồi. Hàm `historicalMarkowitz`, `simulateInvestments`, `historicalEpisodes` là các điểm chính.
- `frontend/src/workers/investmentComparison.worker.ts`: chạy phép tính trong Web Worker, hủy Worker cũ khi đổi phép tính hoặc rời tab.
- `frontend/src/components/tabs/TaaTab.tsx`: gắn mô phỏng trước phần kế hoạch phân bổ hiện có, kể cả khi chưa có kế hoạch.
- `ml/build_investment_comparison_data.py`: tải/kiểm tra/đóng băng dữ liệu, lưu bản nguồn nén và SHA256.
- `frontend/public/data/investment-comparison-v1.json`: snapshot dùng cho giao diện.
- `frontend/tests/investment-comparison.test.mjs`, `frontend/tests/investment-comparison.browser.cjs`: kiểm tra công thức, chống nhìn trước và luồng trình duyệt.

Tab vẫn React.lazy. JSON và Worker chỉ được tải khi mở Phân bổ tài sản; không tính cả tám tab lúc vào web. JSON được kiểm tra trước khi dùng; dữ liệu lỗi có nút thử lại, không hiện kết quả cũ giả thành kết quả mới. Không thêm thư viện hay dịch vụ backend.

## Dữ liệu và giới hạn

Snapshot 1.662 phiên chung 02/01/2020–26/10/2026. Cần 126 phiên khởi động, nên ngày bắt đầu mô phỏng sớm nhất 15/07/2020. Không dùng dữ liệu từ 2006 để giả lập vàng khi không có giá vàng tương ứng. Không tự động cập nhật hàng ngày; giao diện ghi rõ ngày dữ liệu.

- ETF: DNSE E1VFVN30, giá đóng cửa nhân 1.000 ra đồng. Đây là ETF VN30, không phải VNINDEX. [Nguồn OHLC DNSE](https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?symbol=E1VFVN30&resolution=1D&from=1546275600&to=1793033999).
- Vàng: [GiaVangHN SJC chart](https://giavanghn.com/api/v1/sjc-chart?period=all), nguồn tổng hợp tham khảo, không gọi là kho lịch sử chính thức SJC. Triệu đồng/lượng đổi thành đồng/chỉ bằng nhân 100.000; giữ cả giá mua và bán. Chỉ lấy báo giá cùng ngày hoặc quá khứ tối đa 7 ngày; 60 phiên dùng báo giá quá khứ, không điền giá tương lai. Đối chiếu 33 ngày với nguồn vàng hiện có của ứng dụng cho sai lệch bán tối đa khoảng **2,15%** do nguồn/thời điểm/sản phẩm khác; tuyệt đối không trộn hoặc ghi đè giá tài khoản.
- VNINDEX: bản DNSE nén đã xác minh manifest tại `ml/data/vn100/current/symbols/VNINDEX/dnse.csv.gz`, chỉ dùng phân loại giai đoạn theo lợi suất nửa năm >5%, <-5% hoặc còn lại. Phân loại biết sau kỳ, không đưa vào quyết định giao dịch.
- Loại bốn phiên thiếu dữ liệu chung: 04–06/07/2022 và 23/02/2026. Mức giảm sâu nhất dựa trên các quan sát còn lại, có thể bỏ sót biến động giữa các phiên.
- Bản nguồn nén và receipt/hash tại `ml/data/research/investment_comparison_20261026/`. SHA256 snapshot: `078f58086bc8aa74a172b65cd630564297655c32b3706346e2687e1c2471d514`.

Chưa mô hình hóa cổ tức riêng, lạm phát, lô tối thiểu, thay đổi thuế/phí/lãi suất lịch sử hoặc tác động thanh khoản. Dùng đơn vị tài sản phân số. Không dùng vàng futures USD thay vàng trong nước. Lãi ngân hàng là giả định do người dùng chọn, không phải chuỗi lãi suất lịch sử.

## Cách tính

Cùng vốn và lịch góp tiền cho mọi chiến lược. Góp vào phiên có dữ liệu đầu tiên của tháng mới. Giá trị mỗi ngày là tiền có thể thu hồi sau chi phí thoát vị thế; tiền gửi chưa đáo hạn tính lãi rút sớm. Tiền gửi tính actual/365, đáo hạn theo tháng lịch (có điều chỉnh cuối tháng), ngân hàng thuần tự tái tục đúng ngày kể cả cuối tuần. Không ép phá lô tiết kiệm đang khóa để tái cân bằng danh mục hỗn hợp; tiền đáo hạn đợi lần cân bằng tiếp. Phần lãi hợp đồng chưa được hưởng hiển thị riêng. Vì vậy kỳ dưới 12 tháng với mặc định kỳ hạn 12 tháng chỉ hưởng lãi rút sớm: cần chọn kỳ hạn phù hợp để so công bằng.

ETF mua/bán chịu phí 0,15%, bán thêm thuế giả định 0,1%, trượt giá 0,05% mỗi chiều; vàng mua giá bán, bán giá mua. Tái cân bằng mặc định 3 tháng, chỉ mua/bán phần chênh, không bán sạch danh mục. Lãi rút sớm mặc định 0,2%/năm, lãi hợp đồng 6%/năm; đều sửa được. Tiền góp mua theo tỷ trọng mục tiêu gần nhất, không tự bán các vị thế khác ngoài lịch cân bằng.

Markowitz dùng đúng 126 quan sát **trước** ngày thực hiện, ETF và vàng midpoint, kỳ vọng/covariance thường niên ×252, covariance ngoài đường chéo ×0,9 và ridge 1e-6. Tối đa hóa μ·w − λ/2·wᵀΣw, λ = 1 + 9×(1−risk/100). Không bán khống, tổng tỷ trọng 1; trần ETF = 0,15+0,75×risk/100, vàng 0,6. Chiếu lên simplex có trần, tối đa 1.500 bước, sai số 1e-8. Tiền gửi đang khóa có thể khiến tỷ trọng thực khác mục tiêu. Audit `learnedThrough < executionDate`; kiểm tra thay giá ngày hiện tại/tương lai không đổi quyết định trước đó. Đây là baseline cố định, chưa phải mô hình được xác nhận ngoài mẫu độc lập.

TWR loại tiền góp: mỗi phiên nhân tăng trưởng trước dòng tiền rồi nhân phần sau dòng tiền/chi phí. Drawdown và phục hồi dựa trên TWR, nên nạp tiền không che lỗ; phục hồi tính từ đáy đến lúc về đỉnh trước đó. Đường biểu đồ tiền vẫn phản ánh toàn bộ tiền góp.

## Ví dụ mặc định, không phải cam kết

100 triệu, không góp thêm, rủi ro 50, 15/07/2020–26/10/2026, các giả định nêu trên:

| Cách | Tiền thu hồi cuối kỳ | Giảm sâu nhất |
|---|---:|---:|
| Ngân hàng | 141.953.981 đ | 0% |
| ETF E1VFVN30 | 246.936.783 đ | 42,29% |
| Markowitz | 228.700.963 đ | 19,54% |
| Phân bổ cố định 35/35/20/10 | 216.956.651 đ | 16,97% |
| Chia đều bốn phần | 182.047.879 đ | 11,82% |

Markowitz mất khoảng 8,94 triệu chi phí mô hình hóa trong toàn kỳ và đợt giảm sâu nhất chưa phục hồi đến ngày cuối. Ngân hàng có khoảng 2,32 triệu lãi hợp đồng chưa được hưởng do kết thúc giữa kỳ hạn. Cân bằng lợi suất/rủi ro không đồng nghĩa lợi nhuận cao nhất hoặc rủi ro thấp nhất.

### Tất cả các kỳ nửa năm có dữ liệu

Mỗi hàng bắt đầu lại với 100 triệu, cùng cấu hình; không ghép các kỳ thắng. Đầu/cuối dữ liệu có kỳ không đủ sáu tháng. Chênh lệch ngân hàng bên dưới chịu giả định rút trước hạn 12 tháng như trên.

| Kỳ | Nhóm VNINDEX | VNINDEX | Markowitz − ngân hàng (đ) | DD Markowitz | DD ETF |
|---|---|---:|---:|---:|---:|
| 2020-H2 | up | 27.79% | 12,382,456 | 8.18% | 11.03% |
| 2021-H1 | up | 27.60% | 18,828,452 | 3.10% | 6.11% |
| 2021-H2 | up | 6.37% | -436,716 | 5.84% | 11.07% |
| 2022-H1 | down | -20.07% | 1,282,079 | 8.52% | 21.77% |
| 2022-H2 | down | -15.91% | -2,857,019 | 5.89% | 31.53% |
| 2023-H1 | up | 11.23% | 0 | 0.00% | 11.24% |
| 2023-H2 | sideways | 0.87% | 315,957 | 8.87% | 16.02% |
| 2024-H1 | up | 10.21% | 2,578,047 | 6.48% | 8.42% |
| 2024-H2 | sideways | 1.72% | 1,561,490 | 3.55% | 7.52% |
| 2025-H1 | up | 8.63% | 22,338,621 | 3.86% | 15.27% |
| 2025-H2 | up | 29.68% | 31,927,813 | 4.89% | 9.58% |
| 2026-H1 | sideways | 4.23% | -9,663,591 | 22.03% | 15.91% |
| 2026-H2 | down | -5.19% | 0 | 0.00% | 9.85% |

Đặc biệt 2026-H1 Markowitz thua ngân hàng khoảng 9,66 triệu và DD 22,03% so với ETF 15,91%. 2021-H2 cũng thua ngân hàng dù thị trường tăng. Giao diện không giấu các kỳ này; không được dùng tính năng để quảng cáo luôn thắng uptrend hoặc luôn giảm ít hơn thị trường.

## Kiểm chứng và tái lập

- Build TypeScript/Vite thành công.
- 31/31 kiểm tra UI/engine và 5/5 kiểm tra security qua.
- Công thức độc lập Python cho ngân hàng đáo hạn/rút sớm và ETF mua giữ có phí khớp <0,01 đồng.
- Playwright dùng Worker thật, đối chiếu cả ba kết quả mặc định, tiền góp, lãi 0%, chọn kỳ giảm, tỷ trọng sai rồi sửa, nguồn JSON lỗi rồi thử lại; không phát sinh request ghi dữ liệu. Desktop, dark, mobile 390px không tràn ngang.
- Lazy-load browser qua cả tám tab, điều hướng khi chunk chậm, tải lại khi lỗi import và biểu đồ chọn mã.
- GitNexus TaaTab và component LOW; validator dữ liệu HIGH vì UI/Worker cùng phụ thuộc, đã báo ảnh hưởng và kiểm tra nhánh dữ liệu hỏng.
- Chi tiết máy đọc được trong thư mục `investment-comparison-evidence/`.

```bash
cd frontend
npm run build
npm run test:ui
npm run test:security
cd ..
node frontend/tests/investment-comparison.browser.cjs
LAZY_TABS_URL=http://127.0.0.1:18091 node frontend/tests/lazy-tabs.browser.cjs
python3 ml/build_investment_comparison_data.py --as-of 2026-10-26
```

Các browser test cần Playwright/Chromium và web đang chạy; có thể cấu hình `COMPARISON_TEST_URL`, `LAZY_TABS_URL`, `PLAYWRIGHT_MODULE`. Script builder gọi mạng nếu không có cache; nguồn tương lai có thể sửa dữ liệu nên receipt/bản raw nén mới là bản tái lập snapshot này.

## Triển khai

Chỉ thay frontend; giữ nguyên backend, database, billing giả lập và các model. Dataset JSON khoảng 200 KB, nguồn nén dưới 100 KB, không thêm image backend hoặc nhân bản DB. Đã triển khai image `equifolio-comparison-frontend:20261026` và chạy lại toàn bộ browser comparison + lazy tabs trên cổng production 80: đều qua. Backend vẫn `equifolio-universal-backend:20261026`. Fingerprint toàn bộ 543 giao dịch trước/sau smoke test trùng nhau; không có request ghi từ mô phỏng. Đã giữ image rollback `equifolio-comparison-frontend-before:20261026`; override frontend riêng tại `~/.local/state/equifolio-comparison-rollout/override.json`. Dung lượng trống sau triển khai khoảng 542 MB; không tải bộ dữ liệu lớn.
